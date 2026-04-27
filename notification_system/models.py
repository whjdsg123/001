from django.db import models
from django.conf import settings
from django.utils.translation import gettext_lazy as _
from django.utils import timezone


class Notification(models.Model):
    NOTIFICATION_TYPE_CHOICES = [
        ('meeting', '会议通知'),
        ('document', '公文通知'),
        ('supplies', '办公用品通知'),
        ('vehicle', '车辆通知'),
        ('system', '系统通知'),
        ('urgent', '紧急通知'),
    ]

    CHANNEL_CHOICES = [
        ('wechat', '企业微信'),
        ('email', '邮件'),
        ('sms', '短信'),
        ('in_app', '站内消息'),
    ]

    STATUS_CHOICES = [
        ('pending', '待发送'),
        ('sent', '已发送'),
        ('failed', '发送失败'),
        ('read', '已阅读'),
    ]

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='notifications',
        verbose_name='接收人',
        null=True,
        blank=True
    )
    notification_type = models.CharField(
        max_length=20,
        choices=NOTIFICATION_TYPE_CHOICES,
        default='system',
        verbose_name='通知类型'
    )
    channel = models.CharField(
        max_length=20,
        choices=CHANNEL_CHOICES,
        default='in_app',
        verbose_name='推送渠道'
    )
    title = models.CharField(max_length=200, verbose_name='通知标题')
    message = models.TextField(verbose_name='通知内容')
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='pending',
        verbose_name='状态'
    )
    is_urgent = models.BooleanField(default=False, verbose_name='是否紧急')
    is_read = models.BooleanField(default=False, verbose_name='是否已读')
    read_at = models.DateTimeField(null=True, blank=True, verbose_name='阅读时间')
    sent_at = models.DateTimeField(null=True, blank=True, verbose_name='发送时间')
    related_type = models.CharField(max_length=50, blank=True, null=True, verbose_name='关联类型')
    related_id = models.IntegerField(blank=True, null=True, verbose_name='关联ID')
    error_message = models.TextField(blank=True, null=True, verbose_name='错误信息')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')

    class Meta:
        verbose_name = '通知记录'
        verbose_name_plural = '通知记录管理'
        ordering = ['-created_at', '-is_urgent']

    def __str__(self):
        return f'{self.get_notification_type_display()} - {self.title} - {self.created_at.strftime("%Y-%m-%d %H:%M")}'

    def mark_as_read(self):
        if not self.is_read:
            self.is_read = True
            self.read_at = timezone.now()
            self.status = 'read'
            self.save()

    def mark_as_sent(self, success=True, error_message=''):
        if success:
            self.sent_at = timezone.now()
            self.status = 'sent'
        else:
            self.status = 'failed'
            self.error_message = error_message[:500] if error_message else ''
        self.save()


class NotificationTemplate(models.Model):
    TEMPLATE_TYPE_CHOICES = [
        ('meeting_reminder', '会议提醒'),
        ('meeting_invite', '会议邀请'),
        ('document_approval', '公文审批'),
        ('document_result', '公文结果'),
        ('supply_request', '办公用品申请'),
        ('supply_result', '办公用品结果'),
        ('vehicle_reservation', '车辆预约'),
        ('vehicle_result', '车辆结果'),
        ('urgent_reminder', '紧急提醒'),
    ]

    name = models.CharField(max_length=100, verbose_name='模板名称')
    template_type = models.CharField(
        max_length=50,
        choices=TEMPLATE_TYPE_CHOICES,
        verbose_name='模板类型'
    )
    channel = models.CharField(
        max_length=20,
        choices=Notification.CHANNEL_CHOICES,
        default='in_app',
        verbose_name='推送渠道'
    )
    title_template = models.CharField(max_length=200, verbose_name='标题模板')
    content_template = models.TextField(verbose_name='内容模板')
    is_active = models.BooleanField(default=True, verbose_name='是否启用')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        verbose_name = '通知模板'
        verbose_name_plural = '通知模板管理'
        ordering = ['template_type', 'channel']

    def __str__(self):
        return f'{self.get_template_type_display()} - {self.name}'

    def render(self, context):
        from django.template import Template, Context
        
        title = Template(self.title_template).render(Context(context))
        content = Template(self.content_template).render(Context(context))
        
        return title, content


class TodoItem(models.Model):
    TODO_TYPE_CHOICES = [
        ('meeting_approval', '会议审批'),
        ('document_approval', '公文审批'),
        ('supply_approval', '办公用品审批'),
        ('vehicle_approval', '车辆审批'),
        ('meeting_attendance', '会议确认'),
        ('escalation', '超期督办'),
    ]

    PRIORITY_CHOICES = [
        (1, '低'),
        (2, '中'),
        (3, '高'),
        (4, '紧急'),
    ]

    STATUS_CHOICES = [
        ('pending', '待处理'),
        ('in_progress', '处理中'),
        ('completed', '已完成'),
        ('cancelled', '已取消'),
        ('overdue', '已逾期'),
    ]

    assignee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='todo_items',
        verbose_name='负责人'
    )
    todo_type = models.CharField(
        max_length=50,
        choices=TODO_TYPE_CHOICES,
        verbose_name='待办类型'
    )
    title = models.CharField(max_length=200, verbose_name='待办标题')
    description = models.TextField(blank=True, null=True, verbose_name='待办描述')
    priority = models.IntegerField(
        choices=PRIORITY_CHOICES,
        default=2,
        verbose_name='优先级'
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='pending',
        verbose_name='状态'
    )
    due_date = models.DateTimeField(null=True, blank=True, verbose_name='截止时间')
    completed_at = models.DateTimeField(null=True, blank=True, verbose_name='完成时间')
    related_type = models.CharField(max_length=50, blank=True, null=True, verbose_name='关联类型')
    related_id = models.IntegerField(blank=True, null=True, verbose_name='关联ID')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        verbose_name = '待办事项'
        verbose_name_plural = '待办事项管理'
        ordering = ['-priority', 'due_date', '-created_at']

    def __str__(self):
        return f'{self.get_todo_type_display()} - {self.title} - {self.get_status_display()}'

    def is_overdue(self):
        if self.due_date and self.status == 'pending':
            return timezone.now() > self.due_date
        return False

    def complete(self):
        self.status = 'completed'
        self.completed_at = timezone.now()
        self.save()

    def cancel(self):
        self.status = 'cancelled'
        self.save()


class NotificationLog(models.Model):
    LOG_LEVEL_CHOICES = [
        ('info', '信息'),
        ('warning', '警告'),
        ('error', '错误'),
        ('success', '成功'),
    ]

    notification = models.ForeignKey(
        Notification,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='logs',
        verbose_name='关联通知'
    )
    level = models.CharField(
        max_length=20,
        choices=LOG_LEVEL_CHOICES,
        default='info',
        verbose_name='日志级别'
    )
    message = models.TextField(verbose_name='日志内容')
    channel = models.CharField(
        max_length=20,
        choices=Notification.CHANNEL_CHOICES,
        verbose_name='推送渠道'
    )
    recipient_info = models.CharField(max_length=200, blank=True, null=True, verbose_name='接收人信息')
    error_details = models.TextField(blank=True, null=True, verbose_name='错误详情')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')

    class Meta:
        verbose_name = '通知日志'
        verbose_name_plural = '通知日志管理'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.get_level_display()} - {self.created_at.strftime("%Y-%m-%d %H:%M")}'


class EscalationLevel(models.Model):
    LEVEL_CHOICES = [
        (1, '一级督办（本人提醒）'),
        (2, '二级督办（直属上级）'),
        (3, '三级督办（部门负责人）'),
        (4, '四级督办（公司领导）'),
    ]

    level = models.IntegerField(
        unique=True,
        choices=LEVEL_CHOICES,
        verbose_name='督办级别'
    )
    name = models.CharField(max_length=50, verbose_name='级别名称')
    delay_hours = models.IntegerField(
        default=0,
        verbose_name='触发延迟（小时）',
        help_text='超期后多少小时触发此级别督办'
    )
    notify_sms = models.BooleanField(default=False, verbose_name='是否发送短信')
    notify_wechat = models.BooleanField(default=True, verbose_name='是否发送企业微信')
    notify_email = models.BooleanField(default=True, verbose_name='是否发送邮件')
    is_active = models.BooleanField(default=True, verbose_name='是否启用')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        verbose_name = '督办级别配置'
        verbose_name_plural = '督办级别配置管理'
        ordering = ['level']

    def __str__(self):
        return f'{self.get_level_display()} - {self.name}'


class EscalationRecord(models.Model):
    ESCALATION_TYPE_CHOICES = [
        ('document', '公文超期'),
        ('meeting', '会议议题超期'),
        ('supply', '办公用品超期'),
        ('vehicle', '车辆预约超期'),
    ]

    original_record = models.ForeignKey(
        Notification,
        on_delete=models.CASCADE,
        related_name='escalations',
        verbose_name='原通知记录'
    )
    escalation_type = models.CharField(
        max_length=20,
        choices=ESCALATION_TYPE_CHOICES,
        verbose_name='督办类型'
    )
    escalation_level = models.ForeignKey(
        EscalationLevel,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name='督办级别'
    )
    original_approver = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='escalated_items',
        verbose_name='原审批人'
    )
    escalated_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='escalation_tasks',
        verbose_name='督办人'
    )
    title = models.CharField(max_length=200, verbose_name='督办标题')
    message = models.TextField(verbose_name='督办内容')
    original_due_date = models.DateTimeField(verbose_name='原截止时间')
    escalation_date = models.DateTimeField(auto_now_add=True, verbose_name='督办时间')
    related_type = models.CharField(max_length=50, blank=True, null=True, verbose_name='关联类型')
    related_id = models.IntegerField(blank=True, null=True, verbose_name='关联ID')
    is_resolved = models.BooleanField(default=False, verbose_name='是否已处理')
    resolved_at = models.DateTimeField(null=True, blank=True, verbose_name='处理时间')
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='resolved_escalations',
        verbose_name='处理人'
    )
    resolution_notes = models.TextField(blank=True, null=True, verbose_name='处理说明')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')

    class Meta:
        verbose_name = '超期督办记录'
        verbose_name_plural = '超期督办管理'
        ordering = ['-escalation_date']

    def __str__(self):
        return f'{self.get_escalation_type_display()} - {self.title}'

    def resolve(self, resolved_by, notes=''):
        self.is_resolved = True
        self.resolved_at = timezone.now()
        self.resolved_by = resolved_by
        self.resolution_notes = notes
        self.save()

    @classmethod
    def get_pending_escalations(cls, related_type, related_id):
        return cls.objects.filter(
            related_type=related_type,
            related_id=related_id,
            is_resolved=False
        )

    @classmethod
    def resolve_all_pending(cls, related_type, related_id, resolved_by, notes=''):
        pending = cls.get_pending_escalations(related_type, related_id)
        for record in pending:
            record.resolve(resolved_by, notes)
