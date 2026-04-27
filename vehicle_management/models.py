from django.db import models
from django.conf import settings
from django.utils.translation import gettext_lazy as _
from django.utils import timezone
from datetime import datetime, timedelta
import qrcode
from io import BytesIO
from django.core.files import File


class Vehicle(models.Model):
    VEHICLE_TYPE_CHOICES = [
        ('sedan', '轿车'),
        ('suv', 'SUV'),
        ('van', '面包车'),
        ('bus', '中巴/大巴'),
        ('truck', '货车'),
        ('other', '其他'),
    ]

    STATUS_CHOICES = [
        ('available', '可用'),
        ('in_use', '使用中'),
        ('maintenance', '维护中'),
        ('disabled', '已停用'),
    ]

    FUEL_TYPE_CHOICES = [
        ('gasoline', '汽油'),
        ('diesel', '柴油'),
        ('electric', '电动'),
        ('hybrid', '混动'),
    ]

    plate_number = models.CharField(max_length=20, unique=True, verbose_name='车牌号')
    vehicle_type = models.CharField(
        max_length=20,
        choices=VEHICLE_TYPE_CHOICES,
        default='sedan',
        verbose_name='车辆类型'
    )
    brand = models.CharField(max_length=50, blank=True, null=True, verbose_name='品牌')
    model = models.CharField(max_length=50, blank=True, null=True, verbose_name='型号')
    seating_capacity = models.IntegerField(default=5, verbose_name='载客量')
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='available',
        verbose_name='状态'
    )
    fuel_type = models.CharField(
        max_length=20,
        choices=FUEL_TYPE_CHOICES,
        default='gasoline',
        verbose_name='燃料类型'
    )
    current_mileage = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        verbose_name='当前里程（公里）'
    )
    next_maintenance_mileage = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=5000,
        verbose_name='下次保养里程'
    )
    purchase_date = models.DateField(null=True, blank=True, verbose_name='购置日期')
    last_maintenance_date = models.DateField(null=True, blank=True, verbose_name='上次保养日期')
    image = models.ImageField(
        upload_to='vehicles/',
        blank=True,
        null=True,
        verbose_name='车辆照片'
    )
    qr_code = models.ImageField(
        upload_to='vehicle_qr/',
        blank=True,
        null=True,
        verbose_name='车辆二维码'
    )
    qr_token = models.CharField(
        max_length=50,
        unique=True,
        blank=True,
        null=True,
        verbose_name='二维码令牌'
    )
    required_position_level = models.IntegerField(
        default=1,
        verbose_name='所需职级',
        help_text='对应职级表中的level字段，该职级及以上可预约此车辆'
    )
    notes = models.TextField(blank=True, null=True, verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        verbose_name = '公务车辆'
        verbose_name_plural = '公务车辆管理'
        ordering = ['plate_number']

    def __str__(self):
        return f'{self.plate_number} - {self.get_vehicle_type_display()}'

    def save(self, *args, **kwargs):
        if not self.qr_token and self.plate_number:
            import uuid
            token = uuid.uuid4().hex[:20]
            self.qr_token = token
            
            qr = qrcode.QRCode(
                version=1,
                error_correction=qrcode.constants.ERROR_CORRECT_L,
                box_size=10,
                border=4,
            )
            
            qr_data = f'vehicle-verify:{token}'
            qr.add_data(qr_data)
            qr.make(fit=True)
            
            img = qr.make_image(fill_color="black", back_color="white")
            buffer = BytesIO()
            img.save(buffer, format='PNG')
            buffer.seek(0)
            
            self.qr_code.save(
                f'vehicle_{self.plate_number}_qr.png',
                File(buffer),
                save=False
            )
        
        super().save(*args, **kwargs)

    def is_available(self, start_time, end_time, exclude_reservation_id=None):
        if self.status != 'available':
            return False
        
        overlapping_reservations = VehicleReservation.objects.filter(
            vehicle=self,
            status__in=['approved', 'in_progress'],
            start_time__lt=end_time,
            end_time__gt=start_time
        )
        
        if exclude_reservation_id:
            overlapping_reservations = overlapping_reservations.exclude(id=exclude_reservation_id)
        
        return not overlapping_reservations.exists()

    def can_reserve_by(self, employee):
        if not employee.position_level:
            return False
        return employee.position_level.level >= self.required_position_level


class Driver(models.Model):
    name = models.CharField(max_length=50, verbose_name='姓名')
    phone = models.CharField(max_length=20, verbose_name='手机号')
    license_number = models.CharField(max_length=50, verbose_name='驾驶证号')
    license_type = models.CharField(max_length=10, verbose_name='驾照类型')
    license_expiry = models.DateField(null=True, blank=True, verbose_name='驾照有效期')
    is_active = models.BooleanField(default=True, verbose_name='是否在职')
    employee = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='driver_profile',
        verbose_name='关联员工'
    )
    notes = models.TextField(blank=True, null=True, verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        verbose_name = '司机'
        verbose_name_plural = '司机管理'
        ordering = ['name']

    def __str__(self):
        return self.name

    def is_available(self, start_time, end_time, exclude_reservation_id=None):
        if not self.is_active:
            return False
        
        overlapping_reservations = VehicleReservation.objects.filter(
            driver=self,
            status__in=['approved', 'in_progress'],
            start_time__lt=end_time,
            end_time__gt=start_time
        )
        
        if exclude_reservation_id:
            overlapping_reservations = overlapping_reservations.exclude(id=exclude_reservation_id)
        
        return not overlapping_reservations.exists()

    def get_upcoming_reservations(self, limit=5):
        now = timezone.now()
        return self.reservations.filter(
            status__in=['approved', 'in_progress'],
            end_time__gte=now
        ).order_by('start_time')[:limit]


class VehicleReservation(models.Model):
    STATUS_CHOICES = [
        ('draft', '草稿'),
        ('submitted', '已提交'),
        ('approved', '已通过'),
        ('rejected', '已驳回'),
        ('in_progress', '使用中'),
        ('completed', '已完成'),
        ('cancelled', '已取消'),
    ]

    vehicle = models.ForeignKey(
        Vehicle,
        on_delete=models.CASCADE,
        related_name='reservations',
        verbose_name='车辆'
    )
    requester = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='vehicle_reservations',
        verbose_name='申请人'
    )
    department = models.ForeignKey(
        'users_management.Department',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='vehicle_reservations',
        verbose_name='所属部门'
    )
    driver = models.ForeignKey(
        Driver,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reservations',
        verbose_name='司机'
    )
    start_time = models.DateTimeField(verbose_name='开始时间')
    end_time = models.DateTimeField(verbose_name='结束时间')
    purpose = models.TextField(verbose_name='用车事由')
    destination = models.CharField(max_length=200, verbose_name='目的地')
    passenger_count = models.IntegerField(default=1, verbose_name='乘车人数')
    priority = models.IntegerField(
        default=1,
        choices=[(1, '普通'), (2, '紧急'), (3, '特急')],
        verbose_name='优先级'
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='draft',
        verbose_name='状态'
    )
    approval_remark = models.TextField(blank=True, null=True, verbose_name='审批意见')
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='approved_vehicle_reservations',
        verbose_name='审批人'
    )
    approved_at = models.DateTimeField(null=True, blank=True, verbose_name='审批时间')
    actual_start_time = models.DateTimeField(null=True, blank=True, verbose_name='实际开始时间')
    actual_end_time = models.DateTimeField(null=True, blank=True, verbose_name='实际结束时间')
    start_mileage = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name='出发里程（公里）'
    )
    end_mileage = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name='返程里程（公里）'
    )
    actual_duration = models.DurationField(
        null=True,
        blank=True,
        verbose_name='实际用车时长'
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        verbose_name = '车辆预约'
        verbose_name_plural = '车辆预约管理'
        ordering = ['-start_time']

    def __str__(self):
        return f'{self.requester.name} - {self.vehicle.plate_number} - {self.start_time.strftime("%Y-%m-%d")}'

    def get_actual_mileage(self):
        if self.start_mileage is not None and self.end_mileage is not None:
            return self.end_mileage - self.start_mileage
        return None

    def calculate_actual_duration(self):
        if self.actual_start_time and self.actual_end_time:
            self.actual_duration = self.actual_end_time - self.actual_start_time
            self.save()
            return self.actual_duration
        return None


class VehicleUsageRecord(models.Model):
    reservation = models.ForeignKey(
        VehicleReservation,
        on_delete=models.CASCADE,
        related_name='usage_records',
        verbose_name='预约记录'
    )
    vehicle = models.ForeignKey(
        Vehicle,
        on_delete=models.CASCADE,
        related_name='usage_records',
        verbose_name='车辆'
    )
    driver = models.ForeignKey(
        Driver,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='usage_records',
        verbose_name='司机'
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='vehicle_usage_records',
        verbose_name='使用人'
    )
    check_in_time = models.DateTimeField(null=True, blank=True, verbose_name='用车核验时间')
    check_out_time = models.DateTimeField(null=True, blank=True, verbose_name='还车时间')
    start_mileage = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name='出发里程'
    )
    end_mileage = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name='返程里程'
    )
    mileage_used = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name='使用里程'
    )
    duration = models.DurationField(
        null=True,
        blank=True,
        verbose_name='使用时长'
    )
    notes = models.TextField(blank=True, null=True, verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')

    class Meta:
        verbose_name = '车辆使用记录'
        verbose_name_plural = '车辆使用记录管理'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.vehicle.plate_number} - {self.user.name} - {self.created_at.strftime("%Y-%m-%d")}'


class VehicleVerification(models.Model):
    VERIFICATION_TYPE_CHOICES = [
        ('check_in', '用车核验'),
        ('check_out', '还车核验'),
    ]

    reservation = models.ForeignKey(
        VehicleReservation,
        on_delete=models.CASCADE,
        related_name='verifications',
        verbose_name='预约记录'
    )
    vehicle = models.ForeignKey(
        Vehicle,
        on_delete=models.CASCADE,
        related_name='verifications',
        verbose_name='车辆'
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='vehicle_verifications',
        verbose_name='核验人'
    )
    verification_type = models.CharField(
        max_length=20,
        choices=VERIFICATION_TYPE_CHOICES,
        verbose_name='核验类型'
    )
    qr_token = models.CharField(
        max_length=50,
        verbose_name='二维码令牌'
    )
    is_verified = models.BooleanField(default=False, verbose_name='是否核验通过')
    verification_time = models.DateTimeField(auto_now_add=True, verbose_name='核验时间')
    ip_address = models.GenericIPAddressField(null=True, blank=True, verbose_name='IP地址')
    device_info = models.CharField(max_length=200, blank=True, null=True, verbose_name='设备信息')
    notes = models.TextField(blank=True, null=True, verbose_name='备注')

    class Meta:
        verbose_name = '车辆核验记录'
        verbose_name_plural = '车辆核验记录管理'
        ordering = ['-verification_time']

    def __str__(self):
        return f'{self.user.name} - {self.get_verification_type_display()} - {self.verification_time.strftime("%Y-%m-%d %H:%M")}'


class VehicleFeedback(models.Model):
    RATING_CHOICES = [
        (1, '很差'),
        (2, '较差'),
        (3, '一般'),
        (4, '较好'),
        (5, '很好'),
    ]

    reservation = models.OneToOneField(
        VehicleReservation,
        on_delete=models.CASCADE,
        related_name='feedback',
        verbose_name='预约记录'
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='vehicle_feedbacks',
        verbose_name='评价人'
    )
    vehicle_condition_rating = models.IntegerField(
        choices=RATING_CHOICES,
        default=3,
        verbose_name='车辆状况评价'
    )
    driver_service_rating = models.IntegerField(
        choices=RATING_CHOICES,
        default=3,
        blank=True,
        null=True,
        verbose_name='司机服务评价'
    )
    overall_rating = models.IntegerField(
        choices=RATING_CHOICES,
        default=3,
        verbose_name='总体评价'
    )
    comments = models.TextField(blank=True, null=True, verbose_name='评价内容')
    suggestions = models.TextField(blank=True, null=True, verbose_name='改进建议')
    has_problem = models.BooleanField(default=False, verbose_name='是否存在问题')
    problem_description = models.TextField(blank=True, null=True, verbose_name='问题描述')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='评价时间')

    class Meta:
        verbose_name = '用车反馈'
        verbose_name_plural = '用车反馈管理'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.user.name} - 评价：{self.overall_rating}星'


class VehicleMaintenance(models.Model):
    MAINTENANCE_TYPE_CHOICES = [
        ('routine', '常规保养'),
        ('repair', '维修'),
        ('inspection', '年检'),
        ('insurance', '保险'),
        ('other', '其他'),
    ]

    STATUS_CHOICES = [
        ('pending', '待处理'),
        ('in_progress', '处理中'),
        ('completed', '已完成'),
    ]

    vehicle = models.ForeignKey(
        Vehicle,
        on_delete=models.CASCADE,
        related_name='maintenances',
        verbose_name='车辆'
    )
    maintenance_type = models.CharField(
        max_length=20,
        choices=MAINTENANCE_TYPE_CHOICES,
        verbose_name='维护类型'
    )
    description = models.TextField(verbose_name='维护描述')
    scheduled_date = models.DateField(verbose_name='计划日期')
    actual_date = models.DateField(null=True, blank=True, verbose_name='实际日期')
    mileage_at_maintenance = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name='维护时里程'
    )
    cost = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name='费用'
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='pending',
        verbose_name='状态'
    )
    notes = models.TextField(blank=True, null=True, verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        verbose_name = '车辆维护记录'
        verbose_name_plural = '车辆维护管理'
        ordering = ['-scheduled_date']

    def __str__(self):
        return f'{self.vehicle.plate_number} - {self.get_maintenance_type_display()} - {self.scheduled_date}'
