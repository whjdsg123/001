from django import forms
from django.utils.translation import gettext_lazy as _
from .models import Document, ApprovalRecord, DocumentCC


class DocumentForm(forms.ModelForm):
    class Meta:
        model = Document
        fields = ['title', 'document_type', 'content', 'priority', 'attached_files']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control'}),
            'document_type': forms.Select(attrs={'class': 'form-control'}),
            'content': forms.Textarea(attrs={'class': 'form-control', 'rows': 15}),
            'priority': forms.Select(attrs={'class': 'form-control'}),
            'attached_files': forms.FileInput(attrs={'class': 'form-control-file'}),
        }

    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)


class ApprovalActionForm(forms.Form):
    ACTION_CHOICES = [
        ('approve', '通过'),
        ('reject', '驳回'),
    ]

    action = forms.ChoiceField(
        label='审批意见',
        choices=ACTION_CHOICES,
        widget=forms.RadioSelect(attrs={'class': 'form-check-input'})
    )
    comment = forms.CharField(
        label='审批说明',
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        required=False
    )

    def clean(self):
        cleaned_data = super().clean()
        action = cleaned_data.get('action')
        comment = cleaned_data.get('comment')

        if action == 'reject' and not comment:
            raise forms.ValidationError('驳回时必须填写审批意见。')

        return cleaned_data


class DocumentCCForm(forms.Form):
    employees = forms.ModelMultipleChoiceField(
        label='选择抄送人',
        queryset=None,
        widget=forms.SelectMultiple(attrs={'class': 'form-control', 'size': 10})
    )

    def __init__(self, *args, **kwargs):
        from users_management.models import Employee
        self.user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        self.fields['employees'].queryset = Employee.objects.filter(is_active=True)


class DocumentSearchForm(forms.Form):
    DOCUMENT_TYPE_CHOICES = [('', '全部')] + list(Document.DOCUMENT_TYPE_CHOICES)
    STATUS_CHOICES = [('', '全部')] + list(Document.STATUS_CHOICES)

    keyword = forms.CharField(
        label='关键词',
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': '标题或内容'}),
        required=False
    )
    document_type = forms.ChoiceField(
        label='公文类型',
        choices=DOCUMENT_TYPE_CHOICES,
        widget=forms.Select(attrs={'class': 'form-control'}),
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
