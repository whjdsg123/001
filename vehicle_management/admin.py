from django.contrib import admin
from django.utils.translation import gettext_lazy as _
from .models import (
    Vehicle, Driver, VehicleReservation, VehicleUsageRecord,
    VehicleVerification, VehicleFeedback, VehicleMaintenance
)


class VehicleReservationInline(admin.TabularInline):
    model = VehicleReservation
    extra = 0
    fields = ['requester', 'start_time', 'end_time', 'status']
    readonly_fields = ['requester', 'start_time', 'end_time', 'status']


class VehicleUsageRecordInline(admin.TabularInline):
    model = VehicleUsageRecord
    extra = 0
    fields = ['user', 'driver', 'check_in_time', 'mileage_used', 'duration']
    readonly_fields = ['user', 'driver', 'check_in_time', 'mileage_used', 'duration']


class VehicleVerificationInline(admin.TabularInline):
    model = VehicleVerification
    extra = 0
    fields = ['user', 'verification_type', 'is_verified', 'verification_time']
    readonly_fields = ['user', 'verification_type', 'is_verified', 'verification_time']


@admin.register(Vehicle)
class VehicleAdmin(admin.ModelAdmin):
    list_display = [
        'plate_number', 'vehicle_type', 'brand', 'model', 'seating_capacity',
        'current_mileage', 'status', 'required_position_level', 'created_at'
    ]
    list_filter = ['vehicle_type', 'status', 'fuel_type', 'created_at']
    search_fields = ['plate_number', 'brand', 'model']
    readonly_fields = ['qr_token', 'created_at', 'updated_at']
    inlines = [VehicleReservationInline, VehicleUsageRecordInline, VehicleVerificationInline]
    fieldsets = (
        (None, {
            'fields': ('plate_number', 'vehicle_type', 'brand', 'model', 'seating_capacity', 'fuel_type')
        }),
        (_('状态信息'), {
            'fields': ('status', 'current_mileage', 'next_maintenance_mileage')
        }),
        (_('日期信息'), {
            'fields': ('purchase_date', 'last_maintenance_date')
        }),
        (_('权限设置'), {
            'fields': ('required_position_level',)
        }),
        (_('其他信息'), {
            'fields': ('image', 'qr_code', 'qr_token', 'notes')
        }),
        (_('时间信息'), {
            'fields': ('created_at', 'updated_at')
        }),
    )


@admin.register(Driver)
class DriverAdmin(admin.ModelAdmin):
    list_display = ['name', 'phone', 'license_type', 'license_expiry', 'is_active', 'employee']
    list_filter = ['is_active', 'license_type', 'created_at']
    search_fields = ['name', 'phone', 'license_number']
    readonly_fields = ['created_at', 'updated_at']
    raw_id_fields = ['employee']
    fieldsets = (
        (None, {
            'fields': ('name', 'phone', 'employee')
        }),
        (_('驾照信息'), {
            'fields': ('license_number', 'license_type', 'license_expiry')
        }),
        (_('状态'), {
            'fields': ('is_active', 'notes')
        }),
        (_('时间信息'), {
            'fields': ('created_at', 'updated_at')
        }),
    )


class VehicleUsageRecordInlineForReservation(admin.TabularInline):
    model = VehicleUsageRecord
    extra = 0
    fields = ['check_in_time', 'check_out_time', 'start_mileage', 'end_mileage', 'mileage_used', 'duration']
    readonly_fields = ['check_in_time', 'check_out_time', 'start_mileage', 'end_mileage', 'mileage_used', 'duration']


class VehicleVerificationInlineForReservation(admin.TabularInline):
    model = VehicleVerification
    extra = 0
    fields = ['user', 'verification_type', 'is_verified', 'verification_time']
    readonly_fields = ['user', 'verification_type', 'is_verified', 'verification_time']


@admin.register(VehicleReservation)
class VehicleReservationAdmin(admin.ModelAdmin):
    list_display = [
        'vehicle', 'requester', 'driver', 'start_time', 'end_time',
        'destination', 'status', 'priority', 'created_at'
    ]
    list_filter = ['status', 'priority', 'created_at']
    search_fields = ['requester__name', 'vehicle__plate_number', 'purpose', 'destination']
    readonly_fields = [
        'actual_duration', 'created_at', 'updated_at', 'approved_at',
        'actual_start_time', 'actual_end_time'
    ]
    raw_id_fields = ['vehicle', 'requester', 'department', 'driver', 'approved_by']
    inlines = [VehicleUsageRecordInlineForReservation, VehicleVerificationInlineForReservation]
    fieldsets = (
        (None, {
            'fields': ('vehicle', 'requester', 'department', 'driver')
        }),
        (_('时间安排'), {
            'fields': ('start_time', 'end_time')
        }),
        (_('用车信息'), {
            'fields': ('purpose', 'destination', 'passenger_count', 'priority')
        }),
        (_('状态信息'), {
            'fields': ('status', 'approval_remark', 'approved_by', 'approved_at')
        }),
        (_('实际使用'), {
            'fields': (
                'actual_start_time', 'actual_end_time', 'actual_duration',
                'start_mileage', 'end_mileage'
            )
        }),
        (_('时间信息'), {
            'fields': ('created_at', 'updated_at')
        }),
    )


@admin.register(VehicleUsageRecord)
class VehicleUsageRecordAdmin(admin.ModelAdmin):
    list_display = [
        'vehicle', 'user', 'driver', 'check_in_time', 'check_out_time',
        'mileage_used', 'duration', 'created_at'
    ]
    list_filter = ['created_at']
    search_fields = ['vehicle__plate_number', 'user__name', 'driver__name']
    readonly_fields = ['created_at']
    raw_id_fields = ['reservation', 'vehicle', 'driver', 'user']
    fieldsets = (
        (None, {
            'fields': ('reservation', 'vehicle', 'driver', 'user')
        }),
        (_('使用时间'), {
            'fields': ('check_in_time', 'check_out_time', 'duration')
        }),
        (_('里程信息'), {
            'fields': ('start_mileage', 'end_mileage', 'mileage_used')
        }),
        (_('其他'), {
            'fields': ('notes',)
        }),
        (_('时间信息'), {
            'fields': ('created_at',)
        }),
    )


@admin.register(VehicleVerification)
class VehicleVerificationAdmin(admin.ModelAdmin):
    list_display = [
        'vehicle', 'user', 'verification_type', 'is_verified',
        'verification_time', 'ip_address'
    ]
    list_filter = ['verification_type', 'is_verified', 'verification_time']
    search_fields = ['vehicle__plate_number', 'user__name', 'qr_token']
    readonly_fields = ['verification_time']
    raw_id_fields = ['reservation', 'vehicle', 'user']
    fieldsets = (
        (None, {
            'fields': ('reservation', 'vehicle', 'user', 'verification_type')
        }),
        (_('核验信息'), {
            'fields': ('qr_token', 'is_verified', 'ip_address', 'device_info', 'notes')
        }),
        (_('时间信息'), {
            'fields': ('verification_time',)
        }),
    )


@admin.register(VehicleFeedback)
class VehicleFeedbackAdmin(admin.ModelAdmin):
    list_display = [
        'reservation', 'user', 'overall_rating', 'vehicle_condition_rating',
        'driver_service_rating', 'has_problem', 'created_at'
    ]
    list_filter = ['overall_rating', 'has_problem', 'created_at']
    search_fields = ['user__name', 'comments', 'suggestions']
    readonly_fields = ['created_at']
    raw_id_fields = ['reservation', 'user']
    fieldsets = (
        (None, {
            'fields': ('reservation', 'user')
        }),
        (_('评分'), {
            'fields': (
                'vehicle_condition_rating', 'driver_service_rating',
                'overall_rating'
            )
        }),
        (_('评价内容'), {
            'fields': ('comments', 'suggestions')
        }),
        (_('问题反馈'), {
            'fields': ('has_problem', 'problem_description')
        }),
        (_('时间信息'), {
            'fields': ('created_at',)
        }),
    )


@admin.register(VehicleMaintenance)
class VehicleMaintenanceAdmin(admin.ModelAdmin):
    list_display = [
        'vehicle', 'maintenance_type', 'scheduled_date', 'actual_date',
        'mileage_at_maintenance', 'cost', 'status', 'created_at'
    ]
    list_filter = ['maintenance_type', 'status', 'scheduled_date']
    search_fields = ['vehicle__plate_number', 'description', 'notes']
    readonly_fields = ['created_at', 'updated_at']
    raw_id_fields = ['vehicle']
    fieldsets = (
        (None, {
            'fields': ('vehicle', 'maintenance_type', 'description')
        }),
        (_('时间信息'), {
            'fields': ('scheduled_date', 'actual_date', 'mileage_at_maintenance')
        }),
        (_('状态信息'), {
            'fields': ('status', 'cost', 'notes')
        }),
        (_('时间信息'), {
            'fields': ('created_at', 'updated_at')
        }),
    )
