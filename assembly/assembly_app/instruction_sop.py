import json
import logging
from rest_framework import status
from assembly.response import *
from django.http import JsonResponse
from rest_framework.views import APIView
from django.db import connection, transaction
logger = logging.getLogger(__name__)


class MainAssemblybyPlant(APIView):
    def post(self,request):
        plant=request.data.get("plant")

        if not plant:
            return ApiResponse.not_found_error('False','Plant IDs are required')
        if isinstance(plant, str):
            try:
                plant = json.loads(plant)  
            except json.JSONDecodeError:
                plant = [int(plant)] if plant.isdigit() else [plant]
        elif isinstance(plant, int):
            plant = [plant]
        elif not isinstance(plant, list):
            return ApiResponse.validation_error('False', 'Plants must be int or list of ints')
        
        with connection.cursor()as cursor:
            cursor.execute("""SELECT
                           mam.id,
                           mam.main_assembly,
                           mam.is_active,
                           mam.plant,
                           pm.plant_name
                           FROM main_assembly_mst mam
                           INNER JOIN plant_mst pm ON mam.plant= pm.plant_id
                           WHERE mam.plant=ANY(%s)
                           AND mam.is_active=true
                           AND pm.is_active=true""",[plant])
            columns=[col[0] for col in cursor.description]
            rows=cursor.fetchall()
            data=[dict(zip(columns,row))for row in rows]
            return JsonResponse(data, safe=False)
    
    def put(self, request):
        try:
            plant_ids = request.data.get("plant_id", [])

            if not plant_ids:
                return JsonResponse({'error': 'plant_id is required'}, status=400)

            plant_ids = [str(pid) for pid in plant_ids]

            placeholders = ",".join(["%s"] * len(plant_ids))

            query = f"""
                SELECT ma.id, ma.main_assembly,ma.plant,pm.plant_name
                FROM main_assembly_mst ma
                LEFT JOIN plant_mst pm ON ma.plant=pm.plant_id
                WHERE plant IN ({placeholders}) AND ma.is_active = TRUE
            """

            with connection.cursor() as cursor:
                cursor.execute(query, plant_ids)
                columns = [col[0] for col in cursor.description]
                rows = cursor.fetchall()

                data = [dict(zip(columns, row)) for row in rows]
                return JsonResponse(data, safe=False)

        except Exception as e:
            return JsonResponse({'error': str(e)}, status=500)
    
import json
from django.db import connection
from django.http import JsonResponse
from rest_framework.views import APIView

class MainAssemblyStationMappingAPI(APIView):
    def post(self, request):
        assembly_id = request.data.get("assembly_id")

        if not assembly_id:
            return JsonResponse(
                {"status": "False", "message": "Assembly ID is required"},
                status=400
            )

        # Normalize input
        if isinstance(assembly_id, str):
            try:
                assembly_id = json.loads(assembly_id)
            except json.JSONDecodeError:
                if assembly_id.isdigit():
                    assembly_id = [int(assembly_id)]
                else:
                    return JsonResponse(
                        {"status": "False", "message": "Invalid assembly_id format"},
                        status=400
                    )
        elif isinstance(assembly_id, int):
            assembly_id = [assembly_id]
        elif not isinstance(assembly_id, list):
            return JsonResponse(
                {"status": "False", "message": "assembly_id must be an int or a list of ints"},
                status=400
            )

        try:
            assembly_id = [int(x) for x in assembly_id]
        except (ValueError, TypeError):
            return JsonResponse(
                {"status": "False", "message": "All assembly_id values must be integers"},
                status=400
            )

        with connection.cursor() as cursor:
            # Step 1: Fetch vehicle, station, and mapping data with names
            cursor.execute("""
                SELECT 
                    vm.id AS vehicle_id,
                    vm.name AS vehicle_name,
                    sm.id AS station_id,
                    sm.station_name,
                    masm.id AS mapping_id
                FROM vehicle_mst vm
                INNER JOIN main_assembly_station_mapping masm
                    ON vm.id = masm.vehicle_id
                INNER JOIN station_mst sm
                    ON masm.station = sm.id
                WHERE vm.assembly_id = ANY(%s)
                  AND vm.is_active = true
                  AND sm.is_active = true
            """, [assembly_id])

            rows = cursor.fetchall()

            if not rows:
                return JsonResponse({
                    "vehicles": [],
                    "stations": [],
                    "components": []
                }, safe=False)

            # Deduplicate vehicles and stations using dicts
            vehicles_dict = {}
            stations_dict = {}
            mapping_ids = []

            for row in rows:
                vehicle_id = row[0]
                vehicle_name = row[1] or f"Vehicle {vehicle_id}"
                station_id = row[2]
                station_name = row[3] or f"Station {station_id}"
                mapping_id = row[4]

                # Store vehicle
                if vehicle_id not in vehicles_dict:
                    vehicles_dict[vehicle_id] = {
                        "vehicle": vehicle_id,
                        "vehicle_name": vehicle_name
                    }

                # Store station
                if station_id not in stations_dict:
                    stations_dict[station_id] = {
                        "station_id": station_id,
                        "station_name": station_name
                    }

                if mapping_id is not None:
                    mapping_ids.append(mapping_id)

            # Convert to sorted lists (optional: sort by ID)
            vehicles_list = sorted(vehicles_dict.values(), key=lambda x: x["vehicle"])
            stations_list = sorted(stations_dict.values(), key=lambda x: x["station_id"])

            # Step 2: Fetch components
            components = []
            if mapping_ids:
                cursor.execute("""
                    SELECT DISTINCT
                        smc.component AS component_id,
                        cm.name AS component_name
                    FROM station_mapping_component smc
                    INNER JOIN component_mst cm
                        ON smc.component = cm.id
                    WHERE smc.station_mapping_id = ANY(%s)
                """, [mapping_ids])

                comp_rows = cursor.fetchall()
                components = [
                    {"component_id": row[0], "name": row[1] or f"Component {row[0]}"}
                    for row in comp_rows
                ]

            response_data = {
                "vehicles": vehicles_list,
                "stations": stations_list,
                "components": components
            }

            return JsonResponse(response_data, safe=False)
