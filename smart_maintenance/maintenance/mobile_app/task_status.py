from rest_framework.views import APIView
from django.http import JsonResponse
from django.utils import timezone
from django.core.mail import send_mail
from django.conf import settings
from django.http import JsonResponse, FileResponse, Http404
import logging
from rest_framework.parsers import MultiPartParser, FormParser
from django.core.files.storage import default_storage
from django.conf import settings
import os
from maintenance.mobile_app.utils.task_status_utils import *

class ApprovedorReject(APIView):
    def post(self,request):
        task_id=request.data.get("task_id")
        action=request.data.get("action")

        if not task_id or not action:
            return JsonResponse({"error":"Task id required"},status=400)
        
        row=get_task_status(task_id)
        if not row:
            return JsonResponse({"error":"Task not found"}, status=400)
        
        if action.lower()=='approve':
            update_task_status(task_id, 3)
            return JsonResponse({"message":"Task completed successfully"},status=200)

        elif action.lower()== 'reject':
            update_task_status(task_id, 4)
            return JsonResponse({"message":"Task Rejected successfully"},status=200)
        else:
            return JsonResponse({"error": "Invalid action. Use 'approve' or 'reject'."}, status=400)


        
class UserComplete(APIView):
    def post(self,request):
        task_id=request.data.get("task_id")

        if not task_id:
            return JsonResponse({"error":"Task_id is required"},status=400)

        row=get_task_status(task_id)
        if not row:
            return JsonResponse({"error":"Task not found"},status=400)
        
        current_status=row[0]
        if current_status ==3:
            return JsonResponse({"message":"Task already completed"},status=200)
        elif current_status==4:
            return JsonResponse({"message":"Task rejected"},status=200)
        

        update_task_complete(task_id)
        return JsonResponse({"message": f"Task {task_id} marked complete, awaiting manager approval"}, status=200)
        

        

        

        
