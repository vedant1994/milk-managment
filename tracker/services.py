from calendar import monthrange
from datetime import date, datetime
from decimal import Decimal

from django.utils import timezone

from .models import MilkEntry, UserMilkSettings


def parse_period_params(month_str: str | None, date_from_str: str | None = None, date_to_str: str | None = None):
    """Parse month ('YYYY-MM' or 'all') or explicit date range into filter bounds and label."""
    today = timezone.localdate()

    if date_from_str or date_to_str:
        start_date = date.fromisoformat(date_from_str) if date_from_str else None
        end_date = date.fromisoformat(date_to_str) if date_to_str else None
        if start_date and end_date:
            label = f"{start_date.strftime('%d %b %Y')} - {end_date.strftime('%d %b %Y')}"
            slug = f'{start_date.isoformat()}_to_{end_date.isoformat()}'
        elif start_date:
            label = f"From {start_date.strftime('%d %b %Y')}"
            slug = f'from_{start_date.isoformat()}'
        else:
            label = f"Until {end_date.strftime('%d %b %Y')}"
            slug = f'until_{end_date.isoformat()}'
        return start_date, end_date, label, slug, ''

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
    end_date = date(year, month, last_day)
    label = start_date.strftime('%B %Y')
    slug = start_date.strftime('%Y-%m')
    return start_date, end_date, label, slug, slug


def get_filtered_entries(user, month_str: str | None = None, date_from_str: str | None = None, date_to_str: str | None = None):
    """Return queryset of active MilkEntry items and computed summary stats."""
    start_date, end_date, label, slug, normalized_month = parse_period_params(
        month_str, date_from_str, date_to_str
    )
    qs = MilkEntry.objects.filter(user=user, is_deleted=False)
    if start_date:
        qs = qs.filter(date__gte=start_date)
    if end_date:
        qs = qs.filter(date__lte=end_date)

    entries = list(qs.order_by('-date', '-created_at'))
    total_liters = sum((e.quantity_liters for e in entries), Decimal('0.00'))
    total_amount = sum((e.total_amount for e in entries), Decimal('0.00'))
    paid_amount = sum((e.total_amount for e in entries if e.is_paid), Decimal('0.00'))
    unpaid_amount = total_amount - paid_amount
    avg_rate = (total_amount / total_liters).quantize(Decimal('0.01')) if total_liters > 0 else Decimal('0.00')
    days_count = len({e.date for e in entries})

    summary = {
        'period_label': label,
        'period_slug': slug,
        'month': normalized_month,
        'entry_count': len(entries),
        'days_count': days_count,
        'total_liters': total_liters.quantize(Decimal('0.01')),
        'total_amount': total_amount.quantize(Decimal('0.01')),
        'paid_amount': paid_amount.quantize(Decimal('0.01')),
        'unpaid_amount': unpaid_amount.quantize(Decimal('0.01')),
        'avg_rate': avg_rate,
    }
    return entries, summary


def get_user_settings(user) -> UserMilkSettings:
    settings_obj, _ = UserMilkSettings.objects.get_or_create(user=user)
    return settings_obj
