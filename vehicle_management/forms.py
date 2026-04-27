from django import forms
from django.utils.translation import gettext_lazy as _
from django.utils import timezone
from .models import (
    Vehicle, Driver, VehicleReservation, VehicleUsageRecord,
    VehicleFeedback, VehicleMaintenance
)


class VehicleForm(forms.ModelForm):
    class Meta:
        model = Vehicle
        fields = [
            'plate_number', 'vehicle_type', 'brand', 'model', 'seating_capacity',
            'status', 'fuel_type', 'current_mileage', 'next_maintenance_mileage',
            'purchase_date', 'last_maintenance_date', 'image',
            'required_position_level', 'notes'
        ]
        widgets = {
            'plate_number': forms.TextInput(attrs={'class': 'form-control'}),
            'vehicle_type': forms.Select(attrs={'class': 'form-control'}),
            'brand': forms.TextInput(attrs={'class': 'form-control'}),
            'model': forms.TextInput(attrs={'class': 'form-control'}),
            'seating_capacity': forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
            'status': forms.Select(attrs={'class': 'form-control'}),
            'fuel_type': forms.Select(attrs={'class': 'form-control'}),
            'current_mileage': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.1'}),
            'next_maintenance_mileage': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.1'}),
            'purchase_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'last_maintenance_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'image': forms.FileInput(attrs={'class': 'form-control-file'}),
            'required_position_level': forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }


class DriverForm(forms.ModelForm):
    class Meta:
        model = Driver
        fields = [
            'name', 'phone', 'license_number', 'license_type',
            'license_expiry', 'is_active', 'employee', 'notes'
        ]
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'phone': forms.TextInput(attrs={'class': 'form-control'}),
            'license_number': forms.TextInput(attrs={'class': 'form-control'}),
            'license_type': forms.TextInput(attrs={'class': 'form-control'}),
            'license_expiry': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'employee': forms.Select(attrs={'class': 'form-control'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }


class VehicleReservationForm(forms.ModelForm):
    class Meta:
        model = VehicleReservation
        fields = [
            'vehicle', 'driver', 'start_time', 'end_time',
            'purpose', 'destination', 'passenger_count', 'priority'
        ]
        widgets = {
            'vehicle': forms.Select(attrs={'class': 'form-control'}),
            'driver': forms.Select(attrs={'class': 'form-control'}),
            'start_time': forms.DateTimeInput(attrs={
                'class': 'form-control',
                'type': 'datetime-local'
            }),
            'end_time': forms.DateTimeInput(attrs={
                'class': 'form-control',
                'type': 'datetime-local'
            }),
            'purpose': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'destination': forms.TextInput(attrs={'class': 'form-control'}),
            'passenger_count': forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
            'priority': forms.Select(attrs={'class': 'form-control'}),
        }

    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        
        available_vehicles = Vehicle.objects.filter(status='available')
        if self.user and not self.user.is_staff:
            available_vehicles = [
                v for v in available_vehicles
                if v.can_reserve_by(self.user)
            ]
        self.fields['vehicle'].queryset = Vehicle.objects.filter(
            id__in=[v.id for v in available_vehicles]
        ) if available_vehicles else Vehicle.objects.none()
        
        self.fields['driver'].queryset = Driver.objects.filter(is_active=True)
        self.fields['driver'].required = False

    def clean_start_time(self):
        start_time = self.cleaned_data.get('start_time')
        if start_time and start_time < timezone.now():
            raise forms.ValidationError('预约开始时间不能早于当前时间')
        return start_time

    def clean_end_time(self):
        end_time = self.cleaned_data.get('end_time')
        start_time = self.cleaned_data.get('start_time')
        
        if end_time and start_time and end_time <= start_time:
            raise forms.ValidationError('预约结束时间必须晚于开始时间')
        
        return end_time

    def clean(self):
        cleaned_data = super().clean()
        vehicle = cleaned_data.get('vehicle')
        start_time = cleaned_data.get('start_time')
        end_time = cleaned_data.get('end_time')
        passenger_count = cleaned_data.get('passenger_count')
        
        if vehicle and passenger_count and passenger_count > vehicle.seating_capacity:
            raise forms.ValidationError(
                f'乘车人数不能超过车辆载客量。当前车辆载客量：{vehicle.seating_capacity}人'
            )
        
        if vehicle and start_time and end_time:
            exclude_reservation_id = self.instance.id if self.instance.id else None
            if not vehicle.is_available(start_time, end_time, exclude_reservation_id):
                raise forms.ValidationError('所选车辆在该时间段已被预约，请选择其他时间或车辆。')
        
        if self.user and vehicle and not self.user.is_staff:
            if not vehicle.can_reserve_by(self.user):
                raise forms.ValidationError(
                    '您的职级不足，无法预约此车辆。请联系管理员或选择其他车辆。'
                )
        
        return cleaned_data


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


class VehicleVerificationForm(forms.Form):
    qr_token = forms.CharField(
        label='二维码令牌',
        widget=forms.HiddenInput(),
        required=False
    )
    start_mileage = forms.DecimalField(
        label='出发里程（公里）',
        max_digits=10,
        decimal_places=2,
        widget=forms.NumberInput(attrs={'class': 'form-control', 'step': '0.1'}),
        required=False
    )
    notes = forms.CharField(
        label='备注',
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
        required=False
    )


class VehicleCheckOutForm(forms.Form):
    end_mileage = forms.DecimalField(
        label='返程里程（公里）',
        max_digits=10,
        decimal_places=2,
        widget=forms.NumberInput(attrs={'class': 'form-control', 'step': '0.1'}),
        required=True
    )
    notes = forms.CharField(
        label='备注',
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
        required=False
    )


class VehicleFeedbackForm(forms.ModelForm):
    class Meta:
        model = VehicleFeedback
        fields = [
            'vehicle_condition_rating', 'driver_service_rating',
            'overall_rating', 'comments', 'suggestions',
            'has_problem', 'problem_description'
        ]
        widgets = {
            'vehicle_condition_rating': forms.Select(attrs={'class': 'form-control'}),
            'driver_service_rating': forms.Select(attrs={'class': 'form-control'}),
            'overall_rating': forms.Select(attrs={'class': 'form-control'}),
            'comments': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'suggestions': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'has_problem': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'problem_description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }


class VehicleMaintenanceForm(forms.ModelForm):
    class Meta:
        model = VehicleMaintenance
        fields = [
            'maintenance_type', 'description', 'scheduled_date',
            'actual_date', 'mileage_at_maintenance', 'cost', 'status', 'notes'
        ]
        widgets = {
            'maintenance_type': forms.Select(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'scheduled_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'actual_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'mileage_at_maintenance': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.1'}),
            'cost': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'status': forms.Select(attrs={'class': 'form-control'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }


class VehicleSearchForm(forms.Form):
    VEHICLE_TYPE_CHOICES = [('', '全部类型')] + list(Vehicle.VEHICLE_TYPE_CHOICES)
    STATUS_CHOICES = [('', '全部状态')] + list(Vehicle.STATUS_CHOICES)

    keyword = forms.CharField(
        label='关键词',
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': '车牌号、品牌或型号'}),
        required=False
    )
    vehicle_type = forms.ChoiceField(
        label='车辆类型',
        choices=VEHICLE_TYPE_CHOICES,
        widget=forms.Select(attrs={'class': 'form-control'}),
        required=False
    )
    status = forms.ChoiceField(
        label='状态',
        choices=STATUS_CHOICES,
        widget=forms.Select(attrs={'class': 'form-control'}),
        required=False
    )


class ReservationSearchForm(forms.Form):
    STATUS_CHOICES = [('', '全部状态')] + list(VehicleReservation.STATUS_CHOICES)

    keyword = forms.CharField(
        label='关键词',
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': '申请人、车牌号或目的地'}),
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
