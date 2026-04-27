from django.contrib import admin
from django.utils.translation import gettext_lazy as _
from .models import (
    ApprovalWorkflow, ApprovalNode, Document, 
    ApprovalRecord, ElectronicSignature, DocumentCC
)


class ApprovalNodeInline(admin.TabularInline):
    model = ApprovalNode
    extra = 0
    fields = ['name', 'node_type', 'approval_mode', 'order', 'required_approval_level', 'is_escalation_node']


@admin.register(ApprovalWorkflow)
class ApprovalWorkflowAdmin(admin.ModelAdmin):
    list_display = ['name', 'document_type', 'is_active', 'default_approval_days', 'created_at']
    list_filter = ['document_type', 'is_active', 'created_at']
    search_fields = ['name', 'description']
    readonly_fields = ['created_at', 'updated_at']
    inlines = [ApprovalNodeInline]
    fieldsets = (
        (None, {
            'fields': ('name', 'document_type', 'description')
        }),
        (_('设置'), {
            'fields': ('is_active', 'default_approval_days')
        }),
        (_('时间信息'), {
            'fields': ('created_at', 'updated_at')
        }),
    )


@admin.register(ApprovalNode)
class ApprovalNodeAdmin(admin.ModelAdmin):
    list_display = ['workflow', 'name', 'node_type', 'approval_mode', 'order', 'is_escalation_node']
    list_filter = ['node_type', 'approval_mode', 'is_escalation_node']
    search_fields = ['name', 'workflow__name']
    filter_horizontal = ['approvers']
    readonly_fields = ['created_at', 'updated_at']
    raw_id_fields = ['workflow']
    fieldsets = (
        (None, {
            'fields': ('workflow', 'name', 'node_type', 'order')
        }),
        (_('审批设置'), {
            'fields': ('approval_mode', 'required_approval_level', 'approvers')
        }),
        (_('督办设置'), {
            'fields': ('is_escalation_node',)
        }),
        (_('时间信息'), {
            'fields': ('created_at', 'updated_at')
        }),
    )


class ApprovalRecordInline(admin.TabularInline):
    model = ApprovalRecord
    extra = 0
    readonly_fields = ['document', 'node', 'approver', 'action', 'comment', 'processed_at']
    fields = ['approver', 'node', 'action', 'comment', 'processed_at']


class DocumentCCInline(admin.TabularInline):
    model = DocumentCC
    extra = 0
    raw_id_fields = ['employee']
    fields = ['employee', 'is_read', 'read_at']
    readonly_fields = ['read_at']


class ElectronicSignatureInline(admin.TabularInline):
    model = ElectronicSignature
    extra = 0
    readonly_fields = ['document', 'signatory', 'signature_hash', 'timestamp', 'ip_address', 'device_info']
    fields = ['signatory', 'signature_image', 'timestamp']


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ['title', 'document_type', 'document_number', 'author', 'priority', 'status', 'created_at']
    list_filter = ['document_type', 'status', 'priority', 'created_at', 'is_escalated', 'has_esignature']
    search_fields = ['title', 'document_number', 'content', 'author__name']
    readonly_fields = ['document_number', 'created_at', 'updated_at', 'submitted_at', 'approved_at', 'archived_at']
    raw_id_fields = ['author', 'department', 'workflow', 'current_node']
    inlines = [ApprovalRecordInline, DocumentCCInline, ElectronicSignatureInline]
    fieldsets = (
        (None, {
            'fields': ('title', 'document_type', 'document_number', 'content', 'attached_files')
        }),
        (_('作者信息'), {
            'fields': ('author', 'department', 'priority')
        }),
        (_('审批状态'), {
            'fields': ('status', 'workflow', 'current_node', 'approval_deadline', 'is_escalated', 'has_esignature')
        }),
        (_('时间信息'), {
            'fields': ('submitted_at', 'approved_at', 'archived_at', 'created_at', 'updated_at')
        }),
    )


@admin.register(ApprovalRecord)
class ApprovalRecordAdmin(admin.ModelAdmin):
    list_display = ['document', 'node', 'approver', 'action', 'processed_at']
    list_filter = ['action', 'processed_at']
    search_fields = ['document__title', 'approver__name', 'comment']
    readonly_fields = ['processed_at']
    raw_id_fields = ['document', 'node', 'approver']
    fieldsets = (
        (None, {
            'fields': ('document', 'node', 'approver', 'action', 'comment')
        }),
        (_('时间信息'), {
            'fields': ('processed_at',)
        }),
    )


@admin.register(ElectronicSignature)
class ElectronicSignatureAdmin(admin.ModelAdmin):
    list_display = ['document', 'signatory', 'timestamp', 'ip_address']
    list_filter = ['timestamp']
    search_fields = ['document__title', 'signatory__name']
    readonly_fields = ['signature_hash', 'timestamp']
    raw_id_fields = ['document', 'signatory']
    fieldsets = (
        (None, {
            'fields': ('document', 'signatory', 'signature_image', 'signature_hash')
        }),
        (_('技术信息'), {
            'fields': ('ip_address', 'device_info', 'timestamp')
        }),
    )


@admin.register(DocumentCC)
class DocumentCCAdmin(admin.ModelAdmin):
    list_display = ['document', 'employee', 'is_read', 'read_at', 'created_at']
    list_filter = ['is_read', 'created_at']
    search_fields = ['document__title', 'employee__name']
    readonly_fields = ['read_at', 'created_at']
    raw_id_fields = ['document', 'employee']
    fieldsets = (
        (None, {
            'fields': ('document', 'employee', 'is_read', 'read_at')
        }),
        (_('时间信息'), {
            'fields': ('created_at',)
        }),
    )
