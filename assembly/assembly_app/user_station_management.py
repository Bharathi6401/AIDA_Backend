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