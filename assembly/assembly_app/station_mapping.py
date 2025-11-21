from django.http import JsonResponse
from django.db import connection,transaction
from rest_framework.views import APIView
from datetime import datetime


class StationMappingAPIView(APIView):
    def get(self, request):
        # 1. Assemblies
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT id, assembly_name, is_station
                FROM assembly_mst
                WHERE is_active = TRUE
                ORDER BY id
            """)
            assemblies = cursor.fetchall()

        # Split assemblies by type
        assemblies_with_station = [a for a in assemblies if a[2] is True]
        assemblies_without_station = [a for a in assemblies if a[2] is False]

        result = []

        # ============================================================
        # 2️⃣ CASE 1: Assemblies WITH stations (existing logic)
        # ============================================================
        if assemblies_with_station:
            assembly_ids = [a[0] for a in assemblies_with_station]

            # 2. Stations
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT id, station_name, assembly_id
                    FROM station_mst
                    WHERE is_active = TRUE AND assembly_id IN %s
                    ORDER BY id
                """, [tuple(assembly_ids)])
                stations = cursor.fetchall()

            station_ids = [s[0] for s in stations]

            # 3. Vehicle mappings for stations - FROM station_mapping
            # FIX: Only execute if station_ids is not empty
            if station_ids:
                with connection.cursor() as cursor:
                    cursor.execute("""
                        SELECT sm.id, sm.station_id, sm.vehicle_id, sm.time, v.name
                        FROM station_mapping sm
                        JOIN vehicle_mst v ON v.id = sm.vehicle_id
                        WHERE sm.station_id IN %s
                        ORDER BY sm.id
                    """, [tuple(station_ids)])
                    mappings = cursor.fetchall()
            else:
                mappings = []

            mapping_ids = [m[0] for m in mappings]

            # 4. Components for station vehicles
            if mapping_ids:  # Check if mapping_ids is not empty
                with connection.cursor() as cursor:
                    cursor.execute("""
                        SELECT smc.station_mapping_id, c.id, c.name, smc.count
                        FROM station_mapping_component smc
                        JOIN component_mst c ON c.id = smc.component
                        WHERE smc.station_mapping_id IN %s
                    """, [tuple(mapping_ids)])
                    components = cursor.fetchall()
            else:
                components = []

            # Convert components
            comp_map = {}
            for mapping_id, cid, cname, count in components:
                comp_map.setdefault(mapping_id, []).append({
                    "component_id": cid,
                    "component_name": cname,
                    "quantity": count
                })

            # Group vehicles by station
            station_map = {}
            for map_id, station_id, vehicle_id, time, vehicle_name in mappings:
                station_map.setdefault(station_id, []).append({
                    "vehicle_id": vehicle_id,
                    "vehicle_name": vehicle_name,
                    "minutes": time,
                    "components": comp_map.get(map_id, [])
                })

            # Group stations by assembly
            assembly_station_map = {}
            for station_id, station_name, assembly_id in stations:
                vehicles = station_map.get(station_id, [])
                assembly_station_map.setdefault(assembly_id, []).append({
                    "station_id": station_id,
                    "station_name": station_name,
                    "no_of_vehicles": len(vehicles),
                    "vehicles": vehicles
                })

            # Add to final result
            for assembly_id, assembly_name, is_station in assemblies_with_station:
                stations_list = assembly_station_map.get(assembly_id, [])
                total_vehicles = sum(s["no_of_vehicles"] for s in stations_list)

                result.append({
                    "assembly_id": assembly_id,
                    "assembly_name": assembly_name,
                    "is_station": True,
                    "no_of_stations": len(stations_list),
                    "no_of_station_vehicles": total_vehicles,
                    "stations": stations_list
                })

        # ============================================================
        # 3️⃣ CASE 2: Assemblies WITHOUT stations (UPDATED LOGIC)
        # ============================================================
        for assembly_id, assembly_name, is_station in assemblies_without_station:

            # A. Fetch vehicles FROM assembly_time_mapping (not vehicle_mst)
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT atm.id, atm.vehicle_id, atm.time, v.name
                    FROM assembly_time_mapping atm
                    JOIN vehicle_mst v ON v.id = atm.vehicle_id
                    WHERE atm.assembly_id = %s
                """, [assembly_id])
                assembly_mappings = cursor.fetchall()

            mapping_ids = [m[0] for m in assembly_mappings]

            # B. Get components from assembly_mapping_component table
            # FIX: Only execute if mapping_ids is not empty
            if mapping_ids:
                with connection.cursor() as cursor:
                    cursor.execute("""
                        SELECT amc.assembly_mapping_id, c.id, c.name, amc.count
                        FROM assembly_mapping_component amc
                        JOIN component_mst c ON c.id = amc.component
                        WHERE amc.assembly_mapping_id IN %s
                    """, [tuple(mapping_ids)])
                    components = cursor.fetchall()
            else:
                components = []

            # Convert components
            comp_map = {}
            for mapping_id, cid, cname, count in components:
                comp_map.setdefault(mapping_id, []).append({
                    "component_id": cid,
                    "component_name": cname,
                    "quantity": count
                })

            # Build vehicle list
            vehicle_list = []
            for mapping_id, vehicle_id, time_val, vehicle_name in assembly_mappings:
                vehicle_list.append({
                    "vehicle_id": vehicle_id,
                    "vehicle_name": vehicle_name,
                    "minutes": time_val,
                    "components": comp_map.get(mapping_id, [])
                })

            # Add result - KEEP CONSISTENT STRUCTURE
            result.append({
                "assembly_id": assembly_id,
                "assembly_name": assembly_name,
                "is_station": False,
                "vehicles": vehicle_list  
            })

        return JsonResponse(result, safe=False)


class StationMappingUpdateAPIView(APIView):
    def post(self, request):
        data = request.data
        station_id = data.get("station_id")
        vehicles = data.get("vehicles", [])
        now = datetime.now()

        if not station_id or not vehicles:
            return JsonResponse({"error": "Missing station_id or vehicles"}, status=400)

        try:
            with transaction.atomic():
                with connection.cursor() as cursor:
                    for vehicle in vehicles:
                        vehicle_id = vehicle["vehicle_id"]
                        minutes = vehicle.get("minutes", 0)
                        components = vehicle.get("components", [])

                        # ✅ Check if station_mapping already exists
                        cursor.execute("""
                            SELECT id FROM public.station_mapping
                            WHERE station_id = %s AND vehicle_id = %s
                        """, [station_id, vehicle_id])
                        result = cursor.fetchone()

                        if result:
                            station_mapping_id = result[0]
                            # Update existing mapping time
                            cursor.execute("""
                                UPDATE public.station_mapping
                                SET time = %s, updated_at = %s
                                WHERE id = %s
                            """, [minutes, now, station_mapping_id])
                        else:
                            # Insert new mapping
                            cursor.execute("""
                                INSERT INTO public.station_mapping (station_id, vehicle_id, time, created_at, updated_at)
                                VALUES (%s, %s, %s, %s, %s)
                                RETURNING id
                            """, [station_id, vehicle_id, minutes, now, now])
                            station_mapping_id = cursor.fetchone()[0]

                        # ✅ Handle Components
                        for comp in components:
                            component_id = comp["component_id"]
                            quantity = comp["quantity"]

                            cursor.execute("""
                                SELECT id FROM public.station_mapping_component
                                WHERE station_mapping_id = %s AND component = %s
                            """, [station_mapping_id, component_id])
                            existing = cursor.fetchone()

                            if existing:
                                # Update count
                                cursor.execute("""
                                    UPDATE public.station_mapping_component
                                    SET count = %s, updated_at = %s
                                    WHERE id = %s
                                """, [quantity, now, existing[0]])
                            else:
                                # Insert new component
                                cursor.execute("""
                                    INSERT INTO public.station_mapping_component
                                    (station_mapping_id, count, component, created_at, updated_at)
                                    VALUES (%s, %s, %s, %s, %s)
                                """, [station_mapping_id, quantity, component_id, now, now])

            return JsonResponse({"message": "Station mapping updated successfully"}, status=200)

        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)


class AssemblyMappingUpdateAPIView(APIView):
    def post(self, request):
        data = request.data
        assembly_id = data.get("assembly_id")
        vehicles = data.get("vehicles", [])
        now = datetime.now()

        if not assembly_id or not vehicles:
            return JsonResponse({"error": "Missing assembly_id or vehicles"}, status=400)

        try:
            with transaction.atomic():
                with connection.cursor() as cursor:
                    # First, check if assembly exists and is_station = false
                    cursor.execute("""
                        SELECT id, is_station FROM assembly_mst 
                        WHERE id = %s AND is_active = TRUE
                    """, [assembly_id])
                    assembly = cursor.fetchone()
                    
                    if not assembly:
                        return JsonResponse({"error": "Assembly not found"}, status=404)
                    
                    if assembly[1]:  # is_station = true
                        return JsonResponse({"error": "This API is only for assemblies without stations"}, status=400)

                    for vehicle in vehicles:
                        vehicle_id = vehicle["vehicle_id"]
                        minutes = vehicle.get("minutes", 0)
                        components = vehicle.get("components", [])

                        # ✅ Check if assembly_time_mapping already exists
                        cursor.execute("""
                            SELECT id FROM public.assembly_time_mapping
                            WHERE assembly_id = %s AND vehicle_id = %s
                        """, [assembly_id, vehicle_id])
                        result = cursor.fetchone()

                        if result:
                            assembly_mapping_id = result[0]
                            # Update existing mapping time
                            cursor.execute("""
                                UPDATE public.assembly_time_mapping
                                SET time = %s, updated_at = %s
                                WHERE id = %s
                            """, [minutes, now, assembly_mapping_id])
                        else:
                            # Insert new mapping
                            cursor.execute("""
                                INSERT INTO public.assembly_time_mapping 
                                (assembly_id, vehicle_id, time, created_at, updated_at)
                                VALUES (%s, %s, %s, %s, %s)
                                RETURNING id
                            """, [assembly_id, vehicle_id, minutes, now, now])
                            assembly_mapping_id = cursor.fetchone()[0]

                        # ✅ Handle Components for assembly_mapping_component
                        for comp in components:
                            component_id = comp["component_id"]
                            quantity = comp["quantity"]

                            cursor.execute("""
                                SELECT id FROM public.assembly_mapping_component
                                WHERE assembly_mapping_id = %s AND component = %s
                            """, [assembly_mapping_id, component_id])
                            existing = cursor.fetchone()

                            if existing:
                                # Update count
                                cursor.execute("""
                                    UPDATE public.assembly_mapping_component
                                    SET count = %s, updated_at = %s
                                    WHERE id = %s
                                """, [quantity, now, existing[0]])
                            else:
                                # Insert new component
                                cursor.execute("""
                                    INSERT INTO public.assembly_mapping_component
                                    (assembly_mapping_id, count, component, created_at, updated_at)
                                    VALUES (%s, %s, %s, %s, %s)
                                """, [assembly_mapping_id, quantity, component_id, now, now])

            return JsonResponse({"message": "Assembly mapping updated successfully"}, status=200)

        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)



# from django.http import JsonResponse
# from django.db import connection,transaction
# from rest_framework.views import APIView
# from datetime import datetime


# class StationMappingAPIView(APIView):
#     def get(self, request):

#         # 1. Assemblies
#         with connection.cursor() as cursor:
#             cursor.execute("""
#                 SELECT id, assembly_name, is_station
#                 FROM assembly_mst
#                 WHERE is_active = TRUE
#                 ORDER BY id
#             """)
#             assemblies = cursor.fetchall()

#         # Split assemblies by type
#         assemblies_with_station = [a for a in assemblies if a[2] is True]
#         assemblies_without_station = [a for a in assemblies if a[2] is False]

#         result = []

#         # ============================================================
#         # 2️⃣ CASE 1: Assemblies WITH stations (existing logic)
#         # ============================================================
#         if assemblies_with_station:
#             assembly_ids = [a[0] for a in assemblies_with_station]

#             # 2. Stations
#             with connection.cursor() as cursor:
#                 cursor.execute("""
#                     SELECT id, station_name, assembly_id
#                     FROM station_mst
#                     WHERE is_active = TRUE AND assembly_id IN %s
#                     ORDER BY id
#                 """, [tuple(assembly_ids)])
#                 stations = cursor.fetchall()

#             station_ids = [s[0] for s in stations]

#             # 3. Vehicle mappings for stations - FROM station_mapping
#             with connection.cursor() as cursor:
#                 cursor.execute("""
#                     SELECT sm.id, sm.station_id, sm.vehicle_id, sm.time, v.name
#                     FROM station_mapping sm
#                     JOIN vehicle_mst v ON v.id = sm.vehicle_id
#                     WHERE sm.station_id IN %s
#                     ORDER BY sm.id
#                 """, [tuple(station_ids)])
#                 mappings = cursor.fetchall()

#             mapping_ids = [m[0] for m in mappings]

#             # 4. Components for station vehicles
#             if mapping_ids:  # Check if mapping_ids is not empty
#                 with connection.cursor() as cursor:
#                     cursor.execute("""
#                         SELECT smc.station_mapping_id, c.id, c.name, smc.count
#                         FROM station_mapping_component smc
#                         JOIN component_mst c ON c.id = smc.component
#                         WHERE smc.station_mapping_id IN %s
#                     """, [tuple(mapping_ids)])
#                     components = cursor.fetchall()
#             else:
#                 components = []

#             # Convert components
#             comp_map = {}
#             for mapping_id, cid, cname, count in components:
#                 comp_map.setdefault(mapping_id, []).append({
#                     "component_id": cid,
#                     "component_name": cname,
#                     "quantity": count
#                 })

#             # Group vehicles by station
#             station_map = {}
#             for map_id, station_id, vehicle_id, time, vehicle_name in mappings:
#                 station_map.setdefault(station_id, []).append({
#                     "vehicle_id": vehicle_id,
#                     "vehicle_name": vehicle_name,
#                     "minutes": time,
#                     "components": comp_map.get(map_id, [])
#                 })

#             # Group stations by assembly
#             assembly_station_map = {}
#             for station_id, station_name, assembly_id in stations:
#                 vehicles = station_map.get(station_id, [])
#                 assembly_station_map.setdefault(assembly_id, []).append({
#                     "station_id": station_id,
#                     "station_name": station_name,
#                     "no_of_vehicles": len(vehicles),
#                     "vehicles": vehicles
#                 })

#             # Add to final result
#             for assembly_id, assembly_name, is_station in assemblies_with_station:
#                 stations_list = assembly_station_map.get(assembly_id, [])
#                 total_vehicles = sum(s["no_of_vehicles"] for s in stations_list)

#                 result.append({
#                     "assembly_id": assembly_id,
#                     "assembly_name": assembly_name,
#                     "is_station": True,
#                     "no_of_stations": len(stations_list),
#                     "no_of_station_vehicles": total_vehicles,
#                     "stations": stations_list
#                 })

#         # ============================================================
#         # 3️⃣ CASE 2: Assemblies WITHOUT stations (UPDATED LOGIC)
#         # ============================================================
#         for assembly_id, assembly_name, is_station in assemblies_without_station:

#             # A. Fetch vehicles FROM assembly_time_mapping (not vehicle_mst)
#             with connection.cursor() as cursor:
#                 cursor.execute("""
#                     SELECT atm.id, atm.vehicle_id, atm.time, v.name
#                     FROM assembly_time_mapping atm
#                     JOIN vehicle_mst v ON v.id = atm.vehicle_id
#                     WHERE atm.assembly_id = %s
#                 """, [assembly_id])
#                 assembly_mappings = cursor.fetchall()

#             mapping_ids = [m[0] for m in assembly_mappings]

#             # B. Get components from assembly_mapping_component table
#             if mapping_ids:  # Check if mapping_ids is not empty
#                 with connection.cursor() as cursor:
#                     cursor.execute("""
#                         SELECT amc.assembly_mapping_id, c.id, c.name, amc.count
#                         FROM assembly_mapping_component amc
#                         JOIN component_mst c ON c.id = amc.component
#                         WHERE amc.assembly_mapping_id IN %s
#                     """, [tuple(mapping_ids)])
#                     components = cursor.fetchall()
#             else:
#                 components = []

#             # Convert components
#             comp_map = {}
#             for mapping_id, cid, cname, count in components:
#                 comp_map.setdefault(mapping_id, []).append({
#                     "component_id": cid,
#                     "component_name": cname,
#                     "quantity": count
#                 })

#             # Build vehicle list
#             vehicle_list = []
#             for mapping_id, vehicle_id, time_val, vehicle_name in assembly_mappings:
#                 vehicle_list.append({
#                     "vehicle_id": vehicle_id,
#                     "vehicle_name": vehicle_name,
#                     "minutes": time_val,
#                     "components": comp_map.get(mapping_id, [])
#                 })

#             # Add result - KEEP CONSISTENT STRUCTURE
#             result.append({
#                 "assembly_id": assembly_id,
#                 "assembly_name": assembly_name,
#                 "is_station": False,
#                 # "no_of_stations": 0,  # Added for consistency
#                 # "no_of_station_vehicles": len(vehicle_list),  # Added for consistency
#                 # "stations": [],  # Added for consistency
#                 "vehicles": vehicle_list  
#             })

#         return JsonResponse(result, safe=False)


    
    
    
# class StationMappingUpdateAPIView(APIView):
#     def post(self, request):
#         data = request.data
#         station_id = data.get("station_id")
#         vehicles = data.get("vehicles", [])
#         now = datetime.now()

#         if not station_id or not vehicles:
#             return JsonResponse({"error": "Missing station_id or vehicles"}, status=400)

#         try:
#             with transaction.atomic():
#                 with connection.cursor() as cursor:
#                     for vehicle in vehicles:
#                         vehicle_id = vehicle["vehicle_id"]
#                         minutes = vehicle.get("minutes", 0)
#                         components = vehicle.get("components", [])

#                         # ✅ Check if station_mapping already exists
#                         cursor.execute("""
#                             SELECT id FROM public.station_mapping
#                             WHERE station_id = %s AND vehicle_id = %s
#                         """, [station_id, vehicle_id])
#                         result = cursor.fetchone()

#                         if result:
#                             station_mapping_id = result[0]
#                             # Update existing mapping time
#                             cursor.execute("""
#                                 UPDATE public.station_mapping
#                                 SET time = %s, updated_at = %s
#                                 WHERE id = %s
#                             """, [minutes, now, station_mapping_id])
#                         else:
#                             # Insert new mapping
#                             cursor.execute("""
#                                 INSERT INTO public.station_mapping (station_id, vehicle_id, time, created_at, updated_at)
#                                 VALUES (%s, %s, %s, %s, %s)
#                                 RETURNING id
#                             """, [station_id, vehicle_id, minutes, now, now])
#                             station_mapping_id = cursor.fetchone()[0]

#                         # ✅ Handle Components
#                         for comp in components:
#                             component_id = comp["component_id"]
#                             quantity = comp["quantity"]

#                             cursor.execute("""
#                                 SELECT id FROM public.station_mapping_component
#                                 WHERE station_mapping_id = %s AND component = %s
#                             """, [station_mapping_id, component_id])
#                             existing = cursor.fetchone()

#                             if existing:
#                                 # Update count
#                                 cursor.execute("""
#                                     UPDATE public.station_mapping_component
#                                     SET count = %s, updated_at = %s
#                                     WHERE id = %s
#                                 """, [quantity, now, existing[0]])
#                             else:
#                                 # Insert new component
#                                 cursor.execute("""
#                                     INSERT INTO public.station_mapping_component
#                                     (station_mapping_id, count, component, created_at, updated_at)
#                                     VALUES (%s, %s, %s, %s, %s)
#                                 """, [station_mapping_id, quantity, component_id, now, now])

#             return JsonResponse({"message": "Station mapping updated successfully"}, status=200)

#         except Exception as e:
#             return JsonResponse({"error": str(e)}, status=500)


# class AssemblyMappingUpdateAPIView(APIView):
#     def post(self, request):
#         data = request.data
#         assembly_id = data.get("assembly_id")
#         vehicles = data.get("vehicles", [])
#         now = datetime.now()

#         if not assembly_id or not vehicles:
#             return JsonResponse({"error": "Missing assembly_id or vehicles"}, status=400)

#         try:
#             with transaction.atomic():
#                 with connection.cursor() as cursor:
#                     # First, check if assembly exists and is_station = false
#                     cursor.execute("""
#                         SELECT id, is_station FROM assembly_mst 
#                         WHERE id = %s AND is_active = TRUE
#                     """, [assembly_id])
#                     assembly = cursor.fetchone()
                    
#                     if not assembly:
#                         return JsonResponse({"error": "Assembly not found"}, status=404)
                    
#                     if assembly[1]:  # is_station = true
#                         return JsonResponse({"error": "This API is only for assemblies without stations"}, status=400)

#                     for vehicle in vehicles:
#                         vehicle_id = vehicle["vehicle_id"]
#                         minutes = vehicle.get("minutes", 0)
#                         components = vehicle.get("components", [])

#                         # ✅ Check if assembly_time_mapping already exists
#                         cursor.execute("""
#                             SELECT id FROM public.assembly_time_mapping
#                             WHERE assembly_id = %s AND vehicle_id = %s
#                         """, [assembly_id, vehicle_id])
#                         result = cursor.fetchone()

#                         if result:
#                             assembly_mapping_id = result[0]
#                             # Update existing mapping time
#                             cursor.execute("""
#                                 UPDATE public.assembly_time_mapping
#                                 SET time = %s, updated_at = %s
#                                 WHERE id = %s
#                             """, [minutes, now, assembly_mapping_id])
#                         else:
#                             # Insert new mapping
#                             cursor.execute("""
#                                 INSERT INTO public.assembly_time_mapping 
#                                 (assembly_id, vehicle_id, time, created_at, updated_at)
#                                 VALUES (%s, %s, %s, %s, %s)
#                                 RETURNING id
#                             """, [assembly_id, vehicle_id, minutes, now, now])
#                             assembly_mapping_id = cursor.fetchone()[0]

#                         # ✅ Handle Components for assembly_mapping_component
#                         for comp in components:
#                             component_id = comp["component_id"]
#                             quantity = comp["quantity"]

#                             cursor.execute("""
#                                 SELECT id FROM public.assembly_mapping_component
#                                 WHERE assembly_mapping_id = %s AND component = %s
#                             """, [assembly_mapping_id, component_id])
#                             existing = cursor.fetchone()

#                             if existing:
#                                 # Update count
#                                 cursor.execute("""
#                                     UPDATE public.assembly_mapping_component
#                                     SET count = %s, updated_at = %s
#                                     WHERE id = %s
#                                 """, [quantity, now, existing[0]])
#                             else:
#                                 # Insert new component
#                                 cursor.execute("""
#                                     INSERT INTO public.assembly_mapping_component
#                                     (assembly_mapping_id, count, component, created_at, updated_at)
#                                     VALUES (%s, %s, %s, %s, %s)
#                                 """, [assembly_mapping_id, quantity, component_id, now, now])

#             return JsonResponse({"message": "Assembly mapping updated successfully"}, status=200)

#         except Exception as e:
#             return JsonResponse({"error": str(e)}, status=500)