from rest_framework.views import APIView
from django.http import JsonResponse
from maintenance.utils.taskboard_util import *
import json
from django.conf import settings
from smart_maintenance.response import *
     
class TaskDescAssign(APIView):
    def get(self, request):
        try:
            data = get_desc_assignat()
            return ApiResponse.success('true','type_2',data)
        except Exception as e:
            return ApiResponse.exception_error('false',str(e))


class TaskInsert(APIView):
    def post(self, request):
        try:
            data = json.loads(request.body)
            user_id=request.META.get("HTTP_X_USER_ID")
            username=request.META.get("HTTP_X_USERNAME","unknown")
            result = update_task_schedule(data,username=username,user_id=user_id)
            return ApiResponse.success('true','type_2',result)
        
        except Exception as e:
            return ApiResponse.exception_error('false',str(e))


class TasksByTechnician(APIView):
    def get(self, request, technician_id):
        try:
            data = get_tasks_by_technician(technician_id)
            return ApiResponse.success('true','type_2',data)
        except Exception as e:
            return ApiResponse.exception_error('false',str(e))



class TaskBoardView(APIView):
    def get(self, request):
        try:
            usertype=request.META.get("HTTP_X_USERTYPE")
            user_id=request.META.get("HTTP_X_USER_ID")

            if not usertype or usertype.lower() == "none":
                return ApiResponse.authentication_error('False','Missing or invalid X-USERTYPE header')
            
            try:
                usertype = int(usertype)
            except ValueError:
                return ApiResponse.authentication_error('False', f'Invalid X-USERTYPE header: {usertype}')
            
            if usertype==1:
                tasks = get_all_tasks()
            else:
                with connection.cursor() as cursor:
                    cursor.execute("""
                        SELECT line_id 
                        FROM users_lines
                        WHERE user_id = %s
                    """, [user_id])
                    rows_user = cursor.fetchall()
                    line_ids = [r[0] for r in rows_user if r[0] is not None]
                    
                if not line_ids:
                    tasks = []
                else:
                    tasks = get_all_tasks_for_line(line_ids)
            
            return ApiResponse.success('true','type_2',tasks)
            
        except Exception as e:
            return ApiResponse.exception_error('false',str(e))


class TaskDetails(APIView):
    def post(self,request):
        date=request.data.get("date")

        if not date:
            return ApiResponse.validation_error("False", "Date is required")
        
        with connection.cursor() as cursor:
            cursor.execute(""" SELECT tb.asset_master_id,mm.model_id, mm.machine_name, tb.assigned_to,u.username, tb.status, tb.maintanence_type, tb.date 
                   FROM public.task_board tb
                   INNER JOIN users_mst u ON  u.id=tb.assigned_to
                   INNER JOIN model_master mm ON mm.id=tb.asset_master_id
                   WHERE tb.date = %s 
             """, [date] )
            columns=[col[0] for col in cursor.description]
            rows=cursor.fetchall()
            data=[dict(zip(columns, row))for row in rows]
            # return JsonResponse(data,safe=False)
            return ApiResponse.success('true','type_2',data)
            

class ApprovedorReject(APIView):
    def post(self,request):
        task_id=request.data.get("task_id")
        status=request.data.get("status")
        note1=request.data.get("note1")
        note2=request.data.get("note2")
        created_by=request.data.get("created_by")

        username = request.META.get("HTTP_X_USERNAME", "unknown")
        user_id = request.META.get("HTTP_X_USER_ID")

        created_by=user_id

        if not task_id or not status:
            return ApiResponse.validation_error("False", "Task id required")
        
        row=get_task_status(task_id)
        if not row:
            return ApiResponse.validation_error("False", "Task not found")
           
        try:
            update_task_status(task_id, int(status), [note1, note2],created_by)
        except Exception as e:
           return ApiResponse.exception_error('false', str(e))
        
        if int(status) == 3:
            response_data = {"message": "Task Approved  successfully"}
            return ApiResponse.success("True", "type_2", response_data)
        elif int(status) == 4:
            response_data = {"message": "Task rejected successfully"}
            return ApiResponse.success("True", "type_2", response_data)
        else:
            response_data = {"message": "Task status updated"}
            return ApiResponse.success("True", "type_2", response_data)
