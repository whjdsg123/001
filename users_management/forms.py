from django import forms
from django.contrib.auth.forms import ReadOnlyPasswordHashField
from django.utils.translation import gettext_lazy as _
from .models import Employee, Department, PositionLevel


class EmployeeLoginForm(forms.Form):
    employee_id = forms.CharField(
        label='工号',
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': '请输入工号'})
    )
    password = forms.CharField(
        label='密码',
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': '请输入密码'})
    )


class EmployeeForm(forms.ModelForm):
    password = forms.CharField(
        label='密码',
        widget=forms.PasswordInput(attrs={'class': 'form-control'}),
        required=False,
        help_text=_('留空则不修改密码')
    )
    password_confirm = forms.CharField(
        label='确认密码',
        widget=forms.PasswordInput(attrs={'class': 'form-control'}),
        required=False,
        help_text=_('请再次输入密码')
    )

    class Meta:
        model = Employee
        fields = [
            'employee_id', 'name', 'gender', 'email', 'phone',
            'department', 'position_level', 'position', 'wechat_userid',
            'avatar', 'is_active'
        ]
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'employee_id': forms.TextInput(attrs={'class': 'form-control'}),
            'gender': forms.Select(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'phone': forms.TextInput(attrs={'class': 'form-control'}),
            'department': forms.Select(attrs={'class': 'form-control'}),
            'position_level': forms.Select(attrs={'class': 'form-control'}),
            'position': forms.TextInput(attrs={'class': 'form-control'}),
            'wechat_userid': forms.TextInput(attrs={'class': 'form-control'}),
            'avatar': forms.FileInput(attrs={'class': 'form-control-file'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

    def __init__(self, *args, **kwargs):
        self.is_edit = kwargs.pop('is_edit', False)
        self.is_profile = kwargs.pop('is_profile', False)
        super().__init__(*args, **kwargs)
        
        if self.is_edit:
            self.fields['employee_id'].disabled = True
        
        if self.is_profile:
            self.fields.pop('is_active')
            self.fields.pop('department')
            self.fields.pop('position_level')
            self.fields.pop('position')
            self.fields.pop('employee_id')

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get('password')
        password_confirm = cleaned_data.get('password_confirm')
        
        if password and password_confirm:
            if password != password_confirm:
                raise forms.ValidationError('两次输入的密码不一致')
        
        if not self.is_edit and not password:
            raise forms.ValidationError('创建员工时密码不能为空')
        
        return cleaned_data


class DepartmentForm(forms.ModelForm):
    class Meta:
        model = Department
        fields = ['name', 'parent', 'description', 'budget_quota']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'parent': forms.Select(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'budget_quota': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
        }


class PositionLevelForm(forms.ModelForm):
    class Meta:
        model = PositionLevel
        fields = [
            'name', 'level', 'description',
            'can_reserve_vehicle', 'vehicle_reservation_priority'
        ]
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'level': forms.NumberInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'can_reserve_vehicle': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'vehicle_reservation_priority': forms.NumberInput(attrs={'class': 'form-control'}),
        }
