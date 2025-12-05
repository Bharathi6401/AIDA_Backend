import os
import json
import logging
import traceback
from datetime import datetime
from assembly.response import *
from django.conf import settings
from rest_framework import status
from django.utils import timezone
from django.http import JsonResponse
logger = logging.getLogger(__name__)
from rest_framework.views import APIView
from django.db import connection, transaction
from rest_framework.parsers import MultiPartParser, JSONParser, FormParser

# Get Main Assembly By Plant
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

# Get Station,Vehicle,Station By Main Assembly
class MainAssemblyStationMappingAPI(APIView):
    def post(self, request):
        try:
            assembly_id = request.data.get("assembly_id")
            if not assembly_id:
                return JsonResponse(
                    {"status": "False", "message": "Assembly ID is required"},
                    status=400
                )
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

# Create Main Assembly Standard Operating Procedure
class MainAssemblySOPCreateAPI(APIView):
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        try:
            payload_str = request.data.get('payload')
            if not payload_str:
                return JsonResponse({"status": "False", "message": "Missing 'payload'"}, status=400)

            if isinstance(payload_str, list):
                payload_str = payload_str[0]
            data = json.loads(payload_str)

            required_fields = ["plant", "main_assembly", "station", "vehicle", "components", "main_assembly_stages"]
            for field in required_fields:
                if field not in data:
                    return JsonResponse({
                        "status": "False",
                        "message": f"Missing required field: {field}"
                    }, status=400)
            try:
                plant = int(data["plant"])
                main_assembly = int(data["main_assembly"])
                station = int(data["station"])
                vehicle = int(data["vehicle"])
                component = int(data["components"])

            except (ValueError, TypeError):
                return JsonResponse({
                    "status": "False",
                    "message": "plant, main_assembly, station, vehicle, components must be integers"
                }, status=400)

            stages_data = data.get("main_assembly_stages", [])
            if not isinstance(stages_data, list) or len(stages_data) == 0:
                return JsonResponse({
                    "status": "False",
                    "message": "main_assembly_stages must be a non-empty list"
                }, status=400)

            now = timezone.now()
            today = datetime.now().strftime("%d%m%Y")
            
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute("""
                        INSERT INTO main_assembly_sop_main (
                            plant, main_assembly, station, vehicle, component, created_at, updated_at
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s)
                        RETURNING id
                    """, [plant, main_assembly, station, vehicle, component, now, now])
                    sop_main_id = cursor.fetchone()[0]

                    file_inserts = []

                    for idx, stage in enumerate(stages_data):
                        try:
                            stage_id = int(stage.get("stage_id"))
                        except (ValueError, TypeError):
                            continue

                        stage_description = str(stage.get("stage_description", "")).strip()
                        is_active = bool(stage.get("is_active", True))

                        cursor.execute("""
                            INSERT INTO main_assembly_sop_stages (
                                sop_main_id, stage_id, stage_description, is_active, created_at, updated_at
                            ) VALUES (%s, %s, %s, %s, %s, %s)
                            RETURNING id
                        """, [sop_main_id, stage_id, stage_description, is_active, now, now])

                        sop_stage_id = cursor.fetchone()[0]

                        # --- MEDIA FILES ---
                        media_files = request.FILES.getlist(f'stages[{idx}].media')
                        for uploaded_file in media_files:
                            if uploaded_file.content_type.startswith('image/'):
                                folder_name = 'images'
                            elif uploaded_file.content_type.startswith('video/'):
                                folder_name = 'videos'
                            else:
                                folder_name = 'media'

                            upload_dir = os.path.join(settings.MEDIA_ROOT, folder_name, today)
                            os.makedirs(upload_dir, exist_ok=True)

                            file_path_on_disk = os.path.join(upload_dir, uploaded_file.name)
                            with open(file_path_on_disk, 'wb+') as f:
                                for chunk in uploaded_file.chunks():
                                    f.write(chunk)

                            # relative_path = f"{folder_name}/{today}/{uploaded_file.name}"
                            relative_path = os.path.join(folder_name,today,uploaded_file.name)
                            file_inserts.append((
                                sop_main_id,
                                sop_stage_id,
                                relative_path,
                                uploaded_file.content_type,
                                uploaded_file.name,
                                uploaded_file.size,
                                is_active,
                                True  # is_media = True for images/videos
                            ))

                        # --- DOCUMENT FILES ---
                        doc_files = request.FILES.getlist(f'stages[{idx}].documents')
                        for uploaded_file in doc_files:
                            folder_name = 'documents'
                            upload_dir = os.path.join(settings.MEDIA_ROOT, folder_name, today)
                            os.makedirs(upload_dir, exist_ok=True)

                            file_path_on_disk = os.path.join(upload_dir, uploaded_file.name)
                            with open(file_path_on_disk, 'wb+') as f:
                                for chunk in uploaded_file.chunks():
                                    f.write(chunk)

                            # relative_path = f"{folder_name}/{today}/{uploaded_file.name}"
                            relative_path = os.path.join(folder_name,today,uploaded_file.name)
                            file_inserts.append((
                                sop_main_id,
                                sop_stage_id,
                                relative_path,
                                uploaded_file.content_type,
                                uploaded_file.name,
                                uploaded_file.size,
                                is_active,
                                False  # is_media = False for documents
                            ))
                    if file_inserts:
                        file_sql = """
                            INSERT INTO public.main_assembly_sop_files 
                            (sop_main_id, stage_id, file_path,filetype,file_name, file_size, is_active, is_media)
                            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                        """
                        with connection.cursor() as file_cursor:
                            file_cursor.executemany(file_sql, file_inserts)

            return JsonResponse({
                "status": "True",
                "message": "SOP created successfully",
                "sop_main_id": sop_main_id
            }, status=201)

        except json.JSONDecodeError:
            return JsonResponse({"status": "False", "message": "Invalid JSON in 'payload'"}, status=400)
        except Exception as e:
            return ApiResponse.exception_error('false',str(e))
        

# Update Main Assembly Standard Operating Procedure
class MainAssemblySOPUpdateAPI(APIView):
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        try:
            payload_str = request.data.get('payload')
            if not payload_str:
                return JsonResponse({"status": "False", "message": "Missing 'payload'"}, status=400)

            if isinstance(payload_str, list):
                payload_str = payload_str[0]

            try:
                data = json.loads(payload_str)
            except json.JSONDecodeError:
                return JsonResponse({"status": "False", "message": "Invalid JSON in 'payload'"}, status=400)
           
            required_fields = ["plant", "main_assembly", "station", "vehicle", "components", "main_assembly_stages"]
            for field in required_fields:
                if field not in data:
                    return JsonResponse({
                        "status": "False",
                        "message": f"Missing required field: {field}"
                    }, status=400)
            try:
                plant = int(data["plant"])
                main_assembly = int(data["main_assembly"])
                station = int(data["station"])
                vehicle = int(data["vehicle"])
                component = int(data["components"])

            except (ValueError, TypeError):
                return JsonResponse({
                    "status": "False",
                    "message": "plant, main_assembly, station, vehicle, components must be integers"
                }, status=400)

            stages_data = data.get("main_assembly_stages", [])
            if not isinstance(stages_data, list) or len(stages_data) == 0:
                return JsonResponse({
                    "status": "False",
                    "message": "main_assembly_stages must be a non-empty list"
                }, status=400)

            now = timezone.now()
            today = datetime.now().strftime("%d%m%Y")
            
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute("""
                        SELECT id FROM main_assembly_sop_main
                        WHERE plant=%s AND main_assembly=%s AND station=%s 
                        AND vehicle=%s AND component=%s
                    """, [plant, main_assembly, station, vehicle, component])

                    row = cursor.fetchone()
                    if not row:
                        return JsonResponse({
                            "status": "False",
                            "message": "main_assembly sop instruction is not available"
                        }, status=400)
                    sop_main_id = row[0]

                    cursor.execute("DELETE FROM main_assembly_sop_files WHERE sop_main_id=%s", [sop_main_id])
                    cursor.execute("DELETE FROM main_assembly_sop_stages WHERE sop_main_id=%s", [sop_main_id])

                    file_inserts = []

                    for idx, stage in enumerate(stages_data):
                        try:
                            stage_id = int(stage.get("stage_id"))
                        except (ValueError, TypeError):
                            continue

                        stage_description = str(stage.get("stage_description", "")).strip()
                        is_active = bool(stage.get("is_active", True))

                        cursor.execute("""
                            INSERT INTO main_assembly_sop_stages (
                                sop_main_id, stage_id, stage_description, is_active, created_at, updated_at
                            ) VALUES (%s, %s, %s, %s, %s, %s)
                            RETURNING id
                        """, [sop_main_id, stage_id, stage_description, is_active, now, now])

                        sop_stage_id = cursor.fetchone()[0]

                        # --- MEDIA FILES ---
                        media_files = request.FILES.getlist(f'stages[{idx}].media')
                        for uploaded_file in media_files:
                            if uploaded_file.content_type.startswith('image/'):
                                folder_name = 'images'
                            elif uploaded_file.content_type.startswith('video/'):
                                folder_name = 'videos'
                            else:
                                folder_name = 'media'

                            upload_dir = os.path.join(settings.MEDIA_ROOT, folder_name, today)
                            os.makedirs(upload_dir, exist_ok=True)

                            file_path_on_disk = os.path.join(upload_dir, uploaded_file.name)
                            with open(file_path_on_disk, 'wb+') as f:
                                for chunk in uploaded_file.chunks():
                                    f.write(chunk)

                            # relative_path = f"{folder_name}/{today}/{uploaded_file.name}"
                            relative_path = os.path.join(folder_name,today,uploaded_file.name)
                            file_inserts.append((
                                sop_main_id,
                                sop_stage_id,
                                relative_path,
                                uploaded_file.content_type,
                                uploaded_file.name,
                                uploaded_file.size,
                                is_active,
                                True  # is_media = True for images/videos
                            ))

                        # --- DOCUMENT FILES ---
                        doc_files = request.FILES.getlist(f'stages[{idx}].documents')
                        for uploaded_file in doc_files:
                            folder_name = 'documents'
                            upload_dir = os.path.join(settings.MEDIA_ROOT, folder_name, today)
                            os.makedirs(upload_dir, exist_ok=True)

                            file_path_on_disk = os.path.join(upload_dir, uploaded_file.name)
                            with open(file_path_on_disk, 'wb+') as f:
                                for chunk in uploaded_file.chunks():
                                    f.write(chunk)

                            # relative_path = f"{folder_name}/{today}/{uploaded_file.name}"
                            relative_path = os.path.join(folder_name,today,uploaded_file.name)
                            file_inserts.append((
                                sop_main_id,
                                sop_stage_id,
                                relative_path,
                                uploaded_file.content_type,
                                uploaded_file.name,
                                uploaded_file.size,
                                is_active,
                                False  # is_media = False for documents
                            ))
                    if file_inserts:
                        file_sql = """
                            INSERT INTO public.main_assembly_sop_files 
                            (sop_main_id, stage_id, file_path,filetype,file_name, file_size, is_active, is_media)
                            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                        """
                        with connection.cursor() as file_cursor:
                            file_cursor.executemany(file_sql, file_inserts)

            return JsonResponse({
                "status": "True",
                "message": "SOP updated successfully",
                "sop_main_id": sop_main_id
            }, status=201)

        except json.JSONDecodeError:
            return JsonResponse({"status": "False", "message": "Invalid JSON in 'payload'"}, status=400)
        except Exception as e:
            return ApiResponse.exception_error('false',str(e))

# Get Main Assembly SOP
class MainAssemblySOPEXistingAPI(APIView):
    def post(self, request):

        data = request.data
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
                "message": "plant, main_assembly, station, vehicle, components must be integers"
            }, status=400)

        try:
            with connection.cursor() as cursor:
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
                if not row:
                    return JsonResponse(response_data)

                sop_main_id = row[0]
                cursor.execute("""
                    SELECT id, sop_main_id, stage_id, stage_description, is_active
                    FROM main_assembly_sop_stages
                    WHERE sop_main_id = %s
                    ORDER BY stage_id
                """, [sop_main_id])

                stages = []
                for record in cursor.fetchall():
                    sop_stages_id = record[0]
                    stage_id = record[2]
                    stage_entry = {
                        "stage_id": stage_id,
                        "stage_description": record[3],
                        "is_active": record[4],
                        "sop_main_id": record[1],  
                        "sop_stages_id": sop_stages_id,
                        "is_existing_stage" :True,
                        "files": [],
                        "documents": []
                    }
                    cursor.execute("""
                        SELECT file_path, file_name, filetype, is_active, is_media
                        FROM main_assembly_sop_files
                        WHERE sop_main_id = %s AND stage_id = %s
                        ORDER BY file_name
                    """, [sop_main_id, sop_stages_id])

                    files = []
                    documents = []
                    for f in cursor.fetchall():
                        file_obj = {
                            "file_path": f[0],
                            "file_name": f[1],
                            "filetype": f[2],
                            "is_active": f[3],
                            "is_media": f[4],
                        }

                        if f[4] is True:  
                            files.append(file_obj)
                        else:
                            documents.append(file_obj)

                    stage_entry["files"] = files
                    stage_entry["documents"] = documents
                    stages.append(stage_entry)

                response_data["is_exist_sop"] = True
                response_data["sop_stages"] = stages

                return JsonResponse(response_data)

        except Exception as e:
            return ApiResponse.exception_error('false',str(e))
        
