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
from .station_mapping  import *
from .instruction_sop  import *
from .dropdown import *
from .views import *

urlpatterns=[
        path("live_stream", LiveStreamAPIView.as_view(), name="live_stream"),    
        path("report", StationCombinedReportView.as_view(), name="report"),
        path("component",Component.as_view(), name="component"),
        path("vehicle_by_vehicletype",VehicleByVehicletype.as_view(), name="vehicle_by_vehicletype"),
        path("components_by_vehicle",VehicleComponentsAPIView.as_view(),name="components_by_vehicle"),
        path("prod_dashboard", ProductionDashboard.as_view(), name="production_dashboard"),
        path("get_vehicles", GetVehiclesView.as_view(), name="get_vehicles"),
        path("vehicle",Vehicle.as_view(),name="vehicle"),
        path("vehicle_type",Vehicletype.as_view(),name="vehicle_type"),
        path("vehicle_station_time",VehicleStationTimeAPIView.as_view(),name="vehicle_station_time"),
        path("station",Station.as_view(),name="station"),
        path("report_filter",AssemblyReportFilter.as_view(),name="report_filter"),
        path("vehicle_filter",VehicleFilter.as_view(),name="vehicle_filter"),
        path("stationby_assembly",StationByAssembly.as_view(),name="stationby_assembly"),
        path("vehicle_by_station",VehiclesByStation.as_view(),name="vehicle_by_station"),
        path("main_assembly",MainAssembly.as_view(),name="main_assembly"),
        path("vehicles",Vehicles.as_view(),name="vehicles"),
        path("component_upload",ComponentUpload.as_view(),name="component_upload"),
        path("component_filter",ComponentFilter.as_view(),name="component_filter"),


        # path("station-mapping", StationMappingAPIView.as_view(), name="station-map"),
        # path("station_component_quantity_upsert",StationMappingUpdateAPIView.as_view(), name="component_quantity"),
        path('station_by_assembly', StationByAssemblyView.as_view(), name='station-by-assembly'),
        path('station_setup', StationSetup.as_view(), name='station_setup'),
        # path('assembly_component_quantity_upsert', AssemblyMappingUpdateAPIView.as_view(), name='station_setup'),
        path("assembly_type",AssemblyType.as_view(),name="assembly_type"),
        path("main-assembly",MainAssemblyHierarchyAPIView.as_view(),name="MainAssemblyHierarchyAPIView"),
        path("sub-assembly",SubAssemblyListingAPI.as_view(),name="GetSubAssemblyView"),
        path("main-assembly-update",MainAssemblyHierarchyUpdateAPI.as_view(),name="GetSubAssemblyView"),
        path("sub-assembly-update",SubAssemblyHierarchyUpdateAPI.as_view(),name="GetSubAssemblyView"),

        path("main-assembly-by-plant",MainAssemblybyPlant.as_view(),name="main-assembly-by-plant"),
        path("main-assembly-mapping",MainAssemblyStationMappingAPI.as_view(),name="main-assembly-mapping"),
        path('operator-panel-initial-data', OperatorPanelDataAPI.as_view(), name='operator_panel_initial_data'),
        path('mainassemblybyplant', MainAssemblyByPlantAPI.as_view(), name='operator_panel_initial_data'),
        path('station-by-main-assembly', StationsByMainAssemblyAPI.as_view(), name='station-by-main-assembly'),
        path('vehicle-by-station', VehiclesByStationAPI.as_view(), name='vehicle-by-station'),
        path('components-by-vehicle', VehicleComponentsAPI.as_view(), name='vehicle-by-station'),
            # Sub Assembly APIs
        path('subassemblies-by-station', SubAssembliesByStationAPI.as_view(), name='sub_assemblies_by_station'),
        path('subassembly-stations', SubAssemblyStationsAPI.as_view(), name='sub_assembly_stations'),
        path('subassembly-vehicles', SubAssemblyVehiclesAPI.as_view(), name='sub_assembly_vehicles'),
        path('subassembly-components', SubAssemblyVehicleComponentsAPI.as_view(), name='sub_assembly_components'),
        
        # Unified API
        path('operator-panel-all-data', OperatorPanelAllDataAPI.as_view(), name='operator_panel_all_data'),
        path('component-by-station-mapping', StationComponentsPostAPIView.as_view(), name="StationComponentNamesView"),
        path('component-by-subassembly-station-mapping', SubAssemblyStationComponentsAPIView.as_view(), name="StationComponentNamesView"),
        
        
        
        


]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
