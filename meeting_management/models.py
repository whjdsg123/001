from django.db import models
from django.conf import settings
from django.utils.translation import gettext_lazy as _
from django.utils import timezone
from datetime import datetime, timedelta
import qrcode
from io import BytesIO
from django.core.files import File
from PIL import Image, ImageDraw


class MeetingRoom(models.Model):
    ROOM_STATUS_CHOICES = [
        ('available', '可用'),
        ('maintenance', '维护中'),
        ('disabled', '已禁用'),
    ]

    name = models.CharField(max_length=100, verbose_name='会议室名称')
    capacity = models.IntegerField(verbose_name='容纳人数')
    location = models.CharField(max_length=200, blank=True, null=True, verbose_name='位置')
    equipment = models.TextField(blank=True, null=True, verbose_name='设备设施')
    status = models.CharField(
        max_length=20,
        choices=ROOM_STATUS_CHOICES,
        default='available',
        verbose_name='状态'
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        verbose_name = '会议室'
        verbose_name_plural = '会议室管理'
        ordering = ['name']

    def __str__(self):
        return self.name

    def is_available(self, start_time, end_time, exclude_meeting_id=None):
        if self.status != 'available':
            return False
        
        overlapping_meetings = Meeting.objects.filter(
            room=self,
            status__in=['scheduled', 'in_progress'],
            start_time__lt=end_time,
            end_time__gt=start_time
        )
        
        if exclude_meeting_id:
            overlapping_meetings = overlapping_meetings.exclude(id=exclude_meeting_id)
        
        return not overlapping_meetings.exists()


class MeetingTopic(models.Model):
    STATUS_CHOICES = [
        ('draft', '草稿'),
        ('submitted', '已提交'),
        ('approved', '已通过'),
        ('rejected', '已驳回'),
        ('scheduled', '已排会'),
    ]

    title = models.CharField(max_length=200, verbose_name='议题名称')
    description = models.TextField(verbose_name='议题详情')
    proposer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='proposed_topics',
        verbose_name='提案人'
    )
    department = models.ForeignKey(
        'users_management.Department',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='meeting_topics',
        verbose_name='所属部门'
    )
    estimated_duration = models.IntegerField(
        default=60,
        verbose_name='预计时长（分钟）'
    )
    priority = models.IntegerField(
        default=1,
        choices=[(1, '低'), (2, '中'), (3, '高')],
        verbose_name='优先级'
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='draft',
        verbose_name='状态'
    )
    review_comment = models.TextField(blank=True, null=True, verbose_name='审核意见')
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reviewed_topics',
        verbose_name='审核人'
    )
    reviewed_at = models.DateTimeField(null=True, blank=True, verbose_name='审核时间')
    meeting = models.ForeignKey(
        'Meeting',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='topics',
        verbose_name='关联会议'
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        verbose_name = '会议议题'
        verbose_name_plural = '会议议题管理'
        ordering = ['-created_at']

    def __str__(self):
        return self.title

    def submit(self):
        if self.status == 'draft':
            self.status = 'submitted'
            self.save()

    def approve(self, reviewer, comment=''):
        self.status = 'approved'
        self.reviewed_by = reviewer
        self.review_comment = comment
        self.reviewed_at = timezone.now()
        self.save()

    def reject(self, reviewer, comment=''):
        self.status = 'rejected'
        self.reviewed_by = reviewer
        self.review_comment = comment
        self.reviewed_at = timezone.now()
        self.save()


class Meeting(models.Model):
    STATUS_CHOICES = [
        ('draft', '草稿'),
        ('submitted', '待审批'),
        ('approved', '已审批'),
        ('scheduled', '已排期'),
        ('in_progress', '进行中'),
        ('completed', '已结束'),
        ('cancelled', '已取消'),
    ]

    title = models.CharField(max_length=200, verbose_name='会议标题')
    description = models.TextField(blank=True, null=True, verbose_name='会议简介')
    room = models.ForeignKey(
        MeetingRoom,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='meetings',
        verbose_name='会议室'
    )
    organizer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='organized_meetings',
        verbose_name='组织者'
    )
    start_time = models.DateTimeField(verbose_name='开始时间')
    end_time = models.DateTimeField(verbose_name='结束时间')
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='draft',
        verbose_name='状态'
    )
    check_in_qr_code = models.ImageField(
        upload_to='meeting_qr_codes/',
        blank=True,
        null=True,
        verbose_name='签到二维码'
    )
    qr_code_token = models.CharField(
        max_length=50,
        unique=True,
        blank=True,
        null=True,
        verbose_name='二维码令牌'
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        verbose_name = '会议'
        verbose_name_plural = '会议管理'
        ordering = ['-start_time']

    def __str__(self):
        return self.title

    def generate_qr_code(self):
        import uuid
        token = uuid.uuid4().hex[:20]
        self.qr_code_token = token
        
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        
        qr_data = f'meeting-checkin:{token}'
        qr.add_data(qr_data)
        qr.make(fit=True)
        
        img = qr.make_image(fill_color="black", back_color="white")
        buffer = BytesIO()
        img.save(buffer, format='PNG')
        buffer.seek(0)
        
        self.check_in_qr_code.save(
            f'meeting_{self.id}_checkin.png',
            File(buffer),
            save=False
        )

    def get_attendance_rate(self):
        total_participants = self.participants.count()
        if total_participants == 0:
            return 0
        checked_in = self.participants.filter(check_in_time__isnull=False).count()
        return round((checked_in / total_participants) * 100, 2)

    def get_checked_in_count(self):
        return self.participants.filter(check_in_time__isnull=False).count()

    def get_late_count(self):
        return self.participants.filter(
            check_in_time__isnull=False,
            check_in_time__gt=self.start_time + timedelta(minutes=5)
        ).count()


class MeetingParticipant(models.Model):
    PARTICIPANT_TYPE_CHOICES = [
        ('attendee', '参会人'),
        ('observer', '列席'),
        ('host', '主持人'),
    ]

    meeting = models.ForeignKey(
        Meeting,
        on_delete=models.CASCADE,
        related_name='participants',
        verbose_name='会议'
    )
    employee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='meeting_participations',
        verbose_name='参会人'
    )
    participant_type = models.CharField(
        max_length=20,
        choices=PARTICIPANT_TYPE_CHOICES,
        default='attendee',
        verbose_name='参会类型'
    )
    check_in_time = models.DateTimeField(null=True, blank=True, verbose_name='签到时间')
    check_out_time = models.DateTimeField(null=True, blank=True, verbose_name='签退时间')
    is_confirmed = models.BooleanField(default=False, verbose_name='是否确认参会')
    confirmed_at = models.DateTimeField(null=True, blank=True, verbose_name='确认时间')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')

    class Meta:
        verbose_name = '会议参会人'
        verbose_name_plural = '会议参会人管理'
        unique_together = ['meeting', 'employee']
        ordering = ['participant_type', 'created_at']

    def __str__(self):
        return f'{self.employee.name} - {self.meeting.title}'

    def is_late(self):
        if not self.check_in_time:
            return False
        grace_period = timedelta(minutes=5)
        return self.check_in_time > self.meeting.start_time + grace_period

    def check_in(self):
        self.check_in_time = timezone.now()
        self.is_confirmed = True
        self.confirmed_at = timezone.now()
        self.save()


class MeetingAgenda(models.Model):
    meeting = models.ForeignKey(
        Meeting,
        on_delete=models.CASCADE,
        related_name='agendas',
        verbose_name='会议'
    )
    order = models.IntegerField(verbose_name='议程顺序')
    title = models.CharField(max_length=200, verbose_name='议程标题')
    description = models.TextField(blank=True, null=True, verbose_name='议程内容')
    presenter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='presented_agendas',
        verbose_name='主讲人'
    )
    estimated_duration = models.IntegerField(
        default=15,
        verbose_name='预计时长（分钟）'
    )
    topic = models.ForeignKey(
        MeetingTopic,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='agendas',
        verbose_name='关联议题'
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        verbose_name = '会议议程'
        verbose_name_plural = '会议议程管理'
        ordering = ['order']

    def __str__(self):
        return f'{self.order}. {self.title}'


class MeetingMinutes(models.Model):
    meeting = models.OneToOneField(
        Meeting,
        on_delete=models.CASCADE,
        related_name='minutes',
        verbose_name='会议'
    )
    content = models.TextField(verbose_name='纪要内容')
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='authored_minutes',
        verbose_name='记录人'
    )
    attached_files = models.FileField(
        upload_to='meeting_minutes/',
        blank=True,
        null=True,
        verbose_name='附件'
    )
    is_archived = models.BooleanField(default=False, verbose_name='是否归档')
    archived_at = models.DateTimeField(null=True, blank=True, verbose_name='归档时间')
    archived_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='archived_minutes',
        verbose_name='归档人'
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        verbose_name = '会议纪要'
        verbose_name_plural = '会议纪要管理'

    def __str__(self):
        return f'{self.meeting.title} - 纪要'

    def archive(self, user):
        self.is_archived = True
        self.archived_at = timezone.now()
        self.archived_by = user
        self.save()


class CheckInRecord(models.Model):
    meeting = models.ForeignKey(
        Meeting,
        on_delete=models.CASCADE,
        related_name='check_in_records',
        verbose_name='会议'
    )
    participant = models.ForeignKey(
        MeetingParticipant,
        on_delete=models.CASCADE,
        related_name='check_in_records',
        verbose_name='参会人'
    )
    check_in_time = models.DateTimeField(auto_now_add=True, verbose_name='签到时间')
    check_in_method = models.CharField(
        max_length=20,
        choices=[
            ('qr_code', '扫码签到'),
            ('manual', '手动签到'),
            ('system', '系统记录'),
        ],
        default='qr_code',
        verbose_name='签到方式'
    )
    ip_address = models.GenericIPAddressField(null=True, blank=True, verbose_name='IP地址')
    device_info = models.CharField(max_length=200, blank=True, null=True, verbose_name='设备信息')

    class Meta:
        verbose_name = '签到记录'
        verbose_name_plural = '签到记录管理'
        ordering = ['-check_in_time']

    def __str__(self):
        return f'{self.participant.employee.name} - {self.check_in_time.strftime("%Y-%m-%d %H:%M")}'
