from django.urls import path
from . import views

app_name = 'meeting_management'

urlpatterns = [
    path('rooms/', views.meeting_room_list, name='room_list'),
    path('rooms/<int:pk>/', views.meeting_room_detail, name='room_detail'),
    
    path('topics/', views.meeting_topic_list, name='topic_list'),
    path('topics/<int:pk>/', views.meeting_topic_detail, name='topic_detail'),
    path('topics/create/', views.meeting_topic_create, name='topic_create'),
    path('topics/<int:pk>/submit/', views.meeting_topic_submit, name='topic_submit'),
    path('topics/<int:pk>/approve/', views.meeting_topic_approve, name='topic_approve'),
    path('topics/<int:pk>/reject/', views.meeting_topic_reject, name='topic_reject'),
    
    path('', views.meeting_list, name='meeting_list'),
    path('create/', views.meeting_create, name='meeting_create'),
    path('<int:pk>/', views.meeting_detail, name='meeting_detail'),
    path('<int:pk>/edit/', views.meeting_edit, name='meeting_edit'),
    path('<int:pk>/submit/', views.meeting_submit_for_approval, name='meeting_submit'),
    path('<int:pk>/approve/', views.meeting_approve, name='meeting_approve'),
    path('<int:pk>/start/', views.meeting_start, name='meeting_start'),
    path('<int:pk>/end/', views.meeting_end, name='meeting_end'),
    path('<int:pk>/cancel/', views.meeting_cancel, name='meeting_cancel'),
    
    path('<int:pk>/participants/add/', views.meeting_add_participant, name='meeting_add_participant'),
    path('<int:meeting_pk>/participants/<int:participant_pk>/remove/', views.meeting_remove_participant, name='meeting_remove_participant'),
    
    path('<int:pk>/confirm/', views.meeting_confirm_attendance, name='meeting_confirm'),
    path('<int:pk>/checkin/', views.meeting_check_in, name='meeting_checkin'),
    path('checkin/<str:token>/', views.meeting_qr_check_in, name='meeting_qr_checkin'),
    
    path('<int:meeting_pk>/minutes/create/', views.meeting_minutes_create, name='minutes_create'),
    path('<int:meeting_pk>/minutes/<int:minutes_pk>/edit/', views.meeting_minutes_edit, name='minutes_edit'),
    path('<int:meeting_pk>/minutes/<int:minutes_pk>/archive/', views.meeting_minutes_archive, name='minutes_archive'),
]
