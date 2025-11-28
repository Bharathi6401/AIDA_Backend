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
                    "count": component_count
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
        
        result = []
        current_station = None
        current_sub_assembly = None
        current_sub_station = None
        
        for row in rows:
            (station_id, station_name, sub_assembly_id, sub_assembly_name,
             sub_station_id, sub_station_name, mapping_id, vehicle_id,
             vehicle_name, time, component_id, component_name, component_count) = row
            
            if not current_station or current_station["station_id"] != station_id:
                current_station = {
                    "station_id": station_id,
                    "station_name": station_name,
                    "has_sub_assembly": True,  # Always true for this API
                    "no_of_vehicles": 0,  # Will calculate below
                    "sub_assemblies": {}
                }
                result.append(current_station)
            
            sub_assembly_key = str(sub_assembly_id)
            if sub_assembly_key not in current_station["sub_assemblies"]:
                current_station["sub_assemblies"][sub_assembly_key] = {
                    "sub_assembly_id": sub_assembly_id,
                    "sub_assembly_name": sub_assembly_name,
                    "stations": {}
                }
            
            current_sub_assembly = current_station["sub_assemblies"][sub_assembly_key]
            
            sub_station_key = str(sub_station_id)
            if sub_station_key not in current_sub_assembly["stations"]:
                current_sub_assembly["stations"][sub_station_key] = {
                    "sub_station_id": sub_station_id,
                    "sub_station_name": sub_station_name,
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
                    "count": component_count
                })
        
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

# =------------------------------------------INSERT---------------------------------------------------------
class MainAssemblyHierarchyUpdateAPI(APIView):
    """POST API for updating vehicle minutes and existing component counts in main assembly hierarchy"""

    def post(self, request):
        try:
            # Validate request data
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
            plant_name = plant_data.get('plant_name')
            
            for station_data in plant_data.get('stations', []):
                station_id = station_data.get('station_id')
                station_name = station_data.get('station_name')
                
                for vehicle_data in station_data.get('vehicles', []):
                    vehicle_id = vehicle_data.get('vehicle_id')
                    vehicle_name = vehicle_data.get('vehicle_name')
                    minutes = vehicle_data.get('minutes')
                    
                    if minutes is not None:
                        mapping_id = self.update_vehicle_minutes(station_id, vehicle_id, minutes)
                        updated_records["vehicles_updated"] += 1
                        
                        updated_records["details"].append({
                            "type": "vehicle_minutes_updated",
                            "plant_id": plant_id,
                            "station_id": station_id,
                            "vehicle_id": vehicle_id,
                            "mapping_id": mapping_id,
                            "minutes": minutes
                        })
                    
                    # Process components for this vehicle-station combination
                    components_result = self.process_vehicle_components(
                        station_id, vehicle_id, vehicle_data.get('components', [])
                    )
                    
                    updated_records["components_updated"] += components_result["updated"]
                    updated_records["components_added"] += components_result["added"]
        
        return updated_records

    def update_vehicle_minutes(self, station_id, vehicle_id, minutes):
        """Update minutes for a vehicle in main_assembly_station_mapping and return mapping_id"""
        with connection.cursor() as cursor:
            # Check if mapping exists
            cursor.execute("""
                SELECT id FROM main_assembly_station_mapping 
                WHERE station = %s AND vehicle_id = %s
            """, [station_id, vehicle_id])
            
            mapping = cursor.fetchone()
            
            if mapping:
                # Update existing mapping
                cursor.execute("""
                    UPDATE main_assembly_station_mapping 
                    SET time = %s 
                    WHERE station = %s AND vehicle_id = %s
                """, [minutes, station_id, vehicle_id])
                return mapping[0]
            else:
                # Create new mapping if it doesn't exist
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
        
        # First, get or create the mapping_id for this station-vehicle combination
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT id FROM main_assembly_station_mapping 
                WHERE station = %s AND vehicle_id = %s
            """, [station_id, vehicle_id])
            
            mapping_result = cursor.fetchone()
            
            if not mapping_result:
                # If no mapping exists, create one with default time
                cursor.execute("""
                    INSERT INTO main_assembly_station_mapping (station, vehicle_id, time)
                    VALUES (%s, %s, %s) RETURNING id
                """, [station_id, vehicle_id, 0])
                mapping_id = cursor.fetchone()[0]
            else:
                mapping_id = mapping_result[0]
            
            # Process each component (only existing components with component_id)
            for component_data in components:
                component_id = component_data.get('component_id')
                count = component_data.get('count')
                
                # Only process if component_id and count are provided
                if component_id is not None and count is not None:
                    self.handle_component_mapping(mapping_id, component_id, count, result)
        
        return result

    def handle_component_mapping(self, mapping_id, component_id, count, result):
        """Handle component mapping - update existing or insert new"""
        with connection.cursor() as cursor:
            # Check if component mapping exists
            cursor.execute("""
                SELECT id FROM station_mapping_component 
                WHERE station_mapping_id = %s AND component = %s
            """, [mapping_id, component_id])
            
            existing_mapping = cursor.fetchone()
            
            if existing_mapping:
                # Update existing component count
                cursor.execute("""
                    UPDATE station_mapping_component 
                    SET count = %s 
                    WHERE station_mapping_id = %s AND component = %s
                """, [count, mapping_id, component_id])
                result["updated"] += 1
            else:
                # Create new component mapping
                cursor.execute("""
                    INSERT INTO station_mapping_component (station_mapping_id, component, count)
                    VALUES (%s, %s, %s)
                """, [mapping_id, component_id, count])
                result["added"] += 1

    def get_updated_hierarchy(self, updated_plants):
        """Get complete updated hierarchy after all changes"""
        # Extract all plant IDs from the update request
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
            WHERE p.plant_id IN %s
            ORDER BY p.plant_name, ma.main_assembly, s.station_name, v.name, c.name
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
             component_id, component_name, component_count) = row
            
            # Create assembly key
            assembly_key = f"{plant_id}_{main_assembly_id}"
            
            # Initialize assembly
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
                    "count": component_count or 0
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
            # Validate request data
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
            
            # Validate data structure
            if not isinstance(data, list):
                return JsonResponse(
                    {"status": False, "error": "Expected list of stations"}, 
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # Process updates within transaction
            with transaction.atomic():
                updated_data = self.process_sub_assembly_updates(data)
                # Get the complete updated hierarchy after all changes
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
                        
                        # Update vehicle time in sub_assembly_station_mapping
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
                        
                        # Process components for this vehicle-sub_station combination
                        components_result = self.process_sub_assembly_components(
                            sub_station_id, vehicle_id, vehicle_data.get('components', [])
                        )
                        
                        updated_records["components_updated"] += components_result["updated"]
                        updated_records["components_added"] += components_result["added"]
        
        return updated_records

    def update_vehicle_time(self, sub_station_id, vehicle_id, time):
        """Update time for a vehicle in sub_assembly_station_mapping and return mapping_id"""
        with connection.cursor() as cursor:
            # Check if mapping exists
            cursor.execute("""
                SELECT id FROM sub_assembly_station_mapping 
                WHERE station_id = %s AND vehicle_id = %s
            """, [sub_station_id, vehicle_id])
            
            mapping = cursor.fetchone()
            
            if mapping:
                # Update existing mapping
                cursor.execute("""
                    UPDATE sub_assembly_station_mapping 
                    SET time = %s 
                    WHERE station_id = %s AND vehicle_id = %s
                """, [time, sub_station_id, vehicle_id])
                return mapping[0]
            else:
                # Create new mapping if it doesn't exist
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
        
        # First, get or create the mapping_id for this sub_station-vehicle combination
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT id FROM sub_assembly_station_mapping 
                WHERE station_id = %s AND vehicle_id = %s
            """, [sub_station_id, vehicle_id])
            
            mapping_result = cursor.fetchone()
            
            if not mapping_result:
                # If no mapping exists, create one with default time
                cursor.execute("""
                    INSERT INTO sub_assembly_station_mapping (station_id, vehicle_id, time)
                    VALUES (%s, %s, %s) RETURNING id
                """, [sub_station_id, vehicle_id, 0])
                mapping_id = cursor.fetchone()[0]
            else:
                mapping_id = mapping_result[0]
            
            # Process each component (only existing components with component_id)
            for component_data in components:
                component_id = component_data.get('component_id')
                count = component_data.get('count')
                
                # Only process if component_id and count are provided
                if component_id is not None and count is not None:
                    self.handle_sub_assembly_component_mapping(mapping_id, component_id, count, result)
        
        return result

    def handle_sub_assembly_component_mapping(self, mapping_id, component_id, count, result):
        """Handle component mapping - update existing or insert new"""
        with connection.cursor() as cursor:
            # Check if component mapping exists
            cursor.execute("""
                SELECT id FROM sub_assembly_station_mapping_component 
                WHERE sub_assembly_station_mapping = %s AND component = %s
            """, [mapping_id, component_id])
            
            existing_mapping = cursor.fetchone()
            
            if existing_mapping:
                # Update existing component count
                cursor.execute("""
                    UPDATE sub_assembly_station_mapping_component 
                    SET count = %s 
                    WHERE sub_assembly_station_mapping = %s AND component = %s
                """, [count, mapping_id, component_id])
                result["updated"] += 1
            else:
                # Create new component mapping
                cursor.execute("""
                    INSERT INTO sub_assembly_station_mapping_component (sub_assembly_station_mapping, component, count)
                    VALUES (%s, %s, %s)
                """, [mapping_id, component_id, count])
                result["added"] += 1

    def get_updated_sub_assembly_hierarchy(self, updated_stations):
        """Get complete updated sub-assembly hierarchy after all changes"""
        # Extract all station IDs from the update request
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
                sasmc.count as component_count
                
            FROM station_mst s
            JOIN sub_assembly_mst sa ON sa.station = s.id
            JOIN sub_assembly_station sas ON sas.sub_assembly_id = sa.id
            JOIN sub_assembly_station_mapping sasm ON sasm.station_id = sas.id
            JOIN vehicle_mst v ON v.id = sasm.vehicle_id
            LEFT JOIN sub_assembly_station_mapping_component sasmc ON sasmc.sub_assembly_station_mapping = sasm.id
            LEFT JOIN component_mst c ON c.id = sasmc.component
            WHERE s.id IN %s
            ORDER BY s.station_name, sa.name, sas.name, v.name, c.name
        """
        
        with connection.cursor() as cursor:
            cursor.execute(query, [tuple(station_ids)])
            rows = cursor.fetchall()

        return self.structure_sub_assembly_data(rows)

    def structure_sub_assembly_data(self, rows):
        """Structure the flat SQL result into hierarchical format"""
        
        # Transform to match sub-assembly structure
        result = []
        stations_map = {}
        
        for row in rows:
            (station_id, station_name, sub_assembly_id, sub_assembly_name,
             sub_station_id, sub_station_name, mapping_id, vehicle_id,
             vehicle_name, time, component_id, component_name, component_count) = row
            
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
            
            # Initialize sub-assembly
            if sub_assembly_id not in station["sub_assemblies"]:
                station["sub_assemblies"][sub_assembly_id] = {
                    "sub_assembly_id": sub_assembly_id,
                    "sub_assembly_name": sub_assembly_name,
                    "stations": {}
                }
            
            sub_assembly = station["sub_assemblies"][sub_assembly_id]
            
            # Initialize sub-station
            if sub_station_id not in sub_assembly["stations"]:
                sub_assembly["stations"][sub_station_id] = {
                    "sub_station_id": sub_station_id,
                    "sub_station_name": sub_station_name,
                    "vehicles": {}
                }
            
            sub_station = sub_assembly["stations"][sub_station_id]
            
            # Initialize vehicle
            if vehicle_id not in sub_station["vehicles"]:
                sub_station["vehicles"][vehicle_id] = {
                    "vehicle_id": vehicle_id,
                    "vehicle_name": vehicle_name,
                    "mapping_id": mapping_id,
                    "time": time,
                    "components": []
                }
                # Count vehicles for the main station
                station["no_of_vehicles"] += 1
            
            vehicle = sub_station["vehicles"][vehicle_id]
            
            # Add component if exists
            if component_id and component_name:
                vehicle["components"].append({
                    "component_id": component_id,
                    "component_name": component_name,
                    "count": component_count or 0
                })
        
        # Convert nested dictionaries to lists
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