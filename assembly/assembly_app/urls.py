from django.urls import path
from .views import *
from django.conf import settings
from django.conf.urls.static import static
from .report import *

urlpatterns=[
        path("health/", HealthCheck.as_view(), name="health-check"),
        path("report", StationCombinedReportView.as_view(), name="report"),




]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)