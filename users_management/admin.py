from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.utils.translation import gettext_lazy as _
from .models import Department, PositionLevel, Employee


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ['name', 'parent', 'budget_quota', 'created_at']
    list_filter = ['parent', 'created_at']
    search_fields = ['name', 'description']
    ordering = ['name']
    readonly_fields = ['created_at', 'updated_at']
    fieldsets = (
        (None, {
            'fields': ('name', 'parent', 'description')
        }),
        (_('预算设置'), {
            'fields': ('budget_quota',)
        }),
        (_('时间信息'), {
            'fields': ('created_at', 'updated_at')
        }),
    )


@admin.register(PositionLevel)
class PositionLevelAdmin(admin.ModelAdmin):
    list_display = ['name', 'level', 'can_reserve_vehicle', 'vehicle_reservation_priority', 'created_at']
    list_filter = ['can_reserve_vehicle', 'created_at']
    search_fields = ['name', 'description']
    ordering = ['level']
    readonly_fields = ['created_at']
    fieldsets = (
        (None, {
            'fields': ('name', 'level', 'description')
        }),
        (_('权限设置'), {
            'fields': ('can_reserve_vehicle', 'vehicle_reservation_priority')
        }),
        (_('时间信息'), {
            'fields': ('created_at',)
        }),
    )


@admin.register(Employee)
class EmployeeAdmin(BaseUserAdmin):
    list_display = ['employee_id', 'name', 'department', 'position_level', 'is_active', 'is_staff', 'date_joined']
    list_filter = ['gender', 'is_active', 'is_staff', 'department', 'position_level', 'date_joined']
    search_fields = ['employee_id', 'name', 'email', 'phone', 'wechat_userid']
    ordering = ['employee_id']
    filter_horizontal = ['groups', 'user_permissions']
    readonly_fields = ['date_joined', 'created_at', 'updated_at', 'last_login']
    
    fieldsets = (
        (None, {
            'fields': ('employee_id', 'password')
        }),
        (_('个人信息'), {
            'fields': ('name', 'gender', 'email', 'phone', 'avatar')
        }),
        (_('组织信息'), {
            'fields': ('department', 'position_level', 'position', 'wechat_userid')
        }),
        (_('权限信息'), {
            'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')
        }),
        (_('时间信息'), {
            'fields': ('date_joined', 'last_login', 'created_at', 'updated_at')
        }),
    )
    
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('employee_id', 'name', 'email', 'password1', 'password2'),
        }),
    )

    def get_readonly_fields(self, request, obj=None):
        if obj:
            return self.readonly_fields + ['employee_id']
        return self.readonly_fields
