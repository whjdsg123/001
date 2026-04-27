from django.urls import path
from . import views

app_name = 'document_management'

urlpatterns = [
    path('', views.document_list, name='document_list'),
    path('create/', views.document_create, name='document_create'),
    path('<int:pk>/', views.document_detail, name='document_detail'),
    path('<int:pk>/edit/', views.document_edit, name='document_edit'),
    path('<int:pk>/submit/', views.document_submit, name='document_submit'),
    path('<int:pk>/approve/', views.document_approve, name='document_approve'),
    path('<int:pk>/add-cc/', views.document_add_cc, name='document_add_cc'),
    path('<int:pk>/esign/', views.document_esign, name='document_esign'),
    path('<int:pk>/archive/', views.document_archive, name='document_archive'),
    
    path('cc/<int:pk>/mark-read/', views.document_cc_mark_read, name='cc_mark_read'),
    
    path('workflows/', views.workflow_list, name='workflow_list'),
]
