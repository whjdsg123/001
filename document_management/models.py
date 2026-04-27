from django.db import models
from django.conf import settings
from django.utils.translation import gettext_lazy as _
from django.utils import timezone
from datetime import timedelta


class ApprovalWorkflow(models.Model):
    DOCUMENT_TYPE_CHOICES = [
        ('notice', '通知'),
        ('request', '请示'),
        ('report', '报告'),
    ]

    name = models.CharField(max_length=100, verbose_name='流程名称')
    document_type = models.CharField(
        max_length=20,
        choices=DOCUMENT_TYPE_CHOICES,
        unique=True,
        verbose_name='公文类型'
    )
    description = models.TextField(blank=True, null=True, verbose_name='流程描述')
    is_active = models.BooleanField(default=True, verbose_name='是否启用')
    default_approval_days = models.IntegerField(
        default=3,
        verbose_name='默认审批时限（天）'
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        verbose_name = '审批流程'
        verbose_name_plural = '审批流程管理'
        ordering = ['document_type']

    def __str__(self):
        return f'{self.get_document_type_display()} - {self.name}'

    @classmethod
    def get_workflow_by_type(cls, doc_type):
        try:
            return cls.objects.get(document_type=doc_type, is_active=True)
        except cls.DoesNotExist:
            return None


class ApprovalNode(models.Model):
    NODE_TYPE_CHOICES = [
        ('start', '开始节点'),
        ('approval', '审批节点'),
        ('cc', '抄送节点'),
        ('end', '结束节点'),
    ]

    APPROVAL_MODE_CHOICES = [
        ('or', '或签（一人通过即可）'),
        ('and', '会签（需全部通过）'),
    ]

    workflow = models.ForeignKey(
        ApprovalWorkflow,
        on_delete=models.CASCADE,
        related_name='nodes',
        verbose_name='所属流程'
    )
    name = models.CharField(max_length=100, verbose_name='节点名称')
    node_type = models.CharField(
        max_length=20,
        choices=NODE_TYPE_CHOICES,
        default='approval',
        verbose_name='节点类型'
    )
    approval_mode = models.CharField(
        max_length=10,
        choices=APPROVAL_MODE_CHOICES,
        default='or',
        verbose_name='审批方式'
    )
    order = models.IntegerField(verbose_name='节点顺序')
    required_approval_level = models.IntegerField(
        default=1,
        verbose_name='所需审批职级',
        help_text='对应职级表中的level字段'
    )
    approvers = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        blank=True,
        related_name='approval_nodes',
        verbose_name='审批人'
    )
    is_escalation_node = models.BooleanField(
        default=False,
        verbose_name='是否为超期督办节点'
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        verbose_name = '审批节点'
        verbose_name_plural = '审批节点管理'
        ordering = ['workflow', 'order']
        unique_together = ['workflow', 'order']

    def __str__(self):
        return f'{self.workflow.name} - {self.name}'


class Document(models.Model):
    DOCUMENT_TYPE_CHOICES = [
        ('notice', '通知'),
        ('request', '请示'),
        ('report', '报告'),
    ]

    STATUS_CHOICES = [
        ('draft', '草稿'),
        ('submitted', '已提交'),
        ('in_approval', '审批中'),
        ('approved', '已通过'),
        ('rejected', '已驳回'),
        ('escalated', '超期督办'),
        ('archived', '已归档'),
    ]

    PRIORITY_CHOICES = [
        (1, '低'),
        (2, '中'),
        (3, '高'),
        (4, '紧急'),
    ]

    title = models.CharField(max_length=200, verbose_name='公文标题')
    document_type = models.CharField(
        max_length=20,
        choices=DOCUMENT_TYPE_CHOICES,
        verbose_name='公文类型'
    )
    document_number = models.CharField(
        max_length=50,
        unique=True,
        blank=True,
        null=True,
        verbose_name='公文编号'
    )
    content = models.TextField(verbose_name='公文内容')
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='authored_documents',
        verbose_name='拟稿人'
    )
    department = models.ForeignKey(
        'users_management.Department',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='documents',
        verbose_name='所属部门'
    )
    priority = models.IntegerField(
        choices=PRIORITY_CHOICES,
        default=2,
        verbose_name='优先级'
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='draft',
        verbose_name='状态'
    )
    workflow = models.ForeignKey(
        ApprovalWorkflow,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='documents',
        verbose_name='审批流程'
    )
    current_node = models.ForeignKey(
        ApprovalNode,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='current_documents',
        verbose_name='当前审批节点'
    )
    approval_deadline = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='审批截止时间'
    )
    is_escalated = models.BooleanField(
        default=False,
        verbose_name='是否已超期督办'
    )
    has_esignature = models.BooleanField(
        default=False,
        verbose_name='是否已签章'
    )
    attached_files = models.FileField(
        upload_to='documents/',
        blank=True,
        null=True,
        verbose_name='附件'
    )
    submitted_at = models.DateTimeField(null=True, blank=True, verbose_name='提交时间')
    approved_at = models.DateTimeField(null=True, blank=True, verbose_name='通过时间')
    archived_at = models.DateTimeField(null=True, blank=True, verbose_name='归档时间')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        verbose_name = '公文'
        verbose_name_plural = '公文管理'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.get_document_type_display()} - {self.title}'

    def save(self, *args, **kwargs):
        if not self.document_number and self.status in ['approved', 'archived']:
            self.generate_document_number()
        super().save(*args, **kwargs)

    def generate_document_number(self):
        now = timezone.now()
        year = now.year
        month = now.month
        
        prefix_map = {
            'notice': '通',
            'request': '请',
            'report': '报',
        }
        prefix = prefix_map.get(self.document_type, '文')
        
        count = Document.objects.filter(
            document_type=self.document_type,
            created_at__year=year
        ).count() + 1
        
        self.document_number = f'{prefix}字[{year}]第{count:04d}号'

    def submit_for_approval(self):
        if self.status != 'draft':
            return False
        
        self.workflow = ApprovalWorkflow.get_workflow_by_type(self.document_type)
        
        if not self.workflow:
            self.status = 'approved'
            self.approved_at = timezone.now()
            self.save()
            return True
        
        start_node = self.workflow.nodes.filter(node_type='start').first()
        if start_node:
            next_nodes = self.workflow.nodes.filter(order__gt=start_node.order, node_type='approval')
            if next_nodes.exists():
                self.current_node = next_nodes.first()
        
        self.status = 'in_approval'
        self.submitted_at = timezone.now()
        
        if self.workflow and self.workflow.default_approval_days:
            self.approval_deadline = timezone.now() + timedelta(days=self.workflow.default_approval_days)
        
        self.save()
        return True

    def check_escalation(self):
        if self.status != 'in_approval':
            return False
        
        if not self.approval_deadline:
            return False
        
        if timezone.now() > self.approval_deadline and not self.is_escalated:
            self.is_escalated = True
            self.status = 'escalated'
            self.save()
            return True
        return False

    def get_approvers(self):
        if not self.current_node:
            return []
        
        approvers = list(self.current_node.approvers.all())
        
        if not approvers and self.current_node.required_approval_level:
            from users_management.models import Employee, PositionLevel
            try:
                level = PositionLevel.objects.get(level=self.current_node.required_approval_level)
                approvers = list(Employee.objects.filter(
                    position_level__level__gte=level.level,
                    is_active=True
                ))
            except PositionLevel.DoesNotExist:
                pass
        
        return approvers

    def get_current_approval_records(self):
        if not self.current_node:
            return ApprovalRecord.objects.none()
        return self.approval_records.filter(
            node=self.current_node,
            action__in=['approve', 'reject']
        )

    def get_approved_count(self):
        if not self.current_node:
            return 0
        return self.approval_records.filter(
            node=self.current_node,
            action='approve'
        ).count()

    def get_rejected_count(self):
        if not self.current_node:
            return 0
        return self.approval_records.filter(
            node=self.current_node,
            action='reject'
        ).count()

    def get_remaining_approvers(self):
        if not self.current_node:
            return []
        
        all_approvers = self.get_approvers()
        processed_approvers = self.get_current_approval_records().values_list('approver', flat=True)
        
        return [a for a in all_approvers if a.id not in processed_approvers]

    def is_approval_complete(self):
        if not self.current_node:
            return True
        
        approval_mode = self.current_node.approval_mode
        all_approvers = self.get_approvers()
        
        if not all_approvers:
            return True
        
        rejected_count = self.get_rejected_count()
        if rejected_count > 0:
            return True
        
        if approval_mode == 'or':
            return self.get_approved_count() >= 1
        else:
            return self.get_approved_count() >= len(all_approvers)

    def is_approval_rejected(self):
        if not self.current_node:
            return False
        return self.get_rejected_count() > 0

    def get_approval_progress(self):
        if not self.current_node:
            return {'total': 0, 'approved': 0, 'rejected': 0, 'remaining': 0}
        
        all_approvers = self.get_approvers()
        approved_count = self.get_approved_count()
        rejected_count = self.get_rejected_count()
        remaining_count = len(all_approvers) - approved_count - rejected_count
        
        return {
            'total': len(all_approvers),
            'approved': approved_count,
            'rejected': rejected_count,
            'remaining': max(0, remaining_count),
            'mode': self.current_node.approval_mode,
            'mode_display': self.current_node.get_approval_mode_display(),
        }


class ApprovalRecord(models.Model):
    ACTION_CHOICES = [
        ('approve', '通过'),
        ('reject', '驳回'),
        ('comment', '意见'),
        ('escalate', '督办'),
    ]

    document = models.ForeignKey(
        Document,
        on_delete=models.CASCADE,
        related_name='approval_records',
        verbose_name='公文'
    )
    node = models.ForeignKey(
        ApprovalNode,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='approval_records',
        verbose_name='审批节点'
    )
    approver = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='approval_records',
        verbose_name='审批人'
    )
    action = models.CharField(
        max_length=20,
        choices=ACTION_CHOICES,
        verbose_name='操作'
    )
    comment = models.TextField(blank=True, null=True, verbose_name='审批意见')
    processed_at = models.DateTimeField(auto_now_add=True, verbose_name='处理时间')

    class Meta:
        verbose_name = '审批记录'
        verbose_name_plural = '审批记录管理'
        ordering = ['document', 'processed_at']

    def __str__(self):
        return f'{self.approver.name} - {self.get_action_display()}'


class ElectronicSignature(models.Model):
    document = models.ForeignKey(
        Document,
        on_delete=models.CASCADE,
        related_name='esignatures',
        verbose_name='公文'
    )
    signatory = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='esignatures',
        verbose_name='签章人'
    )
    signature_image = models.ImageField(
        upload_to='esignatures/',
        null=True,
        blank=True,
        verbose_name='签章图片'
    )
    signature_hash = models.CharField(
        max_length=256,
        verbose_name='签章哈希值'
    )
    timestamp = models.DateTimeField(auto_now_add=True, verbose_name='签章时间')
    ip_address = models.GenericIPAddressField(null=True, blank=True, verbose_name='IP地址')
    device_info = models.CharField(max_length=200, blank=True, null=True, verbose_name='设备信息')

    class Meta:
        verbose_name = '电子签章'
        verbose_name_plural = '电子签章管理'
        ordering = ['document', 'timestamp']

    def __str__(self):
        return f'{self.signatory.name} - {self.timestamp.strftime("%Y-%m-%d %H:%M")}'


class DocumentCC(models.Model):
    document = models.ForeignKey(
        Document,
        on_delete=models.CASCADE,
        related_name='cc_recipients',
        verbose_name='公文'
    )
    employee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='cc_documents',
        verbose_name='抄送人'
    )
    is_read = models.BooleanField(default=False, verbose_name='是否已读')
    read_at = models.DateTimeField(null=True, blank=True, verbose_name='阅读时间')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='抄送时间')

    class Meta:
        verbose_name = '公文抄送'
        verbose_name_plural = '公文抄送管理'
        unique_together = ['document', 'employee']
        ordering = ['document', 'created_at']

    def __str__(self):
        return f'{self.employee.name} - {self.document.title}'
