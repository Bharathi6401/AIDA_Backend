from django.urls import path
from .views import *
from django.conf import settings
from django.conf.urls.static import static
from .report import *
from .components import *
from .dropdown import *

urlpatterns=[
        path("report", StationCombinedReportView.as_view(), name="report"),
        path("component",Component.as_view(), name="component"),
        path("vehicle_by_vehicletype",VehicleByVehicletype.as_view(), name="vehicle_by_vehicletype"),




]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)