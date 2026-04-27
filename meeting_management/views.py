from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from django.core.paginator import Paginator
from django.db.models import Q, Count
from django.http import JsonResponse
from .models import (
    MeetingRoom, MeetingTopic, Meeting, MeetingParticipant,
    MeetingAgenda, MeetingMinutes, CheckInRecord
)
from .forms import (
    MeetingRoomForm, MeetingTopicForm, MeetingForm, 
    MeetingMinutesForm, CheckInForm
)
from notification_system.utils import send_notification, create_todo


@login_required
def meeting_room_list(request):
    rooms = MeetingRoom.objects.all()
    
    search_query = request.GET.get('search', '')
    if search_query:
        rooms = rooms.filter(
            Q(name__icontains=search_query) |
            Q(location__icontains=search_query)
        )
    
    status_filter = request.GET.get('status', '')
    if status_filter:
        rooms = rooms.filter(status=status_filter)
    
    paginator = Paginator(rooms, 10)
    page = request.GET.get('page')
    rooms_page = paginator.get_page(page)
    
    context = {
        'rooms': rooms_page,
        'search_query': search_query,
        'status_filter': status_filter,
    }
    
    return render(request, 'meetings/room_list.html', context)


@login_required
def meeting_room_detail(request, pk):
    room = get_object_or_404(MeetingRoom, pk=pk)
    
    now = timezone.now()
    upcoming_meetings = Meeting.objects.filter(
        room=room,
        status__in=['scheduled', 'in_progress'],
        end_time__gte=now
    ).order_by('start_time')
    
    context = {
        'room': room,
        'upcoming_meetings': upcoming_meetings,
    }
    
    return render(request, 'meetings/room_detail.html', context)


@login_required
def meeting_topic_list(request):
    topics = MeetingTopic.objects.select_related('proposer', 'department').all()
    
    if not request.user.is_staff:
        topics = topics.filter(
            Q(proposer=request.user) |
            Q(department=request.user.department)
        )
    
    status_filter = request.GET.get('status', '')
    if status_filter:
        topics = topics.filter(status=status_filter)
    
    search_query = request.GET.get('search', '')
    if search_query:
        topics = topics.filter(
            Q(title__icontains=search_query) |
            Q(description__icontains=search_query)
        )
    
    paginator = Paginator(topics, 10)
    page = request.GET.get('page')
    topics_page = paginator.get_page(page)
    
    context = {
        'topics': topics_page,
        'status_filter': status_filter,
        'search_query': search_query,
    }
    
    return render(request, 'meetings/topic_list.html', context)


@login_required
def meeting_topic_detail(request, pk):
    topic = get_object_or_404(MeetingTopic, pk=pk)
    
    context = {
        'topic': topic,
    }
    
    return render(request, 'meetings/topic_detail.html', context)


@login_required
def meeting_topic_create(request):
    if request.method == 'POST':
        form = MeetingTopicForm(request.POST)
        if form.is_valid():
            topic = form.save(commit=False)
            topic.proposer = request.user
            topic.department = request.user.department
            topic.save()
            messages.success(request, f'议题 "{topic.title}" 创建成功。')
            return redirect('meeting_topic_detail', pk=topic.pk)
    else:
        form = MeetingTopicForm()
    
    context = {
        'form': form,
        'title': '创建议题',
    }
    
    return render(request, 'meetings/topic_form.html', context)


@login_required
def meeting_topic_submit(request, pk):
    topic = get_object_or_404(MeetingTopic, pk=pk)
    
    if topic.proposer != request.user and not request.user.is_staff:
        messages.error(request, '您没有权限提交此议题。')
        return redirect('meeting_topic_detail', pk=pk)
    
    if topic.status != 'draft':
        messages.error(request, '只能提交草稿状态的议题。')
        return redirect('meeting_topic_detail', pk=pk)
    
    topic.submit()
    messages.success(request, f'议题 "{topic.title}" 已提交审核。')
    
    send_notification(
        recipient=None,
        notification_type='meeting',
        title='新议题待审核',
        message=f'员工 {request.user.name} 提交了新议题：{topic.title}，请及时审核。',
        send_to_managers=True
    )
    
    return redirect('meeting_topic_detail', pk=pk)


@login_required
def meeting_topic_approve(request, pk):
    if not request.user.is_staff:
        messages.error(request, '您没有权限审核议题。')
        return redirect('meeting_topic_list')
    
    topic = get_object_or_404(MeetingTopic, pk=pk)
    
    if request.method == 'POST':
        comment = request.POST.get('comment', '')
        topic.approve(request.user, comment)
        messages.success(request, f'议题 "{topic.title}" 已通过审核。')
        
        send_notification(
            recipient=topic.proposer,
            notification_type='meeting',
            title='议题审核通过',
            message=f'您提交的议题 "{topic.title}" 已通过审核。',
        )
        
        return redirect('meeting_topic_detail', pk=pk)
    
    return redirect('meeting_topic_detail', pk=pk)


@login_required
def meeting_topic_reject(request, pk):
    if not request.user.is_staff:
        messages.error(request, '您没有权限审核议题。')
        return redirect('meeting_topic_list')
    
    topic = get_object_or_404(MeetingTopic, pk=pk)
    
    if request.method == 'POST':
        comment = request.POST.get('comment', '')
        if not comment:
            messages.error(request, '驳回议题时必须填写审核意见。')
            return redirect('meeting_topic_detail', pk=pk)
        
        topic.reject(request.user, comment)
        messages.success(request, f'议题 "{topic.title}" 已驳回。')
        
        send_notification(
            recipient=topic.proposer,
            notification_type='meeting',
            title='议题审核驳回',
            message=f'您提交的议题 "{topic.title}" 已驳回。审核意见：{comment}',
        )
        
        return redirect('meeting_topic_detail', pk=pk)
    
    return redirect('meeting_topic_detail', pk=pk)


@login_required
def meeting_list(request):
    meetings = Meeting.objects.select_related('organizer', 'room').all()
    
    filter_type = request.GET.get('filter', 'all')
    now = timezone.now()
    
    if filter_type == 'upcoming':
        meetings = meetings.filter(
            status__in=['scheduled', 'in_progress'],
            start_time__gte=now
        )
    elif filter_type == 'my':
        meetings = meetings.filter(
            Q(organizer=request.user) |
            Q(participants__employee=request.user)
        ).distinct()
    elif filter_type == 'past':
        meetings = meetings.filter(
            status='completed',
            end_time__lt=now
        )
    
    search_query = request.GET.get('search', '')
    if search_query:
        meetings = meetings.filter(
            Q(title__icontains=search_query) |
            Q(description__icontains=search_query)
        )
    
    meetings = meetings.order_by('-start_time')
    paginator = Paginator(meetings, 10)
    page = request.GET.get('page')
    meetings_page = paginator.get_page(page)
    
    context = {
        'meetings': meetings_page,
        'filter_type': filter_type,
        'search_query': search_query,
    }
    
    return render(request, 'meetings/meeting_list.html', context)


@login_required
def meeting_detail(request, pk):
    meeting = get_object_or_404(Meeting, pk=pk)
    participants = meeting.participants.select_related('employee').all()
    agendas = meeting.agendas.all()
    
    is_participant = participants.filter(employee=request.user).exists()
    is_organizer = meeting.organizer == request.user
    can_manage = is_organizer or request.user.is_staff
    
    participant_record = None
    if is_participant:
        participant_record = participants.filter(employee=request.user).first()
    
    context = {
        'meeting': meeting,
        'participants': participants,
        'agendas': agendas,
        'is_participant': is_participant,
        'is_organizer': is_organizer,
        'can_manage': can_manage,
        'participant_record': participant_record,
        'attendance_rate': meeting.get_attendance_rate(),
        'checked_in_count': meeting.get_checked_in_count(),
    }
    
    return render(request, 'meetings/meeting_detail.html', context)


@login_required
def meeting_create(request):
    if request.method == 'POST':
        form = MeetingForm(request.POST, user=request.user)
        if form.is_valid():
            meeting = form.save(commit=False)
            meeting.organizer = request.user
            meeting.status = 'draft'
            meeting.save()
            
            host_participant = MeetingParticipant(
                meeting=meeting,
                employee=request.user,
                participant_type='host',
                is_confirmed=True
            )
            host_participant.save()
            
            messages.success(request, f'会议 "{meeting.title}" 创建成功。')
            return redirect('meeting_detail', pk=meeting.pk)
    else:
        form = MeetingForm(user=request.user)
    
    context = {
        'form': form,
        'title': '创建会议',
    }
    
    return render(request, 'meetings/meeting_form.html', context)


@login_required
def meeting_edit(request, pk):
    meeting = get_object_or_404(Meeting, pk=pk)
    
    if meeting.organizer != request.user and not request.user.is_staff:
        messages.error(request, '您没有权限编辑此会议。')
        return redirect('meeting_detail', pk=pk)
    
    if meeting.status in ['in_progress', 'completed']:
        messages.error(request, '进行中或已结束的会议不可编辑。')
        return redirect('meeting_detail', pk=pk)
    
    if request.method == 'POST':
        form = MeetingForm(request.POST, user=request.user, instance=meeting)
        if form.is_valid():
            meeting = form.save()
            messages.success(request, f'会议 "{meeting.title}" 更新成功。')
            return redirect('meeting_detail', pk=meeting.pk)
    else:
        form = MeetingForm(user=request.user, instance=meeting)
    
    context = {
        'form': form,
        'title': '编辑会议',
        'meeting': meeting,
    }
    
    return render(request, 'meetings/meeting_form.html', context)


@login_required
def meeting_submit_for_approval(request, pk):
    meeting = get_object_or_404(Meeting, pk=pk)
    
    if meeting.organizer != request.user and not request.user.is_staff:
        messages.error(request, '您没有权限操作此会议。')
        return redirect('meeting_detail', pk=pk)
    
    if meeting.status != 'draft':
        messages.error(request, '只能提交草稿状态的会议。')
        return redirect('meeting_detail', pk=pk)
    
    if not meeting.room:
        messages.error(request, '请先选择会议室。')
        return redirect('meeting_detail', pk=pk)
    
    meeting.status = 'submitted'
    meeting.save()
    
    messages.success(request, f'会议 "{meeting.title}" 已提交审批。')
    
    send_notification(
        recipient=None,
        notification_type='meeting',
        title='新会议待审批',
        message=f'员工 {request.user.name} 申请召开会议：{meeting.title}，时间：{meeting.start_time.strftime("%Y-%m-%d %H:%M")}，请及时审批。',
        send_to_managers=True
    )
    
    return redirect('meeting_detail', pk=pk)


@login_required
def meeting_approve(request, pk):
    if not request.user.is_staff:
        messages.error(request, '您没有权限审批会议。')
        return redirect('meeting_list')
    
    meeting = get_object_or_404(Meeting, pk=pk)
    
    if meeting.status != 'submitted':
        messages.error(request, '只能审批待审批状态的会议。')
        return redirect('meeting_detail', pk=pk)
    
    if meeting.room and not meeting.room.is_available(meeting.start_time, meeting.end_time, meeting.id):
        messages.error(request, '所选会议室在该时间段已被占用，请重新选择时间或会议室。')
        return redirect('meeting_detail', pk=pk)
    
    meeting.status = 'scheduled'
    meeting.generate_qr_code()
    meeting.save()
    
    messages.success(request, f'会议 "{meeting.title}" 已审批通过并排期。')
    
    for participant in meeting.participants.all():
        send_notification(
            recipient=participant.employee,
            notification_type='meeting',
            title='会议邀请',
            message=f'您被邀请参加会议：{meeting.title}\n时间：{meeting.start_time.strftime("%Y-%m-%d %H:%M")} - {meeting.end_time.strftime("%H:%M")}\n地点：{meeting.room.name if meeting.room else "待定"}',
            send_email=True
        )
    
    return redirect('meeting_detail', pk=pk)


@login_required
def meeting_start(request, pk):
    meeting = get_object_or_404(Meeting, pk=pk)
    
    if meeting.organizer != request.user and not request.user.is_staff:
        messages.error(request, '您没有权限操作此会议。')
        return redirect('meeting_detail', pk=pk)
    
    if meeting.status != 'scheduled':
        messages.error(request, '只能开始已排期的会议。')
        return redirect('meeting_detail', pk=pk)
    
    meeting.status = 'in_progress'
    meeting.save()
    
    messages.success(request, f'会议 "{meeting.title}" 已开始。')
    return redirect('meeting_detail', pk=pk)


@login_required
def meeting_end(request, pk):
    meeting = get_object_or_404(Meeting, pk=pk)
    
    if meeting.organizer != request.user and not request.user.is_staff:
        messages.error(request, '您没有权限操作此会议。')
        return redirect('meeting_detail', pk=pk)
    
    if meeting.status != 'in_progress':
        messages.error(request, '只能结束进行中的会议。')
        return redirect('meeting_detail', pk=pk)
    
    meeting.status = 'completed'
    meeting.save()
    
    messages.success(request, f'会议 "{meeting.title}" 已结束。')
    return redirect('meeting_detail', pk=pk)


@login_required
def meeting_cancel(request, pk):
    meeting = get_object_or_404(Meeting, pk=pk)
    
    if meeting.organizer != request.user and not request.user.is_staff:
        messages.error(request, '您没有权限操作此会议。')
        return redirect('meeting_detail', pk=pk)
    
    if meeting.status in ['in_progress', 'completed']:
        messages.error(request, '进行中或已结束的会议不可取消。')
        return redirect('meeting_detail', pk=pk)
    
    meeting.status = 'cancelled'
    meeting.save()
    
    messages.success(request, f'会议 "{meeting.title}" 已取消。')
    
    for participant in meeting.participants.all():
        send_notification(
            recipient=participant.employee,
            notification_type='meeting',
            title='会议取消通知',
            message=f'会议 "{meeting.title}" 已取消。',
            send_email=True
        )
    
    return redirect('meeting_list')


@login_required
def meeting_add_participant(request, pk):
    meeting = get_object_or_404(Meeting, pk=pk)
    
    if meeting.organizer != request.user and not request.user.is_staff:
        messages.error(request, '您没有权限操作此会议。')
        return redirect('meeting_detail', pk=pk)
    
    if request.method == 'POST':
        employee_ids = request.POST.getlist('employees')
        
        from users_management.models import Employee
        
        for emp_id in employee_ids:
            try:
                employee = Employee.objects.get(pk=emp_id)
                participant, created = MeetingParticipant.objects.get_or_create(
                    meeting=meeting,
                    employee=employee,
                    defaults={'participant_type': 'attendee'}
                )
                if created:
                    send_notification(
                        recipient=employee,
                        notification_type='meeting',
                        title='会议邀请',
                        message=f'您被邀请参加会议：{meeting.title}\n时间：{meeting.start_time.strftime("%Y-%m-%d %H:%M")} - {meeting.end_time.strftime("%H:%M")}\n地点：{meeting.room.name if meeting.room else "待定"}',
                    )
            except Employee.DoesNotExist:
                continue
        
        messages.success(request, '参会人添加成功。')
    
    return redirect('meeting_detail', pk=pk)


@login_required
def meeting_remove_participant(request, meeting_pk, participant_pk):
    meeting = get_object_or_404(Meeting, pk=meeting_pk)
    participant = get_object_or_404(MeetingParticipant, pk=participant_pk, meeting=meeting)
    
    if meeting.organizer != request.user and not request.user.is_staff:
        messages.error(request, '您没有权限操作此会议。')
        return redirect('meeting_detail', pk=meeting_pk)
    
    employee_name = participant.employee.name
    participant.delete()
    
    messages.success(request, f'已移除参会人：{employee_name}')
    return redirect('meeting_detail', pk=meeting_pk)


@login_required
def meeting_confirm_attendance(request, pk):
    meeting = get_object_or_404(Meeting, pk=pk)
    
    try:
        participant = MeetingParticipant.objects.get(meeting=meeting, employee=request.user)
    except MeetingParticipant.DoesNotExist:
        messages.error(request, '您不是该会议的参会人。')
        return redirect('meeting_detail', pk=pk)
    
    if participant.is_confirmed:
        messages.warning(request, '您已确认参会。')
        return redirect('meeting_detail', pk=pk)
    
    participant.is_confirmed = True
    participant.confirmed_at = timezone.now()
    participant.save()
    
    messages.success(request, '已确认参会。')
    return redirect('meeting_detail', pk=pk)


@login_required
def meeting_check_in(request, pk):
    meeting = get_object_or_404(Meeting, pk=pk)
    
    try:
        participant = MeetingParticipant.objects.get(meeting=meeting, employee=request.user)
    except MeetingParticipant.DoesNotExist:
        messages.error(request, '您不是该会议的参会人。')
        return redirect('meeting_detail', pk=pk)
    
    if meeting.status != 'in_progress':
        messages.error(request, '会议尚未开始或已结束，无法签到。')
        return redirect('meeting_detail', pk=pk)
    
    if participant.check_in_time:
        messages.warning(request, '您已签到过了。')
        return redirect('meeting_detail', pk=pk)
    
    participant.check_in()
    
    CheckInRecord.objects.create(
        meeting=meeting,
        participant=participant,
        check_in_method='qr_code',
        ip_address=request.META.get('REMOTE_ADDR'),
        device_info=request.META.get('HTTP_USER_AGENT', '')[:200]
    )
    
    messages.success(request, f'签到成功！签到时间：{timezone.now().strftime("%Y-%m-%d %H:%M")}')
    return redirect('meeting_detail', pk=pk)


@login_required
def meeting_qr_check_in(request, token):
    try:
        meeting = Meeting.objects.get(qr_code_token=token)
    except Meeting.DoesNotExist:
        messages.error(request, '无效的签到码。')
        return redirect('meeting_list')
    
    try:
        participant = MeetingParticipant.objects.get(meeting=meeting, employee=request.user)
    except MeetingParticipant.DoesNotExist:
        messages.error(request, '您不是该会议的参会人。')
        return redirect('meeting_detail', pk=meeting.pk)
    
    if meeting.status != 'in_progress':
        messages.error(request, '会议尚未开始或已结束，无法签到。')
        return redirect('meeting_detail', pk=meeting.pk)
    
    if participant.check_in_time:
        messages.warning(request, '您已签到过了。')
        return redirect('meeting_detail', pk=meeting.pk)
    
    participant.check_in()
    
    CheckInRecord.objects.create(
        meeting=meeting,
        participant=participant,
        check_in_method='qr_code',
        ip_address=request.META.get('REMOTE_ADDR'),
        device_info=request.META.get('HTTP_USER_AGENT', '')[:200]
    )
    
    messages.success(request, f'签到成功！签到时间：{timezone.now().strftime("%Y-%m-%d %H:%M")}')
    return redirect('meeting_detail', pk=meeting.pk)


@login_required
def meeting_minutes_create(request, meeting_pk):
    meeting = get_object_or_404(Meeting, pk=meeting_pk)
    
    if meeting.organizer != request.user and not request.user.is_staff:
        messages.error(request, '您没有权限撰写此会议的纪要。')
        return redirect('meeting_detail', pk=meeting_pk)
    
    if meeting.status != 'completed':
        messages.error(request, '只能为已结束的会议撰写纪要。')
        return redirect('meeting_detail', pk=meeting_pk)
    
    existing_minutes = MeetingMinutes.objects.filter(meeting=meeting).first()
    if existing_minutes:
        messages.warning(request, '该会议已有纪要，请直接编辑。')
        return redirect('meeting_minutes_edit', meeting_pk=meeting_pk, minutes_pk=existing_minutes.pk)
    
    if request.method == 'POST':
        form = MeetingMinutesForm(request.POST, request.FILES)
        if form.is_valid():
            minutes = form.save(commit=False)
            minutes.meeting = meeting
            minutes.author = request.user
            minutes.save()
            messages.success(request, '会议纪要保存成功。')
            return redirect('meeting_detail', pk=meeting_pk)
    else:
        form = MeetingMinutesForm()
    
    context = {
        'form': form,
        'meeting': meeting,
        'title': '撰写会议纪要',
    }
    
    return render(request, 'meetings/minutes_form.html', context)


@login_required
def meeting_minutes_edit(request, meeting_pk, minutes_pk):
    meeting = get_object_or_404(Meeting, pk=meeting_pk)
    minutes = get_object_or_404(MeetingMinutes, pk=minutes_pk, meeting=meeting)
    
    if minutes.author != request.user and not request.user.is_staff:
        messages.error(request, '您没有权限编辑此会议纪要。')
        return redirect('meeting_detail', pk=meeting_pk)
    
    if minutes.is_archived:
        messages.error(request, '已归档的纪要不可编辑。')
        return redirect('meeting_detail', pk=meeting_pk)
    
    if request.method == 'POST':
        form = MeetingMinutesForm(request.POST, request.FILES, instance=minutes)
        if form.is_valid():
            minutes = form.save()
            messages.success(request, '会议纪要更新成功。')
            return redirect('meeting_detail', pk=meeting_pk)
    else:
        form = MeetingMinutesForm(instance=minutes)
    
    context = {
        'form': form,
        'meeting': meeting,
        'minutes': minutes,
        'title': '编辑会议纪要',
    }
    
    return render(request, 'meetings/minutes_form.html', context)


@login_required
def meeting_minutes_archive(request, meeting_pk, minutes_pk):
    meeting = get_object_or_404(Meeting, pk=meeting_pk)
    minutes = get_object_or_404(MeetingMinutes, pk=minutes_pk, meeting=meeting)
    
    if not request.user.is_staff:
        messages.error(request, '您没有权限归档会议纪要。')
        return redirect('meeting_detail', pk=meeting_pk)
    
    if minutes.is_archived:
        messages.warning(request, '该纪要已归档。')
        return redirect('meeting_detail', pk=meeting_pk)
    
    minutes.archive(request.user)
    messages.success(request, '会议纪要已归档。')
    return redirect('meeting_detail', pk=meeting_pk)
