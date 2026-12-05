from django.contrib import admin

from .models import Campaign, Contact, Delivery


@admin.register(Contact)
class ContactAdmin(admin.ModelAdmin):
    list_display = ('name', 'email', 'created_at')
    search_fields = ('name', 'email')


class DeliveryInline(admin.TabularInline):
    model = Delivery
    extra = 0
    readonly_fields = ('name', 'email', 'status', 'error', 'sent_at')


@admin.register(Campaign)
class CampaignAdmin(admin.ModelAdmin):
    list_display = ('subject', 'created_at', 'sent_count', 'failed_count')
    inlines = [DeliveryInline]
