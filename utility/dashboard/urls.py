from django.urls import path
from .energy_dashboard import *
from .single_line_reading import *
from .energy_dashboard import *
from .energy_dashboard import *
from .PowerQualityMonitoring import *
from .views import *
from .power_quality_filter import *

urlpatterns = [
    path('todays_consumption', TodaysConsumption.as_view(), name="todays_consumption"),
   path("single_line_reading/<int:plant_id>/", EnergyTreeAPIView.as_view(), name="single_line_reading"),
   

    path('monthly_consumption', MonthlyConsumption.as_view(), name="monthly_consumption"),
    path('shift-consumption', ShiftwiseConsumption.as_view(), name="monthly_consumption"),
    path('daily-consumption', DailyConsumptionAPIView.as_view(), name="daily-consumption"),
    path('daily-energy-table', DailyEnergyTableAPIView.as_view(), name="daily-energy-table"),
    path('shiftwise-energy-table', ShiftwiseEnergyTableAPIView.as_view(), name="shiftwise-energy-table"),


    # ===================================================== Power Quality Monitoring =====================================================

    # path('assetList', PowerQualityAPIView.as_view(), name="asset-list"),

    # path("asset_latest_readings", LatestReadingsAPIView.as_view(),name="latest_readings"),
    # path("asset_averages", AverageValuesAPIView.as_view(),name="averages"),
    # path("asset_phase_breakdown", PhaseBreakdownAPIView.as_view(),name="phase_breakdown"),
    # path("asset_trends", TrendsAPIView.as_view(),name="trends"),
    # path("device_average_values", DeviceAverageValuesAPIView.as_view(), name="device_average_values"),



    path("assets_list", AssetListAPIView.as_view(),name="asset_list"),
    path("device_parameters", DeviceParametersAPIView.as_view(),name="device_parameters"),
    path("device_average_values", DeviceAverageCurrentVoltageAPIView.as_view(), name="device_average_values"),
    path("Phase_Wise_Total", PhaseWiseTotalCurrentVoltageAPIView.as_view(), name="Phase_Wise_Total"),
    path("powerfactor",PowerFactor.as_view(),name="power_factor"),
    path("phase_wise_total", PhaseWiseTotalCurrentVoltageAPIView.as_view(), name="phase_wise_total"),
    path("kvah_history", KvahHistoryAPIView.as_view(), name="kvah_history"),

    
    # ===================================================== utility monitor =====================================================
    
    
    # ViewSet routes (includes company-list, plant-list, dashboard_data)

    
    
    # Additional standalone endpoints
    path('plants/<int:plant_id>/dashboard-data/', get_plant_dashboard_data, name='plant-dashboard-data'),
    path('assets/<int:asset_id>/latest-values/', get_asset_latest_values, name='asset-latest-values'),
    path('plants/list/', get_plants_list_view, name='plants-list'),
    path('companies/list/', get_companies_list_view, name='companies-list'),

    #filters
    # path("power_quality_filter",AssetReadingsAPIView.as_view(),name='power_quality_filter'),
    
    
]








# from django.urls import path
# from .views import DataListView, InsertDataFromIoT

# urlpatterns = [
#     path('data', DataListView.as_view(), name='data-list'),
#     path('insert-iot-data', InsertDataFromIoT.as_view(), name='insert-iot-data'),
# ]