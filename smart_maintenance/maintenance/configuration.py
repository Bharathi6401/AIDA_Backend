from django.db import connection
from rest_framework.views import APIView
from django.http import JsonResponse
from smart_maintenance.response import *


class Designation(APIView):
    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT designation_id, designation_name, user_type_id,is_active FROM public.designation_mst ORDER BY designation_id ASC"
                )
                columns = [col[0] for col in cursor.description]
                rows = cursor.fetchall()

            data = [dict(zip(columns, row)) for row in rows]
            return ApiResponse.success("true", "type_2", data)

        except Exception as e:
            return ApiResponse.exception_error("false", str(e))


class Department(APIView):
    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT department_id,department_name,is_active FROM public.department_mst ORDER BY department_id ASC"
                )
                columns = [col[0] for col in cursor.description]
                rows = cursor.fetchall()
            data = [dict(zip(columns, row)) for row in rows]
            return ApiResponse.success("true", "type_2", data)

        except Exception as e:
            return ApiResponse.exception_error("false", str(e))


class Employment(APIView):
    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT employment_id, employment_type, is_active FROM employment_mst ORDER BY employment_id ASC"
                )
                columns = [col[0] for col in cursor.description]
                rows = cursor.fetchall()

            data = [dict(zip(columns, row)) for row in rows]
            return ApiResponse.success("true", "type_2", data)

        except Exception as e:
            return ApiResponse.exception_error("false", str(e))


class Plant(APIView):
    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                               SELECT 
                                pm.plant_id, 
                                pm.plant_name, 
                                pm.is_active, 
                                pm.plant_location, 
                                pm.plant_type,
                                pt.plant_type AS plant_type_name,
                                pm.address,
                                pm.pincode,
                                pm.gst_number,
                                pm.business_registration_number,
                                pm.plant_manager,
                                um.username AS manager_name,
                                pm.day_start_time
                            FROM plant_mst pm 
                            INNER JOIN plant_type pt ON pm.plant_type=pt.id
                            INNER JOIN users_mst um ON pm.plant_manager=um.id
                            ORDER BY pm.plant_id ASC"""
                )

                columns = [col[0] for col in cursor.description]
                rows = cursor.fetchall()

            data = [dict(zip(columns, row)) for row in rows]
            return ApiResponse.success("true", "type_2", data)

        except Exception as e:
            return ApiResponse.exception_error("false", str(e))


class Line(APIView):
    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT 
                        l.line_id, 
                        l.line_name,
                        l.is_active,
                        l.area_id,
                        am.area_name,
                        l.line_supervisor,
                        um.username AS line_Supervisor_Name
                    FROM 
                        line_mst l
                    INNER JOIN 
                        area_mst am ON l.area_id = am.area_id
                    INNER JOIN
                        users_mst um ON l.line_supervisor = um.id
                    ORDER BY 
                        l.line_id ASC
                """
                )
                columns = [col[0] for col in cursor.description]
                rows = cursor.fetchall()

            data = [dict(zip(columns, row)) for row in rows]
            return ApiResponse.success("true", "type_2", data)

        except Exception as e:
            return ApiResponse.exception_error("false", str(e))


class Shift(APIView):
    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    """SELECT 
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
                """
                )
                columns = [col[0] for col in cursor.description]
                rows = cursor.fetchall()
            data = [dict(zip(columns, row)) for row in rows]
            return ApiResponse.success("true", "type_2", data)

        except Exception as e:
            return ApiResponse.exception_error("false", str(e))


class Fault(APIView):
    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT fm.fault_id, fm.fault_name, fm.is_active, fm.user_id FROM public.fault_mst fm WHERE fm.is_active=true ORDER BY fault_id ASC"
                )
                columns = [col[0] for col in cursor.description]
                rows = cursor.fetchall()
            data = [dict(zip(columns, row)) for row in rows]
            return ApiResponse.success("true", "type_2", data)

        except Exception as e:
            return ApiResponse.exception_error("false", str(e))


class Area(APIView):
    def get(self, request):
        try:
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
                    INNER JOIN plant_mst p ON a.plant = p.plant_id
                    INNER JOIN users_mst u ON a.area_supervisor = u.id
                    ORDER BY a.area_name ASC
                    """
                )
                columns = [col[0] for col in cursor.description]
                rows = cursor.fetchall()

            data = [dict(zip(columns, row)) for row in rows]
            return ApiResponse.success("true", "type_2", data)

        except Exception as e:
            return ApiResponse.exception_error("false", str(e))


class AllUser(APIView):
    def get(self, request):
        try:
            with connection.cursor() as cursor:
                # Modify the SQL query to exclude the user with id = 1
                cursor.execute(
                    """
                    SELECT id, username, employee_id 
                    FROM public.users_mst 
                    WHERE id != 1
                    ORDER BY id ASC
                """
                )
                columns = [col[0] for col in cursor.description]
                rows = cursor.fetchall()

            # Convert rows into a dictionary format
            data = [dict(zip(columns, row)) for row in rows]
            return ApiResponse.success("true", "type_2", data)

        except Exception as e:
            return ApiResponse.exception_error("false", str(e))


class Planttype(APIView):
    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT id,plant_type,is_active FROM public.plant_type ORDER BY id ASC"
                )
                columns = [col[0] for col in cursor.description]
                rows = cursor.fetchall()
            data = [dict(zip(columns, row)) for row in rows]
            return ApiResponse.success("true", "type_2", data)

        except Exception as e:
            return ApiResponse.exception_error("false", str(e))


class Assetcategory(APIView):
    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT id, name,
                        is_active
                    FROM asset_category
                    ORDER BY id ASC
                """
                )
                rows = cursor.fetchall()
                data = [
                    {"id": row[0], "asset_category": row[1], "is_active": row[2]}
                    for row in rows
                ]

            # return JsonResponse(data, safe=False)
            return ApiResponse.success("true", "type_2", data)

        except Exception as e:
            return ApiResponse.exception_error("False", str(e))


class Station(APIView):
    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT 
                        s.id,
                        s.station_name,
                        s.assembly_id,
                        sa.main_assembly,
                        s.is_active,
                        s.is_sub_assembly
                    FROM 
                        station_mst s
                    LEFT JOIN 
                        main_assembly_mst sa ON s.assembly_id = sa.id
                    ORDER BY 
                        s.id ASC
                """
                )
                columns = [col[0] for col in cursor.description]
                rows = cursor.fetchall()

            data = [dict(zip(columns, row)) for row in rows]
            return ApiResponse.success("true", "type_2", data)

        except Exception as e:
            return ApiResponse.exception_error("false", str(e))


class Assembly(APIView):
    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT 
                        ma.id,
                        ma.main_assembly,
                        ma.is_active,
                        ma.plant,
                        pm.plant_name         
                    FROM 
                        main_assembly_mst ma
                    LEFT JOIN 
                        plant_mst pm ON ma.plant=pm.plant_id
                    ORDER BY 
                        ma.id ASC
                """
                )
                columns = [col[0] for col in cursor.description]
                rows = cursor.fetchall()

            data = [dict(zip(columns, row)) for row in rows]
            return ApiResponse.success("true", "type_2", data)

        except Exception as e:
            return ApiResponse.exception_error("false", str(e))


class Vehicletype(APIView):
    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT 
                        id, 
                        name, 
                        is_active
                    FROM 
                        vehicle_type
                    ORDER BY id ASC
                """
                )
                columns = [col[0] for col in cursor.description]
                rows = cursor.fetchall()

            data = [dict(zip(columns, row)) for row in rows]
            return ApiResponse.success("true", "type_2", data)

        except Exception as e:
            return ApiResponse.exception_error("false", str(e))


class EnergysourceView(APIView):
    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT 
                        es.id,
                        es.name,
                        es.unit,
                        es.cost_per_unit,
                        es.currency,
                        cm.currency AS currency_name,
                        es.is_active,
                        es.is_renewable
                    FROM 
                        energy_sources es
                    INNER JOIN currency_mst cm ON es.currency=cm.id
                    ORDER BY id ASC
                """
                )
                columns = [col[0] for col in cursor.description]
                rows = cursor.fetchall()

            data = [dict(zip(columns, row)) for row in rows]
            return ApiResponse.success("true", "energy_sources_list", data)

        except Exception as e:
            return ApiResponse.exception_error("false", str(e))


class MTTR_MTBF(APIView):
    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    """SELECT 
                            mm.id,
                            mm.mttr,
                            mm.mtbf,
                            mm.is_active,
                            mm.plant,
                            pm.plant_name
                            FROM mttr_mtbf_limits mm
                    INNER JOIN plant_mst pm ON mm.plant=pm.plant_id ORDER BY id ASC
                """
                )
                columns = [col[0] for col in cursor.description]
                rows = cursor.fetchall()
            data = [dict(zip(columns, row)) for row in rows]
            return ApiResponse.success("true", "mttr_mtbf_list", data)
        except Exception as e:
            return ApiResponse.exception_error("false", str(e))


class Subassembly(APIView):
    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                            SELECT
                               sam.id,
                               sam.name,
                               sam.station,
                               sm.station_name AS station_name,
                               sam.is_active,
                               sam.is_station
                            FROM sub_assembly_mst sam
                            LEFT JOIN station_mst sm ON sam.station=sm.id"""
                )
                columns = [col[0] for col in cursor.description]
                rows = cursor.fetchall()
            data = [dict(zip(columns, row)) for row in rows]
            return ApiResponse.success("true", "type_2", data)
        except Exception as e:
            return ApiResponse.exception_error("false", str(e))


class SubAssemblystation(APIView):
    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    """SELECT sa.id,sa.name,sa.sub_assembly_id,sam.name AS sub_assembly_name,sa.is_active
                               FROM sub_assembly_station sa 
                               LEFT JOIN sub_assembly_mst sam ON sa.sub_assembly_id=sam.id
                                """
                )
                columns = [col[0] for col in cursor.description]
                rows = cursor.fetchall()
            data = [dict(zip(columns, row)) for row in rows]
            return ApiResponse.success("true", "type_2", data)
        except Exception as e:
            return ApiResponse.exception_error("false", str(e))


class VehicleModel(APIView):
    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    """SELECT id,name,is_active
                               FROM vehicle_model """
                )
                columns = [col[0] for col in cursor.description]
                rows = cursor.fetchall()
            data = [dict(zip(columns, row)) for row in rows]
            return ApiResponse.success("true", "type_2", data)
        except Exception as e:
            return ApiResponse.exception_error("false", str(e))
