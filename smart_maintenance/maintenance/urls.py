"""
URL configuration for smart_maintenance project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""

from django.urls import path
from .views import *
from .asset import *
from django.conf import settings
from django.conf.urls.static import static
from .taskboard import *
from .dropdown import *
from .report import *
from .master_control import *
from .asset_shift_incharge import *
from .user_url_access import *
from .tickets import *
from .account_settings import *
from .change_password import *
from .user_profile_image import *
from .reset_password import *
from .configuration import *
from .maitanence_dashboard import *
from .version import *
from .img_reference import *
from .user_activity_log import *
from .inventory import *
from .report_filter import *
from .asset_master_filter import *
from .taskboard_filter import *
from .inventory_filter import *
from maintenance.mobile_app.machine_task import *
from maintenance.mobile_app.task_by_user import *
from maintenance.mobile_app.all_user_logs import *
from maintenance.mobile_app.user_task_summary import *
from maintenance.mobile_app.inventory_app import *
from maintenance.mobile_app.profile_image import *
from maintenance.mobile_app.task_status import *
from maintenance.mobile_app.task_summary import *
from .maintenace_procedure import *
from .line_management import *
from maintenance.mobile_app.account_settings import*
from maintenance.mobile_app.version import *
from maintenance.company_details import *

urlpatterns = [
    path("newuser", UserListView.as_view(), name="new_user"),
    path("insertuser", UserCreateView.as_view(), name="inseruser"),
    path("otherdoc",OtherDocumentView.as_view(),name="fileview"),
    path("med_doc",MedDocView.as_view(),name="MedDocView"),
    path("getmodel", ModelMasterView.as_view(), name="assets-list"),
    path("uploadmodel", ModelMasterUploadView.as_view(), name="upload-model"),
    path("updatemodel", ModelMasterUploadView.as_view(), name="update-model"),
    path("tasks", TaskBoardView.as_view(), name="get-task"),
    path("tasks/<int:technician_id>",TasksByTechnician.as_view(),name="task_by_technician",),
    path("task_insert", TaskInsert.as_view(), name="task-insert"),
    path("usertype", userTypeDropDown.as_view(), name="user-type"),
    path("designation", DesignationByUserType.as_view(), name="designation"),
    path("getdesignation", designationDropDown.as_view(), name="getdesignation"),
    path("emptype", employmentDropDown.as_view(), name="emptype"),
    path("plant", plantDropDown.as_view(), name="plant"),
    path("plant_location", plantLocationDropDown.as_view(), name="plant_location"),
    path("line", lineDropDown.as_view(), name="line"),
    path("department", DepartmentGetView.as_view(), name="department"),
    path("gender", genderDropDown.as_view(), name="gender"),
    path("area", AreaDropDown.as_view(), name="area"),
    path("state", stateDropDown.as_view(), name="state"),
    path("technician", technicianDropDown.as_view(), name="technician"),
    path("reason", ReasonDropDown.as_view(), name="reason"),
    path("shifts", ShiftDropDown.as_view(), name="shift"),
    path("machine_user_report", CombinedReportView.as_view(), name="machine_user_report"),
    path("user_info", UserInfoDropDown.as_view(), name="user_info"),
    path("machine_info", MachineInfoDropDown.as_view(), name="machine_info"),
    path("commonmaster", CommonMasterView.as_view(), name="common_master"),
    path("filepath", FilePathView.as_view(), name="filepath"),
    path("asset_shift_incharge",MachineUserShiftView.as_view(),name="MachineUserShiftView",),
    path("asset_shift_insert", MachineShiftInsertView.as_view(), name="file_insert"),
    path("asset_shift_update",MachineShiftInsertView.as_view(),name="file_update",),
    path("ticket", RaiseTicketView.as_view(), name="ticketsraise"),
    path("starttask", StartTaskAPIView.as_view(), name="start_task"),
    path("reassign",ReassignRejectedTask.as_view(),name="reassign"),
    path("taskimage", TaskImageView.as_view(), name="TaskImageView"),
    #no change for the ApIResponse
    path("getotp", GetOtpView.as_view(), name="get-otp"),                 
    path("verifyotp", VerifyOtpView.as_view(), name="verify_otp"),
    path("updatepassword", UpdatePasswordView.as_view(), name="update-password"),
    ########
    path("linebyarea", lineByArea.as_view(), name="linebyarea"),
    path("userbyarea", UsersByAreaView.as_view(), name="userbyarea"),
    path("user_activity_log", userActivityLog.as_view(), name="user_activity_log"),
    path("version", MachinePDFVersionView.as_view(), name="MachinePDFVersionView"),
    path("pdf_file", FileView.as_view(), name="FileView"),
    path("planttype", PlantType.as_view(), name="planttype"),
    # key refernce page
    path("uploadimage", ImageUploadView.as_view(), name="upload-image"),
    path("imageview", ImageView.as_view(), name="imageview"),
    path("keys", GetKeys.as_view(), name="keys"),
    path("getfiles", GetFiles.as_view(), name="getfiles"),
    path("updatekey_status",UpdateKeyStatus.as_view(),name="updatekeystatus"),
    # maintanence dashboard
    path("summary", DashboardSummary.as_view(), name="summary"),
    # config
    path("department_conf", Department.as_view(), name="department"),
    path("designation_conf", Designation.as_view(), name="designation"),
    path("line_conf", Line.as_view(), name="line"),
    path("shift_conf", Shift.as_view(), name="shift"),
    path("plant_conf", Plant.as_view(), name="plant"),
    path("employment_conf", Employment.as_view(), name="employment"),
    path('fault',Fault.as_view(),name="fault"),
    path('area_config',Area.as_view(),name="area"),
    path("planttype_conf",Planttype.as_view(),name="planttype"),
    path("assetcategory_conf",AssetCategoryDropdownView.as_view(),name="Assetcategory"),
    
    
        # utility config 
     path("energysource",EnergysourceView.as_view(),name='energysource'),   

    #assembly config
    path("station_conf",Station.as_view(),name="station"),
    path("assembly_conf",Assembly.as_view(),name="assembly"),
    path("vehicle_type_conf",Vehicletype.as_view(),name="vehicletype"),
    

    
    # URLs for master tables insert and update
    path("department/", DepartmentView.as_view(), name="department"),
    path("designation/", DesignationView.as_view(), name="designation"),
    path("asset_category", AssetCategoryView.as_view(), name="asset_category"),
    path("employment/", EmploymentView.as_view(), name="employment"),
    path("gender/", GenderView.as_view(), name="gender"),
    path("line/", LineView.as_view(), name="line"),
    path("maintenance_type/", MaintenanceTypeView.as_view(), name="maintenance_type"),
    path("module/", ModuleMasterView.as_view(), name="module"),
    path("shift/", ShiftMasterView.as_view(), name="shift"),
    path("plant/", PlantMasterView.as_view(), name="plant"),
    path("baseurl/", BaseUrlMasterView.as_view(), name="baseurl"),
    path("userurl/", UserURLAccessView.as_view(), name="UserURLAccessView"),
    path("account_settings", AccountDetailView.as_view(), name="AccountDetailView"),
    path("change_password", ChangePasswordView.as_view(), name="change-password"),
    path('fault/',FaultView.as_view(),name="fault/"),
    path('planttype/',PlanttypeView.as_view(),name="planttype/"),
    path('area/',AreaView.as_view(),name="area/"),
    
    # utility master tables insert and update 
    path('upsert-energysource',EnergySource.as_view(),name="energysource/"),

    # URLs for Assemly master tables insert and update

    path('station/',StationView.as_view(),name="station/"),
    path('assembly/',AssemblyView.as_view(),name="assembly/"),
    path('vehicletype/',VehicleTypeView.as_view(),name="vehicletype/"),



    path("upload_profile_image",UserProfileImageUploadView.as_view(),name="upload_profile",),
    path("get_profile_image", UserProfileImage.as_view(), name="get_profile"),
    path("get_account_detail", AccountRetrieveView.as_view(), name="get_account_detail"),
    path("filter-user", FilterUserView.as_view(), name="FilterUserView"),
    path("get-task-assignat-desc",TaskDescAssign.as_view(),name="get-task-assignat-desc",),

    # inventory
    # path("inventory", InventoryView.as_view(), name="inventory"),
    path("inventory", InventoryAction.as_view(), name="inventoryaction"),
   
    # asset_master_filter
    path("machinebyline", LinebyMachine.as_view(), name="linebymachine"),
    path("machine-filter", MachineFilter.as_view(), name="machine-filter"),
    path("version_control_filter",VersionControlFilter.as_view(),name="version_filter"),
    # path("user_report", UserInfoView.as_view(), name="user_report"),
    # path("machine_report", MachineInfoView.as_view(), name="machine_report"),

    # filter_report
    path("report-filter", ReportFilterView.as_view(), name="reportfilter"),


    # Mobile Views or App
    path('task_by_user', UserTasksByAssignee.as_view(),name="task_by_user"),  
    path("task_by_breakdown", LoginUserTasksBreakdown.as_view(), name="task_by_breakdown"),
    path("all-user-activity-log", AllUserActivityLogApi.as_view(), name="all_user_activity_log"),
    path("inventory-app", InvView.as_view(), name="inventory_app"),
    path("task_by_filter", TaskBoardFilterView.as_view(), name="task_by_filter"),
    path("completed_pending_task_count", LoginUserTaskSummaryCounts.as_view(), name="completed_task_count"),
    path('machine_task', MachineTaskApi.as_view(),name="machine_task"),
    path('total_machine_count', TotalTaskCountView.as_view(),name="total_machine_count"),
    path('user-task-summary', UserTaskSummary.as_view(),name="user_task_summary"),
    path('profile_image', ProfileImageGetApi.as_view(),name="profile_image"),  ##### APi response finised
    path('approve_reject',ApprovedorReject.as_view(),name="approve_reject"),
    path('usertaskcomplete',UserComplete.as_view(),name="usertaskcomplete"),
    path('tasksummary',TaskSummary.as_view(),name="tasksummary"),
    path('machine_by_task',MachineTasksById.as_view(),name="machine_task"),
    path('inventory_filter',InventoryStatusAPI.as_view(),name="inventory_filter"),
    path('inventory_reorder_request',InventoryReorderRequestAPI.as_view(),name="inventory_reorder_request"),
    path("getuserdetails",GetUserDetails.as_view(),name="getuserdtails"),
    path("change_password",ChangePasswordView.as_view,name="change_password"),
    path("upload_profile",UserProfileImageUploadView.as_view(),name="upload_profile"),
    
    




    path('maintenance-dashboard', MaintenanceDashboard.as_view(), name="maintenance_dashboard"),
    path('blood-group', BloodGroupApi.as_view(), name="blood_group"),
    path('create-dummy-breakdowns/', create_dummy_breakdown_tasks),
    # path('plantlinelocation',PlantLineLocation.as_view(),name="plant_line_location"),
    path('tasktabledata',TaskDetails.as_view(),name="tasktabledata"),
    path('alluser',AllUser.as_view(),name="alluser"),
    path('inventoryfilter',InventoryFilter.as_view(),name="inventoryfilter"),
    path('inventorymac_line',InventoryMachine_Line.as_view(),name="inventorymac_line"),

    path("machines-list", MachineListView.as_view(), name="machine-list"),
    path("machines/procedures", MaintenanceProcedureView.as_view(), name="maintenance-procedures"),
    path("schedule_category_list", ScheduleCategoryListView.as_view(), name="schedule_category_list"),
    path("line_manage", Linemanageview.as_view(), name="line_manage"),
    path("assign_line",AssignlineView.as_view(),name="assignline"),
    path("shiftbyplant",Shiftbyplant.as_view(),name="Shiftbyplant"),
    path("areabyplant",AreabyPlant.as_view(),name="AreabyPlant"),
    path("get_machine_by_id", MachineDetailView.as_view(), name="machine-detail"),
    path("linebyuserarea",LineByUserAreaId.as_view(),name="linebyuserarea"),
    path("userbyline",UserbyLine.as_view(), name="userbyline"),
    path("machinebyarea",Machinebyarea.as_view(),name="machinebyarea"),
    path("asset-shift-filter",AssetShiftInchargeFilter.as_view(),name="asset-shift-filter"),
    path("line-filter",Linefilter.as_view(),name="line-filter"),
    path('asset-category', AssetCategoryDropdownView.as_view(), name="assetCategory"),
    path('user-by-plant', UserByPlant.as_view(), name='user-by-plant'),
    path('update-schedule', UpdateScheduleView.as_view(), name='update-schedule'),
    path('adjust-schedule', AdjustScheduleView.as_view(), name="adjust"),
    path('toggle-procedure-status', ToggleProcedureStatusView.as_view(),  name="ToggleProcedureStatusView"),
    path('app-version', AppVersionCheckView.as_view(),  name="app-version"),
    path("update-schedule-category", UpdateScheduleCategoryView.as_view(), name="update-schedule-category"),
    path("company_details", CompanyDetails.as_view(), name="maintenance.company_details"),
    path("currency",Currency.as_view(),name="currency"),
    path("module",Module.as_view(),name="module"),
    path("mttr_mtbf",MTTR_MTBF.as_view(),name="mttr_mtbf"),
    path("mttr_mtbf/",MTTRMTBFView.as_view(),name="mttr_mtbf/"),
    path('usersbyplant', UsersByPlantAPIView.as_view(), name='user-by-plant'),
    path('app-versions-desktop',AppVersionAPIView.as_view(), name='app-versions'),
    path("apk-file-path", DownloadAppVersionAPIView.as_view(), name="apk"),
    path("sub_assembly/",SubAssemblyView.as_view(),name="sub_assembly"),
    path("sub_assembly_conf",Subassembly.as_view(),name="sub_assembly_conf"),
    path("sub_assembly_station/",Subassemblystation.as_view(),name="sub_assembly_station/"),
    path("sub_assembly_station_conf",SubAssemblystation.as_view(),name="sub_assembly_station_conf"),
    path("station",StationDropdown.as_view(),name="station"),
    path("sub_assembly",SubassemblyDropdown.as_view(),name="sub_assembly"),
    path("vehicle_model_conf",VehicleModel.as_view(), name="vehicle_model_conf"),
    path("vehicle_model/",VehicleModelView.as_view(),name="vehicle_model/")



    

]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
