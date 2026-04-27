from django.urls import path
from . import views

app_name = 'vehicle_management'

urlpatterns = [
    path('vehicles/', views.vehicle_list, name='vehicle_list'),
    path('vehicles/<int:pk>/', views.vehicle_detail, name='vehicle_detail'),
    
    path('reservations/', views.reservation_list, name='reservation_list'),
    path('reservations/create/', views.reservation_create, name='reservation_create'),
    path('reservations/<int:pk>/', views.reservation_detail, name='reservation_detail'),
    path('reservations/<int:pk>/edit/', views.reservation_edit, name='reservation_edit'),
    path('reservations/<int:pk>/submit/', views.reservation_submit, name='reservation_submit'),
    path('reservations/<int:pk>/approve/', views.reservation_approve, name='reservation_approve'),
    path('reservations/<int:pk>/cancel/', views.reservation_cancel, name='reservation_cancel'),
    
    path('reservations/<int:pk>/check-in/', views.vehicle_check_in, name='vehicle_check_in'),
    path('reservations/<int:pk>/check-out/', views.vehicle_check_out, name='vehicle_check_out'),
    path('reservations/<int:pk>/feedback/', views.vehicle_feedback, name='vehicle_feedback'),
    
    path('drivers/', views.driver_list, name='driver_list'),
    path('maintenances/', views.maintenance_list, name='maintenance_list'),
]
