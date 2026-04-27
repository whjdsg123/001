from django.db import models
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.utils.translation import gettext_lazy as _
from django.utils import timezone


class Department(models.Model):
    name = models.CharField(max_length=100, verbose_name='部门名称')
    description = models.TextField(blank=True, null=True, verbose_name='部门描述')
    parent = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='children',
        verbose_name='上级部门'
    )
    budget_quota = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        verbose_name='季度办公用品预算'
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        verbose_name = '部门'
        verbose_name_plural = '部门管理'
        ordering = ['name']

    def __str__(self):
        return self.name

    def get_used_quota(self, year, quarter):
        from office_supplies.models import SupplyRequest
        from datetime import datetime
        
        if quarter == 1:
            start_date = datetime(year, 1, 1)
            end_date = datetime(year, 3, 31)
        elif quarter == 2:
            start_date = datetime(year, 4, 1)
            end_date = datetime(year, 6, 30)
        elif quarter == 3:
            start_date = datetime(year, 7, 1)
            end_date = datetime(year, 9, 30)
        else:
            start_date = datetime(year, 10, 1)
            end_date = datetime(year, 12, 31)
        
        approved_requests = SupplyRequest.objects.filter(
            requester__department=self,
            status='approved',
            approved_at__range=[start_date, end_date]
        )
        
        total = 0
        for request in approved_requests:
            for item in request.items.all():
                total += item.quantity * item.supply.unit_price
        return total

    def get_remaining_quota(self):
        now = timezone.now()
        year = now.year
        month = now.month
        
        if month <= 3:
            quarter = 1
        elif month <= 6:
            quarter = 2
        elif month <= 9:
            quarter = 3
        else:
            quarter = 4
        
        used = self.get_used_quota(year, quarter)
        return self.budget_quota - used


class PositionLevel(models.Model):
    name = models.CharField(max_length=50, verbose_name='职级名称')
    level = models.IntegerField(unique=True, verbose_name='级别序号')
    description = models.TextField(blank=True, null=True, verbose_name='职责描述')
    can_reserve_vehicle = models.BooleanField(
        default=True,
        verbose_name='可预约公务用车'
    )
    vehicle_reservation_priority = models.IntegerField(
        default=1,
        verbose_name='车辆预约优先级'
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')

    class Meta:
        verbose_name = '职级'
        verbose_name_plural = '职级管理'
        ordering = ['level']

    def __str__(self):
        return self.name


class EmployeeManager(BaseUserManager):
    def create_user(self, employee_id, password=None, **extra_fields):
        if not employee_id:
            raise ValueError('员工工号不能为空')
        
        employee = self.model(employee_id=employee_id, **extra_fields)
        employee.set_password(password)
        employee.save(using=self._db)
        return employee

    def create_superuser(self, employee_id, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('is_active', True)

        if extra_fields.get('is_staff') is not True:
            raise ValueError('超级用户必须设置is_staff=True.')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('超级用户必须设置is_superuser=True.')

        return self.create_user(employee_id, password, **extra_fields)


class Employee(AbstractBaseUser, PermissionsMixin):
    GENDER_CHOICES = [
        ('M', '男'),
        ('F', '女'),
    ]

    employee_id = models.CharField(
        max_length=20,
        unique=True,
        verbose_name='工号'
    )
    name = models.CharField(max_length=50, verbose_name='姓名')
    gender = models.CharField(
        max_length=1,
        choices=GENDER_CHOICES,
        default='M',
        verbose_name='性别'
    )
    email = models.EmailField(verbose_name='邮箱')
    phone = models.CharField(max_length=20, blank=True, null=True, verbose_name='手机号')
    department = models.ForeignKey(
        Department,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='employees',
        verbose_name='所属部门'
    )
    position_level = models.ForeignKey(
        PositionLevel,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='employees',
        verbose_name='职级'
    )
    position = models.CharField(max_length=100, blank=True, null=True, verbose_name='职位')
    wechat_userid = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name='企业微信用户ID'
    )
    avatar = models.ImageField(
        upload_to='avatars/',
        blank=True,
        null=True,
        verbose_name='头像'
    )
    is_staff = models.BooleanField(default=False, verbose_name='是否管理员')
    is_active = models.BooleanField(default=True, verbose_name='是否在职')
    date_joined = models.DateTimeField(default=timezone.now, verbose_name='入职日期')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    objects = EmployeeManager()

    USERNAME_FIELD = 'employee_id'
    REQUIRED_FIELDS = ['name', 'email']

    class Meta:
        verbose_name = '员工'
        verbose_name_plural = '员工管理'
        ordering = ['employee_id']

    def __str__(self):
        return f'{self.employee_id} - {self.name}'

    def get_full_name(self):
        return self.name

    def get_short_name(self):
        return self.name

    def is_manager(self):
        return self.is_staff or (self.department and self.position_level and self.position_level.level >= 3)
