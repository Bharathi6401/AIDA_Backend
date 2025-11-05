from django.urls import path
from django.conf import settings
from django.conf.urls.static import static
from .station_mapping  import *
from .dropdown import *


urlpatterns=[
        path("station-mapping", StationMappingAPIView.as_view(), name="station-map"),
        path("station_component_quantity_upsert",StationMappingUpdateAPIView.as_view(), name="component_quantity"),
        path('station_by_assembly', StationByAssemblyView.as_view(), name='station-by-assembly'),
]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)