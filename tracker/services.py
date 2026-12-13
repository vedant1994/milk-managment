from calendar import monthrange
from datetime import date, datetime, timedelta
from decimal import Decimal

from django.db.models import Count, DecimalField, Q, Sum, Value
from django.db.models.functions import Coalesce
from django.utils import timezone

from .models import MilkEntry, UserMilkSettings


def parse_period_params(month_str: str | None, date_from_str: str | None = None, date_to_str: str | None = None):
    """Parse month ('YYYY-MM' or 'all') or explicit date range into [start, end_exclusive) bounds and label."""
    today = timezone.localdate()

    if date_from_str or date_to_str:
        try:
            start_date = date.fromisoformat(date_from_str) if date_from_str else None
        except ValueError:
            start_date = None
        try:
            end_inclusive = date.fromisoformat(date_to_str) if date_to_str else None
        except ValueError:
            end_inclusive = None
        if start_date or end_inclusive:
            end_exclusive = (end_inclusive + timedelta(days=1)) if end_inclusive else None
            if start_date and end_inclusive:
                label = f"{start_date.strftime('%d %b %Y')} - {end_inclusive.strftime('%d %b %Y')}"
                slug = f'{start_date.isoformat()}_to_{end_inclusive.isoformat()}'
            elif start_date:
                label = f"From {start_date.strftime('%d %b %Y')}"
                slug = f'from_{start_date.isoformat()}'
            else:
                label = f"Until {end_inclusive.strftime('%d %b %Y')}"
                slug = f'until_{end_inclusive.isoformat()}'
            return start_date, end_exclusive, label, slug, ''

    if month_str == 'all':
        return None, None, 'All Time', 'all_time', 'all'

    if month_str:
        try:
            dt = datetime.strptime(month_str, '%Y-%m')
            year, month = dt.year, dt.month
        except ValueError:
            year, month = today.year, today.month
    else:
        year, month = today.year, today.month

    last_day = monthrange(year, month)[1]
    start_date = date(year, month, 1)
    end_exclusive = date(year, month, last_day) + timedelta(days=1)
    label = start_date.strftime('%B %Y')
    slug = start_date.strftime('%Y-%m')
    return start_date, end_exclusive, label, slug, slug


def build_entries_queryset(user, month_str: str | None = None, date_from_str: str | None = None, date_to_str: str | None = None):
    """Build index-friendly queryset using half-open [start_date, end_exclusive) date range."""
    start_date, end_exclusive, label, slug, normalized_month = parse_period_params(
        month_str, date_from_str, date_to_str
    )
    qs = MilkEntry.objects.filter(user=user, is_deleted=False)
    if start_date:
        qs = qs.filter(date__gte=start_date)
    if end_exclusive:
        qs = qs.filter(date__lt=end_exclusive)
    return qs.order_by('-date', '-created_at'), label, slug, normalized_month


def compute_queryset_summary(qs, label: str, slug: str, normalized_month: str) -> dict:
    """Compute totals in PostgreSQL/SQLite via SQL aggregate() instead of loading rows into Python."""
    zero = Value(Decimal('0.00'), output_field=DecimalField(max_digits=12, decimal_places=2))
    agg = qs.aggregate(
        agg_entry_count=Count('id'),
        agg_days_count=Count('date', distinct=True),
        agg_total_liters=Coalesce(Sum('quantity_liters'), zero),
        agg_total_amount=Coalesce(Sum('total_amount'), zero),
        agg_paid_amount=Coalesce(Sum('total_amount', filter=Q(is_paid=True)), zero),
    )
    total_liters = Decimal(agg['agg_total_liters']).quantize(Decimal('0.01'))
    total_amount = Decimal(agg['agg_total_amount']).quantize(Decimal('0.01'))
    paid_amount = Decimal(agg['agg_paid_amount']).quantize(Decimal('0.01'))
    unpaid_amount = (total_amount - paid_amount).quantize(Decimal('0.01'))
    days_count = agg['agg_days_count'] or 0
    avg_rate = (total_amount / total_liters).quantize(Decimal('0.01')) if total_liters > 0 else Decimal('0.00')
    daily_avg_spend = (total_amount / days_count).quantize(Decimal('0.01')) if days_count > 0 else Decimal('0.00')
    daily_avg_liters = (total_liters / days_count).quantize(Decimal('0.01')) if days_count > 0 else Decimal('0.00')

    return {
        'period_label': label,
        'period_slug': slug,
        'month': normalized_month,
        'entry_count': agg['agg_entry_count'] or 0,
        'days_count': days_count,
        'total_liters': total_liters,
        'total_amount': total_amount,
        'paid_amount': paid_amount,
        'unpaid_amount': unpaid_amount,
        'avg_rate': avg_rate,
        'daily_avg_spend': daily_avg_spend,
        'daily_avg_liters': daily_avg_liters,
    }


def get_period_summary(user, month_str: str | None = None, date_from_str: str | None = None, date_to_str: str | None = None) -> dict:
    """Return SQL-aggregated summary without fetching individual entry rows."""
    qs, label, slug, normalized_month = build_entries_queryset(
        user, month_str, date_from_str, date_to_str
    )
    return compute_queryset_summary(qs, label, slug, normalized_month)


def get_filtered_entries(user, month_str: str | None = None, date_from_str: str | None = None, date_to_str: str | None = None):
    """Return active MilkEntry list and SQL-aggregated summary stats."""
    qs, label, slug, normalized_month = build_entries_queryset(
        user, month_str, date_from_str, date_to_str
    )
    summary = compute_queryset_summary(qs, label, slug, normalized_month)
    entries = list(qs)
    return entries, summary


def get_user_settings(user) -> UserMilkSettings:
    settings_obj, _ = UserMilkSettings.objects.get_or_create(user=user)
    return settings_obj
