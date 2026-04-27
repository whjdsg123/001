from django.contrib import admin
from django.utils.translation import gettext_lazy as _
from .models import (
    MeetingRoom, MeetingTopic, Meeting, MeetingParticipant,
    MeetingAgenda, MeetingMinutes, CheckInRecord
)


@admin.register(MeetingRoom)
class MeetingRoomAdmin(admin.ModelAdmin):
    list_display = ['name', 'capacity', 'location', 'status', 'created_at']
    list_filter = ['status', 'created_at']
    search_fields = ['name', 'location', 'equipment']
    readonly_fields = ['created_at', 'updated_at']
    fieldsets = (
        (None, {
            'fields': ('name', 'capacity', 'location', 'equipment')
        }),
        (_('状态'), {
            'fields': ('status',)
        }),
        (_('时间信息'), {
            'fields': ('created_at', 'updated_at')
        }),
    )


@admin.register(MeetingTopic)
class MeetingTopicAdmin(admin.ModelAdmin):
    list_display = ['title', 'proposer', 'department', 'priority', 'status', 'created_at']
    list_filter = ['status', 'priority', 'department', 'created_at']
    search_fields = ['title', 'description', 'proposer__name']
    readonly_fields = ['created_at', 'updated_at']
    raw_id_fields = ['proposer', 'department', 'reviewed_by', 'meeting']
    fieldsets = (
        (None, {
            'fields': ('title', 'description', 'proposer', 'department')
        }),
        (_('议题信息'), {
            'fields': ('estimated_duration', 'priority', 'meeting')
        }),
        (_('审核信息'), {
            'fields': ('status', 'review_comment', 'reviewed_by', 'reviewed_at')
        }),
        (_('时间信息'), {
            'fields': ('created_at', 'updated_at')
        }),
    )


class MeetingParticipantInline(admin.TabularInline):
    model = MeetingParticipant
    extra = 0
    raw_id_fields = ['employee']
    fields = ['employee', 'participant_type', 'is_confirmed', 'check_in_time']
    readonly_fields = ['check_in_time']


class MeetingAgendaInline(admin.TabularInline):
    model = MeetingAgenda
    extra = 0
    raw_id_fields = ['presenter', 'topic']
    fields = ['order', 'title', 'presenter', 'estimated_duration', 'topic']


@admin.register(Meeting)
class MeetingAdmin(admin.ModelAdmin):
    list_display = ['title', 'organizer', 'room', 'start_time', 'end_time', 'status', 'created_at']
    list_filter = ['status', 'start_time', 'created_at']
    search_fields = ['title', 'description', 'organizer__name']
    readonly_fields = ['created_at', 'updated_at', 'qr_code_token']
    raw_id_fields = ['room', 'organizer']
    inlines = [MeetingParticipantInline, MeetingAgendaInline]
    fieldsets = (
        (None, {
            'fields': ('title', 'description', 'organizer', 'room')
        }),
        (_('时间安排'), {
            'fields': ('start_time', 'end_time')
        }),
        (_('状态信息'), {
            'fields': ('status', 'check_in_qr_code', 'qr_code_token')
        }),
        (_('时间信息'), {
            'fields': ('created_at', 'updated_at')
        }),
    )


@admin.register(MeetingParticipant)
class MeetingParticipantAdmin(admin.ModelAdmin):
    list_display = ['meeting', 'employee', 'participant_type', 'is_confirmed', 'check_in_time', 'created_at']
    list_filter = ['participant_type', 'is_confirmed', 'created_at']
    search_fields = ['meeting__title', 'employee__name']
    readonly_fields = ['created_at']
    raw_id_fields = ['meeting', 'employee']
    fieldsets = (
        (None, {
            'fields': ('meeting', 'employee', 'participant_type')
        }),
        (_('参会状态'), {
            'fields': ('is_confirmed', 'confirmed_at', 'check_in_time', 'check_out_time')
        }),
        (_('时间信息'), {
            'fields': ('created_at',)
        }),
    )


@admin.register(MeetingAgenda)
class MeetingAgendaAdmin(admin.ModelAdmin):
    list_display = ['meeting', 'order', 'title', 'presenter', 'estimated_duration', 'created_at']
    list_filter = ['created_at']
    search_fields = ['meeting__title', 'title', 'presenter__name']
    readonly_fields = ['created_at', 'updated_at']
    raw_id_fields = ['meeting', 'presenter', 'topic']
    fieldsets = (
        (None, {
            'fields': ('meeting', 'order', 'title', 'description')
        }),
        (_('议程信息'), {
            'fields': ('presenter', 'estimated_duration', 'topic')
        }),
        (_('时间信息'), {
            'fields': ('created_at', 'updated_at')
        }),
    )


@admin.register(MeetingMinutes)
class MeetingMinutesAdmin(admin.ModelAdmin):
    list_display = ['meeting', 'author', 'is_archived', 'archived_at', 'created_at']
    list_filter = ['is_archived', 'created_at', 'archived_at']
    search_fields = ['meeting__title', 'content']
    readonly_fields = ['created_at', 'updated_at']
    raw_id_fields = ['meeting', 'author', 'archived_by']
    fieldsets = (
        (None, {
            'fields': ('meeting', 'content', 'author', 'attached_files')
        }),
        (_('归档信息'), {
            'fields': ('is_archived', 'archived_at', 'archived_by')
        }),
        (_('时间信息'), {
            'fields': ('created_at', 'updated_at')
        }),
    )


@admin.register(CheckInRecord)
class CheckInRecordAdmin(admin.ModelAdmin):
    list_display = ['meeting', 'participant', 'check_in_time', 'check_in_method', 'ip_address']
    list_filter = ['check_in_method', 'check_in_time']
    search_fields = ['meeting__title', 'participant__employee__name']
    readonly_fields = ['check_in_time']
    raw_id_fields = ['meeting', 'participant']
    fieldsets = (
        (None, {
            'fields': ('meeting', 'participant', 'check_in_method')
        }),
        (_('技术信息'), {
            'fields': ('ip_address', 'device_info')
        }),
        (_('时间信息'), {
            'fields': ('check_in_time',)
        }),
    )
