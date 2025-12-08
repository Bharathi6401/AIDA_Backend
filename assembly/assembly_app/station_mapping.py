from django.http import JsonResponse
from rest_framework.views import APIView
from rest_framework import status
from django.db import connection
import logging
from django.db import connection, transaction
import json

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
                smc.count as component_count,
                smc.sequence as component_sequence 
                
            FROM plant_mst p
            JOIN main_assembly_mst ma ON ma.plant = p.plant_id
            LEFT JOIN assembly_counts ac ON ac.main_assembly_id = ma.id
            LEFT JOIN station_mst s ON s.assembly_id = ma.id
            LEFT JOIN station_vehicle_counts svc ON svc.station_id = s.id
            LEFT JOIN vehicle_mst v 
                ON v.assembly_id = ma.id
            LEFT JOIN main_assembly_station_mapping masm 
                ON masm.station = s.id AND masm.vehicle_id = v.id
            LEFT JOIN station_mapping_component smc ON smc.station_mapping_id = masm.id
            LEFT JOIN component_mst c ON c.id = smc.component
            ORDER BY p.plant_name, ma.main_assembly, s.station_name, v.name, smc.sequence, c.name
        """
        
        with connection.cursor() as cursor:
            cursor.execute(query)
            rows = cursor.fetchall()

        return self.structure_assembly_data(rows)

    def structure_assembly_data(self, rows):
        """Structure the flat SQL result into plant → assemblies → stations → vehicles → components"""
        
        plants_map = {}
        
        for row in rows:
            (plant_id, plant_name, main_assembly_id, main_assembly_name, station_count, 
             vehicle_count, station_id, station_name, has_sub_assembly, 
             station_vehicle_count, vehicle_id, vehicle_name, minutes, 
             component_id, component_name, component_count,component_sequence) = row
            
            # ---- GROUP BY PLANT ----
            if plant_id not in plants_map:
                plants_map[plant_id] = {
                    "plant_id": plant_id,
                    "plant_name": plant_name,
                    "main_assemblies": {}
                }
            
            plant = plants_map[plant_id]
            
            if main_assembly_id not in plant["main_assemblies"]:
                plant["main_assemblies"][main_assembly_id] = {
                    "main_assembly_id": main_assembly_id,
                    "main_assembly_name": main_assembly_name,
                    "no_of_stations": station_count or 0,
                    "no_of_vehicles": vehicle_count or 0,
                    "stations": {}
                }
            
            assembly = plant["main_assemblies"][main_assembly_id]
            
            if not station_id:
                continue
            
            if station_id not in assembly["stations"]:
                assembly["stations"][station_id] = {
                    "station_id": station_id,
                    "station_name": station_name,
                    "has_sub_assembly": bool(has_sub_assembly),
                    "no_of_vehicles": station_vehicle_count or 0,
                    "vehicles": {}
                }
            
            station = assembly["stations"][station_id]
            
            if not vehicle_id:
                continue
            
            if vehicle_id not in station["vehicles"]:
                station["vehicles"][vehicle_id] = {
                    "vehicle_id": vehicle_id,
                    "vehicle_name": vehicle_name,
                    "minutes": minutes,
                    "components": []
                }
            
            vehicle = station["vehicles"][vehicle_id]
            
            if component_id:
                vehicle["components"].append({
                    "component_id": component_id,
                    "component_name": component_name,
                    "count": component_count,
                    "sequence": component_sequence
                })
        
        return self.convert_maps_to_lists(plants_map)

    def convert_maps_to_lists(self, plants_map):
        """Convert maps to lists for final JSON"""
        final = []
        for plant in plants_map.values():
            plant["main_assemblies"] = list(plant["main_assemblies"].values())
            plant["no_of_main_assemblies"] = len(plant["main_assemblies"])
            for assembly in plant["main_assemblies"]:
                assembly["stations"] = list(assembly["stations"].values())
                for station in assembly["stations"]:
                    station["vehicles"] = list(station["vehicles"].values())
            final.append(plant)
        return final



# class SubAssemblyListingAPI(BaseHierarchyAPIView):
#     """API for station → sub-assembly → sub-station → vehicle → component hierarchy"""

#     def get(self, request):
#         try:
#             final_result = self.get_sub_assembly_hierarchy()
#             return JsonResponse(final_result, safe=False)
            
#         except Exception as e:
#             return self.handle_exception(e)

#     def get_sub_assembly_hierarchy(self):
#         """Get complete sub-assembly hierarchy in optimized queries"""
        
#         query = """
#             SELECT 
#                 p.plant_id,
#                 p.plant_name,
#                 ma.id as main_assembly_id,
#                 ma.main_assembly as main_assembly_name,
#                 s.id as station_id,
#                 s.station_name,
#                 sa.id as sub_assembly_id,
#                 sa.name as sub_assembly_name,
#                 sa.is_station,
#                 sas.id as sub_station_id,
#                 sas.name as sub_station_name,
#                 sasm.id as mapping_id,
#                 v.id as vehicle_id,
#                 v.name as vehicle_name,
#                 sasm.time,
#                 c.id as component_id,
#                 c.name as component_name,
#                 sasmc.count as component_count

#             FROM plant_mst p
#             JOIN main_assembly_mst ma ON ma.plant = p.plant_id
#             JOIN station_mst s ON s.assembly_id = ma.id
#             JOIN sub_assembly_mst sa ON sa.station = s.id
#             LEFT JOIN sub_assembly_station sas ON sas.sub_assembly_id = sa.id
#             LEFT JOIN sub_assembly_station_mapping sasm ON sasm.station_id = sas.id
#             LEFT JOIN vehicle_mst v ON v.id = sasm.vehicle_id
#             LEFT JOIN sub_assembly_station_mapping_component sasmc ON sasmc.sub_assembly_station_mapping = sasm.id
#             LEFT JOIN component_mst c ON c.id = sasmc.component
#             ORDER BY p.plant_name, ma.main_assembly, s.station_name, sa.name, sas.name, v.name, c.name

#         """
        
#         with connection.cursor() as cursor:
#             cursor.execute(query)
#             rows = cursor.fetchall()

#         return self.structure_sub_assembly_data(rows)

#     def structure_sub_assembly_data(self, rows):
#         """Structure the flat SQL result into hierarchical format matching main assembly"""
        
#         result = []
#         current_station = None
#         current_sub_assembly = None
#         current_sub_station = None
        
#         for row in rows:
#             (plant_id, plant_name, main_assembly_id, main_assembly_name, 
#             station_id, station_name, sub_assembly_id, sub_assembly_name,is_station,

#              sub_station_id, sub_station_name, mapping_id, vehicle_id,
#              vehicle_name, time, component_id, component_name, component_count) = row
            
#             if not current_station or current_station["station_id"] != station_id:
#                 current_station = {
#                     "station_id": station_id,
#                     "station_name": station_name,
#                     "plant_id": plant_id,
#                     "plant_name": plant_name,
#                     "main_assembly_id": main_assembly_id,
#                     "main_assembly_name": main_assembly_name,
#                     "has_sub_assembly": True, 
#                     "no_of_vehicles": 0,  
#                     "sub_assemblies": {}
#                 }
#                 result.append(current_station)
            
#             sub_assembly_key = str(sub_assembly_id)
#             if sub_assembly_key not in current_station["sub_assemblies"]:
#                 current_station["sub_assemblies"][sub_assembly_key] = {
#                     "sub_assembly_id": sub_assembly_id,
#                     "sub_assembly_name": sub_assembly_name,
#                     "is_station": is_station,
#                     "stations": {}
#                 }
            
#             current_sub_assembly = current_station["sub_assemblies"][sub_assembly_key]
            
#             sub_station_key = str(sub_station_id)
#             if sub_station_key not in current_sub_assembly["stations"]:
#                 current_sub_assembly["stations"][sub_station_key] = {
#                     "sub_station_id": sub_station_id,
#                     "sub_station_name": sub_station_name,
#                     "vehicles": {}
#                 }
            
#             current_sub_station = current_sub_assembly["stations"][sub_station_key]
            
#             vehicle_key = str(vehicle_id)
#             if vehicle_key not in current_sub_station["vehicles"]:
#                 current_sub_station["vehicles"][vehicle_key] = {
#                     "vehicle_id": vehicle_id,
#                     "vehicle_name": vehicle_name,
#                     "time": time,
#                     "components": []
#                 }
#                 current_station["no_of_vehicles"] += 1
            
#             vehicle = current_sub_station["vehicles"][vehicle_key]
            
#             if component_id and component_name:
#                 vehicle["components"].append({
#                     "component_id": component_id,
#                     "component_name": component_name,
#                     "count": component_count
#                 })
        
#         return self.convert_sub_assembly_maps_to_lists(result)

#     def convert_sub_assembly_maps_to_lists(self, stations):
#         """Convert nested dictionaries to lists for final response"""
#         for station in stations:
#             station["sub_assemblies"] = list(station["sub_assemblies"].values())
#             for sub_assembly in station["sub_assemblies"]:
#                 sub_assembly["stations"] = list(sub_assembly["stations"].values())
#                 for sub_station in sub_assembly["stations"]:
#                     sub_station["vehicles"] = list(sub_station["vehicles"].values())
#         return stations

class SubAssemblyListingAPI(APIView):
    """
    API to return hierarchy:
      plant -> main_assembly -> station -> (either)
         - (if sub-assembly exists) sub_assembly -> sub_station -> vehicle -> components
         - (if no sub-assembly) vehicle -> components (at station level)

    Uses UNION ALL to cleanly separate the two modes.
    """

    def get(self, request):
        try:
            final_result = self.get_sub_assembly_hierarchy()
            return JsonResponse(final_result, safe=False)
            
        except Exception as e:
            return self.handle_exception(e)

    def get_sub_assembly_hierarchy(self):
        """Get complete sub-assembly hierarchy in optimized queries"""
        
        query = """
            SELECT 
                p.plant_id,
                p.plant_name,
                ma.id as main_assembly_id,
                ma.main_assembly as main_assembly_name,
                s.id as station_id,
                s.station_name,
                sa.id as sub_assembly_id,
                sa.name as sub_assembly_name,
                sa.is_station,
                sas.id as sub_station_id,
                sas.name as sub_station_name,
                sasm.id as mapping_id,
                v.id as vehicle_id,
                v.name as vehicle_name,
                sasm.time,
                c.id as component_id,
                c.name as component_name,
                sasmc.count as component_count,
                sasmc.sequence as component_sequence

            FROM plant_mst p
            JOIN main_assembly_mst ma ON ma.plant = p.plant_id
            JOIN station_mst s ON s.assembly_id = ma.id
            JOIN sub_assembly_mst sa ON sa.station = s.id
            LEFT JOIN sub_assembly_station sas ON sas.sub_assembly_id = sa.id
            LEFT JOIN sub_assembly_station_mapping sasm ON sasm.station_id = sas.id
            LEFT JOIN vehicle_mst v ON v.id = sasm.vehicle_id
            LEFT JOIN sub_assembly_station_mapping_component sasmc ON sasmc.sub_assembly_station_mapping = sasm.id
            LEFT JOIN component_mst c ON c.id = sasmc.component
            ORDER BY p.plant_name, ma.main_assembly, s.station_name, sa.name, sas.name, v.name,sasmc.sequence, c.name

    def _fetch_rows(self):
        """
        Fetch all data in one query using UNION ALL to handle:
          Mode 1: Stations with sub-assemblies (nested)
          Mode 2: Stations without sub-assemblies (flat)
        """
        query = """
        -- MODE 1: Stations WITH sub-assemblies
        SELECT 
            p.plant_id,
            p.plant_name,
            ma.id AS main_assembly_id,
            ma.main_assembly AS main_assembly_name,
            s.id AS station_id,
            s.station_name,
            sa.id AS sub_assembly_id,
            sa.name AS sub_assembly_name,
            1 AS has_sub_assembly,
            sas.id AS sub_station_id,
            sas.station_name AS sub_station_name,
            sasm.id AS mapping_id,
            v.id AS vehicle_id,
            v.model_id AS vehicle_name,
            sasm.time AS vehicle_time,
            c.id AS component_id,
            c.name AS component_name,
            sasmc.count AS component_count
        FROM plant_mst p
        JOIN main_assembly_mst ma ON ma.plant = p.plant_id
        JOIN station_mst s ON s.assembly_id = ma.id
        JOIN sub_assembly_mst sa ON sa.station = s.id
        LEFT JOIN station_mst sas ON sas.id = sa.station AND sa.is_station = true
        LEFT JOIN sub_assembly_station_mapping sasm 
            ON sasm.station_id = COALESCE(sas.id, s.id)
        LEFT JOIN vehicle_mst v ON v.id = sasm.vehicle_id
        LEFT JOIN sub_assembly_station_mapping_component sasmc 
            ON sasmc.sub_assembly_station_mapping = sasm.id
        LEFT JOIN component_mst c ON c.id = sasmc.component

        UNION ALL

        -- MODE 2: Stations WITHOUT any sub-assembly (flat mode)
        SELECT 
            p.plant_id,
            p.plant_name,
            ma.id AS main_assembly_id,
            ma.main_assembly AS main_assembly_name,
            s.id AS station_id,
            s.station_name,
            NULL AS sub_assembly_id,
            NULL AS sub_assembly_name,
            0 AS has_sub_assembly,
            NULL AS sub_station_id,
            NULL AS sub_station_name,
            masm.id AS mapping_id,
            v.id AS vehicle_id,
            v.model_id AS vehicle_name,
            masm.time AS vehicle_time,
            c.id AS component_id,
            c.name AS component_name,
            sasmc.count AS component_count
        FROM plant_mst p
        JOIN main_assembly_mst ma ON ma.plant = p.plant_id
        JOIN station_mst s ON s.assembly_id = ma.id
        -- Check if this station has NO linked sub-assembly
        LEFT JOIN sub_assembly_mst sa_check ON sa_check.station = s.id
        LEFT JOIN main_assembly_station_mapping masm ON masm.station = s.id
        LEFT JOIN vehicle_mst v ON v.id = masm.vehicle_id
        LEFT JOIN sub_assembly_station_mapping_component sasmc 
            ON sasmc.sub_assembly_station_mapping = masm.id
        LEFT JOIN component_mst c ON c.id = sasmc.component
        WHERE sa_check.id IS NULL

        ORDER BY plant_name, main_assembly_name, station_name,
                 sub_assembly_name NULLS LAST, sub_station_name NULLS LAST,
                 vehicle_name, component_name
        """

        with connection.cursor() as cursor:
            cursor.execute(query)
            columns = [col[0] for col in cursor.description]
            rows = [dict(zip(columns, row)) for row in cursor.fetchall()]
        return rows

    def _structure_sub_assembly_data(self, rows):
        """
        Convert flat SQL rows into nested dict structure:
          station -> { sub_assemblies: [...], vehicles: [...] }
        """
        station_map = {}

        for row in rows:
            station_id = row["station_id"]

             sub_station_id, sub_station_name, mapping_id, vehicle_id,
             vehicle_name, time, component_id, component_name, component_count, component_sequence) = row
            
            if not current_station or current_station["station_id"] != station_id:
                current_station = {
                    "station_id": station_id,
                    "station_name": row["station_name"],
                    "plant_id": row["plant_id"],
                    "plant_name": row["plant_name"],
                    "main_assembly_id": row["main_assembly_id"],
                    "main_assembly_name": row["main_assembly_name"],
                    "has_sub_assembly": bool(row["has_sub_assembly"]),
                    "no_of_vehicles": 0,
                    "sub_assemblies": {},
                    "vehicles": {}
                }
            
            current_sub_station = current_sub_assembly["stations"][sub_station_key]
            
            vehicle_key = str(vehicle_id)
            if vehicle_key not in current_sub_station["vehicles"]:
                current_sub_station["vehicles"][vehicle_key] = {
                    "vehicle_id": vehicle_id,
                    "vehicle_name": vehicle_name,
                    "time": time,
                    "components": []
                }
                current_station["no_of_vehicles"] += 1
            
            vehicle = current_sub_station["vehicles"][vehicle_key]
            
            if component_id and component_name:
                vehicle["components"].append({
                    "component_id": component_id,
                    "component_name": component_name,
                    "count": component_count,
                    "sequence": component_sequence
                })
        
        return self.convert_sub_assembly_maps_to_lists(result)

            station_obj = station_map[station_id]

            # CASE 1: Flat mode — no sub-assembly
            if not station_obj["has_sub_assembly"]:
                vehicle_id = row["vehicle_id"]
                if vehicle_id is None:
                    continue  # skip if no vehicle mapped

                if vehicle_id not in station_obj["vehicles"]:
                    station_obj["vehicles"][vehicle_id] = {
                        "vehicle_id": vehicle_id,
                        "vehicle_name": row["vehicle_name"],
                        "time": row["vehicle_time"],
                        "components": []
                    }
                    station_obj["no_of_vehicles"] += 1

                # Add component if present
                if row["component_id"] is not None:
                    station_obj["vehicles"][vehicle_id]["components"].append({
                        "component_id": row["component_id"],
                        "component_name": row["component_name"],
                        "count": row["component_count"]
                    })

            # CASE 2: Nested mode — has sub-assembly
            else:
                sub_assembly_id = row["sub_assembly_id"]
                if sub_assembly_id not in station_obj["sub_assemblies"]:
                    station_obj["sub_assemblies"][sub_assembly_id] = {
                        "sub_assembly_id": sub_assembly_id,
                        "sub_assembly_name": row["sub_assembly_name"],
                        "stations": {}
                    }

                sub_assembly_obj = station_obj["sub_assemblies"][sub_assembly_id]
                sub_station_key = row["sub_station_id"]  # can be NULL

                if sub_station_key not in sub_assembly_obj["stations"]:
                    sub_assembly_obj["stations"][sub_station_key] = {
                        "sub_station_id": row["sub_station_id"],
                        "sub_station_name": row["sub_station_name"],
                        "vehicles": {}
                    }

                sub_station_obj = sub_assembly_obj["stations"][sub_station_key]
                vehicle_id = row["vehicle_id"]

                if vehicle_id is None:
                    continue  # skip if no vehicle

                if vehicle_id not in sub_station_obj["vehicles"]:
                    sub_station_obj["vehicles"][vehicle_id] = {
                        "vehicle_id": vehicle_id,
                        "vehicle_name": row["vehicle_name"],
                        "time": row["vehicle_time"],
                        "components": []
                    }
                    station_obj["no_of_vehicles"] += 1

                if row["component_id"] is not None:
                    sub_station_obj["vehicles"][vehicle_id]["components"].append({
                        "component_id": row["component_id"],
                        "component_name": row["component_name"],
                        "count": row["component_count"]
                    })

        return self._convert_maps_to_lists(list(station_map.values()))

    def _convert_maps_to_lists(self, stations):
        """
        Convert internal dict structures to lists for JSON serialization.
        """
        output = []
        for station in stations:
            if station["has_sub_assembly"]:
                # Convert sub_assemblies dict → list
                sub_assemblies_list = []
                for sa in station["sub_assemblies"].values():
                    stations_list = []
                    for st in sa["stations"].values():
                        # Convert vehicles dict → list
                        st["vehicles"] = list(st["vehicles"].values())
                        stations_list.append(st)
                    sa["stations"] = stations_list
                    sub_assemblies_list.append(sa)
                station["sub_assemblies"] = sub_assemblies_list
                station.pop("vehicles", None)  # remove unused key
            else:
                # Flat mode: convert vehicles dict → list
                station["vehicles"] = list(station["vehicles"].values())
                station.pop("sub_assemblies", None)  # remove unused key

            output.append(station)

        return output


# =------------------------------------------INSERT---------------------------------------------------------
class MainAssemblyHierarchyUpdateAPI(APIView):
    """POST API for updating vehicle minutes and existing component counts in main assembly hierarchy"""

    def post(self, request):
        try:
            if not request.body:
                return JsonResponse(
                    {"status": False, "error": "Request body is empty"}, 
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            try:
                data = json.loads(request.body)
            except json.JSONDecodeError as e:
                return JsonResponse(
                    {"status": False, "error": "Invalid JSON format"}, 
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            if not isinstance(data, list):
                return JsonResponse(
                    {"status": False, "error": "Expected list of plants"}, 
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            with transaction.atomic():
                updated_data = self.process_hierarchy_updates(data)
                complete_updated_data = self.get_updated_hierarchy(data)
            
            return JsonResponse({
                "status": True,
                "message": "Hierarchy updated successfully",
                "updated_data": updated_data,
                "complete_data": complete_updated_data
            }, status=status.HTTP_200_OK)
            
        except Exception as e:
            logger.error(f"Error in MainAssemblyHierarchyUpdateAPI: {str(e)}")
            return JsonResponse(
                {"status": False, "error": str(e)}, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    def process_hierarchy_updates(self, data):
        """Process the hierarchical data and update database"""
        updated_records = {
            "vehicles_updated": 0,
            "components_updated": 0,
            "components_added": 0,
            "details": []
        }
        
        for plant_data in data:
            plant_id = plant_data.get('plant_id')
            
            # Iterate through main assemblies
            for main_assembly_data in plant_data.get('main_assemblies', []):
                main_assembly_id = main_assembly_data.get('main_assembly_id')
                
                # Iterate through stations within each main assembly
                for station_data in main_assembly_data.get('stations', []):
                    station_id = station_data.get('station_id')
                    
                    for vehicle_data in station_data.get('vehicles', []):
                        vehicle_id = vehicle_data.get('vehicle_id')
                        minutes = vehicle_data.get('minutes')
                        
                        if minutes is not None:
                            mapping_id = self.update_vehicle_minutes(station_id, vehicle_id, minutes)
                            updated_records["vehicles_updated"] += 1
                            
                            updated_records["details"].append({
                                "type": "vehicle_minutes_updated",
                                "plant_id": plant_id,
                                "main_assembly_id": main_assembly_id,
                                "station_id": station_id,
                                "vehicle_id": vehicle_id,
                                "mapping_id": mapping_id,
                                "minutes": minutes
                            })
                        
                        components_result = self.process_vehicle_components(
                            station_id, vehicle_id, vehicle_data.get('components', [])
                        )
                        
                        updated_records["components_updated"] += components_result["updated"]
                        updated_records["components_added"] += components_result["added"]
        
        return updated_records

    def update_vehicle_minutes(self, station_id, vehicle_id, minutes):
        """Update minutes for a vehicle in main_assembly_station_mapping and return mapping_id"""
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT id FROM main_assembly_station_mapping 
                WHERE station = %s AND vehicle_id = %s
            """, [station_id, vehicle_id])
            
            mapping = cursor.fetchone()
            
            if mapping:
                cursor.execute("""
                    UPDATE main_assembly_station_mapping 
                    SET time = %s 
                    WHERE station = %s AND vehicle_id = %s
                """, [minutes, station_id, vehicle_id])
                return mapping[0]
            else:
                cursor.execute("""
                    INSERT INTO main_assembly_station_mapping (station, vehicle_id, time)
                    VALUES (%s, %s, %s) RETURNING id
                """, [station_id, vehicle_id, minutes])
                return cursor.fetchone()[0]

    def process_vehicle_components(self, station_id, vehicle_id, components):
        """Process component updates for existing components only"""
        result = {
            "updated": 0, 
            "added": 0
        }
        
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT id FROM main_assembly_station_mapping 
                WHERE station = %s AND vehicle_id = %s
            """, [station_id, vehicle_id])
            
            mapping_result = cursor.fetchone()
            
            if not mapping_result:
                cursor.execute("""
                    INSERT INTO main_assembly_station_mapping (station, vehicle_id, time)
                    VALUES (%s, %s, %s) RETURNING id
                """, [station_id, vehicle_id, 0])
                mapping_id = cursor.fetchone()[0]
            else:
                mapping_id = mapping_result[0]
            
            for component_data in components:
                component_id = component_data.get('component_id')
                count = component_data.get('count')
                sequence = component_data.get('sequence')
                
                if component_id is not None and count is not None:
                    self.handle_component_mapping(mapping_id, component_id, count,sequence, result)
        
        return result

    def handle_component_mapping(self, mapping_id, component_id, count, sequence, result):
        """Handle component mapping - update existing or insert new"""
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT id FROM station_mapping_component 
                WHERE station_mapping_id = %s AND component = %s
            """, [mapping_id, component_id])
            
            existing_mapping = cursor.fetchone()
            
            if existing_mapping:
                cursor.execute("""
                    UPDATE station_mapping_component 
                    SET count = %s, sequence = %s 
                    WHERE station_mapping_id = %s AND component = %s
                """, [count, sequence, mapping_id, component_id])
                result["updated"] += 1
            else:
                cursor.execute("""
                    INSERT INTO station_mapping_component 
                        (station_mapping_id, component, count, sequence)
                    VALUES (%s, %s, %s, %s)
                """, [mapping_id, component_id, count, sequence])
                result["added"] += 1


    def get_updated_hierarchy(self, updated_plants):
        """Get complete updated hierarchy after all changes"""
        plant_ids = [plant['plant_id'] for plant in updated_plants if plant.get('plant_id')]
        
        if not plant_ids:
            return []
        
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
                smc.count as component_count,
                smc.sequence as component_sequence 
                
            FROM plant_mst p
            JOIN main_assembly_mst ma ON ma.plant = p.plant_id
            LEFT JOIN assembly_counts ac ON ac.main_assembly_id = ma.id
            LEFT JOIN station_mst s ON s.assembly_id = ma.id
            LEFT JOIN station_vehicle_counts svc ON svc.station_id = s.id
            LEFT JOIN main_assembly_station_mapping masm ON masm.station = s.id
            LEFT JOIN vehicle_mst v ON v.id = masm.vehicle_id
            LEFT JOIN station_mapping_component smc ON smc.station_mapping_id = masm.id
            LEFT JOIN component_mst c ON c.id = smc.component
            WHERE p.plant_id IN %s
            ORDER BY p.plant_name, ma.main_assembly, s.station_name, v.name, smc.sequence, c.name
        """
        
        with connection.cursor() as cursor:
            cursor.execute(query, [tuple(plant_ids)])
            rows = cursor.fetchall()

        return self.structure_assembly_data(rows)

    def structure_assembly_data(self, rows):
        """Structure the flat SQL result into hierarchical format"""
        
        assemblies_map = {}
        
        for row in rows:
            (plant_id, plant_name, main_assembly_id, main_assembly_name, station_count, 
             vehicle_count, station_id, station_name, has_sub_assembly, 
             station_vehicle_count, vehicle_id, vehicle_name, minutes, 
             component_id, component_name, component_count, component_sequence) = row
            
            assembly_key = f"{plant_id}_{main_assembly_id}"
            
            if assembly_key not in assemblies_map:
                assemblies_map[assembly_key] = {
                    "plant_id": plant_id,
                    "plant_name": plant_name,
                    "main_assembly_id": main_assembly_id,
                    "main_assembly_name": main_assembly_name,
                    "no_of_stations": station_count or 0,
                    "no_of_vehicles": vehicle_count or 0,
                    "stations": {}
                }
            
            assembly = assemblies_map[assembly_key]
            
            if not station_id:
                continue
                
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
            
            if not vehicle_id:
                continue
                
            vehicle_key = str(vehicle_id)
            if vehicle_key not in station["vehicles"]:
                station["vehicles"][vehicle_key] = {
                    "vehicle_id": vehicle_id,
                    "vehicle_name": vehicle_name,
                    "minutes": minutes,
                    "components": []
                }
            
            vehicle = station["vehicles"][vehicle_key]
            
            if component_id and component_name:
                vehicle["components"].append({
                    "component_id": component_id,
                    "component_name": component_name,
                    "count": component_count or 0,
                    "sequence": component_sequence
                })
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
    

class SubAssemblyHierarchyUpdateAPI(APIView):
    """POST API for updating vehicle time and component counts in sub-assembly hierarchy"""

    def post(self, request):
        try:
            if not request.body:
                return JsonResponse(
                    {"status": False, "error": "Request body is empty"}, 
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            try:
                data = json.loads(request.body)
            except json.JSONDecodeError as e:
                return JsonResponse(
                    {"status": False, "error": "Invalid JSON format"}, 
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            if not isinstance(data, list):
                return JsonResponse(
                    {"status": False, "error": "Expected list of stations"}, 
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            with transaction.atomic():
                updated_data = self.process_sub_assembly_updates(data)
                complete_updated_data = self.get_updated_sub_assembly_hierarchy(data)
            
            return JsonResponse({
                "status": True,
                "message": "Sub-assembly hierarchy updated successfully",
                "updated_data": updated_data,
                "complete_data": complete_updated_data
            }, status=status.HTTP_200_OK)
            
        except Exception as e:
            logger.error(f"Error in SubAssemblyHierarchyUpdateAPI: {str(e)}")
            return JsonResponse(
                {"status": False, "error": str(e)}, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    def process_sub_assembly_updates(self, data):
        """Process the sub-assembly hierarchical data and update database"""
        updated_records = {
            "vehicles_updated": 0,
            "components_updated": 0,
            "components_added": 0,
            "details": []
        }
        
        for station_data in data:
            station_id = station_data.get('station_id')
            station_name = station_data.get('station_name')
            
            for sub_assembly_data in station_data.get('sub_assemblies', []):
                sub_assembly_id = sub_assembly_data.get('sub_assembly_id')
                sub_assembly_name = sub_assembly_data.get('sub_assembly_name')
                
                for sub_station_data in sub_assembly_data.get('stations', []):
                    sub_station_id = sub_station_data.get('sub_station_id')
                    sub_station_name = sub_station_data.get('sub_station_name')
                    
                    for vehicle_data in sub_station_data.get('vehicles', []):
                        vehicle_id = vehicle_data.get('vehicle_id')
                        vehicle_name = vehicle_data.get('vehicle_name')
                        time = vehicle_data.get('time')
                        
                        if time is not None:
                            mapping_id = self.update_vehicle_time(sub_station_id, vehicle_id, time)
                            updated_records["vehicles_updated"] += 1
                            
                            updated_records["details"].append({
                                "type": "vehicle_time_updated",
                                "station_id": station_id,
                                "sub_assembly_id": sub_assembly_id,
                                "sub_station_id": sub_station_id,
                                "vehicle_id": vehicle_id,
                                "mapping_id": mapping_id,
                                "time": time
                            })
                        
                        components_result = self.process_sub_assembly_components(
                            sub_station_id, vehicle_id, vehicle_data.get('components', [])
                        )
                        
                        updated_records["components_updated"] += components_result["updated"]
                        updated_records["components_added"] += components_result["added"]
        
        return updated_records

    def update_vehicle_time(self, sub_station_id, vehicle_id, time):
        """Update time for a vehicle in sub_assembly_station_mapping and return mapping_id"""
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT id FROM sub_assembly_station_mapping 
                WHERE station_id = %s AND vehicle_id = %s
            """, [sub_station_id, vehicle_id])
            
            mapping = cursor.fetchone()
            
            if mapping:
                cursor.execute("""
                    UPDATE sub_assembly_station_mapping 
                    SET time = %s 
                    WHERE station_id = %s AND vehicle_id = %s
                """, [time, sub_station_id, vehicle_id])
                return mapping[0]
            else:
                cursor.execute("""
                    INSERT INTO sub_assembly_station_mapping (station_id, vehicle_id, time)
                    VALUES (%s, %s, %s) RETURNING id
                """, [sub_station_id, vehicle_id, time])
                return cursor.fetchone()[0]

    def process_sub_assembly_components(self, sub_station_id, vehicle_id, components):
        """Process component updates for existing components only"""
        result = {
            "updated": 0, 
            "added": 0
        }
        
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT id FROM sub_assembly_station_mapping 
                WHERE station_id = %s AND vehicle_id = %s
            """, [sub_station_id, vehicle_id])
            
            mapping_result = cursor.fetchone()
            
            if not mapping_result:
                cursor.execute("""
                    INSERT INTO sub_assembly_station_mapping (station_id, vehicle_id, time)
                    VALUES (%s, %s, %s) RETURNING id
                """, [sub_station_id, vehicle_id, 0])
                mapping_id = cursor.fetchone()[0]
            else:
                mapping_id = mapping_result[0]
            
            for component_data in components:
                component_id = component_data.get('component_id')
                count = component_data.get('count')
                sequence = component_data.get('sequence', 0)
                
                if component_id is not None and count is not None:
                    self.handle_sub_assembly_component_mapping(mapping_id, component_id, count,sequence, result)
        
        return result

    def handle_sub_assembly_component_mapping(self, mapping_id, component_id, count, sequence, result):
        """Handle component mapping - update existing or insert new"""
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT id FROM sub_assembly_station_mapping_component 
                WHERE sub_assembly_station_mapping = %s AND component = %s
            """, [mapping_id, component_id])
            
            existing_mapping = cursor.fetchone()
            
            if existing_mapping:
                cursor.execute("""
                    UPDATE sub_assembly_station_mapping_component 
                    SET count = %s, sequence = %s 
                    WHERE sub_assembly_station_mapping = %s AND component = %s
                """, [count, sequence, mapping_id, component_id])
                result["updated"] += 1
            else:
                cursor.execute("""
                    INSERT INTO sub_assembly_station_mapping_component 
                        (sub_assembly_station_mapping, component, count, sequence)
                    VALUES (%s, %s, %s, %s)
                """, [mapping_id, component_id, count, sequence])
                result["added"] += 1


    def get_updated_sub_assembly_hierarchy(self, updated_stations):
        """Get complete updated sub-assembly hierarchy after all changes"""
        station_ids = [station['station_id'] for station in updated_stations if station.get('station_id')]
        
        if not station_ids:
            return []
        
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
                sasmc.count as component_count,
                sasmc.sequence as component_sequence
                
            FROM station_mst s
            JOIN sub_assembly_mst sa ON sa.station = s.id
            JOIN sub_assembly_station sas ON sas.sub_assembly_id = sa.id
            JOIN sub_assembly_station_mapping sasm ON sasm.station_id = sas.id
            JOIN vehicle_mst v ON v.id = sasm.vehicle_id
            LEFT JOIN sub_assembly_station_mapping_component sasmc ON sasmc.sub_assembly_station_mapping = sasm.id
            LEFT JOIN component_mst c ON c.id = sasmc.component
            WHERE s.id IN %s
            ORDER BY s.station_name, sa.name, sas.name, v.name,sasmc.sequence,  c.name
        """
        
        with connection.cursor() as cursor:
            cursor.execute(query, [tuple(station_ids)])
            rows = cursor.fetchall()

        return self.structure_sub_assembly_data(rows)

    def structure_sub_assembly_data(self, rows):
        """Structure the flat SQL result into hierarchical format"""
        
        result = []
        stations_map = {}
        
        for row in rows:
            (station_id, station_name, sub_assembly_id, sub_assembly_name,
             sub_station_id, sub_station_name, mapping_id, vehicle_id,
             vehicle_name, time, component_id, component_name, component_count,component_sequence) = row
            
            # Initialize station
            if station_id not in stations_map:
                stations_map[station_id] = {
                    "station_id": station_id,
                    "station_name": station_name,
                    "has_sub_assembly": True,
                    "no_of_vehicles": 0,
                    "sub_assemblies": {}
                }
            
            station = stations_map[station_id]
            
            if sub_assembly_id not in station["sub_assemblies"]:
                station["sub_assemblies"][sub_assembly_id] = {
                    "sub_assembly_id": sub_assembly_id,
                    "sub_assembly_name": sub_assembly_name,
                    "stations": {}
                }
            
            sub_assembly = station["sub_assemblies"][sub_assembly_id]
            
            if sub_station_id not in sub_assembly["stations"]:
                sub_assembly["stations"][sub_station_id] = {
                    "sub_station_id": sub_station_id,
                    "sub_station_name": sub_station_name,
                    "vehicles": {}
                }
            
            sub_station = sub_assembly["stations"][sub_station_id]
            
            if vehicle_id not in sub_station["vehicles"]:
                sub_station["vehicles"][vehicle_id] = {
                    "vehicle_id": vehicle_id,
                    "vehicle_name": vehicle_name,
                    "mapping_id": mapping_id,
                    "time": time,
                    "components": []
                }
                station["no_of_vehicles"] += 1
            
            vehicle = sub_station["vehicles"][vehicle_id]
            
            if component_id and component_name:
                vehicle["components"].append({
                    "component_id": component_id,
                    "component_name": component_name,
                    "count": component_count or 0,
                    "sequence": component_sequence
                })
        
        return self.convert_sub_assembly_maps_to_lists(stations_map)

    def convert_sub_assembly_maps_to_lists(self, stations_map):
        """Convert nested dictionaries to lists for final response"""
        result = []
        for station in stations_map.values():
            station["sub_assemblies"] = list(station["sub_assemblies"].values())
            for sub_assembly in station["sub_assemblies"]:
                sub_assembly["stations"] = list(sub_assembly["stations"].values())
                for sub_station in sub_assembly["stations"]:
                    sub_station["vehicles"] = list(sub_station["vehicles"].values())
            result.append(station)
        return result