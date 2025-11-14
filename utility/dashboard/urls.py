from django.urls import path, include
from .energy_dashboard import *
from .single_line_reading import *
from .energy_dashboard import *
from .energy_dashboard import *
from .PowerQualityMonitoring import *
from .views import *
from .views import UtilityDashboardViewSet
from .Air_monitoring import *
from .Vision_Management import *
from .views import (
    UtilityDashboardViewSet,
    get_plant_dashboard_data,
    get_asset_latest_values,
    get_asset_devices_hierarchy,
    get_plants_list_view,
    get_companies_list_view,
    get_machine_details,
    get_live_data_stream,
    health,
    get_asset_device_parameter_map,
    get_plant_device_parameter_map,
    get_company_device_parameter_map
)
from .energy_usage import *
from .electricity_cost import *
from .alerts import *
from .alert_config import *
from .dropdown import *

# Create router and register viewsets
# router = DefaultRouter()
# router.register(r'utility-dashboard', UtilityDashboardViewSet, basename='utility-dashboard')

urlpatterns = [
    
    path("energy-monitoring",EnergyDashboardAPIView.as_view(), name="energy"),
    path("plantreading",PlantFullReadingView.as_view(),name="plantfullreading"),

    # ===== Power Quality Monitoring ========

    path("device_parameters", DeviceParametersAPIView.as_view(),name="device_parameters"),
    path('current-chart', CurrentDataView.as_view(), name='phase_consumption'),
    path('voltage-chart', VoltageDataView.as_view(), name='phase_consumption'),
    
    path("device_average_values", DeviceAverageCurrentVoltageAPIView.as_view(), name="device_average_values"),
    path("powerfactor",PowerFactor.as_view(),name="power_factor"),
    path("phase_wise_total", PhaseWiseTotalCurrentVoltageAPIView.as_view(), name="phase_wise_total"),
    path("kvah_history", KvahHistoryAPIView.as_view(), name="kvah_history"),
    

    #-- Merge Into Single Api For PowerQuality MonitoringDashboard- and Air Dashboard---------
   
    path("device_list", DeviceListAPIView.as_view(),name="device_list"),
    path("power_quality_dashboard", PowerQualityDashboardAPIView.as_view(), name="power_quality_dashboard"),
    path("total_phase_list", TotalPhaseListAPIView.as_view(), name="total_phase_list"),
    path("power_quality", NewPowerQualityDashboardAPIView.as_view(), name="power_quality"),
    
    # ===== Air Monitoring Dashboard ==========

    path("air_monitoring_dashboard", AirMonitoringDashboardAPIView.as_view(), name="air_monitoring_dashboard"),
    path("area_list", AreaListAPIView.as_view(), name="area_list"),
   
    # ==== Vision in IIOT =====================
    
    path("vision_management", VisionManagementAPIView.as_view(), name="vision_management"),

    # ===================================================== utility monitor =====================================================
    
    # Health check
    path('health/', health, name='utility-health'),
    
    # ===================================================== 
    # UTILITY MONITOR - New Schema Routes
    # Plant -> Machine -> Device -> Parameters -> Data flow
    # =====================================================
    # path('', include(router.urls)),
    
    # ViewSet routes (without DRF router)
    path('company-list', UtilityDashboardViewSet.as_view({'get': 'company_list'}), name='company-list'),
    path('plant-list', UtilityDashboardViewSet.as_view({'get': 'plant_list'}), name='plant-list'),
    path('dashboard-data', UtilityDashboardViewSet.as_view({'get': 'dashboard_data'}), name='dashboard-data'),
    path('plant-hierarchy', UtilityDashboardViewSet.as_view({'get': 'plant_hierarchy'}), name='plant-hierarchy'),
    path('machine_status_dashboard',PlantReadingSummaryAPIView.as_view(),name="machine_status_dashboard"),
    path("plant_wise_machine_status",PlantMachineStatusFilterAPIView.as_view(),name="plant_wise_machine_status"),
    
    # ===== PLANT LEVEL ENDPOINTS =======
    path('plants/list', get_plants_list_view, name='plants-list'),
    path('plants/dashboard-data', get_plant_dashboard_data, name='plant-dashboard-data'),

    path('utility-dashboard/enhanced-data', UtilityDashboardViewSet.as_view({'get': 'enhanced_dashboard_data'})),
    path('plants/enhanced-data', get_enhanced_plant_data),
    path('plants/energy-analysis', get_plant_energy_analysis),
    path('assets/performance-report', get_asset_performance_report),
    
    # ===== COMPANY LEVEL ENDPOINTS =====
    path('companies/list', get_companies_list_view, name='companies-list'),
    path('companies/device-parameter-map', get_company_device_parameter_map, name='company-device-parameter-map'),
    
    # ===== MACHINE LEVEL ENDPOINTS =====  
    path('machines/details', get_machine_details, name='machine-details'),
    
    # ====== ASSET LEVEL ENDPOINTS =====
    path('assets/latest-values', get_asset_latest_values, name='asset-latest-values'),
    path('assets/latest-values/', get_asset_latest_values),  # support trailing slash
    path('assets/devices-hierarchy', get_asset_devices_hierarchy, name='asset-devices-hierarchy'),
    path('assets/device-parameter-map', get_asset_device_parameter_map, name='asset-device-parameter-map'),
    
    # ====== LIVE DATA STREAMING ========
    path('live-data-stream', get_live_data_stream, name='live-data-stream'),
    path('plants/device-parameter-map', get_plant_device_parameter_map, name='plant-device-parameter-map'),

    # ======= Utility monitor ===========
    path('shift-by-plant', ShiftByPlant.as_view(), name='shift-by-plant'),
    path('plant', plantDropDown.as_view(), name='shift-by-plant'),
    path("air-monitoring", AirMonitoringAPIView.as_view(), name="air-monitoring"),

    # =======  Energy Usage ===========
    path("device_reading",DeviceReadings.as_view(),name="device_readings"),
    path("electricity-cost", EnergyCostView.as_view(), name="electricity_cost"),
    path("energy-summary", EnergySummaryView.as_view(), name="electricity_cost-plant"),
    # path("electricity-cost-product", EnergyCostByProductView.as_view(), name="electricity_cost-plant"),

    


    
    path("shift-based-alert-crud", ShiftBasedAlertApi.as_view(), name="shift-based-alert-crud"),
    path("get-shift-alert", GetShiftBasedAlertList.as_view(), name="get-shift-alert"),
    path("get-shift-incharge", GetShiftIncharges.as_view(), name="get-shift-incharge"),
    path("get-all-alerts", AlertsAPIView.as_view(), name="get-all-alerts"),
    path("get-alerts-machine", GetMachineData.as_view(), name="get-alerts-machine"),
  

    path("get-all-machine-with-devices", GetAllMachineWithDevicesDataAPI.as_view(), name="get-all-machine-with-devices"),
    path("alert_config",AlertConfigView.as_view(), name="alert_config"),
    path("machine_alert_config",GetAlertConfig.as_view(), name="machine_alert_config"),
    path("post-machine_alert_config",MachineBasedAlertConfigParameter.as_view(), name="post-machine_alert_config"),
    path("user-by-plant", UserByPlant.as_view(), name="userbyplant"),
    path("get-machine_alert_config-parameter",GetMachineAlertConfigParameters.as_view(), name="get-machine_alert_config-parameter"),
    path("get-machine_alert_config-parameter-test",GetTestMachineAlertConfigParameters.as_view(), name="get-machine_alert_config-parameter-test"),

    # path('alert-status-config', AlertStatusByConfigAPIView.as_view(), name='alert-status-config'),
    path('alert-status-config', AlertConfigForDevicesAPIView.as_view(), name='alert-status-config'),

]




