from django.urls import path
from .views import *
from django.conf import settings
from django.conf.urls.static import static
from .live_stream_dashboard import *

urlpatterns=[
        path("live_stream", LiveStreamAPIView.as_view(), name="live_stream"),


]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)