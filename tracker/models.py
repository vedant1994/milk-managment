from decimal import Decimal
import uuid

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


class MilkType(models.TextChoices):
    COW = 'Cow', 'Cow Milk'
    BUFFALO = 'Buffalo', 'Buffalo Milk'
    FULL_CREAM = 'Full Cream', 'Full Cream'
    TONED = 'Toned', 'Toned Milk'
    MIXED = 'Mixed', 'Mixed Milk'
    OTHER = 'Other', 'Other'


class MilkSession(models.TextChoices):
    MORNING = 'morning', 'Morning'
    EVENING = 'evening', 'Evening'
    FULL_DAY = 'full_day', 'Full Day'


class UserMilkSettings(models.Model):
    """Per-user default milk preferences and vendor contact info for quick hisab."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='milk_settings',
    )
    currency_symbol = models.CharField(max_length=8, default='₹')
    default_rate = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=Decimal('60.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    default_quantity = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        default=Decimal('1.00'),
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    default_milk_type = models.CharField(
        max_length=30,
        choices=MilkType.choices,
        default=MilkType.COW,
    )
    vendor_name = models.CharField(max_length=100, blank=True)
    vendor_phone = models.CharField(
        max_length=20,
        blank=True,
        help_text='WhatsApp number with country code (e.g. 919876543210)',
    )
    monthly_budget = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f'{self.user.username} settings'

    def to_dict(self) -> dict:
        return {
            'currency_symbol': self.currency_symbol,
            'default_rate': float(self.default_rate),
            'default_quantity': float(self.default_quantity),
            'default_milk_type': self.default_milk_type,
            'vendor_name': self.vendor_name,
            'vendor_phone': self.vendor_phone,
            'monthly_budget': float(self.monthly_budget) if self.monthly_budget is not None else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }


class MilkEntry(models.Model):
    """Single daily milk usage and spending record, keyed by client_uuid for offline sync."""

    client_uuid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False, db_index=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='milk_entries',
    )
    date = models.DateField(db_index=True)
    session = models.CharField(
        max_length=20,
        choices=MilkSession.choices,
        default=MilkSession.MORNING,
    )
    milk_type = models.CharField(
        max_length=30,
        choices=MilkType.choices,
        default=MilkType.COW,
    )
    quantity_liters = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    rate_per_liter = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    total_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    is_paid = models.BooleanField(default=False)
    notes = models.CharField(max_length=255, blank=True)
    is_deleted = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-date', '-created_at']
        indexes = [
            models.Index(fields=['user', 'date', 'is_deleted'], name='idx_entry_user_date_del'),
            models.Index(fields=['user', 'is_deleted', '-date', '-created_at'], name='idx_entry_user_active_order'),
            models.Index(fields=['user', 'is_deleted', 'is_paid'], name='idx_entry_user_paid'),
            models.Index(fields=['user', 'updated_at'], name='idx_entry_user_updated'),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'date', 'session', 'milk_type'],
                condition=models.Q(is_deleted=False),
                name='uniq_active_milk_entry_slot',
            ),
        ]

    def save(self, *args, **kwargs):
        if self.total_amount is None:
            self.total_amount = (self.quantity_liters * self.rate_per_liter).quantize(Decimal('0.01'))
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f'{self.date} ({self.session}) - {self.quantity_liters}L = {self.total_amount}'

    def to_dict(self) -> dict:
        return {
            'id': self.id,
            'client_uuid': str(self.client_uuid),
            'date': self.date.isoformat(),
            'session': self.session,
            'session_label': self.get_session_display(),
            'milk_type': self.milk_type,
            'quantity_liters': float(self.quantity_liters),
            'rate_per_liter': float(self.rate_per_liter),
            'total_amount': float(self.total_amount),
            'is_paid': self.is_paid,
            'notes': self.notes,
            'is_deleted': self.is_deleted,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }
