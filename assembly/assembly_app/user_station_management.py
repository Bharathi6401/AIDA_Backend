from django.db import connection
from django.http import JsonResponse
from rest_framework.views import APIView
import json
from datetime import datetime

class UserStationManagementAPI(APIView):
    """
    API to list all users with their plants and station assignments
    Each user can have multiple plants and multiple stations
    Excludes users with usertype = 1
    """
    
    def get(self, request):
        try:
            with connection.cursor() as cursor:
                query = """
                -- Get user details with multiple plants (exclude usertype = 1)
                WITH user_plants AS (
                    SELECT 
                        um.id as user_id,
                        um.username,
                        um.usertype,
                        JSON_AGG(
                            DISTINCT JSONB_BUILD_OBJECT(
                                'plant_id', up.plant_id,
                                'plant_name', COALESCE(p.plant_name, 'No Plant Assigned')
                            )
                        ) as plants
                    FROM public.users_mst um
                    LEFT JOIN public.users_plants up ON um.id = up.user_id
                    LEFT JOIN public.plant_mst p ON up.plant_id = p.plant_id
                    WHERE um.isactive = true
                      AND um.usertype = 5 
                      AND um.usertype != 1  -- Exclude users with usertype = 1
                    GROUP BY um.id, um.username, um.usertype
                ),
                -- Get user station assignments (only for users not excluded)
                user_stations AS (
                    SELECT 
                        usa.user_id,
                        JSON_AGG(
                            JSONB_BUILD_OBJECT(
                                'station_id', usa.station_id,
                                'station_type', usa.station_type,
                                'station_type_name', CASE usa.station_type
                                    WHEN 1 THEN 'Main Station'
                                    WHEN 2 THEN 'Sub Assembly'
                                    WHEN 3 THEN 'Sub Assembly Station'
                                    ELSE 'Unknown'
                                END,
                                'station_name', CASE usa.station_type
                                    WHEN 1 THEN COALESCE(sm.station_name, 'Unknown Main Station')
                                    WHEN 2 THEN COALESCE(sam.name, 'Unknown Sub Assembly')
                                    WHEN 3 THEN COALESCE(sas.name, 'Unknown Sub Assembly Station')
                                    ELSE 'Unknown Station'
                                END,
                                'assembly_id', CASE usa.station_type
                                    WHEN 1 THEN sm.assembly_id
                                    WHEN 2 THEN NULL  -- sub_assembly_mst doesn't have assembly_id
                                    WHEN 3 THEN NULL  -- sub_assembly_station doesn't have assembly_id
                                END,
                                'created_at', usa.created_at
                            )
                        ) as assigned_stations
                    FROM public.user_station_assignment usa
                    INNER JOIN public.users_mst um ON usa.user_id = um.id AND um.usertype != 1  -- Join with users table to exclude usertype = 1
                    LEFT JOIN public.station_mst sm 
                        ON usa.station_type = 1 AND usa.station_id = sm.id
                    LEFT JOIN public.sub_assembly_mst sam 
                        ON usa.station_type = 2 AND usa.station_id = sam.id
                    LEFT JOIN public.sub_assembly_station sas 
                        ON usa.station_type = 3 AND usa.station_id = sas.id
                    GROUP BY usa.user_id
                ),
                -- Get user type name (exclude usertype = 1)
                user_type_info AS (
                    SELECT 
                        um.id as user_id,
                        COALESCE(ut.user_type, 'Unknown Type') as user_type_name
                    FROM public.users_mst um
                    LEFT JOIN public.user_type ut ON um.usertype = ut.id
                    WHERE um.isactive = true 
                      AND um.usertype != 1  -- Exclude users with usertype = 1
                )
                -- Final query combining all data
                SELECT 
                    up.user_id,
                    up.username,
                    up.usertype as user_type_id,
                    uti.user_type_name,
                    COALESCE(up.plants, '[]'::json) as plants,
                    COALESCE(us.assigned_stations, '[]'::json) as assigned_stations
                FROM user_plants up
                LEFT JOIN user_stations us ON up.user_id = us.user_id
                LEFT JOIN user_type_info uti ON up.user_id = uti.user_id
                WHERE up.usertype != 1  -- Additional safety check
                ORDER BY up.username
                """
                
                cursor.execute(query)
                columns = [col[0] for col in cursor.description]
                users = []
                
                for row in cursor.fetchall():
                    user_dict = dict(zip(columns, row))
                    
                    if isinstance(user_dict['plants'], str):
                        user_dict['plants'] = json.loads(user_dict['plants'])
                    if isinstance(user_dict['assigned_stations'], str):
                        user_dict['assigned_stations'] = json.loads(user_dict['assigned_stations'])
                    
                    users.append(user_dict)
                
                response_data = {
                    'status': 'success',
                    'timestamp': datetime.now().isoformat(),
                    'count': len(users), 
                    'data': users
                }
                
                return JsonResponse(response_data, safe=False, json_dumps_params={'indent': 2, 'ensure_ascii': False})
                
        except Exception as e:
            error_response = {
                'status': 'error',
                'timestamp': datetime.now().isoformat(),
                'message': str(e)
            }
            return JsonResponse(error_response, status=500, json_dumps_params={'indent': 2})
        
class StationDropdownAPI(APIView):
    """
    API to fetch ALL stations including main stations from station_mst
    """
    
    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT id, station_name 
                    FROM public.station_mst 
                    WHERE is_active = true
                """)
                
                active_stations = []
                for row in cursor.fetchall():
                    station_id, station_name = row
                    active_stations.append({
                        'id': station_id,
                        'name': station_name
                    })
                
                print("Debug - Active stations in station_mst:", active_stations)
                
                query = """
                -- Get ALL active stations from station_mst (Main Stations)
                SELECT 
                    sm.id::text as id,
                    sm.station_name as name,
                    1 as type,
                    'Main Station' as type_name,
                    sm.station_name as display_label
                FROM public.station_mst sm
                WHERE sm.is_active = true
                
                UNION ALL
                
                -- Get Sub Assemblies that DO NOT have sub assembly stations
                SELECT 
                    sam.id::text as id,
                    sam.name as name,
                    2 as type,
                    'Sub Assembly' as type_name,
                    sam.name as display_label
                FROM public.sub_assembly_mst sam
                WHERE sam.is_active = true
                AND sam.is_station = false
                AND NOT EXISTS (
                    SELECT 1 FROM public.sub_assembly_station sas
                    WHERE sas.sub_assembly_id = sam.id AND sas.is_active = true
                )
                
                UNION ALL
                
                -- Get Sub Assembly Stations
                SELECT 
                    sas.id::text as id,
                    sas.name as name,
                    3 as type,
                    'Sub Assembly Station' as type_name,
                    CONCAT(sas.name, ' (', COALESCE(sam.name, 'Unknown'), ')') as display_label
                FROM public.sub_assembly_station sas
                LEFT JOIN public.sub_assembly_mst sam ON sas.sub_assembly_id = sam.id
                WHERE sas.is_active = true
                AND sam.is_active = true
                
                ORDER BY type, name
                """
                
                cursor.execute(query)
                columns = [col[0] for col in cursor.description]
                stations = []
                
                for row in cursor.fetchall():
                    station_dict = dict(zip(columns, row))
                    stations.append(station_dict)
                
                response_data = {
                    'status': 'success',
                    'timestamp': datetime.now().isoformat(),
                    'count': len(stations),
                    'data': stations
                    
                }
                
                return JsonResponse(response_data, safe=False, json_dumps_params={'indent': 2, 'ensure_ascii': False})
                
        except Exception as e:
            error_response = {
                'status': 'error',
                'timestamp': datetime.now().isoformat(),
                'message': str(e)
            }
            return JsonResponse(error_response, status=500, json_dumps_params={'indent': 2})
        
from django.db import connection, transaction
from django.http import JsonResponse
from rest_framework.views import APIView
import json
from datetime import datetime


class UserStationAssignmentUpsertAPI(APIView):
    """
    Insert / Update / Delete user_station_assignment (single station per user)
    - user_id from request body
    - only one station assignment allowed per user
    """

    def post(self, request):
        try:
            if not request.body:
                return JsonResponse(
                    {"status": False, "message": "Request body is empty"},
                    status=400
                )

            data = json.loads(request.body)
            
            # Get user_id from request body
            user_id = data.get("user_id")
            if not user_id:
                return JsonResponse(
                    {"status": False, "message": "user_id is required in request body"},
                    status=400
                )

            # Get station data directly from request body
            assignment_id = data.get("id")  # Optional: for updates
            station_id = data.get("station_id")
            station_type = data.get("station_type")
            action = data.get("action", "assign")  # assign or unassign

            # Validate user exists
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT id FROM public.users_mst 
                    WHERE id = %s AND isactive = true
                """, [user_id])
                if not cursor.fetchone():
                    return JsonResponse(
                        {"status": False, "message": "User not found or inactive"},
                        status=404
                    )

            with transaction.atomic():
                with connection.cursor() as cursor:
                    # UNASSIGN action - remove user's station assignment
                    if action == "unassign":
                        cursor.execute("""
                            DELETE FROM public.user_station_assignment 
                            WHERE user_id = %s
                            RETURNING id
                        """, [user_id])
                        
                        result = cursor.fetchone()
                        if result:
                            deleted_id = result[0]
                            return JsonResponse({
                                "status": True,
                                "message": "Station assignment removed successfully",
                                "deleted_id": deleted_id
                            })
                        else:
                            return JsonResponse({
                                "status": True,
                                "message": "No station assignment found for this user",
                                "deleted_id": None
                            })
                    
                    # ASSIGN action (default) - assign station to user
                    else:
                        # Validate required fields for assign action
                        if not station_id:
                            return JsonResponse(
                                {"status": False, "message": "station_id is required for assign action"},
                                status=400
                            )
                        
                        if station_type not in [1, 2, 3]:
                            return JsonResponse(
                                {"status": False, "message": "station_type must be 1, 2, or 3"},
                                status=400
                            )

                        # If assignment_id is provided, try UPDATE
                        if assignment_id:
                            # Check if assignment belongs to this user
                            cursor.execute("""
                                SELECT id FROM public.user_station_assignment 
                                WHERE id = %s AND user_id = %s
                            """, [assignment_id, user_id])
                            
                            if cursor.fetchone():
                                # UPDATE existing assignment
                                cursor.execute("""
                                    UPDATE public.user_station_assignment 
                                    SET station_id = %s, 
                                        station_type = %s, 
                                        updated_at = %s
                                    WHERE id = %s AND user_id = %s
                                    RETURNING id
                                """, [
                                    station_id,
                                    station_type,
                                    datetime.now(),
                                    assignment_id,
                                    user_id
                                ])
                                
                                result = cursor.fetchone()
                                if result:
                                    updated_id = result[0]
                                    return JsonResponse({
                                        "status": True,
                                        "message": "Station assignment updated successfully",
                                        "updated_id": updated_id
                                    })
                            else:
                                return JsonResponse({
                                    "status": False,
                                    "message": "Assignment ID not found for this user"
                                }, status=404)
                        
                        # INSERT new assignment (only one per user)
                        else:
                            # First, check if user already has an assignment
                            cursor.execute("""
                                SELECT id FROM public.user_station_assignment 
                                WHERE user_id = %s
                            """, [user_id])
                            
                            existing = cursor.fetchone()
                            
                            if existing:
                                # User already has an assignment, update it
                                cursor.execute("""
                                    UPDATE public.user_station_assignment 
                                    SET station_id = %s, 
                                        station_type = %s, 
                                        updated_at = %s
                                    WHERE user_id = %s
                                    RETURNING id
                                """, [
                                    station_id,
                                    station_type,
                                    datetime.now(),
                                    user_id
                                ])
                                
                                result = cursor.fetchone()
                                updated_id = result[0] if result else None
                                return JsonResponse({
                                    "status": True,
                                    "message": "Station assignment updated successfully",
                                    "updated_id": updated_id
                                })
                            else:
                                # INSERT new assignment
                                cursor.execute("""
                                    INSERT INTO public.user_station_assignment
                                    (user_id, station_id, station_type, created_at, updated_at)
                                    VALUES (%s, %s, %s, %s, %s)
                                    RETURNING id
                                """, [
                                    user_id,
                                    station_id,
                                    station_type,
                                    datetime.now(),
                                    datetime.now()
                                ])
                                
                                inserted_id = cursor.fetchone()[0]
                                return JsonResponse({
                                    "status": True,
                                    "message": "Station assignment created successfully",
                                    "inserted_id": inserted_id
                                })

        except json.JSONDecodeError:
            return JsonResponse(
                {"status": False, "message": "Invalid JSON in request body"},
                status=400
            )
        except Exception as e:
            return JsonResponse(
                {"status": False, "message": str(e)},
                status=500
            )
  
# class UserVehiclesCombinedAPI(APIView):
#     """
#     API to get vehicles for a logged-in user using a single combined query
#     - user_id taken from HTTP header: X-User-ID
#     - user_id = 1 → ADMIN → fetch ALL stations & vehicles
#     - other users → fetch ONLY assigned stations
#     """
#     def post(self, request):
#         try:
#             # 1️⃣ Get user_id from header
#             user_id = request.META.get("HTTP_X_USER_ID")

#             if not user_id:
#                 return JsonResponse({
#                     "status": "error",
#                     "message": "X-User-ID header is required"
#                 }, status=400)

#             try:
#                 user_id = int(user_id)
#             except (ValueError, TypeError):
#                 return JsonResponse({
#                     "status": "error",
#                     "message": "Invalid X-User-ID"
#                 }, status=400)

#             vehicles_list = []
#             stations_by_type = {}
#             total_stations = 0

#             with connection.cursor() as cursor:

#                 if user_id == 1:
#                     # ADMIN: Get all stations and vehicles
#                     cursor.execute("""
#                         -- Main assembly stations (type 1)
#                         SELECT vm.id, vm.name, vm.model_id, vm.vehicle_type,
#                                vm.department, masm.time AS assembly_time,
#                                1 AS station_type,
#                                masm.station AS station_id,
#                                sm.station_name AS station_name,
#                                'main_assembly' AS station_category
#                         FROM main_assembly_station_mapping masm
#                         INNER JOIN vehicle_mst vm ON masm.vehicle_id = vm.id
#                         INNER JOIN station_mst sm ON masm.station = sm.id
#                         WHERE vm.is_active = true
#                           AND sm.is_active = true

#                         UNION ALL

#                         -- Sub assemblies that ARE stations themselves (is_station = false)
#                         SELECT vm.id, vm.name, vm.model_id, vm.vehicle_type,
#                                vm.department, sasm.time AS assembly_time,
#                                2 AS station_type,
#                                sasm.station_id AS station_id,
#                                sam.name AS station_name,
#                                'sub_assembly' AS station_category
#                         FROM sub_assembly_station_mapping sasm
#                         INNER JOIN vehicle_mst vm ON sasm.vehicle_id = vm.id
#                         INNER JOIN sub_assembly_mst sam ON sasm.station_id = sam.id
#                         WHERE vm.is_active = true
#                           AND sam.is_active = true
#                           AND sam.is_station = false

#                         UNION ALL

#                         -- Sub assemblies that HAVE stations (is_station = true)
#                         -- Check if station_id exists in sub_assembly_station
#                         SELECT vm.id, vm.name, vm.model_id, vm.vehicle_type,
#                                vm.department, sasm.time AS assembly_time,
#                                3 AS station_type,
#                                sasm.station_id AS station_id,
#                                COALESCE(sas.name, sam.name) AS station_name,
#                                'sub_assembly' AS station_category
#                         FROM sub_assembly_station_mapping sasm
#                         INNER JOIN vehicle_mst vm ON sasm.vehicle_id = vm.id
#                         LEFT JOIN sub_assembly_station sas ON sasm.station_id = sas.id
#                         LEFT JOIN sub_assembly_mst sam ON 
#                             CASE 
#                                 WHEN sas.id IS NOT NULL THEN sas.sub_assembly_id
#                                 ELSE sasm.station_id
#                             END = sam.id
#                         WHERE vm.is_active = true
#                           AND (sas.id IS NOT NULL OR sam.id IS NOT NULL)
#                           AND (sam.is_active = true OR sam.id IS NULL)

#                         ORDER BY station_type, station_id, name
#                     """)

#                 else:
#                     # Regular user: Get only assigned stations
#                     cursor.execute("""
#                         -- Main assembly stations (type 1)
#                         SELECT vm.id, vm.name, vm.model_id, vm.vehicle_type,
#                                vm.department, masm.time AS assembly_time,
#                                usa.station_type,
#                                usa.station_id,
#                                sm.station_name AS station_name,
#                                'main_assembly' AS station_category
#                         FROM user_station_assignment usa
#                         INNER JOIN main_assembly_station_mapping masm
#                             ON usa.station_id = masm.station
#                         INNER JOIN vehicle_mst vm
#                             ON masm.vehicle_id = vm.id
#                         INNER JOIN station_mst sm
#                             ON usa.station_id = sm.id
#                         WHERE usa.user_id = %s
#                           AND usa.station_type = 1
#                           AND vm.is_active = true
#                           AND sm.is_active = true

#                         UNION ALL

#                         -- Sub assemblies that ARE stations themselves (is_station = false)
#                         SELECT vm.id, vm.name, vm.model_id, vm.vehicle_type,
#                                vm.department, sasm.time AS assembly_time,
#                                usa.station_type,
#                                usa.station_id,
#                                sam.name AS station_name,
#                                'sub_assembly' AS station_category
#                         FROM user_station_assignment usa
#                         INNER JOIN sub_assembly_station_mapping sasm
#                             ON usa.station_id = sasm.station_id
#                         INNER JOIN vehicle_mst vm
#                             ON sasm.vehicle_id = vm.id
#                         INNER JOIN sub_assembly_mst sam
#                             ON usa.station_id = sam.id
#                         WHERE usa.user_id = %s
#                           AND usa.station_type = 2
#                           AND vm.is_active = true
#                           AND sam.is_active = true
#                           AND sam.is_station = false

#                         UNION ALL

#                         -- Sub assemblies that HAVE stations (is_station = true)
#                         SELECT vm.id, vm.name, vm.model_id, vm.vehicle_type,
#                                vm.department, sasm.time AS assembly_time,
#                                usa.station_type,
#                                usa.station_id,
#                                sas.name AS station_name,
#                                'sub_assembly' AS station_category
#                         FROM user_station_assignment usa
#                         INNER JOIN sub_assembly_station_mapping sasm
#                             ON usa.station_id = sasm.station_id
#                         INNER JOIN vehicle_mst vm
#                             ON sasm.vehicle_id = vm.id
#                         INNER JOIN sub_assembly_station sas
#                             ON usa.station_id = sas.id
#                         WHERE usa.user_id = %s
#                           AND usa.station_type = 3
#                           AND vm.is_active = true

#                         ORDER BY station_type, station_id, name
#                     """, [user_id, user_id, user_id])

#                 vehicles = cursor.fetchall()

#                 for row in vehicles:
#                     vehicles_list.append({
#                         "id": row[0],
#                         "name": row[1],
#                         "model_id": row[2],
#                         "vehicle_type": row[3],
#                         "department": row[4],
#                         "assembly_time": row[5],
#                         "station_type": row[6],
#                         "station_id": row[7],
#                         "station_name": row[8],
#                         "station_category": row[9]
#                     })

#                 if user_id == 1:
#                     # ADMIN: Count all stations
#                     cursor.execute("""
#                         -- Count main assembly stations (type 1)
#                         SELECT 1 AS station_type, COUNT(DISTINCT sm.id)
#                         FROM station_mst sm
#                         WHERE sm.is_active = true
                        
#                         UNION ALL
                        
#                         -- Count sub assemblies that ARE stations (type 2)
#                         SELECT 2 AS station_type, COUNT(DISTINCT sam.id)
#                         FROM sub_assembly_mst sam
#                         WHERE sam.is_active = true 
#                           AND sam.is_station = false
                        
#                         UNION ALL
                        
#                         -- Count sub assembly stations (type 3)
#                         SELECT 3 AS station_type, COUNT(DISTINCT sas.id)
#                         FROM sub_assembly_station sas
#                         INNER JOIN sub_assembly_mst sam ON sas.sub_assembly_id = sam.id
#                         WHERE sam.is_active = true 
#                           AND sam.is_station = true
#                     """)
#                 else:
#                     # Regular user: Count assigned stations
#                     cursor.execute("""
#                         SELECT station_type, COUNT(DISTINCT station_id)
#                         FROM user_station_assignment
#                         WHERE user_id = %s
#                         GROUP BY station_type
#                     """, [user_id])

#                 station_counts = cursor.fetchall()

#                 for station_type, count in station_counts:
#                     stations_by_type[str(station_type)] = count
#                     total_stations += count

#             return JsonResponse({
#                 "status": "success",
#                 "data": vehicles_list,
#                 "summary": {
#                     "total_vehicles": len(vehicles_list),
#                     "total_stations": total_stations,
#                     "stations_by_type": stations_by_type
#                 }
#             })

#         except Exception as e:
#             return JsonResponse({
#                 "status": "error",
#                 "message": str(e)
#             }, status=500)
          
class UserGuidedAssemblyVehiclesAPI(APIView):
    """
    API to get vehicles for guided assembly for a logged-in user
    - user_id taken from HTTP header: X-User-ID
    - Returns vehicles with all station info needed for guidance API
    """
    def post(self, request):
        try:
            # 1️⃣ Get user_id from header
            user_id = request.META.get("HTTP_X_USER_ID")

            if not user_id:
                return JsonResponse({
                    "status": "error",
                    "message": "X-User-ID header is required"
                }, status=400)

            try:
                user_id = int(user_id)
            except (ValueError, TypeError):
                return JsonResponse({
                    "status": "error",
                    "message": "Invalid X-User-ID"
                }, status=400)

            vehicles_list = []
            stations_by_type = {}
            total_stations = 0

            with connection.cursor() as cursor:

                if user_id == 1:
                    # ADMIN: Get all stations and vehicles
                    cursor.execute("""
                        -- Main assembly vehicles (type 1)
                        SELECT 
                            vm.id AS vehicle_id, 
                            vm.name AS vehicle_name,
                            vm.model_id,
                            vm.vehicle_type,
                            vm.department,
                            masm.time AS assembly_time,
                            masm.station AS station_id,
                            sm.station_name AS station_name,
                            mas.id AS main_assembly_id,
                            mas.main_assembly AS main_assembly_name,
                            sm.assembly_id AS station_assembly_id,
                            1 AS station_type,  -- Main assembly station type
                            1 AS assembly_type, -- Main assembly = 1
                            'main_assembly' AS station_category,
                            p.plant_id,
                            p.plant_name
                        FROM main_assembly_station_mapping masm
                        INNER JOIN vehicle_mst vm ON masm.vehicle_id = vm.id
                        INNER JOIN station_mst sm ON masm.station = sm.id
                        INNER JOIN main_assembly_mst mas ON sm.assembly_id = mas.id
                        INNER JOIN plant_mst p ON mas.plant = p.plant_id
                        WHERE vm.is_active = true
                          AND sm.is_active = true
                          AND mas.is_active = true

                        UNION ALL

                        -- Sub assembly vehicles with stations (is_station = true OR has stations in sub_assembly_station)
                        -- These are from sub_assembly_station_mapping joining with sub_assembly_station
                        SELECT 
                            vm.id AS vehicle_id,
                            vm.name AS vehicle_name,
                            vm.model_id,
                            vm.vehicle_type,
                            vm.department,
                            sasm.time AS assembly_time,
                            sasm.station_id AS station_id,
                            sas.name AS station_name,
                            sam.id AS sub_assembly_id,
                            sam.name AS sub_assembly_name,
                            sas.sub_assembly_id AS station_assembly_id,
                            CASE 
                                -- If it's from sub_assembly_station table, it's ALWAYS type 3
                                WHEN sas.id IS NOT NULL THEN 3
                                -- If from sub_assembly_mst with is_station = false and no stations, it's type 2
                                WHEN sam.is_station = false AND 
                                    NOT EXISTS (SELECT 1 FROM sub_assembly_station WHERE sub_assembly_id = sam.id) 
                                    THEN 2
                                ELSE 1
                            END AS station_type,
                            2 AS assembly_type, -- Sub assembly = 2
                            'sub_assembly' AS station_category,
                            p.plant_id,
                            p.plant_name
                        FROM sub_assembly_station_mapping sasm
                        INNER JOIN vehicle_mst vm ON sasm.vehicle_id = vm.id
                        INNER JOIN sub_assembly_station sas ON sasm.station_id = sas.id
                        INNER JOIN sub_assembly_mst sam ON sas.sub_assembly_id = sam.id
                        INNER JOIN station_mst sm ON sam.station = sm.id
                        INNER JOIN main_assembly_mst mas ON sm.assembly_id = mas.id
                        INNER JOIN plant_mst p ON mas.plant = p.plant_id
                        WHERE vm.is_active = true
                          AND sam.is_active = true
                          -- Include ALL sub assemblies that have stations, regardless of is_station flag
                          AND EXISTS (SELECT 1 FROM sub_assembly_station WHERE sub_assembly_id = sam.id)

                        UNION ALL

                        -- Sub assembly vehicles without stations (is_station = false AND no stations)
                        -- These are direct sub_assembly_mst entries
                        SELECT 
                            vm.id AS vehicle_id,
                            vm.name AS vehicle_name,
                            vm.model_id,
                            vm.vehicle_type,
                            vm.department,
                            sasm.time AS assembly_time,
                            sam.id AS station_id,
                            sam.name AS station_name,
                            sam.id AS sub_assembly_id,
                            sam.name AS sub_assembly_name,
                            sam.id AS station_assembly_id,
                            2 AS station_type,  -- Sub assembly as station type
                            2 AS assembly_type, -- Sub assembly = 2
                            'sub_assembly' AS station_category,
                            p.plant_id,
                            p.plant_name
                        FROM sub_assembly_station_mapping sasm
                        INNER JOIN vehicle_mst vm ON sasm.vehicle_id = vm.id
                        INNER JOIN sub_assembly_mst sam ON sasm.station_id = sam.id
                        INNER JOIN station_mst sm ON sam.station = sm.id
                        INNER JOIN main_assembly_mst mas ON sm.assembly_id = mas.id
                        INNER JOIN plant_mst p ON mas.plant = p.plant_id
                        WHERE vm.is_active = true
                          AND sam.is_active = true
                          AND sam.is_station = false
                          -- Exclude those that have stations in sub_assembly_station
                          AND NOT EXISTS (SELECT 1 FROM sub_assembly_station WHERE sub_assembly_id = sam.id)

                        ORDER BY assembly_type, station_category, vehicle_name
                    """)

                else:
                    # Regular user: Get only assigned stations
                    cursor.execute("""
                        -- Main assembly vehicles (type 1)
                        SELECT 
                            vm.id AS vehicle_id, 
                            vm.name AS vehicle_name,
                            vm.model_id,
                            vm.vehicle_type,
                            vm.department,
                            masm.time AS assembly_time,
                            usa.station_id AS station_id,
                            sm.station_name AS station_name,
                            mas.id AS main_assembly_id,
                            mas.main_assembly AS main_assembly_name,
                            sm.assembly_id AS station_assembly_id,
                            usa.station_type AS station_type,
                            1 AS assembly_type, -- Main assembly = 1
                            'main_assembly' AS station_category,
                            p.plant_id,
                            p.plant_name
                        FROM user_station_assignment usa
                        INNER JOIN main_assembly_station_mapping masm
                            ON usa.station_id = masm.station
                        INNER JOIN vehicle_mst vm
                            ON masm.vehicle_id = vm.id
                        INNER JOIN station_mst sm
                            ON usa.station_id = sm.id
                        INNER JOIN main_assembly_mst mas
                            ON sm.assembly_id = mas.id
                        INNER JOIN plant_mst p
                            ON mas.plant = p.plant_id
                        WHERE usa.user_id = %s
                          AND usa.station_type = 1
                          AND vm.is_active = true
                          AND sm.is_active = true
                          AND mas.is_active = true

                        UNION ALL

                        -- Sub assembly vehicles with stations (type 3, from sub_assembly_station table)
                        -- OR type 2 but has stations
                        SELECT 
                            vm.id AS vehicle_id,
                            vm.name AS vehicle_name,
                            vm.model_id,
                            vm.vehicle_type,
                            vm.department,
                            sasm.time AS assembly_time,
                            usa.station_id AS station_id,
                            COALESCE(sas.name, sam.name) AS station_name,
                            COALESCE(sam.id, sam2.id) AS sub_assembly_id,
                            COALESCE(sam.name, sam2.name) AS sub_assembly_name,
                            COALESCE(sas.sub_assembly_id, sam.id) AS station_assembly_id,
                            usa.station_type AS station_type,
                            2 AS assembly_type, -- Sub assembly = 2
                            'sub_assembly' AS station_category,
                            p.plant_id,
                            p.plant_name
                        FROM user_station_assignment usa
                        INNER JOIN sub_assembly_station_mapping sasm
                            ON usa.station_id = sasm.station_id
                        INNER JOIN vehicle_mst vm
                            ON sasm.vehicle_id = vm.id
                        -- Try to join with sub_assembly_station first
                        LEFT JOIN sub_assembly_station sas
                            ON usa.station_id = sas.id
                        LEFT JOIN sub_assembly_mst sam
                            ON sas.sub_assembly_id = sam.id
                        -- If not found in sub_assembly_station, try sub_assembly_mst
                        LEFT JOIN sub_assembly_mst sam2
                            ON usa.station_id = sam2.id
                        INNER JOIN station_mst sm 
                            ON COALESCE(sam.station, sam2.station) = sm.id
                        INNER JOIN main_assembly_mst mas 
                            ON sm.assembly_id = mas.id
                        INNER JOIN plant_mst p 
                            ON mas.plant = p.plant_id
                        WHERE usa.user_id = %s
                          AND usa.station_type IN (2, 3)
                          AND vm.is_active = true
                          AND (sam.is_active = true OR sam2.is_active = true)

                        ORDER BY station_type, station_category, vehicle_name
                    """, [user_id, user_id])

                vehicles = cursor.fetchall()

                # Debug: Print first few rows to see structure
                print(f"Total vehicles fetched: {len(vehicles)}")
                if vehicles:
                    print(f"First row structure: {vehicles[0]}")
                
                # Group vehicles by plant, assembly type, and station
                vehicle_map = {}
                for row in vehicles:
                    # Correct column indexes based on debug output:
                    plant_id = row[14]  # Index 14: plant_id
                    plant_name = row[15]  # Index 15: plant_name
                    assembly_type = row[12]  # Index 12: assembly_type
                    station_type = row[11]  # Index 11: station_type
                    station_category = row[13]  # Index 13: station_category
                    
                    # Create plant key if not exists
                    plant_key = f"plant_{plant_id}"
                    if plant_key not in vehicle_map:
                        vehicle_map[plant_key] = {
                            "plant_id": plant_id,
                            "plant_name": plant_name,
                            "main_assemblies": {},  # For assembly_type=1
                            "sub_assemblies": {}    # For assembly_type=2
                        }
                    
                    plant_data = vehicle_map[plant_key]
                    
                    if assembly_type == 1:
                        # Main assembly vehicle
                        main_assembly_id = row[8]
                        main_assembly_name = row[9]
                        station_id = row[6]
                        station_name = row[7]
                        
                        # Create main assembly key
                        ma_key = f"ma_{main_assembly_id}"
                        if ma_key not in plant_data["main_assemblies"]:
                            plant_data["main_assemblies"][ma_key] = {
                                "main_assembly_id": main_assembly_id,
                                "main_assembly_name": main_assembly_name,
                                "stations": {}
                            }
                        
                        ma_data = plant_data["main_assemblies"][ma_key]
                        
                        # Create station key
                        station_key = f"station_{station_id}"
                        if station_key not in ma_data["stations"]:
                            ma_data["stations"][station_key] = {
                                "station_id": station_id,
                                "station_name": station_name,
                                "vehicles": []
                            }
                        
                        # Add vehicle to station
                        ma_data["stations"][station_key]["vehicles"].append({
                            "vehicle_id": row[0],
                            "vehicle_name": row[1],
                            "model_id": row[2],
                            "vehicle_type": row[3],
                            "department": row[4],
                            "assembly_time": row[5],
                            "station_category": station_category,  # Should be "main_assembly"
                            "station_type": station_type,  # Should be 1
                            "assembly_type": assembly_type  # Should be 1
                        })
                    
                    else:
                        # Sub assembly vehicle
                        sub_assembly_id = row[8]
                        sub_assembly_name = row[9]
                        station_id = row[6]
                        station_name = row[7]
                        
                        # Create sub assembly key
                        sa_key = f"sa_{sub_assembly_id}"
                        if sa_key not in plant_data["sub_assemblies"]:
                            plant_data["sub_assemblies"][sa_key] = {
                                "sub_assembly_id": sub_assembly_id,
                                "sub_assembly_name": sub_assembly_name,
                                "stations": {}
                            }
                        
                        sa_data = plant_data["sub_assemblies"][sa_key]
                        
                        # Create station key
                        station_key = f"station_{station_id}"
                        if station_key not in sa_data["stations"]:
                            sa_data["stations"][station_key] = {
                                "station_id": station_id,
                                "station_name": station_name,
                                "vehicles": []
                            }
                        
                        # Add vehicle to station
                        sa_data["stations"][station_key]["vehicles"].append({
                            "vehicle_id": row[0],
                            "vehicle_name": row[1],
                            "model_id": row[2],
                            "vehicle_type": row[3],
                            "department": row[4],
                            "assembly_time": row[5],
                            "station_category": station_category,  # Should be "sub_assembly"
                            "station_type": station_type,  # Should be 2 or 3
                            "assembly_type": assembly_type  # Should be 2
                        })

                # Format the response structure
                formatted_response = {
                    "plants": []
                }
                
                for plant_key, plant_data in vehicle_map.items():
                    plant_obj = {
                        "plant_id": plant_data["plant_id"],
                        "plant_name": plant_data["plant_name"],
                        "main_assemblies": [],
                        "sub_assemblies": []
                    }
                    
                    # Add main assemblies
                    for ma_key, ma_data in plant_data["main_assemblies"].items():
                        ma_obj = {
                            "main_assembly_id": ma_data["main_assembly_id"],
                            "main_assembly_name": ma_data["main_assembly_name"],
                            "stations": []
                        }
                        
                        for station_key, station_data in ma_data["stations"].items():
                            station_obj = {
                                "station_id": station_data["station_id"],
                                "station_name": station_data["station_name"],
                                "vehicles": station_data["vehicles"]
                            }
                            ma_obj["stations"].append(station_obj)
                        
                        plant_obj["main_assemblies"].append(ma_obj)
                    
                    # Add sub assemblies
                    for sa_key, sa_data in plant_data["sub_assemblies"].items():
                        sa_obj = {
                            "sub_assembly_id": sa_data["sub_assembly_id"],
                            "sub_assembly_name": sa_data["sub_assembly_name"],
                            "stations": []
                        }
                        
                        for station_key, station_data in sa_data["stations"].items():
                            station_obj = {
                                "station_id": station_data["station_id"],
                                "station_name": station_data["station_name"],
                                "vehicles": station_data["vehicles"]
                            }
                            sa_obj["stations"].append(station_obj)
                        
                        plant_obj["sub_assemblies"].append(sa_obj)
                    
                    formatted_response["plants"].append(plant_obj)

                # Count stations
                if user_id == 1:
                    # In the station count section for user_id == 1:
                    # Correct station count query:
                    cursor.execute("""
                        -- Count main assembly stations (type 1)
                        SELECT 1 AS station_type, COUNT(DISTINCT sm.id)
                        FROM station_mst sm
                        WHERE sm.is_active = true
                        
                        UNION ALL
                        
                        -- Count sub assemblies as stations (type 2)
                        -- ONLY count those with is_station = false AND NO stations
                        SELECT 2 AS station_type, COUNT(DISTINCT sam.id)
                        FROM sub_assembly_mst sam
                        WHERE sam.is_active = true 
                        AND sam.is_station = false
                        AND NOT EXISTS (
                            SELECT 1 FROM sub_assembly_station sas 
                            WHERE sas.sub_assembly_id = sam.id 
                            AND sas.is_active = true
                        )
                        
                        UNION ALL
                        
                        -- Count sub assembly stations (type 3)
                        SELECT 3 AS station_type, COUNT(DISTINCT sas.id)
                        FROM sub_assembly_station sas
                        INNER JOIN sub_assembly_mst sam ON sas.sub_assembly_id = sam.id
                        WHERE sam.is_active = true
                        AND sas.is_active = true
                    """)
                else:
                    # Regular user: Count assigned stations
                    cursor.execute("""
                        SELECT station_type, COUNT(DISTINCT station_id)
                        FROM user_station_assignment
                        WHERE user_id = %s
                        GROUP BY station_type
                    """, [user_id])

                station_counts = cursor.fetchall()
                
                # Initialize all station types to 0
                stations_by_type = {"1": 0, "2": 0, "3": 0}
                total_stations = 0
                
                for station_type, count in station_counts:
                    station_type_str = str(station_type)
                    stations_by_type[station_type_str] = count
                    total_stations += count

            return JsonResponse({
                "status": "success",
                "data": formatted_response,
                "summary": {
                    "total_vehicles": sum(
                        sum(len(station["vehicles"]) for station in ma["stations"]) 
                        for plant in formatted_response["plants"] 
                        for ma in plant["main_assemblies"]
                    ) + sum(
                        sum(len(station["vehicles"]) for station in sa["stations"]) 
                        for plant in formatted_response["plants"] 
                        for sa in plant["sub_assemblies"]
                    ),
                    "total_stations": total_stations,
                    "stations_by_type": stations_by_type
                }
            })

        except Exception as e:
            return JsonResponse({
                "status": "error",
                "message": str(e)
            }, status=500)
            
            
            
