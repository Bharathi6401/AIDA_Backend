# urls.py

from django.urls import path, include
from .energy_dashboard import *
from .single_line_reading import *
from .energy_dashboard import *
from .energy_dashboard import *
from .PowerQualityMonitoring import *
from .views import *


from .views import UtilityDashboardViewSet



from rest_framework.routers import DefaultRouter
from .views import (
    UtilityDashboardViewSet,
    get_plant_dashboard_data,
    get_asset_latest_values,
    get_plants_list_view,
    get_companies_list_view,
)

# Create router and register viewsets
router = DefaultRouter()
router.register(r'utility-dashboard', UtilityDashboardViewSet, basename='utility-dashboard')


urlpatterns = [
    path("energy-monitoring",EnergyDashboardAPIView.as_view(), name="energy"),
    path("single_line_reading/<int:plant_id>",EnergyTreeAPIView.as_view(),name="single_line_reading"),


    # ===================================================== Power Quality Monitoring =====================================

    path("device_parameters", DeviceParametersAPIView.as_view(),name="device_parameters"),
    path('current-chart', CurrentDataView.as_view(), name='phase_consumption'),
    path('voltage-chart', VoltageDataView.as_view(), name='phase_consumption'),
    
    path("device_average_values", DeviceAverageCurrentVoltageAPIView.as_view(), name="device_average_values"),
    path("powerfactor",PowerFactor.as_view(),name="power_factor"),
    path("phase_wise_total", PhaseWiseTotalCurrentVoltageAPIView.as_view(), name="phase_wise_total"),
    path("kvah_history", KvahHistoryAPIView.as_view(), name="kvah_history"),
    


    #------ Merge Into Single Api For PowerQuality MonitoringDashboard-------------------------------------------
   
    path("device_list", DeviceListAPIView.as_view(),name="device_list"),
    path("power_quality_dashboard", PowerQualityDashboardAPIView.as_view(), name="power_quality_dashboard"),
    path("total_phase_list", TotalPhaseListAPIView.as_view(), name="total_phase_list"),

    


    # ===================================================== utility monitor =====================================================


    # ViewSet routes (includes company-list, plant-list, dashboard_data)
    path('', include(router.urls)),

    # Additional standalone endpoints
    path('plants/<int:plant_id>/dashboard-data/', get_plant_dashboard_data, name='plant-dashboard-data'),
    path('assets/<int:asset_id>/latest-values/', get_asset_latest_values, name='asset-latest-values'),
    path('plants/list/', get_plants_list_view, name='plants-list'),
    path('companies/list/', get_companies_list_view, name='companies-list'),


    # ===================================================== utility monitor =====================================================
    
    path('shift-by-plant', ShiftByPlant.as_view(), name='shift-by-plant'),
    path('plant', plantDropDown.as_view(), name='shift-by-plant'),
    
    
    
]





