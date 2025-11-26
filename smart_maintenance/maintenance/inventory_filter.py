from rest_framework.views import APIView
from django.http import JsonResponse
from django.db import connection
from smart_maintenance.response import *

class InventoryFilter(APIView):
    def post(self,request):
        try:
            filters=request.data

            def extract_ids(value):
                if isinstance(value,list):
                    return[v["id"] for v in value if isinstance(v,dict)and "id" in v]
                elif isinstance(value,dict) and "id" in value:
                    return[value["id"]]
                return[]
            
            plant=extract_ids(filters.get("Plant"))
            area=extract_ids(filters.get("Area"))
            line = extract_ids(filters.get("Line"))
            machine = extract_ids(filters.get("Machine"))
            status = extract_ids(filters.get("Status"))
            # department = extract_ids(filters.get("Department"))

            query=("""
                     SELECT
                      im.id, im.machine_id, mm.machine_name,mm.area_id,am.area_name, im.is_active, im.department, im.part_id, im.part_name, im.quantity, im.maximum_qty,
                        im.minimum_qty, dm.department_name, mm.model_line AS Model_line, mm.model_plant AS Model_plant 
                      FROM inventory_mst im
                      LEFT JOIN model_master mm ON im.machine_id=mm.id
                      LEFT JOIN line_mst lm ON mm.model_line=lm.line_id
                      LEFT JOIN plant_mst pm ON mm.model_plant=pm.plant_id
                      LEFT JOIN area_mst am ON mm.area_id =am.area_id
                      LEFT JOIN department_mst dm ON im.department=dm.department_id
                      WHERE 1=1
                      """)
            params=[]
            if plant:
                query += f" AND mm.model_plant IN ({','.join(['%s'] * len(plant))})"
                params.extend(plant)
            if area:
                query+=f" AND mm.area_id IN({','.join(['%s']*len(area))})"
                params.extend(area)

            if line:
                query += f" AND mm.model_line IN ({','.join(['%s'] * len(line))})"
                params.extend(line)

            if machine:
                query += f" AND im.id IN ({','.join(['%s'] * len(machine))})"
                params.extend(machine)

            if status:
                query += f" AND im.is_active IN ({','.join(['%s'] * len(status))})"
                params.extend(status)

            # if department:
            #     query += f" AND im.department IN ({','.join(['%s'] * len(department))})"
            #     params.extend(department)
            

            query+=" ORDER BY im.updated_at DESC"
            with connection.cursor() as cursor:
                cursor.execute(query, params)
                columns = [col[0] for col in cursor.description]
                rows = cursor.fetchall()

            result = [dict(zip(columns, row)) for row in rows]
            # return JsonResponse(result, safe=False, status=200)
            return ApiResponse.success('true','type_2',result)

        except Exception as e:
            return ApiResponse.exception_error('false',str(e))
            
              
class InventoryMachine_Line(APIView):
    def post(self,request):
        try:
            line=request.data.get("line",[])

            if not line:
                return JsonResponse([],safe=False)
            

            query="""SELECT im.id, im.machine_id, mm.model_id, mm.machine_name,mm.model_line, lm.line_name, im.department, dm.department_name FROM inventory_mst im 
            LEFT JOIN model_master mm ON im.machine_id=mm.id
            LEFT JOIN department_mst dm  ON dm.department_id=mm.department
            LEFT JOIN line_mst lm ON mm.model_line=lm.line_id"""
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