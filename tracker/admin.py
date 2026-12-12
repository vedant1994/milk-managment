from django.contrib import admin

from .models import MilkEntry, UserMilkSettings


@admin.register(UserMilkSettings)
class UserMilkSettingsAdmin(admin.ModelAdmin):
    list_display = ('user', 'default_milk_type', 'default_quantity', 'default_rate', 'currency_symbol', 'vendor_name')


@admin.register(MilkEntry)
class MilkEntryAdmin(admin.ModelAdmin):
    list_display = ('date', 'user', 'session', 'milk_type', 'quantity_liters', 'rate_per_liter', 'total_amount', 'is_paid', 'is_deleted')
    list_filter = ('session', 'milk_type', 'is_paid', 'is_deleted', 'date')
    search_fields = ('user__username', 'notes', 'client_uuid')
