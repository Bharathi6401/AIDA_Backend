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

# -----------------------------------------------------------------------------------------------------------------------------

from django.http import JsonResponse
from rest_framework.views import APIView
from rest_framework import status
from django.db import connection
import logging

logger = logging.getLogger(__name__)


class BaseHierarchyAPIView(APIView):
    """Base class with common functionality for hierarchy APIs"""
    
    def handle_exception(self, exc):
        """Global exception handler"""
        logger.error(f"Error in {self.__class__.__name__}: {str(exc)}")
        return JsonResponse(
            {"error": "Internal server error", "details": str(exc)}, 
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            safe=False
        )


class MainAssemblyHierarchyAPIView(BaseHierarchyAPIView):
    """API for plant → main assembly → station → vehicle → component hierarchy"""

    def get(self, request):
        try:
            final_result = self.get_assembly_hierarchy()
            return JsonResponse(final_result, safe=False)
            
        except Exception as e:
            return self.handle_exception(e)

    def get_assembly_hierarchy(self):
        """Get complete assembly hierarchy in a single optimized query"""
        
        query = """
            WITH station_vehicle_counts AS (
                SELECT 
                    s.assembly_id,
                    s.id as station_id,
                    COUNT(DISTINCT masm.vehicle_id) as vehicle_count
                FROM station_mst s
                LEFT JOIN main_assembly_station_mapping masm ON masm.station = s.id
                GROUP BY s.assembly_id, s.id
            ),
            assembly_counts AS (
                SELECT 
                    ma.id as main_assembly_id,
                    COUNT(DISTINCT s.id) as station_count,
                    COUNT(DISTINCT masm.vehicle_id) as vehicle_count
                FROM main_assembly_mst ma
                LEFT JOIN station_mst s ON s.assembly_id = ma.id
                LEFT JOIN main_assembly_station_mapping masm ON masm.station = s.id
                GROUP BY ma.id
            )
            
            SELECT
                p.plant_id,  
                p.plant_name,
                ma.id as main_assembly_id,
                ma.main_assembly,
                ac.station_count,
                ac.vehicle_count,
                s.id as station_id,
                s.station_name,
                s.is_sub_assembly,
                svc.vehicle_count as station_vehicle_count,
                v.id as vehicle_id,
                v.name as vehicle_name, 
                masm.time as minutes,
                c.id as component_id,
                c.name as component_name,
                smc.count as component_count
                
            FROM plant_mst p
            JOIN main_assembly_mst ma ON ma.plant = p.plant_id
            LEFT JOIN assembly_counts ac ON ac.main_assembly_id = ma.id
            LEFT JOIN station_mst s ON s.assembly_id = ma.id
            LEFT JOIN station_vehicle_counts svc ON svc.station_id = s.id
            LEFT JOIN main_assembly_station_mapping masm ON masm.station = s.id
            LEFT JOIN vehicle_mst v ON v.id = masm.vehicle_id
            LEFT JOIN station_mapping_component smc ON smc.station_mapping_id = masm.id
            LEFT JOIN component_mst c ON c.id = smc.component
            ORDER BY p.plant_name, ma.main_assembly, s.station_name, v.name, c.name
        """
        
        with connection.cursor() as cursor:
            cursor.execute(query)
            rows = cursor.fetchall()

        return self.structure_assembly_data(rows)

    def structure_assembly_data(self, rows):
        """Structure the flat SQL result into hierarchical format"""
        
        assemblies_map = {}
        
        for row in rows:
            (plant_id, plant_name, main_assembly_id, main_assembly_name, station_count, 
             vehicle_count, station_id, station_name, has_sub_assembly, 
             station_vehicle_count, vehicle_id, vehicle_name, minutes, 
             component_id, component_name, component_count) = row
            
            # Create assembly key
            assembly_key = f"{plant_name}_{main_assembly_id}"
            
            # Initialize assembly
            if assembly_key not in assemblies_map:
                assemblies_map[assembly_key] = {
                    "plant_id":  plant_id,
                    "plant_name": plant_name,
                    "main_assembly_id": main_assembly_id,
                    "main_assembly_name": main_assembly_name,
                    "no_of_stations": station_count or 0,
                    "no_of_vehicles": vehicle_count or 0,
                    "stations": {}
                }
            
            assembly = assemblies_map[assembly_key]
            
            # Skip if no station
            if not station_id:
                continue
                
            # Initialize station
            station_key = str(station_id)
            if station_key not in assembly["stations"]:
                assembly["stations"][station_key] = {
                    "station_id": station_id,
                    "station_name": station_name,
                    "has_sub_assembly": bool(has_sub_assembly),
                    "no_of_vehicles": station_vehicle_count or 0,
                    "vehicles": {}
                }
            
            station = assembly["stations"][station_key]
            
            # Skip if no vehicle
            if not vehicle_id:
                continue
                
            # Initialize vehicle
            vehicle_key = str(vehicle_id)
            if vehicle_key not in station["vehicles"]:
                station["vehicles"][vehicle_key] = {
                    "vehicle_id": vehicle_id,
                    "vehicle_name": vehicle_name,
                    "minutes": minutes,
                    "components": []
                }
            
            vehicle = station["vehicles"][vehicle_key]
            
            # Add component if exists
            if component_id and component_name:
                vehicle["components"].append({
                    "component_id": component_id,
                    "component_name": component_name,
                    "count": component_count
                })
        
        # Convert maps to lists and return
        return self.convert_maps_to_lists(assemblies_map)

    def convert_maps_to_lists(self, assemblies_map):
        """Convert nested dictionaries to lists for final response"""
        result = []
        for assembly in assemblies_map.values():
            assembly["stations"] = list(assembly["stations"].values())
            for station in assembly["stations"]:
                station["vehicles"] = list(station["vehicles"].values())
            result.append(assembly)
        return result


class SubAssemblyListingAPI(BaseHierarchyAPIView):
    """API for station → sub-assembly → sub-station → vehicle → component hierarchy"""

    def get(self, request):
        try:
            final_result = self.get_sub_assembly_hierarchy()
            return JsonResponse(final_result, safe=False)
            
        except Exception as e:
            return self.handle_exception(e)

    def get_sub_assembly_hierarchy(self):
        """Get complete sub-assembly hierarchy in optimized queries"""
        
        # Single query to get all data
        query = """
            SELECT 
                s.id as station_id,
                s.station_name,
                sa.id as sub_assembly_id,
                sa.name as sub_assembly_name,
                sas.id as sub_station_id,
                sas.name as sub_station_name,
                sasm.id as mapping_id,
                v.id as vehicle_id,
                v.name as vehicle_name,
                sasm.time,
                c.id as component_id,
                c.name as component_name,
                sasmc.count as component_count
                
            FROM station_mst s
            JOIN sub_assembly_mst sa ON sa.station = s.id
            JOIN sub_assembly_station sas ON sas.sub_assembly_id = sa.id
            JOIN sub_assembly_station_mapping sasm ON sasm.station_id = sas.id
            JOIN vehicle_mst v ON v.id = sasm.vehicle_id
            LEFT JOIN sub_assembly_station_mapping_component sasmc ON sasmc.sub_assembly_station_mapping = sasm.id
            LEFT JOIN component_mst c ON c.id = sasmc.component
            ORDER BY s.station_name, sa.name, sas.name, v.name, c.name
        """
        
        with connection.cursor() as cursor:
            cursor.execute(query)
            rows = cursor.fetchall()

        return self.structure_sub_assembly_data(rows)

    def structure_sub_assembly_data(self, rows):
        """Structure the flat SQL result into hierarchical format matching main assembly"""
        
        # Transform to match main assembly structure but with sub-assembly hierarchy
        result = []
        current_station = None
        current_sub_assembly = None
        current_sub_station = None
        
        for row in rows:
            (station_id, station_name, sub_assembly_id, sub_assembly_name,
             sub_station_id, sub_station_name, mapping_id, vehicle_id,
             vehicle_name, time, component_id, component_name, component_count) = row
            
            # Find or create station
            if not current_station or current_station["station_id"] != station_id:
                current_station = {
                    "station_id": station_id,
                    "station_name": station_name,
                    "has_sub_assembly": True,  # Always true for this API
                    "no_of_vehicles": 0,  # Will calculate below
                    "sub_assemblies": {}
                }
                result.append(current_station)
            
            # Find or create sub-assembly
            sub_assembly_key = str(sub_assembly_id)
            if sub_assembly_key not in current_station["sub_assemblies"]:
                current_station["sub_assemblies"][sub_assembly_key] = {
                    "sub_assembly_id": sub_assembly_id,
                    "sub_assembly_name": sub_assembly_name,
                    "stations": {}
                }
            
            current_sub_assembly = current_station["sub_assemblies"][sub_assembly_key]
            
            # Find or create sub-station
            sub_station_key = str(sub_station_id)
            if sub_station_key not in current_sub_assembly["stations"]:
                current_sub_assembly["stations"][sub_station_key] = {
                    "sub_station_id": sub_station_id,
                    "sub_station_name": sub_station_name,
                    "vehicles": {}
                }
            
            current_sub_station = current_sub_assembly["stations"][sub_station_key]
            
            # Find or create vehicle
            vehicle_key = str(vehicle_id)
            if vehicle_key not in current_sub_station["vehicles"]:
                current_sub_station["vehicles"][vehicle_key] = {
                    "vehicle_id": vehicle_id,
                    "vehicle_name": vehicle_name,
                    "time": time,
                    "components": []
                }
                # Count vehicles for the main station
                current_station["no_of_vehicles"] += 1
            
            vehicle = current_sub_station["vehicles"][vehicle_key]
            
            # Add component if exists
            if component_id and component_name:
                vehicle["components"].append({
                    "component_id": component_id,
                    "component_name": component_name,
                    "count": component_count
                })
        
        # Convert nested dictionaries to lists
        return self.convert_sub_assembly_maps_to_lists(result)

    def convert_sub_assembly_maps_to_lists(self, stations):
        """Convert nested dictionaries to lists for final response"""
        for station in stations:
            station["sub_assemblies"] = list(station["sub_assemblies"].values())
            for sub_assembly in station["sub_assemblies"]:
                sub_assembly["stations"] = list(sub_assembly["stations"].values())
                for sub_station in sub_assembly["stations"]:
                    sub_station["vehicles"] = list(sub_station["vehicles"].values())
        return stations
