from django.db import connection
from rest_framework.views import APIView
from django.http import JsonResponse
import json
import logging
from  assembly.response  import *
 


class VehicleByVehicletype(APIView):
    def post(self,request):
        data=request.data
        vehicle_type=data.get("vehicle_type")

        if not vehicle_type:
            return ApiResponse.response_data('Missing required fields', status.HTTP_400_BAD_REQUEST)
        
        with connection.cursor() as cursor:
            cursor.execute("""
                          SELECT 
                           id,
                           name,
                           model_id,
                           department,
                           station
                           FROM vehicle_mst
                           WHERE vehicle_type = %s 
                              AND is_active = true
                           ORDER BY id ASC""",
                           [vehicle_type])
            columns=[col[0] for col in cursor.description]
            rows=cursor.fetchall()
        result=[dict(zip(columns,row))for row in rows]  
        return JsonResponse(result,safe=False)
    
    def put(self, request):
        data = request.data
        vehicle_type = data.get("vehicle_type", [])

        if not isinstance(vehicle_type, list):
            return ApiResponse.validation_error('False', 'Vehicle Type must be a list of integers')

        if not vehicle_type:
            return JsonResponse([], safe=False)

        placeholders = ', '.join(['%s'] * len(vehicle_type))

        query = f"""
            SELECT 
                vm.id, 
                vm.name,
                vm.model_id,
                vm.vehicle_type,
                vt.name AS vehicle_type_name
            FROM vehicle_mst vm
            INNER JOIN vehicle_type vt ON vm.vehicle_type = vt.id
            WHERE vm.vehicle_type IN ({placeholders})
        """

        with connection.cursor() as cursor:
            cursor.execute(query, vehicle_type) 
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()

        result = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(result, safe=False)
    
class VehicleComponentsAPIView(APIView):
    def post(self, request):
        vehicle_id = request.data.get("vehicle_id")

        # Validate input
        if not vehicle_id:
            return JsonResponse({"error": "vehicle_id is required"}, status=400)

        try:
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT 
                        c.id, 
                        c.name,
                        COALESCE(SUM(smc.count), 0) AS quantity
                    FROM vehicle_components vc
                    JOIN component_mst c ON vc.component_id = c.id
                    LEFT JOIN station_mapping_component smc 
                        ON smc.component = c.id
                    WHERE vc.vehicle_id = %s
                    GROUP BY c.id, c.name
                    ORDER BY c.id ASC
                """, [vehicle_id])
                
                rows = cursor.fetchall()

            components = [
                {"id": r[0], "name": r[1], "quantity": r[2]} for r in rows
            ]

            return JsonResponse({
                "vehicle_id": vehicle_id,
                "components": components
            }, status=200)

        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)


class Vehicletype(APIView):
    def get(self,request):
        with connection.cursor() as cursor:
            cursor.execute("""SELECT id AS vehicle_type_id,name AS vehicle_type_name FROM vehicle_type WHERE is_active=true """)
            columns=[col[0] for col in cursor.description]
            rows=cursor.fetchall()
        data=[dict(zip(columns,row))for row in rows]
        return JsonResponse(data,safe=False)


class VehicleStationTimeAPIView(APIView):
    def post(self, request):
        station_id = request.data.get("station_id")
        vehicle_id = request.data.get("vehicle_id")
        time = request.data.get("time")

        if not all([station_id, vehicle_id, time]):
            return JsonResponse(
                {"error": "station_id, vehicle_id, and time are required"},
                status=400
            )

        try:
            with connection.cursor() as cursor:
                cursor.execute("""
                    UPDATE station_mapping
                    SET time = %s
                    WHERE station_id = %s AND vehicle_id = %s
                """, [
                    time,
                    station_id,
                    vehicle_id
                ])

                if cursor.rowcount == 0:
                    return JsonResponse({"message": "No matching record found."}, status=404)

            return JsonResponse({"message": "Record updated successfully."}, status=200)

        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)


class Station(APIView):
    def get(self,request):
        with connection.cursor()as cursor:
            cursor.execute("""
                        SELECT 
                        sm.id,
                        sm.station_name,
                        sm.assembly_id,
                        sa.assembly_name,
                        sm.plant,
                        pm.plant_name  
                        FROM station_mst sm
                        INNER JOIN assembly_mst sa ON sm.assembly_id=sa.id
                        INNER JOIN plant_mst pm ON sm.plant=pm.plant_id 
                        WHERE sm.is_active=true
                        ORDER BY sm.id ASC""")
            columns=[col[0] for col in cursor.description]
            rows=cursor.fetchall()
        data=[dict(zip(columns,row))for row in rows]
        return JsonResponse(data,safe=False)


class StationByAssembly(APIView):
    def post(self,request):
        data=request.data
        assembly=data.get("assembly",[])

        if not isinstance(assembly, list):
            return ApiResponse.validation_error('False', 'Assembly must be a list of integers')

        if not assembly:
            return JsonResponse([], safe=False)
        
        
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT 
                sm.id, sm.station_name, sm.is_active,sm.assembly_id, sam.assembly_name FROM station_mst sm
                INNER JOIN assembly_mst sam ON sm.assembly_id=sam.id
                WHERE assembly_id=ANY(%s)""",[assembly])
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()
        result=[dict(zip(columns,row))for row in rows]
        return JsonResponse(result,safe=False)
    
class VehiclesByStation(APIView):
    def post(self,request):
        data=request.data
        station=data.get("station",[])

        if not isinstance(station,list):
            return ApiResponse.validation_error('False','Statiom must be a list of integers')
        
        if not station:
            return JsonResponse([],safe=False)
        
        with connection.cursor() as cursor:
            cursor.execute("""SELECT vm.id,vm.name,vm.is_active,vm.station, sm.station_name FROM vehicle_mst vm
                          INNER JOIN station_mst sm ON vm.station=sm.id WHERE station=ANY(%s)""",[station])
            columns=[col[0]for col in cursor.description]
            rows=cursor.fetchall()
        result=[dict(zip(columns,row)) for row in rows]
        return JsonResponse(result,safe=False)
    
class Assembly(APIView):
    def get(self,request):
        with connection.cursor() as cursor:
            cursor.execute("""SELECT id AS assembly_id,assembly_name  FROM assembly_mst WHERE is_active=true ORDER BY id ASC """)
            columns=[col[0] for col in cursor.description]
            rows=cursor.fetchall()

        data=[dict(zip(columns,row))for row in rows]
        print(data,'data')
        return JsonResponse(data,safe=False)
    


class Vehicles(APIView):
    def get(self,request):
        with connection.cursor() as cursor:
            cursor.execute("""SELECT id,name,is_active FROM vehicle_mst  WHERE is_active=true ORDER BY id ASC """)
            columns=[col[0] for col in cursor.description]
            rows=cursor.fetchall()
        data=[dict(zip(columns,row))for row in rows]
        return JsonResponse(data,safe=False)
    


class StationByAssemblyView(APIView):

    def post(self, request):
        try:
            assembly_id = request.data.get('assembly_id')

            if not assembly_id:
                return JsonResponse({'error': 'assembly_id is required'}, status=400)
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT id, station_name 
                    FROM station_mst
                    WHERE sub_assembly_id = %s AND is_active = TRUE
                """, [assembly_id])

                rows = cursor.fetchall()
            stations = [
                {'id': row[0], 'station_name': row[1]}
                for row in rows
            ]

            return JsonResponse({'stations': stations}, status=200, safe=False)

        except Exception as e:
            return JsonResponse({'error': str(e)}, status=500)


# class StationSetup(APIView):
#     def post(self, request):
#         try:
#             assembly_id = request.data.get('assembly_id')

#             if not assembly_id:
#                 return JsonResponse({'error': 'assembly_id is required'}, status=400)

#             with connection.cursor() as cursor:
#                 cursor.execute("""
#                     SELECT id AS assembly_id, assembly_name,is_active
#                     FROM assembly_mst
#                     WHERE is_active = TRUE
#                     ORDER BY id ASC
#                 """)
#                 columns = [col[0] for col in cursor.description]
#                 rows = cursor.fetchall()

#                 # Convert query results to list of dicts
#                 assemblies = [dict(zip(columns, row)) for row in rows]

#                 cursor.execute("""
#                     SELECT id, station_name 
#                     FROM station_mst
#                     WHERE assembly_id = %s AND is_active = TRUE
#                 """, [assembly_id])

#                 rows = cursor.fetchall()

#                 stations = [
#                     {'id': row[0], 'station_name': row[1]}
#                     for row in rows
#                 ]

#             # Return as JSON
#             return JsonResponse({
#                 'assemblies': assemblies,
#                 'stations': stations
#                 }, safe=False, status=200)

#         except Exception as e:
#             return JsonResponse({'error': str(e)}, status=500)




class StationSetup(APIView):
    def post(self, request):
        try:
            assembly_id = request.data.get('assembly_id')
            station_id = request.data.get('station_id')
            vehicle_id = request.data.get('vehicle_id')

            if not assembly_id:
                return JsonResponse({'error': 'assembly_id is required'}, status=400)

            with connection.cursor() as cursor:
                # Check if assembly exists
                cursor.execute("""
                    SELECT id, assembly_name, is_active,is_station
                    FROM assembly_mst
                    WHERE id = %s
                """, [assembly_id])
                assembly = cursor.fetchone()

                print(assembly,'assembly--------')

                if not assembly:
                    return JsonResponse({'error': 'Assembly not found'}, status=404)

                data = {
                    'assembly_id': assembly[0],
                    'assembly_name': assembly[1],
                    'is_active': assembly[2],
                    'is_station': assembly[3],
                    'stations': [],
                    'vehicles': []
                }

                # --- CASE 1: ACTIVE ASSEMBLY ---
                if assembly[3] is True:
                    print('1-true------')
                    # Fetch stations
                    cursor.execute("""
                        SELECT id, station_name
                        FROM station_mst
                        WHERE assembly_id = %s AND is_active = TRUE
                        ORDER BY id ASC
                    """, [assembly_id])
                    data['stations'] = [
                        {'id': s[0], 'station_name': s[1]} for s in cursor.fetchall()
                    ]

                    # Fetch vehicles filtered by station_id (if given)
                    if station_id:
                        cursor.execute("""
                            SELECT id, name, model_id, station, assembly_id
                            FROM vehicle_mst
                            WHERE station = %s
                            ORDER BY id ASC
                        """, [station_id])
                    # else:
                    #     cursor.execute("""
                    #         SELECT id, name, model_id, station, assembly_id
                    #         FROM vehicle_mst
                    #         WHERE assembly_id = %s
                    #         ORDER BY id ASC
                    #     """, [assembly_id])

                        data['vehicles'] = [
                            {
                                'id': v[0],
                                'name': v[1],
                                'model_id': v[2],
                                'station': v[3],
                                'assembly_id': v[4]
                            } for v in cursor.fetchall()
                        ]

                    if vehicle_id:
                        cursor.execute("""
                            SELECT vm.id, vm.name, vm.model_id, vm.station, sm.station_name, vm.assembly_id
                            FROM vehicle_mst vm
                            LEFT JOIN station_mst sm ON sm.id = vm.station
                            WHERE vm.id = %s
                        """, [vehicle_id])
                        v = cursor.fetchone()
                        if v:
                            data['vehicle_detail'] = {
                                'vehicle_id': v[0],
                                'vehicle_name': v[1],
                                'model_id': v[2],
                                'station_id': v[3],
                                'station_name': v[4],
                                'assembly_id': v[5]
                            }

                            cursor.execute("""
                                SELECT cm.id, cm.name, cm.torque, cm.part_number
                                FROM component_mst cm
                                JOIN vehicle_components vc ON vc.component_id = cm.id
                                WHERE vc.vehicle_id = %s
                                ORDER BY cm.id ASC
                            """, [vehicle_id])

                            data['vehicle_detail']['vehicle_components'] = [
                                {
                                    'id': c[0],
                                    'component_name': c[1],
                                    'torque': c[2],
                                    'part_number': c[3]
                                }
                                for c in cursor.fetchall()
                            ]

                    

                # --- CASE 2: INACTIVE ASSEMBLY ---
                else:
                    # Fetch vehicles only (with proper JOIN order)
                    cursor.execute("""
                        SELECT vm.id, vm.name, vm.model_id, vm.assembly_id
                        FROM vehicle_mst vm
                        JOIN assembly_mst am ON am.id = vm.assembly_id
                        WHERE vm.assembly_id = %s
                        ORDER BY vm.id ASC
                    """, [assembly_id])

                    data['vehicles'] = [
                        {
                            'id': v[0],
                            'name': v[1],
                            'model_id': v[2],
                            'assembly_id': v[3]
                        } for v in cursor.fetchall()
                    ]

                    if vehicle_id:
                        cursor.execute("""
                            SELECT vm.id, vm.name, vm.model_id,vm.assembly_id
                            FROM vehicle_mst vm
                            LEFT JOIN assembly_mst am ON am.id = vm.assembly_id
                            WHERE vm.id = %s
                                     
                        """, [vehicle_id])
                        v = cursor.fetchone()
                        if v:
                            data['vehicle_detail'] = {
                                'vehicle_id': v[0],
                                'vehicle_name': v[1],
                                'model_id': v[2],
                                'assembly_id': v[3],
                                'vehicle_components':[]
                            }

                            cursor.execute("""
                                SELECT cm.id, cm.name, cm.torque, cm.part_number
                                FROM component_mst cm
                                JOIN vehicle_components vc ON vc.component_id = cm.id
                                WHERE vc.vehicle_id = %s
                                ORDER BY cm.id ASC
                            """, [vehicle_id])

                            data['vehicle_detail']['vehicle_components'] = [
                                {
                                    'id': c[0],
                                    'component_name': c[1],
                                    'torque': c[2],
                                    'part_number': c[3]
                                }
                                for c in cursor.fetchall()
                            ]

            return JsonResponse(data, safe=False, status=200)

        except Exception as e:
            return JsonResponse({'error': str(e)}, status=500)




# class StationSetup(APIView):
#     def post(self, request):
#         try:
#             assembly_id = request.data.get('assembly_id')
#             station_id = request.data.get('station_id')
#             vehicle_id = request.data.get('vehicle_id')

#             if not assembly_id:
#                 return JsonResponse({'error': 'assembly_id is required'}, status=400)

#             with connection.cursor() as cursor:
#                 # --- Check if assembly exists ---
#                 cursor.execute("""
#                     SELECT id, assembly_name, is_active
#                     FROM assembly_mst
#                     WHERE id = %s
#                 """, [assembly_id])
#                 assembly = cursor.fetchone()

#                 if not assembly:
#                     return JsonResponse({'error': 'Assembly not found'}, status=404)

#                 data = {
#                     'assembly_id': assembly[0],
#                     'assembly_name': assembly[1],
#                     'is_active': assembly[2],
#                     'stations': [],
#                     'vehicles': [],
#                     'vehicle_detail': None
#                 }

#                 # --- CASE 1: ACTIVE ASSEMBLY ---
#                 if assembly[2] is True:
#                     # Fetch all active stations for this assembly
#                     cursor.execute("""
#                         SELECT id, station_name
#                         FROM station_mst
#                         WHERE assembly_id = %s AND is_active = TRUE
#                         ORDER BY id ASC
#                     """, [assembly_id])
#                     data['stations'] = [
#                         {'id': s[0], 'station_name': s[1]} for s in cursor.fetchall()
#                     ]

#                     # If a specific vehicle_id is provided, show its details
#                     if vehicle_id:
#                         cursor.execute("""
#                             SELECT vm.id, vm.name, vm.model_id, vm.station, sm.station_name, vm.assembly_id
#                             FROM vehicle_mst vm
#                             LEFT JOIN station_mst sm ON sm.id = vm.station
#                             WHERE vm.id = %s
#                         """, [vehicle_id])
#                         v = cursor.fetchone()
#                         if v:
#                             data['vehicle_detail'] = {
#                                 'vehicle_id': v[0],
#                                 'vehicle_name': v[1],
#                                 'model_id': v[2],
#                                 'station_id': v[3],
#                                 'station_name': v[4],
#                                 'assembly_id': v[5]
#                             }

#                     else:
#                         # Fetch vehicles filtered by station_id (if provided)
#                         if station_id:
#                             cursor.execute("""
#                                 SELECT id, name, model_id, station, assembly_id
#                                 FROM vehicle_mst
#                                 WHERE assembly_id = %s AND station = %s
#                                 ORDER BY id ASC
#                             """, [assembly_id, station_id])
#                         else:
#                             cursor.execute("""
#                                 SELECT id, name, model_id, station, assembly_id
#                                 FROM vehicle_mst
#                                 WHERE assembly_id = %s
#                                 ORDER BY id ASC
#                             """, [assembly_id])

#                         data['vehicles'] = [
#                             {
#                                 'id': v[0],
#                                 'name': v[1],
#                                 'model_id': v[2],
#                                 'station': v[3],
#                                 'assembly_id': v[4]
#                             } for v in cursor.fetchall()
#                         ]

#                 # --- CASE 2: INACTIVE ASSEMBLY ---
#                 else:
#                     # Skip stations, show vehicles directly
#                     cursor.execute("""
#                         SELECT vm.id, vm.name, vm.model_id, vm.station, sm.station_name, vm.assembly_id
#                         FROM vehicle_mst vm
#                         LEFT JOIN station_mst sm ON sm.id = vm.station
#                         WHERE vm.assembly_id = %s
#                         ORDER BY vm.id ASC
#                     """, [assembly_id])
#                     data['vehicles'] = [
#                         {
#                             'id': v[0],
#                             'name': v[1],
#                             'model_id': v[2],
#                             'station_id': v[3],
#                             'station_name': v[4],
#                             'assembly_id': v[5]
#                         } for v in cursor.fetchall()
#                     ]

#             return JsonResponse(data, safe=False, status=200)

#         except Exception as e:
#             return JsonResponse({'error': str(e)}, status=500)

class AssemblyType(APIView):
    def get(self,request):
        with connection.cursor() as cursor:
            cursor.execute("SELECT id,name,is_active FROM assembly_type WHERE is_active=true")
            columns=[col[0] for col in cursor.description]
            rows=cursor.fetchall()
        data=[dict(zip(columns,row))for row in rows]
        return JsonResponse(data,safe=False)

