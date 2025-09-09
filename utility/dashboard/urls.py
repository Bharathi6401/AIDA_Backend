from django.urls import path
from .utility_dashboard import *
from .single_line_reading import *


urlpatterns = [
    path('todays_consumption', TodaysConsumption.as_view(), name="todays_consumption"),
    path("single_line_reading", EnergyTreeAPIView.as_view(), name="single_line_reading"),
   

]








# from django.urls import path
# from .views import DataListView, InsertDataFromIoT

# urlpatterns = [
#     path('data', DataListView.as_view(), name='data-list'),
#     path('insert-iot-data', InsertDataFromIoT.as_view(), name='insert-iot-data'),
# ]