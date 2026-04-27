from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.views.generic import RedirectView

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', RedirectView.as_view(url='/dashboard/', permanent=False)),
    path('users/', include('users_management.urls')),
    path('meetings/', include('meeting_management.urls')),
    path('documents/', include('document_management.urls')),
    path('supplies/', include('office_supplies.urls')),
    path('vehicles/', include('vehicle_management.urls')),
    path('notifications/', include('notification_system.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
