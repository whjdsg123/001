from django.urls import path
from . import views

app_name = 'office_supplies'

urlpatterns = [
    path('supplies/', views.supply_list, name='supply_list'),
    path('supplies/<int:pk>/', views.supply_detail, name='supply_detail'),
    path('supplies/<int:pk>/stock-adjust/', views.supply_stock_adjust, name='supply_stock_adjust'),
    
    path('requests/', views.request_list, name='request_list'),
    path('requests/create/', views.request_create, name='request_create'),
    path('requests/<int:pk>/', views.request_detail, name='request_detail'),
    path('requests/<int:pk>/edit/', views.request_edit, name='request_edit'),
    path('requests/<int:pk>/submit/', views.request_submit, name='request_submit'),
    path('requests/<int:pk>/approve/', views.request_approve, name='request_approve'),
    path('requests/<int:pk>/fulfill/', views.request_fulfill, name='request_fulfill'),
    
    path('purchase-reminders/', views.purchase_reminder_list, name='purchase_reminder_list'),
    path('purchase-reminders/<int:pk>/resolve/', views.purchase_reminder_resolve, name='purchase_reminder_resolve'),
    
    path('budget-overview/', views.budget_overview, name='budget_overview'),
]
