from django.db import connection
from rest_framework.views import APIView
from django.http import JsonResponse
import json


class userTypeDropDown(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute("SELECT id, user_type FROM user_type")
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()

        data = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(data, safe=False)


class designationDropDown(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT designation_id, designation_name, user_type_id,is_active FROM public.designation_mst ORDER BY designation_id ASC"
            )
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()

        data = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(data, safe=False)


class employmentDropDown(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute("SELECT employment_id, employment_type, is_active FROM employment_mst")
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()

        data = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(data, safe=False)


class plantDropDown(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute("SELECT plant_id, plant_name,is_active FROM plant_mst ORDER BY plant_name ASC")
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()

        data=  [dict(zip(columns, row)) for row in rows]
        return JsonResponse(data, safe=False)


class plantLocationDropDown(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute("SELECT id, city FROM location_mst ORDER BY city ASC")
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()

        data = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(data, safe=False)


class lineDropDown(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute("SELECT line_id, line_name,is_active FROM line_mst ORDER BY line_name ASC")
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()

        data = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(data, safe=False)


class genderDropDown(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute("SELECT gender_id, gender FROM gender_mst")
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()

        data = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(data, safe=False)


class stateDropDown(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute("SELECT state_id, state_name, is_active FROM state_mst ORDER BY state_name ASC")
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()

        data = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(data, safe=False)


class technicianDropDown(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT id, username FROM public.users_mst WHERE usertype = 2"
            )
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()

        data = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(data, safe=False)


class UserInfoDropDown(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT id, username FROM public.users_mst where usertype=2"
            )
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()

        data = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(data, safe=False)


class MachineInfoDropDown(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute("SELECT id, machine_name FROM public.model_master")
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()

        data = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(data, safe=False)

class ReasonDropDown(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute("SELECT service_id,service_name FROM public.maintanence_type_mst")
            columns =  [col[0] for col in cursor.description]
            rows =  cursor.fetchall()

        data =  [dict(zip(columns, row)) for row in rows]
        return  JsonResponse(data, safe=False)
        
    
class ShiftDropDown(APIView):
    def get(self,request):
        with connection.cursor()as cursor:
            cursor.execute("SELECT id,shift_name,is_active,start_time,end_time FROM public.shift_mst ORDER BY id ASC")
            columns=[col[0] for col in cursor.description]
            rows=cursor.fetchall()
        data=[dict(zip(columns,row)) for row in rows]
        return JsonResponse(data,safe=False)
    
# class UserInfoDropDown(APIView):
#     def get(self, request):
#         with connection.cursor() as cursor:
#             cursor.execute("SELECT id, username FROM public.users_mst where designation in (1,2)")
#             columns =  [col[0] for col in cursor.description]
#             rows =  cursor.fetchall()

#         data =  [dict(zip(columns, row)) for row in rows]
#         return  JsonResponse(data, safe=False)
    
# class MachineInfoDropDown(APIView):
#     def get(self, request):
#         with connection.cursor() as cursor:
#             cursor.execute("SELECT id, machine_name FROM public.model_master")
#             columns =  [col[0] for col in cursor.description]
#             rows =  cursor.fetchall()

#         data =  [dict(zip(columns, row)) for row in rows]
#         return  JsonResponse(data, safe=False) 
    
# class ReasonDropDown(APIView):
#     def get(self, request):
#         with connection.cursor() as cursor:
#             cursor.execute("SELECT service_id,service_name FROM public.maintanence_type_mst")
#             columns =  [col[0] for col in cursor.description]
#             rows =  cursor.fetchall()

#         data =  [dict(zip(columns, row)) for row in rows]
#         return  JsonResponse(data, safe=False)  

    


class DesignationByUserType(APIView):
    def post(self, request):
        data = json.loads(request.body)
        user_type_id = data.get("user_type_id")

        if user_type_id not in [1, 2]:
            return JsonResponse({"error": "Invalid user_type_id"}, status=400)

        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT designation_id, designation_name
                FROM designation_mst
                WHERE user_type_id = %s
            """, [user_type_id])
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()

        result = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(result, safe=False)



class DepartmentGetView(APIView):
    def get(self,request):
        with connection.cursor()as cursor:
            cursor.execute("SELECT department_id,department_name,is_active FROM public.department_mst ORDER BY department_id ASC")
            columns=[col[0] for col in cursor.description]
            rows=cursor.fetchall()
        data=[dict(zip(columns,row)) for row in rows]
        return JsonResponse(data,safe=False)
    

