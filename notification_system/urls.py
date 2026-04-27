from django.urls import path
from . import views

app_name = 'notification_system'

urlpatterns = [
    path('dashboard/', views.dashboard, name='dashboard'),
    
    path('notifications/', views.notification_list, name='notification_list'),
    path('notifications/<int:pk>/', views.notification_detail, name='notification_detail'),
    path('notifications/<int:pk>/mark-read/', views.notification_mark_read, name='notification_mark_read'),
    path('notifications/mark-all-read/', views.notification_mark_all_read, name='notification_mark_all_read'),
    path('notifications/unread-count/', views.get_unread_count_ajax, name='get_unread_count_ajax'),
    
    path('todos/', views.todo_list, name='todo_list'),
    path('todos/<int:pk>/', views.todo_detail, name='todo_detail'),
    path('todos/<int:pk>/complete/', views.todo_complete, name='todo_complete'),
    path('todos/<int:pk>/cancel/', views.todo_cancel, name='todo_cancel'),
    
    path('logs/', views.notification_log_list, name='notification_log_list'),
    path('escalations/', views.escalation_list, name='escalation_list'),
    path('templates/', views.template_list, name='template_list'),
]
