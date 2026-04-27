from django.contrib import admin
from django.utils.translation import gettext_lazy as _
from .models import (
    Notification, NotificationTemplate, TodoItem,
    NotificationLog, EscalationRecord
)


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = [
        'recipient', 'notification_type', 'channel', 'title',
        'status', 'is_urgent', 'is_read', 'sent_at', 'created_at'
    ]
    list_filter = [
        'notification_type', 'channel', 'status', 'is_urgent',
        'is_read', 'created_at', 'sent_at'
    ]
    search_fields = ['title', 'message', 'recipient__name', 'recipient__employee_id']
    readonly_fields = ['sent_at', 'read_at', 'created_at']
    raw_id_fields = ['recipient']
    fieldsets = (
        (None, {
            'fields': ('recipient', 'notification_type', 'channel')
        }),
        (_('内容'), {
            'fields': ('title', 'message')
        }),
        (_('状态'), {
            'fields': ('status', 'is_urgent', 'is_read', 'sent_at', 'read_at')
        }),
        (_('关联'), {
            'fields': ('related_type', 'related_id')
        }),
        (_('错误信息'), {
            'fields': ('error_message',)
        }),
        (_('时间信息'), {
            'fields': ('created_at',)
        }),
    )
    actions = ['mark_as_read', 'mark_as_pending']

    def mark_as_read(self, request, queryset):
        updated = queryset.update(is_read=True, status='read')
        self.message_user(request, f'已将 {updated} 条通知标记为已读')
    mark_as_read.short_description = '标记为已读'

    def mark_as_pending(self, request, queryset):
        updated = queryset.update(status='pending')
        self.message_user(request, f'已将 {updated} 条通知标记为待发送')
    mark_as_pending.short_description = '标记为待发送'


@admin.register(NotificationTemplate)
class NotificationTemplateAdmin(admin.ModelAdmin):
    list_display = [
        'name', 'template_type', 'channel', 'is_active',
        'created_at', 'updated_at'
    ]
    list_filter = ['template_type', 'channel', 'is_active', 'created_at']
    search_fields = ['name', 'title_template', 'content_template']
    readonly_fields = ['created_at', 'updated_at']
    fieldsets = (
        (None, {
            'fields': ('name', 'template_type', 'channel', 'is_active')
        }),
        (_('模板内容'), {
            'fields': ('title_template', 'content_template')
        }),
        (_('时间信息'), {
            'fields': ('created_at', 'updated_at')
        }),
    )


@admin.register(TodoItem)
class TodoItemAdmin(admin.ModelAdmin):
    list_display = [
        'assignee', 'todo_type', 'title', 'priority', 'status',
        'due_date', 'completed_at', 'created_at'
    ]
    list_filter = [
        'todo_type', 'priority', 'status', 'due_date',
        'created_at', 'completed_at'
    ]
    search_fields = ['title', 'description', 'assignee__name']
    readonly_fields = ['completed_at', 'created_at', 'updated_at']
    raw_id_fields = ['assignee']
    fieldsets = (
        (None, {
            'fields': ('assignee', 'todo_type', 'title', 'description')
        }),
        (_('优先级'), {
            'fields': ('priority', 'due_date')
        }),
        (_('状态'), {
            'fields': ('status', 'completed_at')
        }),
        (_('关联'), {
            'fields': ('related_type', 'related_id')
        }),
        (_('时间信息'), {
            'fields': ('created_at', 'updated_at')
        }),
    )
    actions = ['mark_as_completed', 'mark_as_cancelled', 'mark_as_pending']

    def mark_as_completed(self, request, queryset):
        from django.utils import timezone
        updated = queryset.update(status='completed', completed_at=timezone.now())
        self.message_user(request, f'已将 {updated} 条待办标记为已完成')
    mark_as_completed.short_description = '标记为已完成'

    def mark_as_cancelled(self, request, queryset):
        updated = queryset.update(status='cancelled')
        self.message_user(request, f'已将 {updated} 条待办标记为已取消')
    mark_as_cancelled.short_description = '标记为已取消'

    def mark_as_pending(self, request, queryset):
        updated = queryset.update(status='pending')
        self.message_user(request, f'已将 {updated} 条待办标记为待处理')
    mark_as_pending.short_description = '标记为待处理'


@admin.register(NotificationLog)
class NotificationLogAdmin(admin.ModelAdmin):
    list_display = [
        'notification', 'level', 'channel', 'message',
        'recipient_info', 'created_at'
    ]
    list_filter = ['level', 'channel', 'created_at']
    search_fields = ['message', 'recipient_info', 'error_details']
    readonly_fields = ['created_at']
    raw_id_fields = ['notification']
    fieldsets = (
        (None, {
            'fields': ('notification', 'level', 'channel', 'message')
        }),
        (_('详细信息'), {
            'fields': ('recipient_info', 'error_details')
        }),
        (_('时间信息'), {
            'fields': ('created_at',)
        }),
    )


@admin.register(EscalationRecord)
class EscalationRecordAdmin(admin.ModelAdmin):
    list_display = [
        'escalation_type', 'title', 'original_approver',
        'escalated_to', 'is_resolved', 'escalation_date', 'resolved_at'
    ]
    list_filter = ['escalation_type', 'is_resolved', 'escalation_date']
    search_fields = ['title', 'message', 'original_approver__name', 'escalated_to__name']
    readonly_fields = ['escalation_date', 'resolved_at', 'created_at']
    raw_id_fields = ['original_record', 'original_approver', 'escalated_to', 'resolved_by']
    fieldsets = (
        (None, {
            'fields': ('original_record', 'escalation_type', 'title', 'message')
        }),
        (_('人员信息'), {
            'fields': ('original_approver', 'escalated_to')
        }),
        (_('时间信息'), {
            'fields': ('original_due_date', 'escalation_date')
        }),
        (_('处理信息'), {
            'fields': ('is_resolved', 'resolved_at', 'resolved_by', 'resolution_notes')
        }),
        (_('创建时间'), {
            'fields': ('created_at',)
        }),
    )
