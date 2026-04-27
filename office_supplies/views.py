from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from django.core.paginator import Paginator
from django.db.models import Q, Sum
from django.forms import inlineformset_factory
from django.db import transaction
from .models import (
    SupplyCategory, OfficeSupply, StockRecord,
    SupplyRequest, SupplyRequestItem, PurchaseReminder, BudgetUsageRecord
)
from .forms import (
    OfficeSupplyForm, SupplyRequestForm, SupplyRequestItemForm,
    SupplyItemFormset, ApprovalForm, StockAdjustmentForm,
    SupplySearchForm, RequestSearchForm, PurchaseReminderForm
)
from notification_system.utils import send_notification


@login_required
def supply_list(request):
    supplies = OfficeSupply.objects.select_related('category').all()
    
    search_form = SupplySearchForm(request.GET)
    if search_form.is_valid():
        keyword = search_form.cleaned_data.get('keyword')
        category = search_form.cleaned_data.get('category')
        status = search_form.cleaned_data.get('status')
        
        if keyword:
            supplies = supplies.filter(
                Q(name__icontains=keyword) |
                Q(specification__icontains=keyword)
            )
        if category:
            supplies = supplies.filter(category_id=category)
        if status:
            supplies = supplies.filter(status=status)
    
    paginator = Paginator(supplies, 20)
    page = request.GET.get('page')
    supplies_page = paginator.get_page(page)
    
    low_stock_count = OfficeSupply.objects.filter(
        Q(status='low_stock') | Q(status='out_of_stock'),
        is_active=True
    ).count()
    
    context = {
        'supplies': supplies_page,
        'search_form': search_form,
        'low_stock_count': low_stock_count,
    }
    
    return render(request, 'supplies/supply_list.html', context)


@login_required
def supply_detail(request, pk):
    supply = get_object_or_404(OfficeSupply, pk=pk)
    stock_records = supply.stock_records.select_related('operator').all()[:20]
    
    context = {
        'supply': supply,
        'stock_records': stock_records,
    }
    
    return render(request, 'supplies/supply_detail.html', context)


@login_required
def supply_stock_adjust(request, pk):
    if not request.user.is_staff:
        messages.error(request, '您没有权限调整库存。')
        return redirect('supply_detail', pk=pk)
    
    supply = get_object_or_404(OfficeSupply, pk=pk)
    
    if request.method == 'POST':
        form = StockAdjustmentForm(request.POST)
        if form.is_valid():
            operation_type = form.cleaned_data.get('operation_type')
            quantity = form.cleaned_data.get('quantity')
            notes = form.cleaned_data.get('notes', '')
            
            try:
                supply.update_stock(quantity, operation_type, request.user, notes)
                messages.success(request, f'库存调整成功。当前库存：{supply.current_stock}')
                
                if supply.check_stock_status() in ['low_stock', 'out_of_stock']:
                    PurchaseReminder.check_and_create_reminders()
                
                return redirect('supply_detail', pk=pk)
            except ValueError as e:
                messages.error(request, str(e))
    else:
        form = StockAdjustmentForm()
    
    context = {
        'form': form,
        'supply': supply,
        'title': '库存调整',
    }
    
    return render(request, 'supplies/stock_adjust_form.html', context)


@login_required
def request_list(request):
    requests = SupplyRequest.objects.select_related('requester', 'department', 'approved_by').all()
    
    search_form = RequestSearchForm(request.GET)
    if search_form.is_valid():
        keyword = search_form.cleaned_data.get('keyword')
        status = search_form.cleaned_data.get('status')
        date_from = search_form.cleaned_data.get('date_from')
        date_to = search_form.cleaned_data.get('date_to')
        
        if keyword:
            requests = requests.filter(
                Q(requester__name__icontains=keyword) |
                Q(purpose__icontains=keyword)
            )
        if status:
            requests = requests.filter(status=status)
        if date_from:
            requests = requests.filter(request_date__gte=date_from)
        if date_to:
            requests = requests.filter(request_date__lte=date_to)
    
    filter_type = request.GET.get('filter', 'all')
    if filter_type == 'my':
        requests = requests.filter(requester=request.user)
    elif filter_type == 'pending':
        if request.user.is_staff:
            requests = requests.filter(status='pending_approval')
        else:
            requests = requests.filter(requester=request.user, status__in=['submitted', 'pending_approval'])
    
    requests = requests.order_by('-created_at')
    paginator = Paginator(requests, 15)
    page = request.GET.get('page')
    requests_page = paginator.get_page(page)
    
    context = {
        'requests': requests_page,
        'search_form': search_form,
        'filter_type': filter_type,
    }
    
    return render(request, 'supplies/request_list.html', context)


@login_required
def request_detail(request, pk):
    supply_request = get_object_or_404(SupplyRequest, pk=pk)
    items = supply_request.items.select_related('supply').all()
    
    is_requester = supply_request.requester == request.user
    can_approve = request.user.is_staff and supply_request.status == 'pending_approval'
    can_fulfill = request.user.is_staff and supply_request.status == 'approved'
    
    context = {
        'request': supply_request,
        'items': items,
        'is_requester': is_requester,
        'can_approve': can_approve,
        'can_fulfill': can_fulfill,
    }
    
    return render(request, 'supplies/request_detail.html', context)


@login_required
def request_create(request):
    SupplyRequestItemFormSet = inlineformset_factory(
        SupplyRequest, SupplyRequestItem,
        form=SupplyRequestItemForm,
        formset=SupplyItemFormset,
        extra=1,
        can_delete=True,
        min_num=1,
        validate_min=True
    )
    
    if request.method == 'POST':
        form = SupplyRequestForm(request.POST)
        formset = SupplyRequestItemFormSet(request.POST)
        
        if form.is_valid() and formset.is_valid():
            with transaction.atomic():
                supply_request = form.save(commit=False)
                supply_request.requester = request.user
                supply_request.department = request.user.department
                supply_request.status = 'draft'
                supply_request.save()
                
                formset.instance = supply_request
                items = formset.save()
                
                supply_request.calculate_total_amount()
                
                messages.success(request, '申领单创建成功。')
                return redirect('request_detail', pk=supply_request.pk)
    else:
        form = SupplyRequestForm()
        formset = SupplyRequestItemFormSet()
    
    if request.user.department:
        remaining_quota = request.user.department.get_remaining_quota()
    else:
        remaining_quota = 0
    
    context = {
        'form': form,
        'formset': formset,
        'title': '新建申领单',
        'remaining_quota': remaining_quota,
    }
    
    return render(request, 'supplies/request_form.html', context)


@login_required
def request_edit(request, pk):
    supply_request = get_object_or_404(SupplyRequest, pk=pk)
    
    if supply_request.requester != request.user and not request.user.is_staff:
        messages.error(request, '您没有权限编辑此申领单。')
        return redirect('request_detail', pk=pk)
    
    if supply_request.status != 'draft':
        messages.error(request, '只能编辑草稿状态的申领单。')
        return redirect('request_detail', pk=pk)
    
    SupplyRequestItemFormSet = inlineformset_factory(
        SupplyRequest, SupplyRequestItem,
        form=SupplyRequestItemForm,
        formset=SupplyItemFormset,
        extra=0,
        can_delete=True
    )
    
    if request.method == 'POST':
        form = SupplyRequestForm(request.POST, instance=supply_request)
        formset = SupplyRequestItemFormSet(request.POST, instance=supply_request)
        
        if form.is_valid() and formset.is_valid():
            with transaction.atomic():
                form.save()
                formset.save()
                supply_request.calculate_total_amount()
                
                messages.success(request, '申领单更新成功。')
                return redirect('request_detail', pk=supply_request.pk)
    else:
        form = SupplyRequestForm(instance=supply_request)
        formset = SupplyRequestItemFormSet(instance=supply_request)
    
    if request.user.department:
        remaining_quota = request.user.department.get_remaining_quota()
    else:
        remaining_quota = 0
    
    context = {
        'form': form,
        'formset': formset,
        'title': '编辑申领单',
        'supply_request': supply_request,
        'remaining_quota': remaining_quota,
    }
    
    return render(request, 'supplies/request_form.html', context)


@login_required
def request_submit(request, pk):
    supply_request = get_object_or_404(SupplyRequest, pk=pk)
    
    if supply_request.requester != request.user and not request.user.is_staff:
        messages.error(request, '您没有权限提交此申领单。')
        return redirect('request_detail', pk=pk)
    
    if supply_request.status != 'draft':
        messages.error(request, '只能提交草稿状态的申领单。')
        return redirect('request_detail', pk=pk)
    
    items = supply_request.items.all()
    if not items.exists():
        messages.error(request, '申领单至少需要添加一件物品。')
        return redirect('request_edit', pk=pk)
    
    if not supply_request.check_budget():
        remaining = supply_request.department.get_remaining_quota() if supply_request.department else 0
        messages.error(
            request, 
            f'部门预算不足。剩余预算：¥{remaining:.2f}，申请金额：¥{supply_request.total_amount:.2f}'
        )
        return redirect('request_detail', pk=pk)
    
    supply_request.status = 'pending_approval'
    supply_request.save()
    
    messages.success(request, '申领单已提交审批。')
    
    send_notification(
        recipient=None,
        notification_type='supplies',
        title='新申领单待审批',
        message=f'员工 {request.user.name} 提交了办公用品申领单，金额：¥{supply_request.total_amount:.2f}，请及时审批。',
        send_to_managers=True
    )
    
    return redirect('request_detail', pk=pk)


@login_required
def request_approve(request, pk):
    if not request.user.is_staff:
        messages.error(request, '您没有权限审批申领单。')
        return redirect('request_list')
    
    supply_request = get_object_or_404(SupplyRequest, pk=pk)
    
    if supply_request.status != 'pending_approval':
        messages.error(request, '此申领单不在待审批状态。')
        return redirect('request_detail', pk=pk)
    
    if request.method == 'POST':
        form = ApprovalForm(request.POST)
        if form.is_valid():
            action = form.cleaned_data.get('action')
            remark = form.cleaned_data.get('remark', '')
            
            with transaction.atomic():
                if action == 'approve':
                    supply_request.status = 'approved'
                    supply_request.approved_by = request.user
                    supply_request.approved_at = timezone.now()
                    supply_request.save()
                    
                    messages.success(request, '申领单审批通过。')
                    
                    send_notification(
                        recipient=supply_request.requester,
                        notification_type='supplies',
                        title='申领单审批通过',
                        message=f'您的办公用品申领单已审批通过，金额：¥{supply_request.total_amount:.2f}，请等待发放。',
                    )
                
                else:
                    supply_request.status = 'rejected'
                    supply_request.approval_remark = remark
                    supply_request.approved_by = request.user
                    supply_request.approved_at = timezone.now()
                    supply_request.save()
                    
                    messages.success(request, '申领单已驳回。')
                    
                    send_notification(
                        recipient=supply_request.requester,
                        notification_type='supplies',
                        title='申领单审批驳回',
                        message=f'您的办公用品申领单已被驳回。审批意见：{remark}',
                    )
            
            return redirect('request_detail', pk=pk)
    else:
        form = ApprovalForm()
    
    context = {
        'form': form,
        'request': supply_request,
        'title': '审批申领单',
    }
    
    return render(request, 'supplies/approval_form.html', context)


@login_required
def request_fulfill(request, pk):
    if not request.user.is_staff:
        messages.error(request, '您没有权限发放物品。')
        return redirect('request_list')
    
    supply_request = get_object_or_404(SupplyRequest, pk=pk)
    
    if supply_request.status != 'approved':
        messages.error(request, '只能发放已审批通过的申领单。')
        return redirect('request_detail', pk=pk)
    
    with transaction.atomic():
        for item in supply_request.items.all():
            try:
                item.supply.update_stock(
                    item.quantity,
                    'out',
                    request.user,
                    f'发放给 {supply_request.requester.name} - 申领单 #{supply_request.id}'
                )
            except ValueError as e:
                messages.error(request, f'发放失败：{e}')
                return redirect('request_detail', pk=pk)
        
        if supply_request.department:
            BudgetUsageRecord.objects.create(
                department=supply_request.department,
                year=timezone.now().year,
                quarter=((timezone.now().month - 1) // 3) + 1,
                request=supply_request,
                amount=supply_request.total_amount,
                description=f'办公用品发放 - 申领单 #{supply_request.id}'
            )
        
        supply_request.status = 'fulfilled'
        supply_request.fulfilled_by = request.user
        supply_request.fulfilled_at = timezone.now()
        supply_request.save()
        
        PurchaseReminder.check_and_create_reminders()
    
    messages.success(request, '物品发放成功。')
    
    send_notification(
        recipient=supply_request.requester,
        notification_type='supplies',
        title='办公用品已发放',
        message=f'您申请的办公用品已发放，请查收。申领单金额：¥{supply_request.total_amount:.2f}',
    )
    
    return redirect('request_detail', pk=pk)


@login_required
def purchase_reminder_list(request):
    if not request.user.is_staff:
        messages.error(request, '您没有权限查看采购提醒。')
        return redirect('supply_list')
    
    reminders = PurchaseReminder.objects.select_related('supply', 'resolved_by').all()
    
    status_filter = request.GET.get('status', '')
    if status_filter:
        reminders = reminders.filter(status=status_filter)
    
    reminders = reminders.order_by('-priority', '-created_at')
    paginator = Paginator(reminders, 20)
    page = request.GET.get('page')
    reminders_page = paginator.get_page(page)
    
    context = {
        'reminders': reminders_page,
        'status_filter': status_filter,
    }
    
    return render(request, 'supplies/purchase_reminder_list.html', context)


@login_required
def purchase_reminder_resolve(request, pk):
    if not request.user.is_staff:
        messages.error(request, '您没有权限处理采购提醒。')
        return redirect('purchase_reminder_list')
    
    reminder = get_object_or_404(PurchaseReminder, pk=pk)
    
    if request.method == 'POST':
        form = PurchaseReminderForm(request.POST, instance=reminder)
        if form.is_valid():
            reminder = form.save(commit=False)
            if reminder.status == 'resolved':
                reminder.resolved_by = request.user
                reminder.resolved_at = timezone.now()
            reminder.save()
            
            messages.success(request, '采购提醒已更新。')
            return redirect('purchase_reminder_list')
    else:
        form = PurchaseReminderForm(instance=reminder)
    
    context = {
        'form': form,
        'reminder': reminder,
        'title': '处理采购提醒',
    }
    
    return render(request, 'supplies/reminder_form.html', context)


@login_required
def budget_overview(request):
    if not request.user.is_staff and not request.user.department:
        messages.error(request, '您没有权限查看预算信息。')
        return redirect('supply_list')
    
    from users_management.models import Department
    
    if request.user.is_staff:
        departments = Department.objects.all()
    else:
        departments = Department.objects.filter(id=request.user.department.id)
    
    now = timezone.now()
    year = now.year
    month = now.month
    quarter = ((month - 1) // 3) + 1
    
    budget_data = []
    for dept in departments:
        used = dept.get_used_quota(year, quarter)
        remaining = dept.budget_quota - used
        budget_data.append({
            'department': dept,
            'budget_quota': dept.budget_quota,
            'used': used,
            'remaining': remaining,
            'usage_percent': round((used / dept.budget_quota * 100), 2) if dept.budget_quota > 0 else 0
        })
    
    context = {
        'budget_data': budget_data,
        'year': year,
        'quarter': quarter,
    }
    
    return render(request, 'supplies/budget_overview.html', context)
