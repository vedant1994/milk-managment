from datetime import date, timezone as dt_timezone
from decimal import Decimal, InvalidOperation
from functools import wraps
import json
import uuid

from django.core.paginator import Paginator
from django.db import connection, transaction
from django.http import JsonResponse
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.views.decorators.http import require_GET, require_POST

from .models import MilkEntry, MilkSession, MilkType
from .security import get_client_ip, rate_limit, security_logger
from .services import build_entries_queryset, compute_queryset_summary, get_user_settings


def api_login_required(view_func):
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            security_logger.warning(
                'Unauthorized API access attempt path=%s ip=%s',
                request.path, get_client_ip(request),
            )
            return JsonResponse({'error': 'Authentication required'}, status=401)
        return view_func(request, *args, **kwargs)
    return _wrapped


def _parse_decimal(value, default=None):
    if value is None or value == '':
        return default
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return None


def _upsert_entry_from_payload(user, client_uuid_obj, payload: dict):
    """Create or update a MilkEntry scoped to user and client_uuid."""
    date_str = payload.get('date')
    if not date_str:
        raise ValueError('date is required')
    entry_date = date.fromisoformat(date_str)

    qty = _parse_decimal(payload.get('quantity_liters'))
    rate = _parse_decimal(payload.get('rate_per_liter'))
    if qty is None or qty <= 0:
        raise ValueError('quantity_liters must be positive')
    if rate is None or rate < 0:
        raise ValueError('rate_per_liter must be non-negative')

    total = _parse_decimal(payload.get('total_amount'))
    if total is None:
        total = (qty * rate).quantize(Decimal('0.01'))
    else:
        total = total.quantize(Decimal('0.01'))

    session = payload.get('session') or MilkSession.MORNING
    if session not in MilkSession.values:
        session = MilkSession.MORNING

    milk_type = payload.get('milk_type') or MilkType.COW
    if milk_type not in MilkType.values:
        milk_type = MilkType.OTHER

    is_paid = bool(payload.get('is_paid', False))
    notes = str(payload.get('notes', '') or '')[:255]

    defaults = {
        'date': entry_date,
        'session': session,
        'milk_type': milk_type,
        'quantity_liters': qty.quantize(Decimal('0.01')),
        'rate_per_liter': rate.quantize(Decimal('0.01')),
        'total_amount': total,
        'is_paid': is_paid,
        'notes': notes,
        'is_deleted': False,
    }

    # Prevent duplicate active records for the same (user, date, session, milk_type)
    duplicate_slot = (
        MilkEntry.objects
        .filter(
            user=user,
            date=entry_date,
            session=session,
            milk_type=milk_type,
            is_deleted=False,
        )
        .exclude(client_uuid=client_uuid_obj)
        .first()
    )
    if duplicate_slot:
        for attr, val in defaults.items():
            setattr(duplicate_slot, attr, val)
        duplicate_slot.save()
        return duplicate_slot

    entry, _ = MilkEntry.objects.update_or_create(
        user=user,
        client_uuid=client_uuid_obj,
        defaults=defaults,
    )
    return entry


def _parse_client_timestamp(raw_ts):
    if not raw_ts:
        return None
    dt = parse_datetime(str(raw_ts))
    if dt is not None and timezone.is_naive(dt):
        dt = timezone.make_aware(dt, dt_timezone.utc)
    return dt


@require_GET
@api_login_required
@rate_limit('api_entries', limit=60, window=60)
def api_entries(request):
    """Return user's entries (with optional pagination), settings, and SQL-aggregated summary."""
    month_param = request.GET.get('month', 'all')
    qs, label, slug, normalized_month = build_entries_queryset(request.user, month_str=month_param)
    summary = compute_queryset_summary(qs, label, slug, normalized_month)
    user_settings = get_user_settings(request.user)

    page_param = request.GET.get('page')
    pagination = None
    if page_param is not None:
        try:
            page_size = min(200, max(1, int(request.GET.get('page_size', 30))))
        except ValueError:
            page_size = 30
        paginator = Paginator(qs, page_size)
        page_obj = paginator.get_page(page_param)
        entries = list(page_obj.object_list)
        pagination = {
            'page': page_obj.number,
            'page_size': page_size,
            'num_pages': paginator.num_pages,
            'total_count': paginator.count,
            'has_next': page_obj.has_next(),
            'has_previous': page_obj.has_previous(),
        }
    else:
        entries = list(qs)

    summary_json = {
        k: (float(v) if isinstance(v, Decimal) else v)
        for k, v in summary.items()
    }
    payload = {
        'user': {
            'username': request.user.username,
            'display_name': request.user.first_name or request.user.username,
        },
        'settings': user_settings.to_dict(),
        'entries': [e.to_dict() for e in entries],
        'summary': summary_json,
        'server_time': timezone.now().isoformat(),
    }
    if pagination is not None:
        payload['pagination'] = pagination
    return JsonResponse(payload)


@require_POST
@api_login_required
@rate_limit('api_sync', limit=60, window=60)
def api_sync(request):
    """Idempotent batch sync endpoint for offline-first IndexedDB operations."""
    try:
        body = json.loads(request.body.decode('utf-8') or '{}')
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON payload'}, status=400)

    operations = body.get('operations', [])
    if not isinstance(operations, list):
        return JsonResponse({'error': 'operations must be a list'}, status=400)
    if len(operations) > 500:
        return JsonResponse({'error': 'Too many operations in one batch (max 500)'}, status=400)

    synced_op_ids = []
    conflicts = []
    errors = []

    with transaction.atomic():
        for op in operations:
            op_id = op.get('op_id')
            action = op.get('action')
            raw_uuid = op.get('client_uuid')
            payload = op.get('payload') or {}
            client_ts = _parse_client_timestamp(op.get('updated_at') or op.get('queued_at'))

            try:
                client_uuid_obj = uuid.UUID(str(raw_uuid))
            except (ValueError, TypeError):
                errors.append({'op_id': op_id, 'error': 'Invalid client_uuid'})
                continue

            # Prevent collision if another user somehow generated the same UUID
            if MilkEntry.objects.filter(client_uuid=client_uuid_obj).exclude(user=request.user).exists():
                security_logger.warning(
                    'Cross-user UUID conflict attempt user=%s ip=%s client_uuid=%s',
                    request.user.username, get_client_ip(request), client_uuid_obj,
                )
                errors.append({'op_id': op_id, 'error': 'UUID conflict'})
                continue

            existing = MilkEntry.objects.filter(user=request.user, client_uuid=client_uuid_obj).first()
            if existing and client_ts and existing.updated_at and client_ts < existing.updated_at:
                # Last-write-wins: server already has a newer update from another device
                conflicts.append({'op_id': op_id, 'client_uuid': str(client_uuid_obj), 'resolution': 'server_kept'})
                if op_id is not None:
                    synced_op_ids.append(op_id)
                continue

            try:
                if action == 'upsert':
                    _upsert_entry_from_payload(request.user, client_uuid_obj, payload)
                elif action == 'delete':
                    MilkEntry.objects.filter(
                        user=request.user,
                        client_uuid=client_uuid_obj,
                    ).update(is_deleted=True, updated_at=timezone.now())
                else:
                    errors.append({'op_id': op_id, 'error': f'Unknown action: {action}'})
                    continue

                if op_id is not None:
                    synced_op_ids.append(op_id)
            except (ValueError, TypeError) as exc:
                errors.append({'op_id': op_id, 'error': str(exc)})

    all_entries = list(
        MilkEntry.objects.filter(user=request.user, is_deleted=False).order_by('-date', '-created_at')
    )
    user_settings = get_user_settings(request.user)

    return JsonResponse({
        'synced_op_ids': synced_op_ids,
        'conflicts': conflicts,
        'errors': errors,
        'entries': [e.to_dict() for e in all_entries],
        'settings': user_settings.to_dict(),
        'server_time': timezone.now().isoformat(),
    })


@require_GET
def api_health(request):
    """Lightweight connectivity probe; pass ?db=1 to verify live database connection."""
    payload = {'status': 'ok', 'authenticated': request.user.is_authenticated}
    if request.GET.get('db') == '1':
        try:
            with connection.cursor() as cursor:
                cursor.execute('SELECT 1')
                cursor.fetchone()
            payload['db_ok'] = True
            payload['database_engine'] = connection.vendor
        except Exception:
            return JsonResponse({'status': 'error', 'db_ok': False}, status=503)
    return JsonResponse(payload)
