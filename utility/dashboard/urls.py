from django.urls import path
from .utility_dashboard import *
from .single_line_reading import *
from .energy_dashboard import *
from .energy_dashboard import *
from .PowerQualityMonitoring import *


urlpatterns = [
    path('todays_consumption', TodaysConsumption.as_view(), name="todays_consumption"),
    path("single_line_reading", EnergyTreeAPIView.as_view(), name="single_line_reading"),
   

    path('monthly_consumption', MonthlyConsumption.as_view(), name="monthly_consumption"),
    path('shift-consumption', ShiftwiseConsumption.as_view(), name="monthly_consumption"),
    path('assetList', PowerQualityAPIView.as_view(), name="asset-list"),
    path('daily-consumption', DailyConsumptionAPIView.as_view(), name="daily-consumption"),
    path('daily-energy-table', DailyEnergyTableAPIView.as_view(), name="daily-energy-table"),
    path('shiftwise-energy-table', ShiftwiseEnergyTableAPIView.as_view(), name="shiftwise-energy-table"),
    
    
    
]








# from django.urls import path
# from .views import DataListView, InsertDataFromIoT

# urlpatterns = [
#     path('data', DataListView.as_view(), name='data-list'),
#     path('insert-iot-data', InsertDataFromIoT.as_view(), name='insert-iot-data'),
# ]