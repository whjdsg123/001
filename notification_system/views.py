from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import JsonResponse
from .models import (
    Notification, NotificationTemplate, TodoItem,
    NotificationLog, EscalationRecord
)
from .utils import (
    get_user_notifications, get_user_todos,
    send_notification, create_todo
)


@login_required
def notification_list(request):
    notifications = get_user_notifications(request.user, unread_only=False)

    filter_type = request.GET.get('filter', 'all')
    if filter_type == 'unread':
        notifications = notifications.filter(is_read=False)
    elif filter_type == 'read':
        notifications = notifications.filter(is_read=True)
    elif filter_type == 'urgent':
        notifications = notifications.filter(is_urgent=True)

    paginator = Paginator(notifications, 20)
    page = request.GET.get('page')
    notifications_page = paginator.get_page(page)

    unread_count = Notification.objects.filter(
        recipient=request.user,
        is_read=False
    ).count()

    context = {
        'notifications': notifications_page,
        'unread_count': unread_count,
        'filter_type': filter_type,
    }

    return render(request, 'notifications/notification_list.html', context)


@login_required
def notification_detail(request, pk):
    notification = get_object_or_404(Notification, pk=pk, recipient=request.user)

    if not notification.is_read:
        notification.mark_as_read()

    context = {
        'notification': notification,
    }

    return render(request, 'notifications/notification_detail.html', context)


@login_required
def notification_mark_read(request, pk):
    notification = get_object_or_404(Notification, pk=pk, recipient=request.user)

    if not notification.is_read:
        notification.mark_as_read()

    return redirect('notification_detail', pk=pk)


@login_required
def notification_mark_all_read(request):
    unread_notifications = Notification.objects.filter(
        recipient=request.user,
        is_read=False
    )

    count = unread_notifications.update(
        is_read=True,
        status='read',
        read_at=timezone.now()
    )

    messages.success(request, f'已将 {count} 条未读通知标记为已读')

    return redirect('notification_list')


@login_required
def todo_list(request):
    todos = get_user_todos(request.user, pending_only=False)

    filter_type = request.GET.get('filter', 'all')
    if filter_type == 'pending':
        todos = todos.filter(status='pending')
    elif filter_type == 'in_progress':
        todos = todos.filter(status='in_progress')
    elif filter_type == 'completed':
        todos = todos.filter(status='completed')
    elif filter_type == 'overdue':
        todos = todos.filter(status='overdue')

    paginator = Paginator(todos, 20)
    page = request.GET.get('page')
    todos_page = paginator.get_page(page)

    pending_count = TodoItem.objects.filter(
        assignee=request.user,
        status__in=['pending', 'in_progress']
    ).count()

    context = {
        'todos': todos_page,
        'pending_count': pending_count,
        'filter_type': filter_type,
    }

    return render(request, 'notifications/todo_list.html', context)


@login_required
def todo_detail(request, pk):
    todo = get_object_or_404(TodoItem, pk=pk, assignee=request.user)

    context = {
        'todo': todo,
    }

    return render(request, 'notifications/todo_detail.html', context)


@login_required
def todo_complete(request, pk):
    todo = get_object_or_404(TodoItem, pk=pk, assignee=request.user)

    if todo.status in ['completed', 'cancelled']:
        messages.warning(request, '此待办已完成或已取消')
        return redirect('todo_detail', pk=pk)

    todo.complete()
    messages.success(request, '待办已标记为完成')

    return redirect('todo_detail', pk=pk)


@login_required
def todo_cancel(request, pk):
    todo = get_object_or_404(TodoItem, pk=pk, assignee=request.user)

    if todo.status in ['completed', 'cancelled']:
        messages.warning(request, '此待办已完成或已取消')
        return redirect('todo_detail', pk=pk)

    todo.cancel()
    messages.success(request, '待办已取消')

    return redirect('todo_detail', pk=pk)


@login_required
def dashboard(request):
    unread_notifications = get_user_notifications(request.user, unread_only=True, limit=10)
    pending_todos = get_user_todos(request.user, pending_only=True, limit=10)

    unread_count = Notification.objects.filter(
        recipient=request.user,
        is_read=False
    ).count()

    pending_count = TodoItem.objects.filter(
        assignee=request.user,
        status__in=['pending', 'in_progress']
    ).count()

    urgent_count = Notification.objects.filter(
        recipient=request.user,
        is_read=False,
        is_urgent=True
    ).count()

    overdue_count = TodoItem.objects.filter(
        assignee=request.user,
        status='overdue'
    ).count()

    context = {
        'unread_notifications': unread_notifications,
        'pending_todos': pending_todos,
        'unread_count': unread_count,
        'pending_count': pending_count,
        'urgent_count': urgent_count,
        'overdue_count': overdue_count,
    }

    return render(request, 'notifications/dashboard.html', context)


@login_required
def notification_log_list(request):
    if not request.user.is_staff:
        messages.error(request, '您没有权限查看通知日志')
        return redirect('dashboard')

    logs = NotificationLog.objects.all().order_by('-created_at')

    paginator = Paginator(logs, 50)
    page = request.GET.get('page')
    logs_page = paginator.get_page(page)

    context = {
        'logs': logs_page,
    }

    return render(request, 'notifications/notification_log_list.html', context)


@login_required
def escalation_list(request):
    if not request.user.is_staff:
        messages.error(request, '您没有权限查看督办记录')
        return redirect('dashboard')

    escalations = EscalationRecord.objects.all().order_by('-escalation_date')

    status_filter = request.GET.get('status', '')
    if status_filter == 'pending':
        escalations = escalations.filter(is_resolved=False)
    elif status_filter == 'resolved':
        escalations = escalations.filter(is_resolved=True)

    paginator = Paginator(escalations, 20)
    page = request.GET.get('page')
    escalations_page = paginator.get_page(page)

    context = {
        'escalations': escalations_page,
        'status_filter': status_filter,
    }

    return render(request, 'notifications/escalation_list.html', context)


@login_required
def get_unread_count_ajax(request):
    if not request.user.is_authenticated:
        return JsonResponse({'error': '未登录'}, status=401)

    unread_count = Notification.objects.filter(
        recipient=request.user,
        is_read=False
    ).count()

    pending_count = TodoItem.objects.filter(
        assignee=request.user,
        status__in=['pending', 'in_progress']
    ).count()

    return JsonResponse({
        'unread_count': unread_count,
        'pending_count': pending_count
    })


@login_required
def template_list(request):
    if not request.user.is_staff:
        messages.error(request, '您没有权限查看通知模板')
        return redirect('dashboard')

    templates = NotificationTemplate.objects.all().order_by('template_type', 'channel')

    context = {
        'templates': templates,
    }

    return render(request, 'notifications/template_list.html', context)
