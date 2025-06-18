"""
URL configuration for dashboard_service project.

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
from . import views
from .views import UserListView, UserCreateView
from .asset import *
from django.conf import settings
from django.conf.urls.static import static
from .taskboard import *
from .dropdown import *
from .report import *
from .department import  *
from.master_control import*
from .asset_shift_incharge import *

urlpatterns = [
    path("newuser", UserListView.as_view(), name="new_user"),
    path("insertuser", UserCreateView.as_view()),
    path("updateuser/<int:pk>", UserCreateView.as_view()),
    path("getmodel", ModelMasterView.as_view(), name="assets-list"),
    path("uploadmodel", ModelMasterUploadView.as_view(), name="upload-model"),
    path("updatemodel", ModelMasterUploadView.as_view(), name="update-model"),
    path("tasks", TaskBoardView.as_view(), name="get-task"),
    path("usertype", userTypeDropDown.as_view(), name="user-type"),
    path("designation", DesignationByUserType.as_view(), name="designation"),
    path("emptype", employmentDropDown.as_view(), name="employment"),
    path("plant", plantDropDown.as_view(), name="plant"),
    path("plant_location", plantLocationDropDown.as_view(), name="plant_location"),
    path("line", lineDropDown.as_view(), name="line"),
    path("gender", genderDropDown.as_view(), name="gender"),
    path("state", stateDropDown.as_view(), name="state"),
    path("technician", technicianDropDown.as_view(), name="technician"),
    path("user_report", UserInfoView.as_view(), name="user_report"),
    path("machine_report", MachineInfoView.as_view(), name="machine_report"),
    path("user_info", UserInfoDropDown.as_view(), name="user_info"),
    path("machine_info", MachineInfoDropDown.as_view(), name="machine_info"),
    path("reason", ReasonDropDown.as_view(), name="reason"),
    path("technician", technicianDropDown.as_view(), name="technician"),
    path("task_insert", TaskInsert.as_view(), name="task-insert"),
    path("user_report", UserInfoView.as_view(), name="user_report"),
    path("machine_report", MachineInfoView.as_view(), name="machine_report"),
    path("shifts", ShiftDropDown.as_view(), name="shift"),
    path(
        "tasks/<int:technician_id",
        TasksByTechnician.as_view(),
        name="task_by_technician",
    ),
    # path('task_description', TaskDescription.as_view(), name="task-des"),
    path("filepath", FilePathView.as_view(), name="filepath"),
    path(
        "asset_shift_incharge",
        MachineUserShiftView.as_view(),
        name="MachineUserShiftView",
    ),

    path('newuser', UserListView.as_view(), name='new_user'),
    path('insertuser', UserCreateView.as_view()),
    path('updateuser/<int:pk>', UserCreateView.as_view()),
    path('getmodel', ModelMasterView.as_view(), name='assets-list'),
    path('uploadmodel',ModelMasterUploadView.as_view(), name='upload-model' ),
    path('updatemodel', ModelMasterUploadView.as_view(), name='update-model'),
    path('tasks', TaskBoardView.as_view(), name = 'get-task' ),
    path('usertype',userTypeDropDown.as_view(), name="user-type" ),
    path('designation', DesignationByUserType.as_view(), name="designation"),
    path('emptype', employmentDropDown.as_view(), name="employment"),
    path('plant', plantDropDown.as_view(), name="plant"),
    path('plant_location', plantLocationDropDown.as_view(), name="plant_location"),
    path('line', lineDropDown.as_view(), name="line"),
    path('gender', genderDropDown.as_view(), name="gender"),
    path('state', stateDropDown.as_view(), name="state"),
    path('technician', technicianDropDown.as_view(), name="technician"),
    path('user_report', UserInfoView.as_view(), name="user_report"),
    path('machine_report', MachineInfoView.as_view(), name="machine_report"),
    path('user_info', UserInfoDropDown.as_view(), name="user_info"),
    path('machine_info', MachineInfoDropDown.as_view(), name="machine_info"),
    path('reason', ReasonDropDown.as_view(), name="reason"),
    path('technician', technicianDropDown.as_view(), name="technician"),
    path('task_insert', TaskInsert.as_view(), name="task-insert"),
    path('user_report', UserInfoView.as_view(), name="user_report"),
    path('machine_report', MachineInfoView.as_view(), name="machine_report"),
    path('shifts',ShiftDropDown.as_view(),name="shift"),
    path('tasks/<int:technician_id>',TasksByTechnician.as_view(),name='task_by_technician'),
    
    
    # urls for master tables insert and update
    path('department/',DepartmentView.as_view(),name='department'),
    path('designation/',DesignationView.as_view(),name='designation'),
    path('employment/',EmploymentView.as_view(),name='employment'),
    path('gender/',GenderView.as_view(),name='gender'),
    path('line/',LineView.as_view(),name='line'),
    path('maintenance_type/',MaintenanceTypeView.as_view(),name='maintenance_type'),
    path('module/',ModuleMasterView.as_view(),name='module'),
    path('shift/',ShiftMasterView.as_view(),name='shift'),
    path('plant/',PlantMasterView.as_view(),name='plant'),
    path('baseurl/',BaseUrlMasterView.as_view(),name='baseurl'),

    path("asset_shift_insert", MachineShiftInsertView.as_view(), name="file_insert"),
    path("asset_shift_update/<int:id>", MachineShiftInsertView.as_view(), name="file_update"),

]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
