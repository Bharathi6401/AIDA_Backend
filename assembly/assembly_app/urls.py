from django.urls import path
from .views import *
from django.conf import settings
from django.conf.urls.static import static
from .live_stream_dashboard import *
from .report import *
from .components import *
from .dropdown import *
from .prod_dashoard import *
from .vehicle import *
from .vehicle_filter import *
from .station_mapping import *
from .instruction_sop import *
from .dropdown import *
from .assembly_process import *
from .user_station_management import *

urlpatterns = [
    path("live_stream", LiveStreamAPIView.as_view(), name="live_stream"),
    path("plant_list", plantDropDown.as_view(), name="plant_list"),
    path("report", StationCombinedReportView.as_view(), name="report"),
    path("component", Component.as_view(), name="component"),
    path(
        "vehicle_by_vehicletype",
        VehicleByVehicletype.as_view(),
        name="vehicle_by_vehicletype",
    ),
    path(
        "components_by_vehicle",
        VehicleComponentsAPIView.as_view(),
        name="components_by_vehicle",
    ),
    path(
        "main_shift_wise_production",
        MainAssemblyShiftWiseProductionAPIView.as_view(),
        name="production_dashboard",
    ),
    path(
        "sub_shift_wise_production",
        SubAssemblyShiftWiseProductionAPIView.as_view(),
        name="production_dashboard",
    ),
    path("main_target_actual", MainAssemblyProductionAPIView.as_view(), name="target"),
    path("sub_target_actual", SubAssemblyProductionAPIView.as_view(), name="target"),
    path("main_loss", MainAssemblyLossCountAPIView.as_view(), name="main_loss"),
    path("sub_loss", SubAssemblyLossCountAPIView.as_view(), name="loss"),
    path(
        "dashboard_card_data",
        PlantDashboardAPIView.as_view(),
        name="dashboard_card_data",
    ),
    path("get_vehicles", GetVehiclesView.as_view(), name="get_vehicles"),
    path("vehicle", Vehicle.as_view(), name="vehicle"),
    path("vehicle_type", Vehicletype.as_view(), name="vehicle_type"),
    path("vehicle_model", VehicleModel.as_view(), name="vehicle_model"),
    path(
        "vehicle_station_time",
        VehicleStationTimeAPIView.as_view(),
        name="vehicle_station_time",
    ),
    path("station", Station.as_view(), name="station"),
    # path("report_filter",AssemblyReportFilter.as_view(),name="report_filter"),
    path("vehicle_filter", VehicleFilter.as_view(), name="vehicle_filter"),
    path("stationby_assembly", StationByAssembly.as_view(), name="stationby_assembly"),
    path("vehicle_by_station", VehiclesByStation.as_view(), name="vehicle_by_station"),
    path("main_assembly", MainAssembly.as_view(), name="main_assembly"),
    path("vehicles", Vehicles.as_view(), name="vehicles"),
    path("component_upload", ComponentUpload.as_view(), name="component_upload"),
    path("component_filter", ComponentFilter.as_view(), name="component_filter"),
    # path("station-mapping", StationMappingAPIView.as_view(), name="station-map"),
    # path("station_component_quantity_upsert",StationMappingUpdateAPIView.as_view(), name="component_quantity"),
    path(
        "station_by_assembly",
        StationByAssemblyView.as_view(),
        name="station-by-assembly",
    ),
    path("station_setup", StationSetup.as_view(), name="station_setup"),
    # path('assembly_component_quantity_upsert', AssemblyMappingUpdateAPIView.as_view(), name='station_setup'),
    path("assembly_type", AssemblyType.as_view(), name="assembly_type"),
    path(
        "main-assembly",
        MainAssemblyHierarchyAPIView.as_view(),
        name="MainAssemblyHierarchyAPIView",
    ),
    path("sub-assembly", SubAssemblyListingAPI.as_view(), name="GetSubAssemblyView"),
    path(
        "main-assembly-update",
        MainAssemblyHierarchyUpdateAPI.as_view(),
        name="GetSubAssemblyView",
    ),
    path(
        "sub-assembly-update",
        SubAssemblyHierarchyUpdateAPI.as_view(),
        name="GetSubAssemblyView",
    ),
    path(
        "exist-sop-component",
        MainAssemblySOPEXistingAPI.as_view(),
        name="exist-sop-component",
    ),
    # path("main-assembly-sop",MainAssemblyWithStationsVehiclesComponentsAPI.as_view(),name="main-assembly-sop"),
    path(
        "operator-panel-initial-data",
        OperatorPanelDataAPI.as_view(),
        name="exist-sop-component",
    ),
    path(
        "mainassemblybyplant",
        MainAssemblyByPlantAPI.as_view(),
        name="exist-sop-component",
    ),
    path(
        "station-by-main-assembly",
        StationsByMainAssemblyAPI.as_view(),
        name="exist-sop-component",
    ),
    path(
        "vehicle-by-station", VehiclesByStationAPI.as_view(), name="exist-sop-component"
    ),
    path(
        "components-by-vehicle",
        VehicleComponentsAPI.as_view(),
        name="exist-sop-component",
    ),
    path(
        "subassemblies-by-station",
        SubAssembliesByStationAPI.as_view(),
        name="exist-sop-component",
    ),
    path(
        "subassembly-stations",
        SubAssemblyStationsAPI.as_view(),
        name="exist-sop-component",
    ),
    path(
        "subassembly-vehicles",
        SubAssembliesVehiclesAPI.as_view(),
        name="exist-sop-component",
    ),
    path(
        "subassembly-components",
        SubAssemblyVehicleComponentsAPI.as_view(),
        name="exist-sop-component",
    ),
    path("report_get", StationCombinedReportAll.as_view(), name="report_get"),
    path("assembly-process", AssemblyProcessAPI.as_view(), name="report_get"),
    # path('component-status',ComponentStatusAPI.as_view(), name='component-status'),
    path(
        "component-status-by-id",
        ComponentStatusByIDAPI.as_view(),
        name="component-status-by-id",
    ),
    path(
        "get-job-card-for-vehicle",
        GetJobCardForVehicleAPI.as_view(),
        name="component-status-by-id",
    ),
    path("assembly-losses", AssemblyLossAPI.as_view(), name="component-status-by-id"),
    path(
        "check-assembly-completion",
        CheckAssemblyCompletionAPI.as_view(),
        name="component-status-by-id",
    ),
    path(
        "get-station-jobcard-info",
        GetStationJobCardInfoAPI.as_view(),
        name="get-station-jobcard-info",
    ),
    path(
        "subassembly-by-plant",
        SubAssembliesByPlantAPI.as_view(),
        name="get-station-jobcard-info",
    ),
    # Main Assembly SOP Instructions
    path(
        "main-assembly-vehicle-component",
        MainAssemblyVehicleComponentsAPI.as_view(),
        name="main-assembly-vehicle-component",
    ),
    path(
        "add-sop-component",
        MainAssemblySOPCreateAPI.as_view(),
        name="add-sop-component",
    ),
    path(
        "update-sop-component",
        MainAssemblySOPUpdateAPI.as_view(),
        name="update-sop-component",
    ),
    path(
        "exist-sop-component",
        MainAssemblySOPEXistingAPI.as_view(),
        name="exist-sop-component",
    ),
    path("view-sop-file", SOPFileViewAPI.as_view(), name="view-sop-file"),
    path(
        "guide-main-sop-component",
        MainAssemblySOPGuideAPI.as_view(),
        name="guide-main-sop-component",
    ),
    # SUb ASSEmbly SOP Dropdown
    path(
        "sub-assembly-by-plant",
        PlantBasedSubAssemblyAPI.as_view(),
        name="sub-assembly-by-plant",
    ),
    path(
        "sub-assembly-station",
        SubAssemblySubStationAPI.as_view(),
        name="sub-assembly-station",
    ),
    path(
        "vehicle-by-sub-station",
        SubStationVehiclesAPI.as_view(),
        name="vehicle-by-sub-station",
    ),
    path(
        "vehicle-by-sub-assembly",
        SubAssemblyVehiclesAPI.as_view(),
        name="vehicle-by-sub-assembly",
    ),
    path(
        "vehicle-component-by-sub-assembly",
        SubAssemblyForVehicleComponentsAPI.as_view(),
        name="vehicle-component-by-sub-assembly",
    ),
    # Sub Assembly SOP INstructions
    path(
        "station-for-sub-assembly",
        StationForSubAssembliesAPI.as_view(),
        name="station-for-sub-assembly",
    ),
    path(
        "exist-sub-sop-component",
        SubAssemblySOPEXistingAPI.as_view(),
        name="exist-sub-sop-component",
    ),
    path(
        "add-sub-sop-component",
        SubAssemblySOPCreateAPI.as_view(),
        name="add-sub-sop-component",
    ),
    path(
        "update-sub-sop-component",
        SubAssemblySOPUpdateAPI.as_view(),
        name="update-sub-sop-component",
    ),
    path("view-sub-sop-file", SubSOPFileViewAPI.as_view(), name="view-sub-sop-file"),
    path(
        "sub-assembly-vehicle-component",
        SubAssemblyVehicleComponentsForSOPAPI.as_view(),
        name="sub-assembly-vehicle-component",
    ),
    path(
        "guide-sub-sop-component",
        SubAssemblySOPGuideAPI.as_view(),
        name="guide-sub-sop-component",
    ),
    path("report-map", ReportMap.as_view(), name="report-map"),
    path(
        "user-station-management",
        UserStationManagementAPI.as_view(),
        name="UserStationManagementAPI",
    ),
    path("station-dropdown", StationDropdownAPI.as_view(), name="StationDropdownAPI"),
    path(
        "user-station-upsert",
        UserStationAssignmentUpsertAPI.as_view(),
        name="StationDropdownAPI",
    ),
    path(
        "user-by-vehicle", UserVehiclesCombinedAPI.as_view(), name="StationDropdownAPI"
    ),
    path("polly-tts", PollyTTSView.as_view(), name="polly-tts"),
]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
