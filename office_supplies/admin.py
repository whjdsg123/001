from django.contrib import admin
from django.utils.translation import gettext_lazy as _
from .models import (
    SupplyCategory, OfficeSupply, StockRecord,
    SupplyRequest, SupplyRequestItem, PurchaseReminder, BudgetUsageRecord
)


class OfficeSupplyInline(admin.TabularInline):
    model = OfficeSupply
    extra = 0
    fields = ['name', 'specification', 'unit', 'unit_price', 'current_stock', 'status']


@admin.register(SupplyCategory)
class SupplyCategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'parent', 'created_at']
    list_filter = ['parent', 'created_at']
    search_fields = ['name', 'description']
    readonly_fields = ['created_at', 'updated_at']
    inlines = [OfficeSupplyInline]
    fieldsets = (
        (None, {
            'fields': ('name', 'parent', 'description')
        }),
        (_('时间信息'), {
            'fields': ('created_at', 'updated_at')
        }),
    )


class StockRecordInline(admin.TabularInline):
    model = StockRecord
    extra = 0
    readonly_fields = ['supply', 'operation_type', 'quantity', 'current_stock', 'operator', 'notes', 'created_at']
    fields = ['operation_type', 'quantity', 'current_stock', 'operator', 'notes', 'created_at']


@admin.register(OfficeSupply)
class OfficeSupplyAdmin(admin.ModelAdmin):
    list_display = ['name', 'category', 'specification', 'unit', 'unit_price', 'current_stock', 'status', 'is_active']
    list_filter = ['category', 'status', 'is_active', 'created_at']
    search_fields = ['name', 'specification', 'description']
    readonly_fields = ['created_at', 'updated_at']
    inlines = [StockRecordInline]
    fieldsets = (
        (None, {
            'fields': ('name', 'category', 'specification', 'unit', 'unit_price')
        }),
        (_('库存信息'), {
            'fields': ('current_stock', 'minimum_stock', 'maximum_stock', 'status')
        }),
        (_('其他信息'), {
            'fields': ('image', 'description', 'is_active')
        }),
        (_('时间信息'), {
            'fields': ('created_at', 'updated_at')
        }),
    )


@admin.register(StockRecord)
class StockRecordAdmin(admin.ModelAdmin):
    list_display = ['supply', 'operation_type', 'quantity', 'current_stock', 'operator', 'created_at']
    list_filter = ['operation_type', 'created_at']
    search_fields = ['supply__name', 'notes']
    readonly_fields = ['created_at']
    raw_id_fields = ['supply', 'operator']
    fieldsets = (
        (None, {
            'fields': ('supply', 'operation_type', 'quantity', 'current_stock')
        }),
        (_('操作信息'), {
            'fields': ('operator', 'notes')
        }),
        (_('时间信息'), {
            'fields': ('created_at',)
        }),
    )


class SupplyRequestItemInline(admin.TabularInline):
    model = SupplyRequestItem
    extra = 0
    raw_id_fields = ['supply']
    fields = ['supply', 'quantity', 'unit_price', 'notes']


@admin.register(SupplyRequest)
class SupplyRequestAdmin(admin.ModelAdmin):
    list_display = ['requester', 'department', 'request_date', 'total_amount', 'status', 'created_at']
    list_filter = ['status', 'request_date', 'department', 'created_at']
    search_fields = ['requester__name', 'purpose']
    readonly_fields = ['total_amount', 'request_date', 'created_at', 'updated_at', 'approved_at', 'fulfilled_at']
    raw_id_fields = ['requester', 'department', 'approved_by', 'fulfilled_by']
    inlines = [SupplyRequestItemInline]
    fieldsets = (
        (None, {
            'fields': ('requester', 'department', 'purpose')
        }),
        (_('状态信息'), {
            'fields': ('status', 'total_amount')
        }),
        (_('审批信息'), {
            'fields': ('approval_remark', 'approved_by', 'approved_at')
        }),
        (_('发放信息'), {
            'fields': ('fulfilled_by', 'fulfilled_at')
        }),
        (_('时间信息'), {
            'fields': ('request_date', 'created_at', 'updated_at')
        }),
    )


@admin.register(SupplyRequestItem)
class SupplyRequestItemAdmin(admin.ModelAdmin):
    list_display = ['request', 'supply', 'quantity', 'unit_price', 'created_at']
    list_filter = ['created_at']
    search_fields = ['request__requester__name', 'supply__name']
    readonly_fields = ['unit_price', 'created_at']
    raw_id_fields = ['request', 'supply']
    fieldsets = (
        (None, {
            'fields': ('request', 'supply', 'quantity', 'unit_price', 'notes')
        }),
        (_('时间信息'), {
            'fields': ('created_at',)
        }),
    )


@admin.register(PurchaseReminder)
class PurchaseReminderAdmin(admin.ModelAdmin):
    list_display = ['supply', 'current_stock', 'minimum_stock', 'priority', 'status', 'created_at']
    list_filter = ['priority', 'status', 'created_at']
    search_fields = ['supply__name', 'notes']
    readonly_fields = ['current_stock', 'minimum_stock', 'created_at', 'resolved_at']
    raw_id_fields = ['supply', 'resolved_by']
    fieldsets = (
        (None, {
            'fields': ('supply', 'current_stock', 'minimum_stock', 'priority', 'status')
        }),
        (_('处理信息'), {
            'fields': ('notes', 'resolved_by', 'resolved_at')
        }),
        (_('时间信息'), {
            'fields': ('created_at',)
        }),
    )


@admin.register(BudgetUsageRecord)
class BudgetUsageRecordAdmin(admin.ModelAdmin):
    list_display = ['department', 'year', 'quarter', 'amount', 'request', 'created_at']
    list_filter = ['year', 'quarter', 'department', 'created_at']
    search_fields = ['department__name', 'description']
    readonly_fields = ['created_at']
    raw_id_fields = ['department', 'request']
    fieldsets = (
        (None, {
            'fields': ('department', 'year', 'quarter', 'request', 'amount')
        }),
        (_('说明'), {
            'fields': ('description',)
        }),
        (_('时间信息'), {
            'fields': ('created_at',)
        }),
    )
