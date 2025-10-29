from django.urls import path
from django.conf import settings
from django.conf.urls.static import static
from .station_mapping  import *


urlpatterns=[
        path("station-mapping", StationMappingAPIView.as_view(), name="station-map"),

]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)