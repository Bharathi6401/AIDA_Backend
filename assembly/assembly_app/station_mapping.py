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



class MainAssemblyHierarchyAPIView(APIView):

    def get(self, request):

        final_result = []

        # 1️⃣ Get plant + main assembly list
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT p.plant_name, id, ma.main_assembly
                FROM plant_mst p
                JOIN main_assembly_mst ma ON ma.plant = p.plant_id
            """)
            assemblies = cursor.fetchall()

        for plant_name, main_assembly_id, main_assembly_name in assemblies:

            # 2️⃣ Count stations and vehicles for top table
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT COUNT(*)
                    FROM station_mst
                    WHERE assembly_id = %s
                """, [main_assembly_id])
                no_of_stations = cursor.fetchone()[0]

                cursor.execute("""
                    SELECT COUNT(DISTINCT masm.vehicle_id)
                    FROM main_assembly_station_mapping masm
                    JOIN station_mst s ON masm.station = s.id
                    WHERE s.assembly_id = %s
                """, [main_assembly_id])
                no_of_vehicles = cursor.fetchone()[0]

            assembly_dict = {
                "plant_name": plant_name,
                "main_assembly_name": main_assembly_name,
                "no_of_stations": no_of_stations,
                "no_of_vehicles": no_of_vehicles,
                "stations": []
            }

            # 3️⃣ Get stations for that main assembly
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT id, station_name, is_sub_assembly
                    FROM station_mst
                    WHERE assembly_id = %s
                """, [main_assembly_id])
                stations = cursor.fetchall()

            for station_id, station_name, has_sub_assembly in stations:

                # 4️⃣ Count vehicles in that station
                with connection.cursor() as cursor:
                    cursor.execute("""
                        SELECT COUNT(DISTINCT vehicle_id)
                        FROM main_assembly_station_mapping
                        WHERE station = %s
                    """, [station_id])
                    no_of_vehicles_station = cursor.fetchone()[0]

                station_dict = {
                    "station_name": station_name,
                    "has_sub_assembly": bool(has_sub_assembly),
                    "no_of_vehicles": no_of_vehicles_station,
                    "vehicles": []
                }

                # 5️⃣ Get station-wise vehicle list
                with connection.cursor() as cursor:
                    cursor.execute("""
                        SELECT v.name, masm.time, v.id
                        FROM main_assembly_station_mapping masm
                        JOIN vehicle_mst v ON v.id = masm.vehicle_id
                        WHERE masm.station = %s
                    """, [station_id])
                    vehicles = cursor.fetchall()

                for vehicle_name, minutes, vehicle_id in vehicles:

                    vehicle_dict = {
                        "vehicle_name": vehicle_name,
                        "minutes": minutes,
                        "components": []
                    }

                    # 6️⃣ Get components mapped for that station & vehicle
                    with connection.cursor() as cursor:
                        cursor.execute("""
                        SELECT c.name, smc.count
                        FROM station_mapping_component smc
                        JOIN component_mst c ON c.id = smc.component
                        JOIN main_assembly_station_mapping masm
                            ON masm.id = smc.station_mapping_id      -- FIXED
                        WHERE masm.station = %s AND masm.vehicle_id = %s
                    """, [station_id, vehicle_id])
                        components = cursor.fetchall()


                    for component_name, count in components:
                        vehicle_dict["components"].append({
                            "component_name": component_name,
                            "count": count
                        })

                    station_dict["vehicles"].append(vehicle_dict)

                assembly_dict["stations"].append(station_dict)

            final_result.append(assembly_dict)

        return JsonResponse(final_result, safe=False)




from django.http import JsonResponse
from rest_framework.views import APIView
from django.db import connection

class SubAssemblyListingAPI(APIView):
    def get(self, request):
        try:
            response_data = []

            with connection.cursor() as cursor:
                # Get all stations that have sub assemblies
                cursor.execute("""
                    SELECT DISTINCT s.id, s.station_name
                    FROM station_mst s
                    JOIN sub_assembly_mst sa ON sa.station = s.id
                """)
                stations = cursor.fetchall()

                for station_id, station_name in stations:
                    station_dict = {
                        "station_id": station_id,
                        "station_name": station_name,
                        "sub_assemblies": []
                    }

                    # Get sub-assemblies under that station
                    cursor.execute("""
                        SELECT id, name
                        FROM sub_assembly_mst
                        WHERE station = %s
                    """, [station_id])
                    sub_assemblies = cursor.fetchall()

                    for sa_id, sa_name in sub_assemblies:
                        sa_dict = {
                            "sub_assembly_id": sa_id,
                            "sub_assembly_name": sa_name,
                            "stations": []
                        }

                        # Get stations of that sub-assembly
                        cursor.execute("""
                            SELECT id, name
                            FROM sub_assembly_station
                            WHERE sub_assembly_id = %s
                        """, [sa_id])
                        sub_stations = cursor.fetchall()

                        for sub_st_id, sub_st_name in sub_stations:
                            sub_st_dict = {
                                "sub_station_id": sub_st_id,
                                "sub_station_name": sub_st_name,
                                "vehicles": []
                            }

                            # Get vehicle mappings
                            cursor.execute("""
                                SELECT m.id, v.id, v.name, m.time
                                FROM sub_assembly_station_mapping m
                                JOIN vehicle_mst v ON v.id = m.vehicle_id
                                WHERE m.station_id = %s
                            """, [sub_st_id])
                            vehicles = cursor.fetchall()

                            for mapping_id, vehicle_id, vehicle_name, time in vehicles:
                                vehicle_dict = {
                                    "vehicle_id": vehicle_id,
                                    "vehicle_name": vehicle_name,
                                    "time": time,
                                    "components": []
                                }

                                # ↓↓↓ Get components for that mapping ↓↓↓
                                cursor.execute("""
                                    SELECT c.name, smc.count
                                    FROM sub_assembly_station_mapping_component smc
                                    JOIN component_mst c ON c.id = smc.component
                                    WHERE smc.sub_assembly_station_mapping = %s
                                """, [mapping_id])
                                components = cursor.fetchall()

                                for component_name, count in components:
                                    vehicle_dict["components"].append({
                                        "component": component_name,
                                        "count": count
                                    })

                                sub_st_dict["vehicles"].append(vehicle_dict)

                            sa_dict["stations"].append(sub_st_dict)

                        station_dict["sub_assemblies"].append(sa_dict)

                    response_data.append(station_dict)

            return JsonResponse({"status": True, "data": response_data}, status=200)

        except Exception as e:
            return JsonResponse({"status": False, "error": str(e)}, status=500)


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