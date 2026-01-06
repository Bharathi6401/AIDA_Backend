from django.urls import path
from django.conf import settings
from django.conf.urls.static import static
from kaizen_app.views import *
from kaizen_app.approvals import *
from kaizen_app.audit import *
from kaizen_app.department import *
from kaizen_app.reports import *
from kaizen_app.kaizen_requests import *

urlpatterns=[
    path("kaizen-health-check", KaiZenHealthCheckAPIView.as_view(), name="kaizen-health-check"),
    path('kaizen/<int:pk>/own-manager/',own_manager_decision, name='own_manager_decision'),
    path('kaizen/<int:pk>/own-hod/', own_hod_decision, name='own_hod_decision'),
    path('kaizen/<int:pk>/manager/', manager_evaluation, name='manager_evaluation'),
    path('kaizen/<int:pk>/cross-hod/', cross_hod_evaluation, name='cross_hod_evaluation'),
    path('kaizen/<int:pk>/agm/', agm_decision, name='agm_decision'),
    path('kaizen/<int:pk>/gm/', gm_decision, name='gm_decision'),
    path('kaizen/by-request-id/<str:request_id>/own-manager/', own_manager_decision_by_request_id, name='own_manager_decision_by_request_id'),
    path('kaizen/by-request-id/<str:request_id>/own-hod/', own_hod_decision_by_request_id, name='own_hod_decision_by_request_id'),
    path('kaizen/by-request-id/<str:request_id>/manager/', manager_evaluation_by_request_id, name='manager_evaluation_by_request_id'),
    path('kaizen/by-request-id/<str:request_id>/cross-hod/', cross_hod_evaluation_by_request_id, name='cross_hod_evaluation_by_request_id'),
    path('kaizen/by-request-id/<str:request_id>/agm/', agm_decision_by_request_id, name='agm_decision_by_request_id'),
    path('kaizen/by-request-id/<str:request_id>/gm/', gm_decision_by_request_id, name='gm_decision_by_request_id'),
    path('logs/', AuditLogListView.as_view(), name='audit_logs'),
    path('settings/', get_settings, name='get_settings'),
    path('settings/update/', update_setting, name='update_setting'),
    path('settings/notifications/', get_notification_settings, name='notification_settings'),
    path('settings/notifications/email/', save_email_settings, name='save_email_settings'),
    path('settings/notifications/whatsapp/', save_whatsapp_settings, name='save_whatsapp_settings'),
    path('settings/notifications/test/email/', test_email, name='test_email'),
    path('settings/notifications/test/whatsapp/', test_whatsapp, name='test_whatsapp'),
    
    
    # Pending - Reports ::
    path('department-summary/', DepartmentKaizenSummaryReport.as_view(), name='department_summary_report'),
    path('evaluation-details/', DepartmentEvaluationDetailReport.as_view(), name='evaluation_details_report'),
    path('risk-heatmap/', EvaluationRiskHeatmapReport.as_view(), name='risk_heatmap_report'),
    path('cross-dept-status/', CrossDepartmentApprovalStatusReport.as_view(), name='cross_dept_status_report'),
    path('rejection-analysis/', CrossDepartmentRejectionAnalysisReport.as_view(), name='rejection_analysis_report'),
    path('pipeline/', KaizenPipelineReport.as_view(), name='pipeline_report'),
    path('cost-impact/', CostImpactReport.as_view(), name='cost_impact_report'),
    path('budget/', BudgetUtilizationReport.as_view(), name='budget_report'),
    path('manpower-process/', ManpowerProcessImpactReport.as_view(), name='manpower_process_report'),
    path('high-risk/', HighRiskKaizenReport.as_view(), name='high_risk_report'),
    path('compliance/', ComplianceDocumentationReport.as_view(), name='compliance_report'),
    path('audit-trail/', AuditTrailReport.as_view(), name='audit_trail_report'),
    path('sla-delay/', SLADelayReport.as_view(), name='sla_delay_report'),
    path('tat/', ApprovalTATReport.as_view(), name='tat_report'),
    path('notifications/', NotificationDeliveryReport.as_view(), name='notifications_report'),
    path('user-activity/', UserActivityReport.as_view(), name='user_activity_report'),
    
    path('<int:pk>/submit/', submit_request, name='kaizen_submit'),
    path('my/', my_requests, name='my_requests'),
    path('<int:pk>/', KaizenRequestDetailView.as_view(), name='kaizen_detail'),
    
    # Development :::
    path('kaizen-request-list', KaizenRequestListView.as_view(), name='kaizen-request-list'),
    path('add-kaizen-request', ADDKaizenRequest.as_view(), name='add-kaizen-request'),
    path('kaizen_by_request_id', get_by_request_id, name='kaizen_by_request_id'),
    path('dept-eval-question', DepartmentListView.as_view(), name='dept-eval-question'),
    path('report-dashboard', report_dashboard, name='report-dashboard'),
    path('my-kaizen-requests', MyKaizenRequestsReport.as_view(), name='my-kaizen-requests'),
    path('pending-approvals', pending_approvals, name='pending-approvals'),


]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)    



