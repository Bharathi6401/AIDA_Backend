# urls.py

from django.urls import path, include
from .energy_dashboard import *
from .single_line_reading import *
from .energy_dashboard import *
from .energy_dashboard import *
from .PowerQualityMonitoring import *
from .views import *


urlpatterns = [
    path('todays_consumption', TodaysConsumption.as_view(), name="todays_consumption"),
    path("single_line_reading", EnergyTreeAPIView.as_view(), name="single_line_reading"),
   

    path('monthly_consumption', MonthlyConsumption.as_view(), name="monthly_consumption"),
    path('shift-consumption', ShiftwiseConsumption.as_view(), name="monthly_consumption"),
    path('daily-consumption', DailyConsumptionAPIView.as_view(), name="daily-consumption"),
    path('daily-energy-table', DailyEnergyTableAPIView.as_view(), name="daily-energy-table"),
    path('shiftwise-energy-table', ShiftwiseEnergyTableAPIView.as_view(), name="shiftwise-energy-table"),


    # ===================================================== Power Quality Monitoring =====================================

    path("assets_list", AssetListAPIView.as_view(),name="asset_list"),
    path("device_parameters", DeviceParametersAPIView.as_view(),name="device_parameters"),
    path('current-chart', CurrentDataView.as_view(), name='phase_consumption'),
    path('voltage-chart', VoltageDataView.as_view(), name='phase_consumption'),
    
    path("device_average_values", DeviceAverageCurrentVoltageAPIView.as_view(), name="device_average_values"),
    path("powerfactor",PowerFactor.as_view(),name="power_factor"),
    path("phase_wise_total", PhaseWiseTotalCurrentVoltageAPIView.as_view(), name="phase_wise_total"),
    path("kvah_history", KvahHistoryAPIView.as_view(), name="kvah_history"),
    


    #------ Merge Into Single Api For PowerQuality MonitoringDashboard-------------------------------------------
    
    path("power_quality_dashboard", PowerQualityDashboardAPIView.as_view(), name="power_quality_dashboard"),

    
    # ===================================================== utility monitor =================================================
    
    
    # ViewSet routes (includes company-list, plant-list, dashboard_data)

    
    # Additional standalone endpoints
    path('plants/<int:plant_id>/dashboard-data/', get_plant_dashboard_data, name='plant-dashboard-data'),
    path('assets/<int:asset_id>/latest-values/', get_asset_latest_values, name='asset-latest-values'),
    path('plants/list/', get_plants_list_view, name='plants-list'),
    path('companies/list/', get_companies_list_view, name='companies-list'),


    # ===================================================== utility monitor =====================================================

    
    
]





