from django.urls import path
from .utility_dashboard import *


urlpatterns = [
    path('todays_consumption', TodaysConsumption.as_view(), name="todays_consumption"),
]








# from django.urls import path
# from .views import DataListView, InsertDataFromIoT

# urlpatterns = [
#     path('data', DataListView.as_view(), name='data-list'),
#     path('insert-iot-data', InsertDataFromIoT.as_view(), name='insert-iot-data'),
# ]