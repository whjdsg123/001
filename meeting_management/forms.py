from django import forms
from django.utils.translation import gettext_lazy as _
from django.utils import timezone
from .models import (
    MeetingRoom, MeetingTopic, Meeting, MeetingParticipant,
    MeetingAgenda, MeetingMinutes
)


class MeetingRoomForm(forms.ModelForm):
    class Meta:
        model = MeetingRoom
        fields = ['name', 'capacity', 'location', 'equipment', 'status']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'capacity': forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
            'location': forms.TextInput(attrs={'class': 'form-control'}),
            'equipment': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'status': forms.Select(attrs={'class': 'form-control'}),
        }


class MeetingTopicForm(forms.ModelForm):
    class Meta:
        model = MeetingTopic
        fields = ['title', 'description', 'estimated_duration', 'priority']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
            'estimated_duration': forms.NumberInput(attrs={'class': 'form-control', 'min': 15, 'step': 15}),
            'priority': forms.Select(attrs={'class': 'form-control'}),
        }


class MeetingForm(forms.ModelForm):
    class Meta:
        model = Meeting
        fields = ['title', 'description', 'room', 'start_time', 'end_time']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'room': forms.Select(attrs={'class': 'form-control'}),
            'start_time': forms.DateTimeInput(attrs={
                'class': 'form-control',
                'type': 'datetime-local'
            }),
            'end_time': forms.DateTimeInput(attrs={
                'class': 'form-control',
                'type': 'datetime-local'
            }),
        }

    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        self.fields['room'].queryset = MeetingRoom.objects.filter(status='available')

    def clean_start_time(self):
        start_time = self.cleaned_data.get('start_time')
        if start_time and start_time < timezone.now():
            raise forms.ValidationError('会议开始时间不能早于当前时间')
        return start_time

    def clean_end_time(self):
        end_time = self.cleaned_data.get('end_time')
        start_time = self.cleaned_data.get('start_time')
        
        if end_time and start_time and end_time <= start_time:
            raise forms.ValidationError('会议结束时间必须晚于开始时间')
        
        return end_time

    def clean(self):
        cleaned_data = super().clean()
        room = cleaned_data.get('room')
        start_time = cleaned_data.get('start_time')
        end_time = cleaned_data.get('end_time')
        
        if room and start_time and end_time:
            exclude_meeting_id = self.instance.id if self.instance.id else None
            if not room.is_available(start_time, end_time, exclude_meeting_id):
                raise forms.ValidationError('所选会议室在该时间段已被预约')
        
        return cleaned_data


class MeetingParticipantForm(forms.ModelForm):
    class Meta:
        model = MeetingParticipant
        fields = ['employee', 'participant_type']
        widgets = {
            'employee': forms.Select(attrs={'class': 'form-control'}),
            'participant_type': forms.Select(attrs={'class': 'form-control'}),
        }


class MeetingAgendaForm(forms.ModelForm):
    class Meta:
        model = MeetingAgenda
        fields = ['order', 'title', 'description', 'presenter', 'estimated_duration', 'topic']
        widgets = {
            'order': forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
            'title': forms.TextInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
            'presenter': forms.Select(attrs={'class': 'form-control'}),
            'estimated_duration': forms.NumberInput(attrs={'class': 'form-control', 'min': 5}),
            'topic': forms.Select(attrs={'class': 'form-control'}),
        }


class MeetingMinutesForm(forms.ModelForm):
    class Meta:
        model = MeetingMinutes
        fields = ['content', 'attached_files']
        widgets = {
            'content': forms.Textarea(attrs={'class': 'form-control', 'rows': 10}),
            'attached_files': forms.FileInput(attrs={'class': 'form-control-file'}),
        }


class CheckInForm(forms.Form):
    qr_token = forms.CharField(
        label='签到令牌',
        widget=forms.HiddenInput(),
        required=False
    )
    
    def clean_qr_token(self):
        token = self.cleaned_data.get('qr_token')
        if not token:
            raise forms.ValidationError('无效的签到码')
        
        try:
            meeting = Meeting.objects.get(qr_code_token=token, status='in_progress')
            return meeting
        except Meeting.DoesNotExist:
            raise forms.ValidationError('会议未开始或签到码已过期')
