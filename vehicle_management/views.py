from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from django.core.paginator import Paginator
from django.db.models import Q, Sum
from django.db import transaction
from datetime import timedelta
from .models import (
    Vehicle, Driver, VehicleReservation, VehicleUsageRecord,
    VehicleVerification, VehicleFeedback, VehicleMaintenance
)
from .forms import (
    VehicleForm, DriverForm, VehicleReservationForm,
    ApprovalForm, VehicleVerificationForm, VehicleCheckOutForm,
    VehicleFeedbackForm, VehicleMaintenanceForm,
    VehicleSearchForm, ReservationSearchForm
)
from notification_system.utils import send_notification, create_todo


@login_required
def vehicle_list(request):
    vehicles = Vehicle.objects.all()
    
    search_form = VehicleSearchForm(request.GET)
    if search_form.is_valid():
        keyword = search_form.cleaned_data.get('keyword')
        vehicle_type = search_form.cleaned_data.get('vehicle_type')
        status = search_form.cleaned_data.get('status')
        
        if keyword:
            vehicles = vehicles.filter(
                Q(plate_number__icontains=keyword) |
                Q(brand__icontains=keyword) |
                Q(model__icontains=keyword)
            )
        if vehicle_type:
            vehicles = vehicles.filter(vehicle_type=vehicle_type)
        if status:
            vehicles = vehicles.filter(status=status)
    
    if not request.user.is_staff:
        vehicles = [v for v in vehicles if v.can_reserve_by(request.user)]
        vehicles = Vehicle.objects.filter(id__in=[v.id for v in vehicles]) if vehicles else Vehicle.objects.none()
    
    paginator = Paginator(vehicles, 10)
    page = request.GET.get('page')
    vehicles_page = paginator.get_page(page)
    
    context = {
        'vehicles': vehicles_page,
        'search_form': search_form,
    }
    
    return render(request, 'vehicles/vehicle_list.html', context)


@login_required
def vehicle_detail(request, pk):
    vehicle = get_object_or_404(Vehicle, pk=pk)
    
    now = timezone.now()
    upcoming_reservations = VehicleReservation.objects.filter(
        vehicle=vehicle,
        status__in=['approved', 'in_progress'],
        end_time__gte=now
    ).order_by('start_time')
    
    recent_usages = VehicleUsageRecord.objects.filter(
        vehicle=vehicle
    ).select_related('user', 'driver')[:10]
    
    can_reserve = request.user.is_staff or vehicle.can_reserve_by(request.user)
    
    context = {
        'vehicle': vehicle,
        'upcoming_reservations': upcoming_reservations,
        'recent_usages': recent_usages,
        'can_reserve': can_reserve,
    }
    
    return render(request, 'vehicles/vehicle_detail.html', context)


@login_required
def reservation_list(request):
    reservations = VehicleReservation.objects.select_related(
        'vehicle', 'requester', 'driver', 'approved_by'
    ).all()
    
    search_form = ReservationSearchForm(request.GET)
    if search_form.is_valid():
        keyword = search_form.cleaned_data.get('keyword')
        status = search_form.cleaned_data.get('status')
        date_from = search_form.cleaned_data.get('date_from')
        date_to = search_form.cleaned_data.get('date_to')
        
        if keyword:
            reservations = reservations.filter(
                Q(requester__name__icontains=keyword) |
                Q(vehicle__plate_number__icontains=keyword) |
                Q(destination__icontains=keyword)
            )
        if status:
            reservations = reservations.filter(status=status)
        if date_from:
            reservations = reservations.filter(start_time__date__gte=date_from)
        if date_to:
            reservations = reservations.filter(end_time__date__lte=date_to)
    
    filter_type = request.GET.get('filter', 'all')
    if filter_type == 'my':
        reservations = reservations.filter(requester=request.user)
    elif filter_type == 'pending':
        if request.user.is_staff:
            reservations = reservations.filter(status='submitted')
        else:
            reservations = reservations.filter(requester=request.user, status='submitted')
    
    reservations = reservations.order_by('-created_at')
    paginator = Paginator(reservations, 15)
    page = request.GET.get('page')
    reservations_page = paginator.get_page(page)
    
    context = {
        'reservations': reservations_page,
        'search_form': search_form,
        'filter_type': filter_type,
    }
    
    return render(request, 'vehicles/reservation_list.html', context)


@login_required
def reservation_detail(request, pk):
    reservation = get_object_or_404(VehicleReservation, pk=pk)
    verifications = reservation.verifications.all()
    feedback = getattr(reservation, 'feedback', None)
    
    is_requester = reservation.requester == request.user
    can_approve = request.user.is_staff and reservation.status == 'submitted'
    can_check_in = (is_requester or request.user.is_staff) and reservation.status == 'approved'
    can_check_out = (is_requester or request.user.is_staff) and reservation.status == 'in_progress'
    can_feedback = is_requester and reservation.status == 'completed' and not feedback
    
    context = {
        'reservation': reservation,
        'verifications': verifications,
        'feedback': feedback,
        'is_requester': is_requester,
        'can_approve': can_approve,
        'can_check_in': can_check_in,
        'can_check_out': can_check_out,
        'can_feedback': can_feedback,
    }
    
    return render(request, 'vehicles/reservation_detail.html', context)


@login_required
def reservation_create(request):
    if request.method == 'POST':
        form = VehicleReservationForm(request.POST, user=request.user)
        if form.is_valid():
            with transaction.atomic():
                reservation = form.save(commit=False)
                reservation.requester = request.user
                reservation.department = request.user.department
                reservation.status = 'draft'
                reservation.save()
                
                messages.success(request, '车辆预约单创建成功。')
                return redirect('reservation_detail', pk=reservation.pk)
    else:
        form = VehicleReservationForm(user=request.user)
    
    context = {
        'form': form,
        'title': '新建车辆预约',
    }
    
    return render(request, 'vehicles/reservation_form.html', context)


@login_required
def reservation_edit(request, pk):
    reservation = get_object_or_404(VehicleReservation, pk=pk)
    
    if reservation.requester != request.user and not request.user.is_staff:
        messages.error(request, '您没有权限编辑此预约单。')
        return redirect('reservation_detail', pk=pk)
    
    if reservation.status not in ['draft', 'submitted']:
        messages.error(request, '只能编辑草稿或已提交状态的预约单。')
        return redirect('reservation_detail', pk=pk)
    
    if request.method == 'POST':
        form = VehicleReservationForm(request.POST, instance=reservation, user=request.user)
        if form.is_valid():
            reservation = form.save()
            messages.success(request, '车辆预约单更新成功。')
            return redirect('reservation_detail', pk=reservation.pk)
    else:
        form = VehicleReservationForm(instance=reservation, user=request.user)
    
    context = {
        'form': form,
        'title': '编辑车辆预约',
        'reservation': reservation,
    }
    
    return render(request, 'vehicles/reservation_form.html', context)


@login_required
def reservation_submit(request, pk):
    reservation = get_object_or_404(VehicleReservation, pk=pk)
    
    if reservation.requester != request.user and not request.user.is_staff:
        messages.error(request, '您没有权限提交此预约单。')
        return redirect('reservation_detail', pk=pk)
    
    if reservation.status != 'draft':
        messages.error(request, '只能提交草稿状态的预约单。')
        return redirect('reservation_detail', pk=pk)
    
    reservation.status = 'submitted'
    reservation.save()
    
    messages.success(request, '车辆预约单已提交审批。')
    
    send_notification(
        recipient=None,
        notification_type='vehicle',
        title='新车辆预约待审批',
        message=f'员工 {request.user.name} 提交了车辆预约申请，车牌号：{reservation.vehicle.plate_number}，时间：{reservation.start_time.strftime("%Y-%m-%d %H:%M")} - {reservation.end_time.strftime("%H:%M")}，请及时审批。',
        send_to_managers=True
    )
    
    return redirect('reservation_detail', pk=pk)


@login_required
def reservation_approve(request, pk):
    if not request.user.is_staff:
        messages.error(request, '您没有权限审批预约单。')
        return redirect('reservation_list')
    
    reservation = get_object_or_404(VehicleReservation, pk=pk)
    
    if reservation.status != 'submitted':
        messages.error(request, '此预约单不在待审批状态。')
        return redirect('reservation_detail', pk=pk)
    
    if request.method == 'POST':
        form = ApprovalForm(request.POST)
        if form.is_valid():
            action = form.cleaned_data.get('action')
            remark = form.cleaned_data.get('remark', '')
            
            with transaction.atomic():
                if action == 'approve':
                    if not reservation.vehicle.is_available(
                        reservation.start_time, 
                        reservation.end_time,
                        reservation.id
                    ):
                        messages.error(request, '所选车辆在该时间段已被占用，请驳回预约。')
                        return redirect('reservation_detail', pk=pk)
                    
                    if reservation.driver and not reservation.driver.is_available(
                        reservation.start_time,
                        reservation.end_time,
                        reservation.id
                    ):
                        messages.error(request, f'所选司机 {reservation.driver.name} 在该时间段已有其他安排，请重新选择司机或驳回预约。')
                        return redirect('reservation_detail', pk=pk)
                    
                    reservation.status = 'approved'
                    reservation.approved_by = request.user
                    reservation.approved_at = timezone.now()
                    reservation.save()
                    
                    messages.success(request, '车辆预约单审批通过。')
                    
                    send_notification(
                        recipient=reservation.requester,
                        notification_type='vehicle',
                        title='车辆预约审批通过',
                        message=f'您的车辆预约已审批通过。\n车牌号：{reservation.vehicle.plate_number}\n时间：{reservation.start_time.strftime("%Y-%m-%d %H:%M")} - {reservation.end_time.strftime("%H:%M")}',
                        send_email=True
                    )
                
                else:
                    reservation.status = 'rejected'
                    reservation.approval_remark = remark
                    reservation.approved_by = request.user
                    reservation.approved_at = timezone.now()
                    reservation.save()
                    
                    messages.success(request, '车辆预约单已驳回。')
                    
                    send_notification(
                        recipient=reservation.requester,
                        notification_type='vehicle',
                        title='车辆预约审批驳回',
                        message=f'您的车辆预约已被驳回。\n审批意见：{remark}',
                        send_email=True
                    )
            
            return redirect('reservation_detail', pk=pk)
    else:
        form = ApprovalForm()
    
    context = {
        'form': form,
        'reservation': reservation,
        'title': '审批车辆预约',
    }
    
    return render(request, 'vehicles/approval_form.html', context)


@login_required
def reservation_cancel(request, pk):
    reservation = get_object_or_404(VehicleReservation, pk=pk)
    
    if reservation.requester != request.user and not request.user.is_staff:
        messages.error(request, '您没有权限取消此预约单。')
        return redirect('reservation_detail', pk=pk)
    
    if reservation.status not in ['draft', 'submitted', 'approved']:
        messages.error(request, '只能取消草稿、已提交或已通过状态的预约单。')
        return redirect('reservation_detail', pk=pk)
    
    reservation.status = 'cancelled'
    reservation.save()
    
    messages.success(request, '车辆预约单已取消。')
    
    if reservation.status == 'approved':
        send_notification(
            recipient=None,
            notification_type='vehicle',
            title='车辆预约已取消',
            message=f'员工 {reservation.requester.name} 取消了车辆预约，车牌号：{reservation.vehicle.plate_number}，原预约时间：{reservation.start_time.strftime("%Y-%m-%d %H:%M")}',
            send_to_managers=True
        )
    
    return redirect('reservation_detail', pk=pk)


@login_required
def vehicle_check_in(request, pk):
    reservation = get_object_or_404(VehicleReservation, pk=pk)
    
    if reservation.requester != request.user and not request.user.is_staff:
        messages.error(request, '您没有权限进行此操作。')
        return redirect('reservation_detail', pk=pk)
    
    if reservation.status != 'approved':
        messages.error(request, '只能对已通过的预约进行用车核验。')
        return redirect('reservation_detail', pk=pk)
    
    if request.method == 'POST':
        form = VehicleVerificationForm(request.POST)
        if form.is_valid():
            qr_token = form.cleaned_data.get('qr_token', '')
            start_mileage = form.cleaned_data.get('start_mileage')
            notes = form.cleaned_data.get('notes', '')
            
            is_verified = True
            if qr_token and qr_token != reservation.vehicle.qr_token:
                is_verified = False
                messages.warning(request, '二维码核验失败，但您可以手动确认用车。')
            
            with transaction.atomic():
                VehicleVerification.objects.create(
                    reservation=reservation,
                    vehicle=reservation.vehicle,
                    user=request.user,
                    verification_type='check_in',
                    qr_token=qr_token if qr_token else '',
                    is_verified=is_verified,
                    ip_address=request.META.get('REMOTE_ADDR'),
                    device_info=request.META.get('HTTP_USER_AGENT', '')[:200],
                    notes=notes
                )
                
                reservation.status = 'in_progress'
                reservation.actual_start_time = timezone.now()
                if start_mileage:
                    reservation.start_mileage = start_mileage
                reservation.save()
                
                messages.success(request, '用车核验成功，车辆已开始使用。')
            
            return redirect('reservation_detail', pk=pk)
    else:
        form = VehicleVerificationForm()
    
    context = {
        'form': form,
        'reservation': reservation,
        'title': '用车核验',
    }
    
    return render(request, 'vehicles/check_in_form.html', context)


@login_required
def vehicle_check_out(request, pk):
    reservation = get_object_or_404(VehicleReservation, pk=pk)
    
    if reservation.requester != request.user and not request.user.is_staff:
        messages.error(request, '您没有权限进行此操作。')
        return redirect('reservation_detail', pk=pk)
    
    if reservation.status != 'in_progress':
        messages.error(request, '只能对使用中的车辆进行还车操作。')
        return redirect('reservation_detail', pk=pk)
    
    if request.method == 'POST':
        form = VehicleCheckOutForm(request.POST)
        if form.is_valid():
            end_mileage = form.cleaned_data.get('end_mileage')
            notes = form.cleaned_data.get('notes', '')
            
            with transaction.atomic():
                VehicleVerification.objects.create(
                    reservation=reservation,
                    vehicle=reservation.vehicle,
                    user=request.user,
                    verification_type='check_out',
                    qr_token='',
                    is_verified=True,
                    ip_address=request.META.get('REMOTE_ADDR'),
                    device_info=request.META.get('HTTP_USER_AGENT', '')[:200],
                    notes=notes
                )
                
                reservation.status = 'completed'
                reservation.actual_end_time = timezone.now()
                reservation.end_mileage = end_mileage
                reservation.calculate_actual_duration()
                
                if end_mileage and reservation.start_mileage:
                    mileage_used = end_mileage - reservation.start_mileage
                    reservation.vehicle.current_mileage = end_mileage
                    reservation.vehicle.save()
                else:
                    mileage_used = None
                
                VehicleUsageRecord.objects.create(
                    reservation=reservation,
                    vehicle=reservation.vehicle,
                    driver=reservation.driver,
                    user=request.user,
                    check_in_time=reservation.actual_start_time,
                    check_out_time=reservation.actual_end_time,
                    start_mileage=reservation.start_mileage,
                    end_mileage=reservation.end_mileage,
                    mileage_used=mileage_used,
                    duration=reservation.actual_duration,
                    notes=notes
                )
                
                messages.success(request, '还车成功，车辆使用已结束。')
            
            return redirect('reservation_detail', pk=pk)
    else:
        form = VehicleCheckOutForm()
    
    context = {
        'form': form,
        'reservation': reservation,
        'title': '还车确认',
    }
    
    return render(request, 'vehicles/check_out_form.html', context)


@login_required
def vehicle_feedback(request, pk):
    reservation = get_object_or_404(VehicleReservation, pk=pk)
    
    if reservation.requester != request.user:
        messages.error(request, '您没有权限评价此预约。')
        return redirect('reservation_detail', pk=pk)
    
    if reservation.status != 'completed':
        messages.error(request, '只能对已完成的预约进行评价。')
        return redirect('reservation_detail', pk=pk)
    
    existing_feedback = getattr(reservation, 'feedback', None)
    if existing_feedback:
        messages.warning(request, '您已评价过此预约。')
        return redirect('reservation_detail', pk=pk)
    
    if request.method == 'POST':
        form = VehicleFeedbackForm(request.POST)
        if form.is_valid():
            feedback = form.save(commit=False)
            feedback.reservation = reservation
            feedback.user = request.user
            feedback.save()
            
            messages.success(request, '评价提交成功，感谢您的反馈！')
            return redirect('reservation_detail', pk=pk)
    else:
        form = VehicleFeedbackForm()
    
    context = {
        'form': form,
        'reservation': reservation,
        'title': '用车评价',
    }
    
    return render(request, 'vehicles/feedback_form.html', context)


@login_required
def driver_list(request):
    if not request.user.is_staff:
        messages.error(request, '您没有权限查看司机信息。')
        return redirect('vehicle_list')
    
    drivers = Driver.objects.select_related('employee').all()
    paginator = Paginator(drivers, 20)
    page = request.GET.get('page')
    drivers_page = paginator.get_page(page)
    
    context = {
        'drivers': drivers_page,
    }
    
    return render(request, 'vehicles/driver_list.html', context)


@login_required
def maintenance_list(request):
    if not request.user.is_staff:
        messages.error(request, '您没有权限查看维护记录。')
        return redirect('vehicle_list')
    
    maintenances = VehicleMaintenance.objects.select_related('vehicle').all()
    
    status_filter = request.GET.get('status', '')
    if status_filter:
        maintenances = maintenances.filter(status=status_filter)
    
    maintenances = maintenances.order_by('-scheduled_date')
    paginator = Paginator(maintenances, 20)
    page = request.GET.get('page')
    maintenances_page = paginator.get_page(page)
    
    context = {
        'maintenances': maintenances_page,
        'status_filter': status_filter,
    }
    
    return render(request, 'vehicles/maintenance_list.html', context)
