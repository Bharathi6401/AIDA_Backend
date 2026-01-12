from django.http import JsonResponse
from django.db import connection
import json
from rest_framework.views import APIView
from django.http import HttpResponse
from google.cloud import texttospeech
import re


class OperatorPanelDataAPI(APIView):
    """
    API to get all initial data for Operator Panel
    """

    def get(self, request):
        try:
            # 1. Get Plants
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT plant_id, plant_name 
                    FROM plant_mst 
                    WHERE is_active = true 
                    ORDER BY plant_name
                """
                )
                plants = cursor.fetchall()
                plants_list = [
                    {"plant_id": row[0], "plant_name": row[1]} for row in plants
                ]

            # 2. Get Assembly Types
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT id, name 
                    FROM assembly_type 
                    WHERE is_active = true 
                    ORDER BY id
                """
                )
                assembly_types = cursor.fetchall()
                assembly_types_list = [
                    {"id": row[0], "name": row[1]} for row in assembly_types
                ]

            return JsonResponse(
                {
                    "status": "success",
                    "data": {
                        "plants": plants_list,
                        "assembly_types": assembly_types_list,
                    },
                }
            )

        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=500)


# ============================
# MAIN ASSEMBLY APIs
# ============================


class MainAssemblyByPlantAPI(APIView):
    """
    API to get main assemblies by plant (POST method)
    """

    def post(self, request):
        try:
            data = json.loads(request.body)
            plant_id = data.get("plant_id")

            if not plant_id:
                return JsonResponse(
                    {"status": "error", "message": "plant_id is required"}, status=400
                )

            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT id, main_assembly 
                    FROM main_assembly_mst 
                    WHERE plant = %s AND is_active = true 
                    ORDER BY main_assembly
                """,
                    [plant_id],
                )

                main_assemblies = cursor.fetchall()
                main_assemblies_list = [
                    {"id": row[0], "name": row[1]} for row in main_assemblies
                ]

                return JsonResponse({"status": "success", "data": main_assemblies_list})

        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=500)


class StationsByMainAssemblyAPI(APIView):
    """
    API to get stations by main assembly (POST method)
    """

    def post(self, request):
        try:
            data = json.loads(request.body)
            main_assembly_id = data.get("main_assembly_id")

            if not main_assembly_id:
                return JsonResponse(
                    {"status": "error", "message": "main_assembly_id is required"},
                    status=400,
                )

            with connection.cursor() as cursor:
                # Get distinct stations used by vehicles in this main assembly
                cursor.execute(
                    """
                    SELECT DISTINCT sm.id, sm.station_name
                    FROM station_mst sm
                    WHERE sm.assembly_id = %s
                    ORDER BY sm.station_name
                """,
                    [main_assembly_id],
                )

                stations = cursor.fetchall()
                stations_list = [{"id": row[0], "name": row[1]} for row in stations]

                return JsonResponse({"status": "success", "data": stations_list})

        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=500)


class VehiclesByStationAPI(APIView):
    """
    API to get vehicles by station and main assembly
    """

    def post(self, request):
        try:
            data = json.loads(request.body)
            main_assembly_id = data.get("main_assembly_id")
            station_id = data.get("station_id")

            if not main_assembly_id or not station_id:
                return JsonResponse(
                    {
                        "status": "error",
                        "message": "main_assembly_id and station_id are required",
                    },
                    status=400,
                )

            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT vm.id, vm.name, vm.model_id, vm.vehicle_type, 
                           vm.department, masm.time as assembly_time
                    FROM vehicle_mst vm
                    INNER JOIN main_assembly_station_mapping masm ON vm.id = masm.vehicle_id
                    WHERE vm.assembly_id = %s 
                    AND masm.station = %s
                    AND vm.is_active = true
                    ORDER BY vm.name
                """,
                    [main_assembly_id, station_id],
                )

                vehicles = cursor.fetchall()
                vehicles_list = []

                for row in vehicles:
                    vehicles_list.append(
                        {
                            "id": row[0],
                            "name": row[1],
                            "model_id": row[2],
                            "vehicle_type": row[3],
                            "department": row[4],
                            "assembly_time": row[5],
                        }
                    )

                return JsonResponse({"status": "success", "data": vehicles_list})

        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=500)


class VehicleComponentsAPI(APIView):
    """
    API to get components for a specific vehicle at a specific station (Main Assembly)
    Now returns components in sequence order + station time
    """

    def post(self, request):
        try:
            data = json.loads(request.body)
            vehicle_id = data.get("vehicle_id")
            station_id = data.get("station_id")

            if not vehicle_id or not station_id:
                return JsonResponse(
                    {
                        "status": "error",
                        "message": "vehicle_id and station_id are required",
                    },
                    status=400,
                )

            with connection.cursor() as cursor:
                # Get station mapping ID + time
                cursor.execute(
                    """
                    SELECT masm.id, masm.time
                    FROM main_assembly_station_mapping masm
                    WHERE masm.vehicle_id = %s 
                    AND masm.station = %s
                """,
                    [vehicle_id, station_id],
                )

                mapping_result = cursor.fetchone()
                if not mapping_result:
                    return JsonResponse({"status": "success", "data": [], "time": None})

                station_mapping_id = mapping_result[0]
                station_time = mapping_result[1]  # <-- time fetched
                cursor.execute(
                    """
                    SELECT cm.id, cm.name, cm.torque, cm.part_number, 
                           cm.description, smc.count, smc.sequence
                    FROM station_mapping_component smc
                    INNER JOIN component_mst cm ON smc.component = cm.id
                    WHERE smc.station_mapping_id = %s
                    AND cm.is_active = true
                    ORDER BY 
                        CASE 
                            WHEN smc.sequence IS NULL THEN 999999 
                            ELSE smc.sequence 
                        END,
                        cm.name
                """,
                    [station_mapping_id],
                )

                components = cursor.fetchall()
                components_list = []

                for row in components:
                    components_list.append(
                        {
                            "id": row[0],
                            "name": row[1],
                            "torque": row[2],
                            "part_number": row[3],
                            "description": row[4],
                            "count": row[5],
                            "sequence": row[6],
                        }
                    )

                return JsonResponse(
                    {
                        "status": "success",
                        "time": station_time,  # <-- Added here in response
                        "data": components_list,
                    }
                )

        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=500)


# ============================
# SUB ASSEMBLY APIs
# ============================


class SubAssembliesByStationAPI(APIView):
    """
    API to get sub-assemblies by station (POST method)
    """

    def post(self, request):
        try:
            data = json.loads(request.body)
            station_id = data.get("station_id")

            if not station_id:
                return JsonResponse(
                    {"status": "error", "message": "station_id is required"}, status=400
                )

            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT id, name 
                    FROM sub_assembly_mst 
                    WHERE station = %s 
                    AND is_active = true 
                    ORDER BY name
                """,
                    [station_id],
                )

                sub_assemblies = cursor.fetchall()
                sub_assemblies_list = [
                    {"id": row[0], "name": row[1]} for row in sub_assemblies
                ]

                return JsonResponse({"status": "success", "data": sub_assemblies_list})

        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=500)


class SubAssemblyStationsAPI(APIView):
    """
    API to get sub-assembly stations by sub-assembly (POST method)
    """

    def post(self, request):
        try:
            data = json.loads(request.body)
            sub_assembly_id = data.get("sub_assembly_id")

            if not sub_assembly_id:
                return JsonResponse(
                    {"status": "error", "message": "sub_assembly_id is required"},
                    status=400,
                )

            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT id, name 
                    FROM sub_assembly_station 
                    WHERE sub_assembly_id = %s 
                    AND is_active = true 
                    ORDER BY name
                """,
                    [sub_assembly_id],
                )

                sub_assembly_stations = cursor.fetchall()
                sub_assembly_stations_list = [
                    {"id": row[0], "name": row[1]} for row in sub_assembly_stations
                ]

                return JsonResponse(
                    {"status": "success", "data": sub_assembly_stations_list}
                )

        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=500)


class SubAssembliesVehiclesAPI(APIView):
    """
    API to get vehicles by sub-assembly station (POST method)
    """

    def post(self, request):
        try:
            data = json.loads(request.body)
            sub_assembly_station_id = data.get("sub_assembly_station_id")

            if not sub_assembly_station_id:
                return JsonResponse(
                    {
                        "status": "error",
                        "message": "sub_assembly_station_id is required",
                    },
                    status=400,
                )

            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT vm.id, vm.name, vm.model_id, vm.vehicle_type, 
                           vm.department, sasm.time
                    FROM vehicle_mst vm
                    INNER JOIN sub_assembly_station_mapping sasm ON vm.id = sasm.vehicle_id
                    WHERE sasm.station_id = %s
                    AND vm.is_active = true
                    ORDER BY vm.name
                """,
                    [sub_assembly_station_id],
                )

                vehicles = cursor.fetchall()
                vehicles_list = []

                for row in vehicles:
                    vehicles_list.append(
                        {
                            "id": row[0],
                            "name": row[1],
                            "model_id": row[2],
                            "vehicle_type": row[3],
                            "department": row[4],
                            "assembly_time": row[5],
                        }
                    )

                return JsonResponse({"status": "success", "data": vehicles_list})

        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=500)


class SubAssemblyVehicleComponentsAPI(APIView):
    """
    API to get components for a specific vehicle at a specific sub-assembly station
    Now returns components in sequence order + station time
    """

    def post(self, request):
        try:
            data = json.loads(request.body)
            vehicle_id = data.get("vehicle_id")
            sub_assembly_station_id = data.get("sub_assembly_station_id")

            if not vehicle_id or not sub_assembly_station_id:
                return JsonResponse(
                    {
                        "status": "error",
                        "message": "vehicle_id and sub_assembly_station_id are required",
                    },
                    status=400,
                )

            with connection.cursor() as cursor:
                # Get sub-assembly station mapping ID + time
                cursor.execute(
                    """
                    SELECT sasm.id, sasm.time
                    FROM sub_assembly_station_mapping sasm
                    WHERE sasm.vehicle_id = %s 
                    AND sasm.station_id = %s
                """,
                    [vehicle_id, sub_assembly_station_id],
                )

                mapping_result = cursor.fetchone()
                if not mapping_result:
                    return JsonResponse({"status": "success", "data": [], "time": None})

                station_mapping_id = mapping_result[0]
                station_time = mapping_result[1]  # <-- fetched time value

                # Get components for this mapping - ORDER BY sequence
                cursor.execute(
                    """
                    SELECT 
                        cm.id, 
                        cm.name, 
                        cm.torque, 
                        cm.part_number, 
                        cm.description, 
                        sasmc.count,
                        sasmc.sequence
                    FROM sub_assembly_station_mapping_component sasmc
                    INNER JOIN component_mst cm ON sasmc.component = cm.id
                    WHERE sasmc.sub_assembly_station_mapping = %s
                    AND cm.is_active = true
                    ORDER BY 
                        COALESCE(sasmc.sequence, 999999),
                        cm.name
                """,
                    [station_mapping_id],
                )

                components = cursor.fetchall()
                components_list = []

                for row in components:
                    components_list.append(
                        {
                            "id": row[0],
                            "name": row[1],
                            "torque": row[2],
                            "part_number": row[3],
                            "description": row[4],
                            "count": row[5],
                            "sequence": row[6],
                        }
                    )

                return JsonResponse(
                    {
                        "status": "success",
                        "time": station_time,  # <-- Added in response
                        "data": components_list,
                    }
                )

        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=500)


# ============================
# UNIFIED APIs
# ============================

# class OperatorPanelAllDataAPI(APIView):
#     """
#     API to get all data in one call for Operator Panel (POST method)
#     """
#     def post(self, request):
#         try:
#             data = json.loads(request.body)
#             plant_id = data.get('plant_id')
#             assembly_type_id = data.get('assembly_type_id')
#             main_assembly_id = data.get('main_assembly_id')
#             station_id = data.get('station_id')
#             sub_assembly_id = data.get('sub_assembly_id')
#             sub_assembly_station_id = data.get('sub_assembly_station_id')
#             vehicle_id = data.get('vehicle_id')

#             result = {}

#             with connection.cursor() as cursor:
#                 # Get Plants
#                 cursor.execute("""
#                     SELECT plant_id, plant_name
#                     FROM plant_mst
#                     WHERE is_active = true
#                     ORDER BY plant_name
#                 """)
#                 plants = cursor.fetchall()
#                 result['plants'] = [{'plant_id': row[0], 'plant_name': row[1]} for row in plants]

#                 # Get Assembly Types
#                 cursor.execute("""
#                     SELECT id, name
#                     FROM assembly_type
#                     WHERE is_active = true
#                     ORDER BY id
#                 """)
#                 assembly_types = cursor.fetchall()
#                 result['assembly_types'] = [{'id': row[0], 'name': row[1]} for row in assembly_types]

#                 # Get Main Assemblies if plant is provided and assembly_type is Main Assembly (id: 1)
#                 if plant_id and assembly_type_id == '1':
#                     cursor.execute("""
#                         SELECT id, main_assembly
#                         FROM main_assembly_mst
#                         WHERE plant = %s AND is_active = true
#                         ORDER BY main_assembly
#                     """, [plant_id])
#                     main_assemblies = cursor.fetchall()
#                     result['main_assemblies'] = [{'id': row[0], 'name': row[1]} for row in main_assemblies]

#                     # Get Stations if main assembly is provided
#                     if main_assembly_id:
#                         cursor.execute("""
#                             SELECT DISTINCT sm.id, sm.station_name
#                             FROM station_mst sm
#                             INNER JOIN main_assembly_station_mapping masm ON sm.id = masm.station
#                             INNER JOIN vehicle_mst vm ON masm.vehicle_id = vm.id
#                             WHERE vm.assembly_id = %s
#                             ORDER BY sm.station_name
#                         """, [main_assembly_id])
#                         stations = cursor.fetchall()
#                         result['stations'] = [{'id': row[0], 'name': row[1]} for row in stations]

#                         # Get Vehicles if station is provided
#                         if station_id:
#                             cursor.execute("""
#                                 SELECT vm.id, vm.name, vm.model_id, masm.time as assembly_time
#                                 FROM vehicle_mst vm
#                                 INNER JOIN main_assembly_station_mapping masm ON vm.id = masm.vehicle_id
#                                 WHERE vm.assembly_id = %s
#                                 AND masm.station = %s
#                                 AND vm.is_active = true
#                                 ORDER BY vm.name
#                             """, [main_assembly_id, station_id])
#                             vehicles = cursor.fetchall()
#                             result['vehicles'] = [{
#                                 'id': row[0],
#                                 'name': row[1],
#                                 'model_id': row[2],
#                                 'assembly_time': row[3]
#                             } for row in vehicles]

#                             # Get Components if vehicle is provided
#                             if vehicle_id:
#                                 # Get station mapping ID
#                                 cursor.execute("""
#                                     SELECT masm.id
#                                     FROM main_assembly_station_mapping masm
#                                     WHERE masm.vehicle_id = %s
#                                     AND masm.station = %s
#                                 """, [vehicle_id, station_id])

#                                 mapping_result = cursor.fetchone()
#                                 if mapping_result:
#                                     station_mapping_id = mapping_result[0]

#                                     cursor.execute("""
#                                         SELECT cm.id, cm.name, cm.torque, cm.part_number,
#                                                cm.description, smc.count
#                                         FROM station_mapping_component smc
#                                         INNER JOIN component_mst cm ON smc.component = cm.id
#                                         WHERE smc.station_mapping_id = %s
#                                         AND cm.is_active = true
#                                         ORDER BY cm.name
#                                     """, [station_mapping_id])

#                                     components = cursor.fetchall()
#                                     result['components'] = [{
#                                         'id': row[0],
#                                         'name': row[1],
#                                         'torque': row[2],
#                                         'part_number': row[3],
#                                         'description': row[4],
#                                         'count': row[5]
#                                     } for row in components]

#                 # Get Sub Assemblies if plant is provided and assembly_type is Sub Assembly (id: 2)
#                 elif plant_id and assembly_type_id == '2':
#                     # Get stations for this plant
#                     cursor.execute("""
#                         SELECT sm.id, sm.station_name
#                         FROM station_mst sm
#                         WHERE sm.is_active = true
#                         ORDER BY sm.station_name
#                     """)
#                     stations = cursor.fetchall()
#                     result['stations'] = [{'id': row[0], 'name': row[1]} for row in stations]

#                     # Get Sub Assemblies if station is provided
#                     if station_id:
#                         cursor.execute("""
#                             SELECT id, name
#                             FROM sub_assembly_mst
#                             WHERE station = %s
#                             AND is_active = true
#                             ORDER BY name
#                         """, [station_id])
#                         sub_assemblies = cursor.fetchall()
#                         result['sub_assemblies'] = [{'id': row[0], 'name': row[1]} for row in sub_assemblies]

#                         # Get Sub Assembly Stations if sub_assembly is provided
#                         if sub_assembly_id:
#                             cursor.execute("""
#                                 SELECT id, name
#                                 FROM sub_assembly_station
#                                 WHERE sub_assembly_id = %s
#                                 AND is_active = true
#                                 ORDER BY name
#                             """, [sub_assembly_id])
#                             sub_assembly_stations = cursor.fetchall()
#                             result['sub_assembly_stations'] = [{'id': row[0], 'name': row[1]} for row in sub_assembly_stations]

#                             # Get Vehicles if sub_assembly_station is provided
#                             if sub_assembly_station_id:
#                                 cursor.execute("""
#                                     SELECT vm.id, vm.name, vm.model_id, sasm.time as assembly_time
#                                     FROM vehicle_mst vm
#                                     INNER JOIN sub_assembly_station_mapping sasm ON vm.id = sasm.vehicle_id
#                                     WHERE sasm.station_id = %s
#                                     AND vm.is_active = true
#                                     ORDER BY vm.name
#                                 """, [sub_assembly_station_id])
#                                 vehicles = cursor.fetchall()
#                                 result['vehicles'] = [{
#                                     'id': row[0],
#                                     'name': row[1],
#                                     'model_id': row[2],
#                                     'assembly_time': row[3]
#                                 } for row in vehicles]

#                                 # Get Components if vehicle is provided
#                                 if vehicle_id:
#                                     # Get sub-assembly station mapping ID
#                                     cursor.execute("""
#                                         SELECT sasm.id
#                                         FROM sub_assembly_station_mapping sasm
#                                         WHERE sasm.vehicle_id = %s
#                                         AND sasm.station_id = %s
#                                     """, [vehicle_id, sub_assembly_station_id])

#                                     mapping_result = cursor.fetchone()
#                                     if mapping_result:
#                                         station_mapping_id = mapping_result[0]

#                                         cursor.execute("""
#                                             SELECT cm.id, cm.name, cm.torque, cm.part_number,
#                                                    cm.description, sasmc.count
#                                             FROM sub_assembly_station_mapping_component sasmc
#                                             INNER JOIN component_mst cm ON sasmc.component = cm.id
#                                             WHERE sasmc.sub_assembly_station_mapping = %s
#                                             AND cm.is_active = true
#                                             ORDER BY cm.name
#                                         """, [station_mapping_id])

#                                         components = cursor.fetchall()
#                                         result['components'] = [{
#                                             'id': row[0],
#                                             'name': row[1],
#                                             'torque': row[2],
#                                             'part_number': row[3],
#                                             'description': row[4],
#                                             'count': row[5]
#                                         } for row in components]

#             return JsonResponse({
#                 'status': 'success',
#                 'data': result
#             })

#         except Exception as e:
#             return JsonResponse({
#                 'status': 'error',
#                 'message': str(e)
#             }, status=500)


class SubAssembliesByPlantAPI(APIView):
    """
    API to get sub-assemblies by plant (POST method)
    """

    def post(self, request):
        try:
            data = json.loads(request.body)
            plant_id = data.get("plant_id")

            if not plant_id:
                return JsonResponse(
                    {"status": "error", "message": "plant_id is required"}, status=400
                )

            with connection.cursor() as cursor:
                cursor.execute(
                    """
                SELECT DISTINCT 
                    sam.id, 
                    sam.name, 
                    sam.is_station
                FROM sub_assembly_mst sam
                LEFT JOIN station_mst sm ON sam.station = sm.id
                LEFT JOIN main_assembly_mst mam ON sm.assembly_id = mam.id
                WHERE mam.plant = %s
                AND sam.is_active = true
                ORDER BY sam.name
            """,
                    [plant_id],
                )

                sub_assemblies = cursor.fetchall()
                sub_assemblies_list = [
                    {"id": row[0], "name": row[1], "is_station": row[2]}
                    for row in sub_assemblies
                ]

                return JsonResponse({"status": "success", "data": sub_assemblies_list})

        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=500)


from django.http import JsonResponse
from django.db import connection
from rest_framework.views import APIView
import json


class UserVehiclesCombinedAPI(APIView):
    """
    API to get vehicles for a logged-in user using a single combined query
    - assembly_type: 1=Main, 2=Sub (NOT assembly_id from vehicle_mst!)
    - station_type: 1=Main Station, 2=Sub Assembly, 3=Sub Assembly Station
    """

    def post(self, request):
        try:
            # 1️⃣ Get user_id from header
            user_id = request.META.get("HTTP_X_USER_ID")

            if not user_id:
                return JsonResponse(
                    {"status": "error", "message": "X-User-ID header is required"},
                    status=400,
                )

            try:
                user_id = int(user_id)
            except (ValueError, TypeError):
                return JsonResponse(
                    {"status": "error", "message": "Invalid X-User-ID"}, status=400
                )

            vehicles_list = []
            stations_by_type = {}
            total_stations = 0

            with connection.cursor() as cursor:

                # ======================================================
                # 2️⃣ VEHICLE QUERY - CORRECT ASSEMBLY_TYPE
                # ======================================================
                if user_id == 1:
                    # 🔥 ADMIN → ALL stations
                    cursor.execute(
                        """
                        -- ===========================================
                        -- 1. MAIN ASSEMBLY VEHICLES (assembly_type = 1)
                        -- ===========================================
                        SELECT 
                            vm.id, 
                            vm.name, 
                            vm.model_id, 
                            vm.vehicle_type,
                            vm.department, 
                            masm.time AS assembly_time,
                            1 AS station_type,           -- Main Station
                            masm.station AS station_id,
                            vm.assembly_id AS assembly_id,
                            1 AS assembly_type,          -- FIXED: Main Assembly = 1
                            'main_assembly' AS station_category
                        FROM main_assembly_station_mapping masm
                        INNER JOIN vehicle_mst vm ON masm.vehicle_id = vm.id
                        WHERE vm.is_active = true

                        UNION ALL

                        -- ===========================================
                        -- 2. SUB ASSEMBLY VEHICLES (assembly_type = 2)
                        --    Both Sub Assembly and Sub Assembly Station
                        -- ===========================================
                        
                        -- 2a) SUB ASSEMBLY WITH STATION (station_type = 3, assembly_type = 2)
                        SELECT 
                            vm.id, 
                            vm.name, 
                            vm.model_id, 
                            vm.vehicle_type,
                            vm.department, 
                            sasm.time AS assembly_time,
                            3 AS station_type,           -- Sub Assembly Station
                            sasm.station_id AS station_id,
                            vm.assembly_id AS assembly_id,
                            2 AS assembly_type,          -- FIXED: Sub Assembly = 2
                            'sub_assembly' AS station_category
                        FROM sub_assembly_station_mapping sasm
                        INNER JOIN vehicle_mst vm ON sasm.vehicle_id = vm.id
                        INNER JOIN sub_assembly_station sas ON sasm.station_id = sas.id
                        INNER JOIN sub_assembly_mst sam ON sas.sub_assembly_id = sam.id
                        WHERE sam.is_station = true
                          AND vm.is_active = true

                        UNION ALL

                        -- 2b) SUB ASSEMBLY WITHOUT STATION (station_type = 2, assembly_type = 2)
                        SELECT 
                            vm.id, 
                            vm.name, 
                            vm.model_id, 
                            vm.vehicle_type,
                            vm.department, 
                            sasm.time AS assembly_time,
                            2 AS station_type,           -- Sub Assembly (no station)
                            sasm.station_id AS station_id,
                            vm.assembly_id AS assembly_id,
                            2 AS assembly_type,          -- FIXED: Sub Assembly = 2
                            'sub_assembly' AS station_category
                        FROM sub_assembly_station_mapping sasm
                        INNER JOIN vehicle_mst vm ON sasm.vehicle_id = vm.id
                        INNER JOIN sub_assembly_mst sam ON sasm.station_id = sam.id
                        WHERE sam.is_station = false
                          AND vm.is_active = true

                        ORDER BY station_type, station_id, name
                    """
                    )

                else:
                    # 👤 NORMAL USER → assigned stations only
                    cursor.execute(
                        """
                        -- ===========================================
                        -- 1. MAIN ASSEMBLY VEHICLES (assembly_type = 1)
                        -- ===========================================
                        SELECT 
                            vm.id, 
                            vm.name, 
                            vm.model_id, 
                            vm.vehicle_type,
                            vm.department, 
                            masm.time AS assembly_time,
                            usa.station_type,
                            usa.station_id,
                            vm.assembly_id AS assembly_id,
                            1 AS assembly_type,          -- FIXED: Main Assembly = 1
                            'main_assembly' AS station_category
                        FROM user_station_assignment usa
                        INNER JOIN main_assembly_station_mapping masm
                            ON usa.station_id = masm.station
                        INNER JOIN vehicle_mst vm
                            ON masm.vehicle_id = vm.id
                        WHERE usa.user_id = %s
                          AND usa.station_type = 1       -- Only Main Stations
                          AND vm.is_active = true

                        UNION ALL

                        -- ===========================================
                        -- 2. SUB ASSEMBLY VEHICLES (assembly_type = 2)
                        --    Both station_type 2 and 3 use assembly_type = 2
                        -- ===========================================
                        SELECT 
                            vm.id, 
                            vm.name, 
                            vm.model_id, 
                            vm.vehicle_type,
                            vm.department, 
                            sasm.time AS assembly_time,
                            usa.station_type,
                            usa.station_id,
                            vm.assembly_id AS assembly_id,
                            2 AS assembly_type,          -- FIXED: Sub Assembly = 2
                            'sub_assembly' AS station_category
                        FROM user_station_assignment usa
                        INNER JOIN sub_assembly_station_mapping sasm
                            ON usa.station_id = sasm.station_id
                        INNER JOIN vehicle_mst vm
                            ON sasm.vehicle_id = vm.id
                        WHERE usa.user_id = %s
                          AND usa.station_type IN (2, 3)  -- Both Sub Assembly types
                          AND vm.is_active = true

                        ORDER BY station_type, station_id, name
                    """,
                        [user_id, user_id],
                    )

                vehicles = cursor.fetchall()

                # ======================================================
                # 3️⃣ PROCESS RESULTS
                # ======================================================
                for row in vehicles:
                    vehicle_data = {
                        "id": row[0],
                        "name": row[1],
                        "model_id": row[2],
                        "vehicle_type": row[3],
                        "department": row[4],
                        "assembly_time": row[5],
                        "station_type": row[6],      # 1, 2, or 3
                        "station_id": row[7],
                        "assembly_id": row[8],       # From vehicle_mst.assembly_id (e.g., 54)
                        "assembly_type": row[9],     # FIXED: 1=Main, 2=Sub
                        "station_category": row[10],
                    }
                    vehicles_list.append(vehicle_data)

                # ======================================================
                # 4️⃣ STATION SUMMARY
                # ======================================================
                if user_id == 1:
                    cursor.execute(
                        """
                        -- Count stations by type for ADMIN
                        SELECT 1 AS station_type, COUNT(DISTINCT station) 
                        FROM main_assembly_station_mapping
                        
                        UNION ALL
                        
                        -- Sub Assembly Stations (type 3)
                        SELECT 3 AS station_type, COUNT(DISTINCT sasm.station_id)
                        FROM sub_assembly_station_mapping sasm
                        INNER JOIN sub_assembly_station sas ON sasm.station_id = sas.id
                        INNER JOIN sub_assembly_mst sam ON sas.sub_assembly_id = sam.id
                        WHERE sam.is_station = true
                        
                        UNION ALL
                        
                        -- Sub Assemblies without stations (type 2)
                        SELECT 2 AS station_type, COUNT(DISTINCT sasm.station_id)
                        FROM sub_assembly_station_mapping sasm
                        INNER JOIN sub_assembly_mst sam ON sasm.station_id = sam.id
                        WHERE sam.is_station = false
                    """
                    )
                else:
                    cursor.execute(
                        """
                        SELECT station_type, COUNT(*)
                        FROM user_station_assignment
                        WHERE user_id = %s
                        GROUP BY station_type
                    """,
                        [user_id],
                    )

                station_counts = cursor.fetchall()

                for station_type, count in station_counts:
                    stations_by_type[str(station_type)] = count
                    total_stations += count

            # ======================================================
            # 5️⃣ RESPONSE
            # ======================================================
            return JsonResponse(
                {
                    "status": "success",
                    "data": vehicles_list,
                    "summary": {
                        "total_vehicles": len(vehicles_list),
                        "total_stations": total_stations,
                        "stations_by_type": stations_by_type,
                    },
                }
            )

        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=500)


GOOGLE_VOICE_CONFIG = {
    "ta-IN": {
        "voice": "ta-IN-Wavenet-A",
        "rate": 0.95,
    },
    "hi-IN": {
        "voice": "hi-IN-Wavenet-A",
        "rate": 1.0,
    },
    "en-US": {
        "voice": "en-US-Wavenet-D",
        "rate": 1.0,
    },
}


def normalize_text(text: str, language: str) -> str:
    text = text.strip()

    if language == "ta-IN":
        text = text.replace("&", " மற்றும் ")

        replacements = {
            "LH": "இடது பக்கம்",
            "RH": "வலது பக்கம்",
            "LHS": "இடது பக்கம்",
            "RHS": "வலது பக்கம்",
            "mm": "மில்லி மீட்டர்",
            "Nm": "நியூட்டன் மீட்டர்",
        }

    elif language == "hi-IN":
        replacements = {
            "&": " और ",
            "LH": "बायाँ",
            "RH": "दायाँ",
        }

    else:  # English
        replacements = {
            "&": " and ",
            "LH": "left hand",
            "RH": "right hand",
        }

    for k, v in replacements.items():
        text = re.sub(rf"\b{k}\b", v, text)

    return re.sub(r"\s+", " ", text)


class PollyTTSView(APIView):
    """
    Google TTS implementation
    (kept same class name to avoid frontend changes)
    """

    def post(self, request):
        text = request.data.get("text", "").strip()
        language = request.data.get("language", "en-US")
        config = GOOGLE_VOICE_CONFIG.get(language)

        if not config:
            raise ValueError("Unsupported language for Google TTS")

        if not text:
            return JsonResponse({"error": "Text is required"}, status=400)

        if len(text) > 5000:  # Google limit
            text = text[:5000]

        try:
            client = texttospeech.TextToSpeechClient()
            ssml = f"""
            <speak>
            <lang xml:lang="{language}">
                {text}
            </lang>
            </speak>
            """

            synthesis_input = texttospeech.SynthesisInput(ssml=ssml)

            voice = texttospeech.VoiceSelectionParams(
                language_code=language,
                name=config["voice"],
                ssml_gender=texttospeech.SsmlVoiceGender.FEMALE,
            )

            audio_config = texttospeech.AudioConfig(
                audio_encoding=texttospeech.AudioEncoding.MP3,
                speaking_rate=config["rate"],
            )

            response = client.synthesize_speech(
                input=synthesis_input,
                voice=voice,
                audio_config=audio_config,
            )

            return HttpResponse(
                response.audio_content,
                content_type="audio/mpeg",
                headers={"Content-Disposition": "inline; filename=tts.mp3"},
            )

        except Exception as e:
            return JsonResponse(
                {"error": "Google TTS failed", "details": str(e)},
                status=500,
            )
