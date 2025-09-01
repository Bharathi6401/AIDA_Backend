from django.db import connection
from rest_framework.views import APIView
from django.http import JsonResponse
import json


class Designation(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT designation_id, designation_name, user_type_id,is_active FROM public.designation_mst ORDER BY designation_id ASC"
            )
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()

        data = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(data, safe=False)
    

class Department(APIView):
    def get(self,request):
        with connection.cursor()as cursor:
            cursor.execute("SELECT department_id,department_name,is_active FROM public.department_mst ORDER BY department_id ASC")
            columns=[col[0] for col in cursor.description]
            rows=cursor.fetchall()
        data=[dict(zip(columns,row)) for row in rows]
        return JsonResponse(data,safe=False)
    


class Employment(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute("SELECT employment_id, employment_type, is_active FROM employment_mst ORDER BY employment_id ASC")
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()

        data = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(data, safe=False)


class Plant(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute("""SELECT 
                              pm.plant_id, 
                              pm.plant_name, 
                              pm.is_active, 
                              pm.state,  
                              sm.state_name,
                              pm.plant_type,
                              pt.plant_type AS plant_type_name,
                              pm.address,
                              pm.pincode,
                              pm.gst_number,
                              pm.business_registration_number,
                              pm.plant_manager,
                              um.username AS manager_name,
                              pm.start_time,
                              pm.end_time
                           FROM 
                              plant_mst pm
                           INNER JOIN
                              state_mst sm ON pm.state=sm.state_id
                            INNER JOIN
                             plant_type pt ON pm.plant_type=pt.id
                            INNER JOIN 
                             users_mst um ON pm.plant_manager=um.id
                           ORDER BY pm.plant_id ASC""")
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()

        data=  [dict(zip(columns, row)) for row in rows]
        return JsonResponse(data, safe=False)
    
class Line(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT 
                    l.line_id, 
                    l.line_name,
                    l.is_active,
                    l.plant,
                    p.plant_name,
                    l.line_supervisor,
                    um.username AS line_Supervisor_Name
                FROM 
                    line_mst l
                INNER JOIN 
                    plant_mst p ON l.plant = p.plant_id
                INNER JOIN
                    users_mst um ON l.line_supervisor = um.id
                ORDER BY 
                    l.line_id ASC
            """)
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()

        data = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(data, safe=False)

    
class Shift(APIView):
    def get(self,request):
        with connection.cursor()as cursor:
            cursor.execute("""SELECT 
                           sm.id,
                           sm.shift_name,
                           sm.start_time,
                           sm.end_time,
                           sm.is_active,
                           sm.plant,
                           pm.plant_name
                        FROM shift_mst sm
                        INNER JOIN plant_mst pm ON sm.plant = pm.plant_id 
                        ORDER BY 
                           sm.id ASC
            """)
            columns=[col[0] for col in cursor.description]
            rows=cursor.fetchall()
        data=[dict(zip(columns,row)) for row in rows]
        return JsonResponse(data,safe=False)
    


class Fault(APIView):
    def get(self,request):
        with connection.cursor()as cursor:
            cursor.execute("SELECT fm.fault_id, fm.fault_name, fm.is_active, fm.user_id FROM public.fault_mst fm  ORDER BY fault_id ASC")
            columns=[col[0] for col in cursor.description]
            rows=cursor.fetchall()
        data=[dict(zip(columns,row)) for row in rows]
        return JsonResponse(data,safe=False)
    
class Area(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT 
                    a.area_id,
                    a.area_name,                 
                    a.is_active,                   
                    a.plant AS plant_id,
                    p.plant_name,
                    a.area_supervisor AS area_supervisor_id,
                    u.username AS area_supervisor_name
                FROM area_mst a
                LEFT JOIN plant_mst p ON a.plant = p.plant_id
                LEFT JOIN users_mst u ON a.area_supervisor = u.id
                WHERE a.is_active = true
                ORDER BY a.area_name ASC
                """
            )
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()

        data = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(data, safe=False)
    


# class userTypeDropDown(APIView):
#     def get(self, request):
#         with connection.cursor() as cursor:
#             cursor.execute("SELECT id, user_type FROM user_type ORDER BY id ASC")
#             columns = [col[0] for col in cursor.description]
#             rows = cursor.fetchall()

#         data = [dict(zip(columns, row)) for row in rows]
#         return JsonResponse(data, safe=False)


# class plantLocation(APIView):
#     def get(self, request):
#         with connection.cursor() as cursor:
#             cursor.execute("SELECT id, city FROM location_mst ORDER BY city ASC")
#             columns = [col[0] for col in cursor.description]
#             rows = cursor.fetchall()

#         data = [dict(zip(columns, row)) for row in rows]
#         return JsonResponse(data, safe=False)





# class gender(APIView):
#     def get(self, request):
#         with connection.cursor() as cursor:
#             cursor.execute("SELECT gender_id, gender FROM gender_mst")
#             columns = [col[0] for col in cursor.description]
#             rows = cursor.fetchall()

#         data = [dict(zip(columns, row)) for row in rows]
#         return JsonResponse(data, safe=False)


# class stateDropDown(APIView):
#     def get(self, request):
#         with connection.cursor() as cursor:
#             cursor.execute("SELECT state_id, state_name, is_active FROM state_mst ORDER BY state_name ASC")
#             columns = [col[0] for col in cursor.description]
#             rows = cursor.fetchall()

#         data = [dict(zip(columns, row)) for row in rows]
#         return JsonResponse(data, safe=False)


# class technicianDropDown(APIView):
#     def get(self, request):
#         with connection.cursor() as cursor:
#             cursor.execute(
#                 "SELECT id, username FROM public.users_mst WHERE usertype = 2"
#             )
#             columns = [col[0] for col in cursor.description]
#             rows = cursor.fetchall()

#         data = [dict(zip(columns, row)) for row in rows]
#         return JsonResponse(data, safe=False)


# class UserInfoDropDown(APIView):
#     def get(self, request):
#         with connection.cursor() as cursor:
#             cursor.execute(
#                 "SELECT id, username FROM public.users_mst where usertype=2"
#             )
#             columns = [col[0] for col in cursor.description]
#             rows = cursor.fetchall()

#         data = [dict(zip(columns, row)) for row in rows]
#         return JsonResponse(data, safe=False)


# class MachineInfoDropDown(APIView):
#     def get(self, request):
#         with connection.cursor() as cursor:
#             cursor.execute("SELECT id, machine_name FROM public.model_master ORDER BY id ASC")
#             columns = [col[0] for col in cursor.description]
#             rows = cursor.fetchall()

#         data = [dict(zip(columns, row)) for row in rows]
#         return JsonResponse(data, safe=False)

# class ReasonDropDown(APIView):
#     def get(self, request):
#         with connection.cursor() as cursor:
#             cursor.execute("SELECT service_id,service_name FROM public.maintanence_type_mst ORDER BY service_id ASC")
#             columns =  [col[0] for col in cursor.description]
#             rows =  cursor.fetchall()

#         data =  [dict(zip(columns, row)) for row in rows]
#         return  JsonResponse(data, safe=False)
        
    

    


    
    


# class DesignationByUserType(APIView):
#     def post(self, request):
#         data = json.loads(request.body)
#         user_type_id = data.get("user_type_id")

#         if user_type_id not in [1, 2]:
#             return JsonResponse({"error": "Invalid user_type_id"}, status=400)

#         with connection.cursor() as cursor:
#             cursor.execute("""
#                 SELECT designation_id, designation_name
#                 FROM designation_mst
#                 WHERE user_type_id = %s
#             """, [user_type_id])
#             columns = [col[0] for col in cursor.description]
#             rows = cursor.fetchall()

#         result = [dict(zip(columns, row)) for row in rows]
#         return JsonResponse(result, safe=False)



class AllUser(APIView):
    def get(self,request):
        with connection.cursor() as cursor:
            cursor.execute("SELECT id, username, employee_id FROM public.users_mst ORDER BY id ASC")
            columns=[col[0] for col in cursor.description]
            rows=cursor.fetchall()
        data=[dict(zip(columns,row)) for row in rows]
        return JsonResponse(data,safe=False)