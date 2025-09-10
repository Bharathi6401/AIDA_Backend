# urls.py

from django.urls import path, include
from .energy_dashboard import *
from .single_line_reading import *
from .energy_dashboard import *
from .energy_dashboard import *
from .PowerQualityMonitoring import *
from .views import *
from .power_quality_filter import *

urlpatterns = [
    path('todays_consumption', TodaysConsumption.as_view(), name="todays_consumption"),
    path("single_line_reading", EnergyTreeAPIView.as_view(), name="single_line_reading"),
   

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
    path('current-chart', CurrentDataView.as_view(), name='phase_consumption'),
    path('voltage-chart', VoltageDataView.as_view(), name='phase_consumption'),
    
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


    # ===================================================== utility monitor =====================================================

 
    #filters
    # path("power_quality_filter",AssetReadingsAPIView.as_view(),name='power_quality_filter'),
    
    
]








# from django.urls import path
# from . import views

# urlpatterns = [
#     # Dashboard (ViewSet actions exposed as simple paths)
#     path('utility-dashboard/', views.UtilityDashboardViewSet.as_view({'get': 'list'}), name='utility-dashboard'),
#     path('utility-dashboard/dashboard_data/', views.UtilityDashboardViewSet.as_view({'get': 'dashboard_data'}), name='utility-dashboard-data'),

#     # Individual plant dashboard data
#     path('plants/<int:plant_id>/dashboard-data/', views.get_plant_dashboard_data, name='plant-dashboard-data'),

#     # Asset latest values
#     path('assets/<int:asset_id>/latest-values/', views.get_asset_latest_values, name='asset-latest-values'),

#     # Lists for dropdowns
#     path('plants/list/', views.get_plants_list, name='plants-list'),
#     path('companies/list/', views.get_companies_list, name='companies-list'),

#     # Additional utility endpoints
#     path('plants/<int:plant_id>/energy-summary/', views.get_plant_energy_summary, name='plant-energy-summary'),
#     path('plants/<int:plant_id>/compressors/', views.get_plant_compressors, name='plant-compressors'),
#     path('plants/<int:plant_id>/diesel-system/', views.get_plant_diesel_system, name='plant-diesel-system'),

#     # Health check
#     path('health/', views.health_check, name='health-check'),
# ]

# """
# API Endpoints Documentation:

# 1. Main Dashboard Data (ViewSet):
#    - GET /api/utility-dashboard/dashboard_data/ - All plants across all companies
#    - GET /api/utility-dashboard/dashboard_data/?company_id=1 - All plants under company
#    - GET /api/utility-dashboard/dashboard_data/?plant_id=1 - Single plant data

# 2. Individual Plant Data:
#    - GET /api/plants/{plant_id}/dashboard-data/ - Complete dashboard for one plant

# 3. Asset Information:
#    - GET /api/assets/{asset_id}/latest-values/ - Latest parameter values for asset

# 4. Dropdown Lists:
#    - GET /api/plants/list/ - All plants for selection
#    - GET /api/companies/list/ - All companies for selection

# 5. Specific Plant Sections:
#    - GET /api/plants/{plant_id}/energy-summary/ - Energy consumption summary
#    - GET /api/plants/{plant_id}/compressors/ - Compressors and dryers data
#    - GET /api/plants/{plant_id}/diesel-system/ - Diesel system information

# 6. System Health:
#    - GET /api/utility-dashboard/health/ - Service health check
# """












# from django.urls import path



# urlpatterns = [

# ]










# # from django.urls import path
# # from .views import DataListView, InsertDataFromIoT

# # urlpatterns = [
# #     path('data', DataListView.as_view(), name='data-list'),
# #     path('insert-iot-data', InsertDataFromIoT.as_view(), name='insert-iot-data'),
# # ]