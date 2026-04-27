from django.db import models
from django.conf import settings
from django.utils.translation import gettext_lazy as _
from django.utils import timezone
from datetime import datetime


class SupplyCategory(models.Model):
    name = models.CharField(max_length=100, verbose_name='分类名称')
    description = models.TextField(blank=True, null=True, verbose_name='分类描述')
    parent = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='children',
        verbose_name='上级分类'
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        verbose_name = '办公用品分类'
        verbose_name_plural = '办公用品分类管理'
        ordering = ['name']

    def __str__(self):
        return self.name


class OfficeSupply(models.Model):
    STATUS_CHOICES = [
        ('in_stock', '在库'),
        ('low_stock', '库存不足'),
        ('out_of_stock', '缺货'),
        ('discontinued', '已停用'),
    ]

    name = models.CharField(max_length=200, verbose_name='物品名称')
    category = models.ForeignKey(
        SupplyCategory,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='supplies',
        verbose_name='分类'
    )
    specification = models.CharField(max_length=200, blank=True, null=True, verbose_name='规格型号')
    unit = models.CharField(max_length=20, default='个', verbose_name='计量单位')
    unit_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        verbose_name='单价'
    )
    current_stock = models.IntegerField(default=0, verbose_name='当前库存')
    minimum_stock = models.IntegerField(
        default=10,
        verbose_name='最低库存阈值'
    )
    maximum_stock = models.IntegerField(
        default=100,
        verbose_name='最高库存阈值'
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='in_stock',
        verbose_name='状态'
    )
    image = models.ImageField(
        upload_to='supplies/',
        blank=True,
        null=True,
        verbose_name='物品图片'
    )
    description = models.TextField(blank=True, null=True, verbose_name='物品描述')
    is_active = models.BooleanField(default=True, verbose_name='是否启用')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        verbose_name = '办公用品'
        verbose_name_plural = '办公用品管理'
        ordering = ['category', 'name']

    def __str__(self):
        return f'{self.name} ({self.specification})' if self.specification else self.name

    def save(self, *args, **kwargs):
        if self.current_stock <= 0:
            self.status = 'out_of_stock'
        elif self.current_stock <= self.minimum_stock:
            self.status = 'low_stock'
        else:
            self.status = 'in_stock'
        
        super().save(*args, **kwargs)

    def check_stock_status(self):
        if self.current_stock <= 0:
            return 'out_of_stock'
        elif self.current_stock <= self.minimum_stock:
            return 'low_stock'
        return 'in_stock'

    def update_stock(self, quantity, operation_type, operator, notes=''):
        if operation_type == 'in':
            self.current_stock += quantity
        elif operation_type == 'out':
            if self.current_stock < quantity:
                raise ValueError('库存不足')
            self.current_stock -= quantity
        
        self.save()
        
        StockRecord.objects.create(
            supply=self,
            operation_type=operation_type,
            quantity=quantity,
            current_stock=self.current_stock,
            operator=operator,
            notes=notes
        )
        
        return self.current_stock


class StockRecord(models.Model):
    OPERATION_TYPE_CHOICES = [
        ('in', '入库'),
        ('out', '出库'),
        ('adjust', '调整'),
    ]

    supply = models.ForeignKey(
        OfficeSupply,
        on_delete=models.CASCADE,
        related_name='stock_records',
        verbose_name='办公用品'
    )
    operation_type = models.CharField(
        max_length=10,
        choices=OPERATION_TYPE_CHOICES,
        verbose_name='操作类型'
    )
    quantity = models.IntegerField(verbose_name='变更数量')
    current_stock = models.IntegerField(verbose_name='当前库存')
    operator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='stock_records',
        verbose_name='操作人'
    )
    notes = models.TextField(blank=True, null=True, verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='操作时间')

    class Meta:
        verbose_name = '库存记录'
        verbose_name_plural = '库存记录管理'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.supply.name} - {self.get_operation_type_display()} {self.quantity}'


class SupplyRequest(models.Model):
    STATUS_CHOICES = [
        ('draft', '草稿'),
        ('submitted', '已提交'),
        ('pending_approval', '待审批'),
        ('approved', '已通过'),
        ('rejected', '已驳回'),
        ('fulfilled', '已发放'),
    ]

    requester = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='supply_requests',
        verbose_name='申领人'
    )
    department = models.ForeignKey(
        'users_management.Department',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='supply_requests',
        verbose_name='所属部门'
    )
    request_date = models.DateField(auto_now_add=True, verbose_name='申请日期')
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='draft',
        verbose_name='状态'
    )
    purpose = models.TextField(blank=True, null=True, verbose_name='用途说明')
    total_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        verbose_name='总金额'
    )
    approval_remark = models.TextField(blank=True, null=True, verbose_name='审批意见')
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='approved_requests',
        verbose_name='审批人'
    )
    approved_at = models.DateTimeField(null=True, blank=True, verbose_name='审批时间')
    fulfilled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='fulfilled_requests',
        verbose_name='发放人'
    )
    fulfilled_at = models.DateTimeField(null=True, blank=True, verbose_name='发放时间')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        verbose_name = '办公用品申领单'
        verbose_name_plural = '办公用品申领管理'
        ordering = ['-created_at']

    def __str__(self):
        return f'申领单 - {self.requester.name} - {self.request_date}'

    def calculate_total_amount(self):
        total = 0
        for item in self.items.all():
            total += item.quantity * item.supply.unit_price
        self.total_amount = total
        self.save()
        return total

    def check_budget(self):
        if not self.department:
            return True
        
        remaining = self.department.get_remaining_quota()
        return self.total_amount <= remaining


class SupplyRequestItem(models.Model):
    request = models.ForeignKey(
        SupplyRequest,
        on_delete=models.CASCADE,
        related_name='items',
        verbose_name='申领单'
    )
    supply = models.ForeignKey(
        OfficeSupply,
        on_delete=models.CASCADE,
        related_name='request_items',
        verbose_name='办公用品'
    )
    quantity = models.IntegerField(verbose_name='申领数量')
    unit_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        verbose_name='单价'
    )
    notes = models.TextField(blank=True, null=True, verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')

    class Meta:
        verbose_name = '申领单明细'
        verbose_name_plural = '申领单明细管理'
        ordering = ['request', 'created_at']
        unique_together = ['request', 'supply']

    def __str__(self):
        return f'{self.supply.name} x {self.quantity}'

    def save(self, *args, **kwargs):
        if self.supply:
            self.unit_price = self.supply.unit_price
        super().save(*args, **kwargs)
        if self.request:
            self.request.calculate_total_amount()


class PurchaseReminder(models.Model):
    PRIORITY_CHOICES = [
        (1, '低'),
        (2, '中'),
        (3, '高'),
    ]

    STATUS_CHOICES = [
        ('pending', '待处理'),
        ('processing', '处理中'),
        ('resolved', '已解决'),
    ]

    supply = models.ForeignKey(
        OfficeSupply,
        on_delete=models.CASCADE,
        related_name='purchase_reminders',
        verbose_name='办公用品'
    )
    current_stock = models.IntegerField(verbose_name='当前库存')
    minimum_stock = models.IntegerField(verbose_name='最低库存阈值')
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
    notes = models.TextField(blank=True, null=True, verbose_name='备注')
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='resolved_reminders',
        verbose_name='处理人'
    )
    resolved_at = models.DateTimeField(null=True, blank=True, verbose_name='处理时间')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')

    class Meta:
        verbose_name = '采购提醒'
        verbose_name_plural = '采购提醒管理'
        ordering = ['-priority', '-created_at']

    def __str__(self):
        return f'{self.supply.name} - 库存: {self.current_stock}'

    @classmethod
    def check_and_create_reminders(cls):
        from django.db.models import Q
        
        low_stock_supplies = OfficeSupply.objects.filter(
            Q(status='low_stock') | Q(status='out_of_stock'),
            is_active=True
        )
        
        created_count = 0
        for supply in low_stock_supplies:
            existing = cls.objects.filter(
                supply=supply,
                status__in=['pending', 'processing']
            ).exists()
            
            if not existing:
                priority = 3 if supply.status == 'out_of_stock' else 2
                cls.objects.create(
                    supply=supply,
                    current_stock=supply.current_stock,
                    minimum_stock=supply.minimum_stock,
                    priority=priority
                )
                created_count += 1
        
        return created_count


class BudgetUsageRecord(models.Model):
    department = models.ForeignKey(
        'users_management.Department',
        on_delete=models.CASCADE,
        related_name='budget_usage_records',
        verbose_name='部门'
    )
    year = models.IntegerField(verbose_name='年份')
    quarter = models.IntegerField(verbose_name='季度')
    request = models.ForeignKey(
        SupplyRequest,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='budget_records',
        verbose_name='关联申领单'
    )
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        verbose_name='使用金额'
    )
    description = models.TextField(blank=True, null=True, verbose_name='说明')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')

    class Meta:
        verbose_name = '预算使用记录'
        verbose_name_plural = '预算使用记录管理'
        ordering = ['-year', '-quarter', '-created_at']

    def __str__(self):
        return f'{self.department.name} - {self.year}Q{self.quarter} - {self.amount}'
