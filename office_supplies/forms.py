from django import forms
from django.utils.translation import gettext_lazy as _
from django.utils import timezone
from .models import (
    SupplyCategory, OfficeSupply, SupplyRequest, SupplyRequestItem,
    PurchaseReminder
)


class OfficeSupplyForm(forms.ModelForm):
    class Meta:
        model = OfficeSupply
        fields = [
            'name', 'category', 'specification', 'unit', 'unit_price',
            'current_stock', 'minimum_stock', 'maximum_stock',
            'image', 'description', 'is_active'
        ]
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'category': forms.Select(attrs={'class': 'form-control'}),
            'specification': forms.TextInput(attrs={'class': 'form-control'}),
            'unit': forms.TextInput(attrs={'class': 'form-control'}),
            'unit_price': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'current_stock': forms.NumberInput(attrs={'class': 'form-control'}),
            'minimum_stock': forms.NumberInput(attrs={'class': 'form-control'}),
            'maximum_stock': forms.NumberInput(attrs={'class': 'form-control'}),
            'image': forms.FileInput(attrs={'class': 'form-control-file'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


class SupplyRequestForm(forms.ModelForm):
    class Meta:
        model = SupplyRequest
        fields = ['purpose']
        widgets = {
            'purpose': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }


class SupplyRequestItemForm(forms.ModelForm):
    class Meta:
        model = SupplyRequestItem
        fields = ['supply', 'quantity', 'notes']
        widgets = {
            'supply': forms.Select(attrs={'class': 'form-control'}),
            'quantity': forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
            'notes': forms.TextInput(attrs={'class': 'form-control'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['supply'].queryset = OfficeSupply.objects.filter(
            is_active=True,
            current_stock__gt=0
        ).select_related('category')


class SupplyItemFormset(forms.BaseInlineFormSet):
    def clean(self):
        super().clean()
        
        total_amount = 0
        for form in self.forms:
            if form.cleaned_data and not form.cleaned_data.get('DELETE', False):
                supply = form.cleaned_data.get('supply')
                quantity = form.cleaned_data.get('quantity')
                
                if supply and quantity:
                    if supply.current_stock < quantity:
                        raise forms.ValidationError(
                            f'{supply.name} 库存不足。当前库存：{supply.current_stock}，申请数量：{quantity}'
                        )
                    
                    total_amount += quantity * supply.unit_price
        
        if self.instance and self.instance.department:
            remaining = self.instance.department.get_remaining_quota()
            if total_amount > remaining:
                raise forms.ValidationError(
                    f'部门预算不足。剩余预算：¥{remaining:.2f}，申请金额：¥{total_amount:.2f}'
                )


class ApprovalForm(forms.Form):
    ACTION_CHOICES = [
        ('approve', '通过'),
        ('reject', '驳回'),
    ]

    action = forms.ChoiceField(
        label='审批意见',
        choices=ACTION_CHOICES,
        widget=forms.RadioSelect(attrs={'class': 'form-check-input'})
    )
    remark = forms.CharField(
        label='审批说明',
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        required=False
    )

    def clean(self):
        cleaned_data = super().clean()
        action = cleaned_data.get('action')
        remark = cleaned_data.get('remark')

        if action == 'reject' and not remark:
            raise forms.ValidationError('驳回时必须填写审批说明。')

        return cleaned_data


class StockAdjustmentForm(forms.Form):
    OPERATION_TYPE_CHOICES = [
        ('in', '入库'),
        ('out', '出库'),
        ('adjust', '调整'),
    ]

    operation_type = forms.ChoiceField(
        label='操作类型',
        choices=OPERATION_TYPE_CHOICES,
        widget=forms.Select(attrs={'class': 'form-control'})
    )
    quantity = forms.IntegerField(
        label='数量',
        min_value=1,
        widget=forms.NumberInput(attrs={'class': 'form-control'})
    )
    notes = forms.CharField(
        label='备注',
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
        required=False
    )


class SupplySearchForm(forms.Form):
    CATEGORY_CHOICES = [('', '全部分类')]
    
    keyword = forms.CharField(
        label='关键词',
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': '物品名称或规格'}),
        required=False
    )
    category = forms.ChoiceField(
        label='分类',
        choices=CATEGORY_CHOICES,
        widget=forms.Select(attrs={'class': 'form-control'}),
        required=False
    )
    status = forms.ChoiceField(
        label='库存状态',
        choices=[
            ('', '全部'),
            ('in_stock', '在库'),
            ('low_stock', '库存不足'),
            ('out_of_stock', '缺货'),
        ],
        widget=forms.Select(attrs={'class': 'form-control'}),
        required=False
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        categories = SupplyCategory.objects.values_list('id', 'name')
        self.fields['category'].choices = [('', '全部分类')] + list(categories)


class RequestSearchForm(forms.Form):
    STATUS_CHOICES = [('', '全部状态')] + list(SupplyRequest.STATUS_CHOICES)

    keyword = forms.CharField(
        label='关键词',
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': '申领人或用途'}),
        required=False
    )
    status = forms.ChoiceField(
        label='状态',
        choices=STATUS_CHOICES,
        widget=forms.Select(attrs={'class': 'form-control'}),
        required=False
    )
    date_from = forms.DateField(
        label='开始日期',
        widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
        required=False
    )
    date_to = forms.DateField(
        label='结束日期',
        widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
        required=False
    )


class PurchaseReminderForm(forms.ModelForm):
    class Meta:
        model = PurchaseReminder
        fields = ['status', 'notes']
        widgets = {
            'status': forms.Select(attrs={'class': 'form-control'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }
