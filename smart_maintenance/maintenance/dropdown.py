from django.db import connection
from rest_framework.views import APIView
from django.http import JsonResponse
import json
import logging
from smart_maintenance.response import *
logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.DEBUG)

from django.http import JsonResponse
from django.db import connection
from rest_framework.views import APIView
import json


class UsersByPlantAPIView(APIView):

    def post(self, request, *args, **kwargs):
        try:
            body = json.loads(request.body.decode("utf-8"))
            plant_id = body.get("plant_id")

            if not plant_id:
                return JsonResponse({"error": "plant_id is required"}, status=400)

            # RAW SQL
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT 
                        u.id AS user_id,
                        u.username 
                    FROM users_plants up
                    JOIN users_mst u ON u.id = up.user_id
                    WHERE up.plant_id = %s
                """, [plant_id])

                rows = cursor.fetchall()

            users = [
                {"user_id": r[0], "user_name": r[1]}
                for r in rows
            ]

            return JsonResponse({
                "plant_id": plant_id,
                "users": users
            })

        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)



class userTypeDropDown(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute("SELECT id, user_type FROM user_type WHERE id<>1")
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()
        data = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(data, safe=False)


class designationDropDown(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT designation_id, designation_name, user_type_id FROM public.designation_mst WHERE is_active = true ORDER BY designation_id ASC"
            )
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()
        data = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(data, safe=False)


class employmentDropDown(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT employment_id, employment_type FROM employment_mst WHERE is_active = true"
            )
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()
        data = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(data, safe=False)


class plantDropDown(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT plant_id, plant_name FROM plant_mst WHERE is_active = true ORDER BY plant_id ASC"
            )
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()
        data = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(data, safe=False)


class plantLocationDropDown(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT state_id, state_name FROM state_mst WHERE is_active=true ORDER BY state_name ASC"
            )
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()
        data = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(data, safe=False)


class lineDropDown(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT line_id, line_name FROM line_mst WHERE is_active = true ORDER BY line_name ASC"
            )
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()
        data = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(data, safe=False)


class genderDropDown(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute("SELECT gender_id, gender FROM gender_mst WHERE is_active=true")
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()
        data = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(data, safe=False)

class AreaDropDown(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT 
                    area_id,
                    area_name,
                    is_active,
                    plant,
                    area_supervisor
                FROM area_mst
                WHERE is_active=true
                ORDER BY area_name ASC
                """
            )
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()
        
        data = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(data, safe=False)

class stateDropDown(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT state_id, state_name FROM state_mst WHERE is_active = true ORDER BY state_name ASC"
            )
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()
        data = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(data, safe=False)


class technicianDropDown(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT id, username FROM public.users_mst WHERE usertype = 2 AND isactive = true"
            )
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()
        data = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(data, safe=False)


class UserInfoDropDown(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT id, username FROM public.users_mst WHERE usertype = 2"
            )
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()
        data = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(data, safe=False)


class MachineInfoDropDown(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute("SELECT id, model_id,machine_name FROM public.model_master WHERE status=true")
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()
        data = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(data, safe=False)


class ReasonDropDown(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT service_id, service_name FROM public.maintanence_type_mst WHERE is_active=true "
            )
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()
        data = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(data, safe=False)


class ShiftDropDown(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT id, shift_name, start_time, end_time FROM public.shift_mst WHERE is_active = true ORDER BY id ASC"
            )
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()
        data = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(data, safe=False)


class DesignationByUserType(APIView):
    def post(self, request):
        data = json.loads(request.body)
        user_type_id = data.get("user_type_id")

        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT designation_id, designation_name
                FROM designation_mst
                WHERE user_type_id = %s AND is_active = true
                """,
                [user_type_id],
            )
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()
        result = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(result, safe=False)


class DepartmentGetView(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT department_id, department_name FROM public.department_mst WHERE is_active = true ORDER BY department_id ASC"
            )
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()
        data = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(data, safe=False)


class CommonMasterView(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute(
                """SELECT cm.master_id, cm.display_name,cm.module_id,mm.module_name AS module_name
                FROM public.common_mst cm
                INNER JOIN module_master mm ON cm.module_id=mm.id
                ORDER BY master_id ASC"""
            )
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()
        data = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(data, safe=False)


class lineByArea(APIView):
    def post(self, request):
        data = json.loads(request.body)
        area = data.get("area")

        if not area:
            return ApiResponse.validation_error('False', 'A list of plant IDs is required')

        with connection.cursor() as cursor:
            cursor.execute(
                """ 
                SELECT l.line_id, l.line_name
                FROM line_mst l
                INNER JOIN area_mst a ON l.area_id=a.area_id
                WHERE l.area_id = %s
                AND l.is_active = true
                AND a.is_active= true
                """,
                [area],
            )
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()
        result = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(result, safe=False)

    def put(self, request):
        data = json.loads(request.body)
        area = data.get("area", [])
        #  line = data.get("line", [])

        if not isinstance(area, list) or len(area) == 0:
            return JsonResponse([], safe=False)

        query = "SELECT line_id, line_name FROM line_mst WHERE is_active = true"
        params = []

        if area:
            query += f" AND area_id IN ({','.join(['%s'] * len(area))})"
            params.extend(area)

        # if line:
        #     query += f" AND line_id IN ({','.join(['%s'] * len(line))})"
        #     params.extend(line)

        with connection.cursor() as cursor:
            cursor.execute(query, params)
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()

        result = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(result, safe=False)


class UsersByAreaView(APIView):
    def post(self, request):
        area_ids = request.data.get("area")
        dept = request.data.get("dept")
        print(area_ids)
        print(dept)
        # print(dept)

        if not area_ids:
            return ApiResponse.validation_error('False', 'Area(s) are required')
        if not isinstance(area_ids, list):
            area_ids = [area_ids]
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT u.id, u.username, u.email, u.designation, ua.area_id, am.area_name
                FROM users_mst u
                INNER JOIN user_area ua ON ua.user_id = u.id
                INNER JOIN area_mst am ON ua.area_id = am.area_id
                INNER JOIN user_department ud ON ud.user_id=u.id
                WHERE ua.area_id = ANY(%s) AND ud.dept_id=%s AND u.isactive= true
                ORDER BY u.username ASC""",
                [area_ids, dept],
            )
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()

        users = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(users, safe=False)

    def put(self, request):
        area = request.data.get("area", [])

        if not isinstance(area, list):
            return ApiResponse.validation_error('False', 'area must be a list of integers')

        if not area:
            return JsonResponse([], safe=False)

        query = """
            SELECT u.id, u.username, email
            FROM users_mst u 
            INNER JOIN user_area ua ON ua.user_id = u.id
            INNER JOIN area_mst am ON am.area_id = ua.area_id
            WHERE ua.area_id = ANY(%s) AND u.isactive= true
        """

        with connection.cursor() as cursor:
            cursor.execute(query, [area])
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()

        result = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(result, safe=False)


class PlantType(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT id, plant_type FROM plant_type WHERE is_active=true ORDER BY plant_type ASC"
            )
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()
        data = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(data, safe=False)


class Shiftbyplant(APIView):
    def post(self,request):
        plant=request.data.get("plant")

        if not plant:
            return ApiResponse.validation_error('False', 'plant IDs is required')
        
        with connection.cursor() as cursor:
            cursor.execute("""SELECT 
                           sm.id,
                           sm.shift_name,
                           sm.start_time, 
                           sm.end_time, 
                           sm.is_active,
                           sm.plant,
                           pm.plant_name,
                           pm.day_start_time AS plant_day_start_time
                           FROM shift_mst sm
                           INNER JOIN plant_mst pm ON sm.plant= pm.plant_id
                           WHERE sm.plant=%s""",[plant])
            columns=[col[0] for col in cursor.description]
            rows=cursor.fetchall()

            if rows:
                data = [dict(zip(columns, row)) for row in rows]
                return JsonResponse(data, safe=False)
            else:
                cursor.execute("""
                    SELECT 
                        day_start_time AS plant_day_start_time
                    FROM plant_mst
                    WHERE plant_id = %s
                """, [plant])

                plant_columns = [col[0] for col in cursor.description]
                plant_row = cursor.fetchone()

                if plant_row:
                    plant_data = dict(zip(plant_columns, plant_row))
                    return JsonResponse([plant_data], safe=False)
                else:
                    return JsonResponse({'error': 'Plant not found'}, status=404)
            
        
class AreabyPlant(APIView):
    def post(self,request):
        plant=request.data.get("plant")

        if not plant:
            return ApiResponse.not_found_error('False','Plant IDs are required')
        if isinstance(plant, str):
            try:
                plant = json.loads(plant)  
            except json.JSONDecodeError:
                plant = [int(plant)] if plant.isdigit() else [plant]
        elif isinstance(plant, int):
            plant = [plant]
        elif not isinstance(plant, list):
            return ApiResponse.validation_error('False', 'Plants must be int or list of ints')
        
        with connection.cursor()as cursor:
            cursor.execute("""SELECT
                           am.area_id,
                           am.area_name,
                           am.plant,
                           pm.plant_name,
                           am.is_active,
                           am.area_supervisor,
                           pm.plant_location
                           FROM area_mst am
                           INNER JOIN plant_mst pm ON am.plant= pm.plant_id
                           WHERE am.plant=ANY(%s)
                           AND am.is_active=true
                           AND pm.is_active=true""",[plant])
            columns=[col[0] for col in cursor.description]
            rows=cursor.fetchall()
            data=[dict(zip(columns,row))for row in rows]
            return JsonResponse(data, safe=False)
        
    # def put(self,request):
    #     plant=request.data.get("plant",[])

    #     if not isinstance(plant,list) or len(plant) == 0:
    #         return JsonResponse([], safe=False)
        
    #     query="SELECT area_id, area_name FROM area_mst WHERE is_active=true"
    #     params=[]

    #     if plant:
    #         query += f" AND plant IN({','.join(['%s'] * len(plant))})"
    #         params.extend([int(p) for p in plant])
    #     with connection.cursor()as cursor:
    #         cursor.execute(query,params)
    #         columns=[col[0] for col in cursor.description]
    #         rows= cursor.fetchall()
        
    #     result=[dict(zip(columns,row)) for row in rows]
    #     return JsonResponse(result,safe=False)
    def put(self, request):
        plant = request.data.get("plant", [])

        if not isinstance(plant, list) or len(plant) == 0:
            return JsonResponse([], safe=False)
        
        query = "SELECT area_id, area_name FROM area_mst WHERE is_active=true"
        params = []

        if plant:
            query += f" AND plant IN ({','.join(['%s'] * len(plant))})"
            params.extend([int(p) for p in plant])  # ensure integers
        
        with connection.cursor() as cursor:
            cursor.execute(query, params)
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()
        
        result = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(result, safe=False)




class AssetCategoryDropdownView(APIView):
    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT id, name,
                        is_active
                    FROM asset_category
                    ORDER BY id ASC
                """)
                rows = cursor.fetchall()
                data = [{"id": row[0], "asset_category": row[1], "is_active":row[2]} for row in rows]

            return JsonResponse(data, safe=False)

        except Exception as e:
            return ApiResponse.exception_error('false',str(e))
        
class UserByPlant(APIView):
    def get(self, request):
        try:
            user_id = request.META.get("HTTP_X_USER_ID")

            if not user_id:
                return ApiResponse.validation_error('False', 'user_id is required')

            with connection.cursor() as cursor:
                # Get usertype first
                cursor.execute(
                    """
                    SELECT usertype 
                    FROM users_mst 
                    WHERE id = %s
                    """,
                    [user_id],
                )
                usertype_row = cursor.fetchone()

                if not usertype_row:
                    return ApiResponse.not_found_error('False','User not found')

                usertype = usertype_row[0]

                if usertype == 1:
                    # Admin (usertype=1) → show all plants
                    cursor.execute(
                        """
                        SELECT plant_id, plant_name
                        FROM plant_mst
                        ORDER BY plant_name ASC
                        """
                    )
                else:
                    # Normal user → only their plants
                    cursor.execute(
                        """
                        SELECT p.plant_id, p.plant_name
                        FROM users_plants up
                        JOIN plant_mst p ON up.plant_id = p.plant_id
                        WHERE up.user_id = %s
                        ORDER BY p.plant_name ASC;
                        """,
                        [user_id],
                    )

                rows = cursor.fetchall()

            # Build response list
            plants = [{"plant_id": r[0], "plant_name": r[1]} for r in rows]

            response_data = {"user_id": user_id, "usertype": usertype, "plants": plants}
            return ApiResponse.success('true','type_2',response_data)

        except Exception as e:
            return ApiResponse.exception_error('false',str(e))


class Currency(APIView):
    def get(self,request):
        with connection.cursor() as cursor:
            cursor.execute("SELECT id, currency FROM currency_mst WHERE is_active=true ORDER BY id ASC")
            columns=[col[0] for col in cursor.description]
            rows=cursor.fetchall()
        data=[dict(zip(columns,row))for row in rows]
        return JsonResponse(data,safe=False)
    

class Module(APIView):
    def get(self,request):
        with connection.cursor() as cursor:
            cursor.execute("SELECT id,module_name,is_active FROM module_master WHERE is_active=true ORDER BY id ASC")
            columns=[col[0]for col in cursor.description]
            rows=cursor.fetchall()
        data=[dict(zip(columns,row))for row in rows]
        return JsonResponse(data,safe=False)
    


class Station(APIView):
    def get(self,request):
        with connection.cursor()as cursor:
            cursor.execute("""
                        SELECT 
                        sm.id,
                        sm.station_name,
                        sm.assembly_id,
                        sa.main_assembly
                        FROM station_mst sm
                        LEFT JOIN main_assembly_mst sa ON sm.assembly_id=sa.id
                        WHERE sm.is_active=true
                        ORDER BY sm.id ASC""")
            columns=[col[0] for col in cursor.description]
            rows=cursor.fetchall()
        data=[dict(zip(columns,row))for row in rows]
        return JsonResponse(data,safe=False)
    
class SubAssembly(APIView):
    def get(self,request):
        with connection.cursor() as cursor:
            cursor.execute("""SELECT sam.id,sam.name,sam.station,sm.station_name,sam.is_active,sam.is_station
                           FROM sub_assembly_mst sam
                           LEFT JOIN station_mst sm ON sam.station=sm.id
                           WHERE sam.is_active=true
                           ORDER BY sam.id ASC""")
            columns=[col[0]for col in cursor.description]
            rows=cursor.fetchall()
        data=[dict(zip(columns,row))for row in rows]
        return JsonResponse(data,safe=False)