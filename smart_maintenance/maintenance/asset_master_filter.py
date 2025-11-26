from rest_framework.views import APIView
from django.http import JsonResponse
from django.db import connection
from smart_maintenance.response import *

class LinebyMachine(APIView):
    def post(self,request):
        try:
            line=request.data.get("line",[])
            if not line:
                return JsonResponse([],safe=False)
            query="SELECT mm.id, mm.model_id, mm.machine_name,mm.department, dm.department_name FROM model_master mm INNER JOIN department_mst dm  ON dm.department_id=mm.department" 
            params=[]
            if line:
                query+=f" WHERE mm.model_line IN  ({','.join(['%s']*len(line))})"
                params.extend(line)    
            with connection.cursor() as cursor:
                cursor.execute(query,params)
                columns=[col[0] for col in cursor.description]
                rows=cursor.fetchall()
            
            result=[dict(zip(columns,row)) for row in rows]
            # return JsonResponse(result,safe=False)
            return ApiResponse.success('true','type_2',result)
        except Exception as e:
            return ApiResponse.exception_error('false',str(e))


class MachineFilter(APIView):
    def post(self, request):
        try:
            filters = request.data

            def extract_ids(value):
                if isinstance(value, list):
                    return [v["id"] for v in value if isinstance(v, dict) and "id" in v]
                elif isinstance(value, dict) and "id" in value:
                    return [value["id"]]
                return []


            plant = extract_ids(filters.get("Plant"))
            line = extract_ids(filters.get("Line"))
            area=extract_ids(filters.get("Area"))
            machine = extract_ids(filters.get("Machine"))
            status = extract_ids(filters.get("Status"))
            # department = extract_ids(filters.get("Department"))

            query = ("""
                SELECT 
                    mm.id, mm.model_id, mm.machine_name, mm.department,
                    dm.department_name, mm.status, mm.model_plant, mm.model_line,mm.oem, mm.oem_contact,mm.amc_start_date,mm.amc_end_date,mm.renewal_date,mm.oem_visit_date,mm.warranty_renewal_date,
                    up.plant_name, li.line_name,mm.area_id, am.area_name
                FROM model_master mm
                LEFT JOIN plant_mst up ON mm.model_plant = up.plant_id
                LEFT JOIN line_mst li ON mm.model_line = li.line_id
                LEFT JOIN area_mst am ON mm.area_id =am.area_id
                LEFT JOIN department_mst dm ON mm.department = dm.department_id
                WHERE mm.department=1
            """)
            params = []

            if plant:
                query += f" AND mm.model_plant IN ({','.join(['%s'] * len(plant))})"
                params.extend(plant)

            if line:
                query += f" AND mm.model_line IN ({','.join(['%s'] * len(line))})"
                params.extend(line)
                
            if area:
                query+=f"AND mm.area_id IN ({','.join(['%s']*len(area))})"
                params.extend(area)

            if machine:
                query += f" AND mm.id IN ({','.join(['%s'] * len(machine))})"
                params.extend(machine)

            if status:
                query += f" AND mm.status IN ({','.join(['%s'] * len(status))})"
                params.extend(status)

            # if department:
            #     query += f" AND mm.department IN ({','.join(['%s'] * len(department))})"
            #     params.extend(department)

            query += " ORDER BY mm.updated_at DESC"

            with connection.cursor() as cursor:
                cursor.execute(query, params)
                columns = [col[0] for col in cursor.description]
                rows = cursor.fetchall()

            result = [dict(zip(columns, row)) for row in rows]
            # return JsonResponse(result, safe=False, status=200)
            return ApiResponse.success('true','type_2',result)

        except Exception as e:
            return ApiResponse.exception_error('false',str(e))


class UserbyLine(APIView):
    def post(self,request):
        try:
            line=request.data.get("line",[])

            if not line:
                return JsonResponse([],safe=False)
            query="""SELECT  u.id,u.username FROM users_mst u 
            INNER JOIN users_lines ul ON u.id=ul.user_id
            """
            params=[]

            if line:
                query+=f"WHERE ul.line_id IN({','.join(['%s']*len(line))})"
                params.extend(line)
            with connection.cursor() as cursor:
                cursor.execute(query,params)
                columns=[col[0] for col in cursor.description]
                rows=cursor.fetchall()
            
            result=[dict(zip(columns,row)) for row in rows]
            # return JsonResponse(result,safe=False)
            return ApiResponse.success('true','type_2',result)
        except Exception as e:
            return ApiResponse.exception_error('false',str(e))

   
class Machinebyarea(APIView):
    def post(self,request):
        try:
            area=request.data.get("area",[])

            if not isinstance(area,list):
                return ApiResponse.validation_error('False', 'area must be a list of integers')

            if not area:
                return JsonResponse([],safe=False)
            
            query="""SELECT mm.id, mm.model_id, mm.machine_name, mm.area_id, am.area_name FROM model_master mm 
            INNER JOIN area_mst am ON mm.area_id=am.area_id"""
            params=[]

            if area:
                query+=f" WHERE mm.area_id IN ({','.join(['%s']*len(area))})"
                params.extend(area)
            with connection.cursor() as cursor:
                cursor.execute(query,params)
                columns=[col[0] for col in cursor.description]
                rows=cursor.fetchall()
            
            result=[dict(zip(columns,row)) for row in rows]
            # return JsonResponse(result,safe=False)
            return ApiResponse.success('true','type_2',result)
        except Exception as e:
            return ApiResponse.exception_error('false',str(e))
        


