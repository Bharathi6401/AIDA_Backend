import json
import logging
from django.utils import timezone
from rest_framework import status
from datetime import datetime
from assembly.response import *
from django.http import JsonResponse
from rest_framework.views import APIView
from django.db import connection, transaction
logger = logging.getLogger(__name__)


class MainAssemblybyPlant(APIView):
    def post(self,request):
        
        plant=request.data.get("plant")
        try:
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
            
        except Exception as e:
            return ApiResponse.exception_error('false',str(e))

class MainAssemblyStationMappingAPI(APIView):
    def post(self, request):

        try:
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
                    {"status": "False", "message": "assembly_id must be an int or list of ints"},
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
                # Step 1: Fetch vehicles + stations + mapping IDs
                cursor.execute("""
                    SELECT 
                        vm.id AS vehicle_id,
                        vm.name AS vehicle_name,
                        sm.id AS station_id,
                        sm.station_name,
                        masm.id AS mapping_id
                    FROM vehicle_mst vm
                    LEFT JOIN main_assembly_station_mapping masm
                        ON vm.id = masm.vehicle_id
                    LEFT JOIN station_mst sm
                        ON masm.station = sm.id
                    WHERE vm.assembly_id = ANY(%s)
                    AND vm.is_active = TRUE
                    AND (sm.is_active = TRUE OR sm.id IS NULL)
                """, [assembly_id])

                rows = cursor.fetchall()

                if not rows:
                    return JsonResponse({
                        "vehicles": [],
                        "stations": [],
                        "components": []
                    }, safe=False)

                vehicles_dict = {}
                stations_dict = {}
                mapping_ids = []

                for row in rows:
                    vehicle_id = row[0]
                    vehicle_name = row[1] or f"Vehicle {vehicle_id}"
                    station_id = row[2]
                    station_name = row[3] or (f"Station {station_id}" if station_id else None)
                    mapping_id = row[4]

                    # Store vehicle
                    if vehicle_id not in vehicles_dict:
                        vehicles_dict[vehicle_id] = {
                            "vehicle": vehicle_id,
                            "vehicle_name": vehicle_name
                        }

                    # Store station only if station exists
                    if station_id is not None and station_id not in stations_dict:
                        stations_dict[station_id] = {
                            "station_id": station_id,
                            "station_name": station_name
                        }

                    if mapping_id:
                        mapping_ids.append(mapping_id)

                # SAFE SORT (None values removed already)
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

                return JsonResponse({
                    "vehicles": vehicles_list,
                    "stations": stations_list,
                    "components": components
                }, safe=False)
        
        except Exception as e:
            return ApiResponse.exception_error('false',str(e))

class MainAssemblySOPCreateAPI(APIView):
    def post(self, request):

        try:
            data = request.data

            # Validate required fields
            required_fields = ['plant', 'main_assembly', 'station', 'vehicle', 'components', 'general_description', 'main_assembly_stages']
            for field in required_fields:
                if field not in data:
                    return JsonResponse({
                        "status": "False",
                        "message": f"Missing required field: {field}"
                    }, status=400)

            plant = data.get("plant")
            main_assembly = data.get("main_assembly")
            station = data.get("station")
            vehicle = data.get("vehicle")
            component = data.get("components")
            general_description = data.get("general_description", "")
            stages = data.get("main_assembly_stages", [])

            # Validate stages
            if not isinstance(stages, list) or len(stages) == 0:
                return JsonResponse({
                    "status": "False",
                    "message": "main_assembly_stages must be a non-empty list"
                }, status=400)

            try:
                plant = int(plant)
                main_assembly = int(main_assembly)
                station = int(station)
                vehicle = int(vehicle)
                component = int(component)
            except (ValueError, TypeError):
                return JsonResponse({
                    "status": "False",
                    "message": "Plant, main_assembly, station, vehicle, components must be integers"
                }, status=400)

            now = datetime.now().isoformat()

            with connection.cursor() as cursor:
                # Step 1: Check if record already exists
                cursor.execute("""
                    SELECT id FROM main_assembly_sop_main
                    WHERE plant = %s
                    AND main_assembly = %s
                    AND station = %s
                    AND vehicle = %s
                    AND component = %s
                """, [plant, main_assembly, station, vehicle, component])

                existing = cursor.fetchone()

                if existing:
                    sop_main_id = existing[0]

                    cursor.execute(
                        "DELETE FROM main_assembly_sop_stages WHERE sop_main_id = %s",
                        [sop_main_id]
                    )

                    for stage in stages:
                        stage_id = stage.get("stage_id")
                        stage_description = str(stage.get("stage_description", "")).strip()
                        file_path = stage.get("file_path", [])
                        is_active = stage.get("is_active", True)
                        document_paths = stage.get("document_path", [])

                        # Validate stage_id
                        try:
                            stage_id = int(stage_id)
                        except (ValueError, TypeError):
                            continue  # Skip invalid stage_id

                        # Ensure path fields are lists
                        if not isinstance(file_path, list):
                            file_path = []
                        if not isinstance(document_paths, list):
                            document_paths = []
                        if not isinstance(is_active, bool):
                            is_active = bool(is_active)

                        file_path_json = json.dumps(file_path)
                        document_paths_json = json.dumps(document_paths)
                        updated_at = timezone.now()

                        # Insert new record
                        cursor.execute(
                            """
                            INSERT INTO main_assembly_sop_stages (
                                sop_main_id,
                                stage_id,
                                stage_description,
                                file_path,
                                document_path,
                                is_active,
                                created_at,
                                updated_at
                            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                            """,
                            [sop_main_id, stage_id, stage_description, file_path_json, document_paths_json, is_active, now, now]
                        )
                    
                        message = "SOP updated successfully"
                else:
                    # Insert new main record
                    cursor.execute("""
                        INSERT INTO main_assembly_sop_main (
                            plant, main_assembly, station, vehicle, component, general_description, created_at, updated_at
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                        RETURNING id
                    """, [plant, main_assembly, station, vehicle, component, general_description, now, now])

                    sop_main_id = cursor.fetchone()[0]
                    message = "SOP created successfully"

                # Step 2: Insert new stages
                for stage in stages:
                    stage_id = stage.get("stage_id")
                    stage_description = stage.get("stage_description", "")
                    file_path = stage.get("file_path", [])
                    is_active = stage.get("is_active", True)
                    document_paths = stage.get("document_path", [])

                    # Validate stage_id
                    try:
                        stage_id = int(stage_id)
                    except (ValueError, TypeError):
                        continue  # Skip invalid stage_id

                    # Ensure path fields are lists
                    if not isinstance(file_path, list):
                        file_path = []
                    # if not isinstance(is_active, bool):
                    #     video_paths = []
                    if not isinstance(document_paths, list):
                        document_paths = []

                    cursor.execute("""
                        INSERT INTO main_assembly_sop_stages (
                            sop_main_id, stage_id, stage_description,
                            file_path,document_path,is_active,created_at, updated_at
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """, [
                        sop_main_id,
                        stage_id,
                        stage_description,
                        file_path,
                        document_paths,
                        is_active,
                        now,
                        now
                    ])

                return JsonResponse({
                    "status": "True",
                    "message": message,
                    "sop_main_id": sop_main_id
                }, status=200 if existing else 201)
            
        except Exception as e:
            return ApiResponse.exception_error('false',str(e))

class MainAssemblySOPEXistingAPI(APIView):
    def post(self, request):
        data = request.data
        try:
            required_fields = ['plant', 'main_assembly', 'station', 'vehicle', 'components']
            for field in required_fields:
                if field not in data:
                    return JsonResponse({
                        "status": "False",
                        "message": f"Missing required field: {field}"
                    }, status=400)
            try:
                plant = int(data['plant'])
                main_assembly = int(data['main_assembly'])
                station = int(data['station'])
                vehicle = int(data['vehicle'])
                component = int(data['components'])
            except (ValueError, TypeError):
                return JsonResponse({
                    "status": "False",
                    "message": "Plant, main_assembly, station, vehicle, components must be integers"
                }, status=400)

            with connection.cursor() as cursor:
                # Check if SOP main record exists
                cursor.execute("""
                    SELECT id FROM main_assembly_sop_main
                    WHERE plant = %s
                    AND main_assembly = %s
                    AND station = %s
                    AND vehicle = %s
                    AND component = %s
                """, [plant, main_assembly, station, vehicle, component])

                row = cursor.fetchone()

                response_data = {
                    "status": "True",
                    "plant": plant,
                    "main_assembly": main_assembly,
                    "station": station,
                    "vehicle": vehicle,
                    "component": component,
                    "is_exist_sop": False,
                    "sop_stages": []
                }

                if row:
                    sop_main_id = row[0]
                    cursor.execute("""
                        SELECT sop_main_id, stage_id, stage_description, file_path, document_path,is_active
                        FROM main_assembly_sop_stages
                        WHERE sop_main_id = %s
                        ORDER BY stage_id
                    """, [sop_main_id])

                    stages = []
                    for record in cursor.fetchall():
                        stages.append({
                            "sop_main_id": record[0],
                            "stage_id": record[1],
                            "stage_description": record[2],
                            "file_path": record[3],
                            "document_path": record[4],
                            "is_active": record[5],
                        })

                    response_data["is_exist_sop"] = True
                    response_data["sop_stages"] = stages

                return JsonResponse(response_data)
        except Exception as e:
            print('==========regmlkdfgmldgkld==========',e)
        
# class MainAssemblyWithStationsVehiclesComponentsAPI(APIView):
#     def get(self, request):
#         with connection.cursor() as cursor:
#             # Step 1: Fetch all active main assemblies with plant info
#             cursor.execute("""
#                 SELECT 
#                     mam.id AS assembly_id,
#                     mam.main_assembly,
#                     mam.plant,
#                     pm.plant_name
#                 FROM main_assembly_mst mam
#                 LEFT JOIN plant_mst pm ON mam.plant = pm.plant_id
#                 WHERE mam.is_active = true
#                 ORDER BY mam.id ASC
#             """)
#             assemblies = cursor.fetchall()
#             result = []

#             for assembly_row in assemblies:
#                 assembly_id = assembly_row[0]
#                 main_assembly = assembly_row[1]
#                 plant = assembly_row[2]
#                 plant_name = assembly_row[3] or f"Plant {plant}"

#                 # Step 2: Get all UNIQUE station_id + station_name used by vehicles in this assembly
#                 cursor.execute("""
#                     SELECT DISTINCT
#                         sm.id AS station_id,
#                         sm.station_name
#                     FROM main_assembly_station_mapping masm
#                     INNER JOIN vehicle_mst vm ON masm.vehicle_id = vm.id
#                     INNER JOIN station_mst sm ON masm.station = sm.id
#                     WHERE vm.assembly_id = %s
#                     ORDER BY sm.station_name ASC
#                 """, [assembly_id])

#                 stations = cursor.fetchall()
#                 station_list = []

#                 for station_row in stations:
#                     station_id = station_row[0]
#                     station_name = station_row[1]

#                     # Step 3: For this station, get all vehicles (from this assembly) that use it
#                     cursor.execute("""
#                         SELECT 
#                             masm.id AS mapping_id,
#                             vm.id AS vehicle_id,
#                             vm.name AS vehicle_name
#                         FROM main_assembly_station_mapping masm
#                         INNER JOIN vehicle_mst vm ON masm.vehicle_id = vm.id
#                         WHERE vm.assembly_id = %s
#                           AND masm.station = %s
#                           AND vm.is_active = true
#                         ORDER BY vm.id ASC
#                     """, [assembly_id, station_id])

#                     vehicle_mappings = cursor.fetchall()
#                     vehicle_list = []

#                     for mapping_row in vehicle_mappings:
#                         mapping_id = mapping_row[0]
#                         vehicle_id = mapping_row[1]
#                         vehicle_name = mapping_row[2]

#                         # Step 4: Get components for this station-vehicle mapping
#                         cursor.execute("""
#                             SELECT 
#                                 smc.component AS component_id,
#                                 cm.name AS component_name
#                             FROM station_mapping_component smc
#                             INNER JOIN component_mst cm ON smc.component = cm.id
#                             WHERE smc.station_mapping_id = %s
#                               AND cm.is_active = true
#                             ORDER BY smc.id ASC
#                         """, [mapping_id])

#                         components = cursor.fetchall()
#                         component_list = [
#                             {
#                                 "component_id": comp[0],
#                                 "name": comp[1] or f"Component {comp[0]}"
#                             }
#                             for comp in components
#                         ]

#                         vehicle_list.append({
#                             "vehicle_id": vehicle_id,
#                             "vehicle_name": vehicle_name,
#                             "no_of_components": len(component_list),
#                             "components": component_list,
#                         })

#                     station_list.append({
#                         "station_id": station_id,
#                         "station_name": station_name,
#                         "no_of_vehicles": len(vehicle_list),
#                         "vehicles": vehicle_list,
#                     })

#                 result.append({
#                     "main_assembly_id": assembly_id,
#                     "main_assembly": main_assembly,
#                     "plant": plant,
#                     "plant_name": plant_name,
#                     "stations": station_list
#                 })

#         return JsonResponse(result, safe=False)