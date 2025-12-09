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
import mimetypes
from docx import Document   # pip install python-docx
from django.http import FileResponse, HttpResponse, Http404

logger = logging.getLogger(__name__)
from rest_framework.views import APIView
from django.db import connection, transaction
from django.http import JsonResponse, FileResponse, Http404
from rest_framework.parsers import MultiPartParser, JSONParser, FormParser


# Main assembly Vehicle Components
class MainAssemblyVehicleComponentsAPI(APIView):
    def post(self, request):
        try:
            data = json.loads(request.body)
            vehicle_id = data.get("vehicle_id")
            station_id = data.get("station_id")

            # Validate required fields
            if not vehicle_id or not station_id:
                return JsonResponse(
                    {
                        "status": "error",
                        "message": "vehicle_id and station_id are required",
                    },
                    status=400,
                )

            with connection.cursor() as cursor:

                # 1️⃣ Check Vehicle & Station Mapping
                cursor.execute(
                    """
                    SELECT id 
                    FROM main_assembly_station_mapping 
                    WHERE vehicle_id = %s AND station = %s
                """,
                    [vehicle_id, station_id],
                )

                mapping = cursor.fetchone()

                if not mapping:
                    return JsonResponse({"status": "success", "data": []})

                station_mapping_id = mapping[0]

                # 2️⃣ Get Components for Mapping → Only id + name
                cursor.execute(
                    """
                    SELECT cm.id, cm.name 
                    FROM station_mapping_component smc
                    INNER JOIN component_mst cm 
                        ON smc.component = cm.id
                    WHERE smc.station_mapping_id = %s
                        AND cm.is_active = TRUE
                    ORDER BY 
                        CASE WHEN smc.sequence IS NULL THEN 999999 ELSE smc.sequence END,
                        cm.name
                """,
                    [station_mapping_id],
                )

                rows = cursor.fetchall()

                # Format response
                components = [{"id": row[0], "name": row[1]} for row in rows]

                return JsonResponse({"status": "success", "data": components})

        except Exception as e:
            return ApiResponse.exception_error("false", str(e))


# Create Main Assembly Standard Operating Procedure
class MainAssemblySOPCreateAPI(APIView):
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        try:
            payload_str = request.data.get("payload")
            if not payload_str:
                return JsonResponse(
                    {"status": "False", "message": "Missing 'payload'"}, status=400
                )

            if isinstance(payload_str, list):
                payload_str = payload_str[0]
            data = json.loads(payload_str)

            required_fields = [
                "plant",
                "main_assembly",
                "station",
                "vehicle",
                "components",
                "main_assembly_stages",
            ]
            for field in required_fields:
                if field not in data:
                    return JsonResponse(
                        {
                            "status": "False",
                            "message": f"Missing required field: {field}",
                        },
                        status=400,
                    )
            try:
                plant = int(data["plant"])
                main_assembly = int(data["main_assembly"])
                station = int(data["station"])
                vehicle = int(data["vehicle"])
                component = int(data["components"])

            except (ValueError, TypeError):
                return JsonResponse(
                    {
                        "status": "False",
                        "message": "plant, main_assembly, station, vehicle, components must be integers",
                    },
                    status=400,
                )

            stages_data = data.get("main_assembly_stages", [])
            if not isinstance(stages_data, list) or len(stages_data) == 0:
                return JsonResponse(
                    {
                        "status": "False",
                        "message": "main_assembly_stages must be a non-empty list",
                    },
                    status=400,
                )

            now = timezone.now()
            today = datetime.now().strftime("%d%m%Y")

            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute(
                        """
                        INSERT INTO main_assembly_sop_main (
                            plant, main_assembly, station, vehicle, component, created_at, updated_at
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s)
                        RETURNING id
                    """,
                        [plant, main_assembly, station, vehicle, component, now, now],
                    )
                    sop_main_id = cursor.fetchone()[0]

                    file_inserts = []

                    for idx, stage in enumerate(stages_data):
                        try:
                            stage_id = int(stage.get("stage_id"))
                        except (ValueError, TypeError):
                            continue

                        stage_description = str(
                            stage.get("stage_description", "")
                        ).strip()
                        is_active = bool(stage.get("is_active", True))

                        cursor.execute(
                            """
                            INSERT INTO main_assembly_sop_stages (
                                sop_main_id, stage_id, stage_description, is_active, created_at, updated_at
                            ) VALUES (%s, %s, %s, %s, %s, %s)
                            RETURNING id
                        """,
                            [
                                sop_main_id,
                                stage_id,
                                stage_description,
                                is_active,
                                now,
                                now,
                            ],
                        )

                        sop_stage_id = cursor.fetchone()[0]

                        # --- MEDIA FILES ---
                        media_files = request.FILES.getlist(f"stages[{idx}].media")
                        for uploaded_file in media_files:
                            if uploaded_file.content_type.startswith("image/"):
                                folder_name = "images"
                            elif uploaded_file.content_type.startswith("video/"):
                                folder_name = "videos"
                            else:
                                folder_name = "media"

                            # Assign Folder Path
                            main_assembly_folder = "main_assembly"
                            component_folder = f"component_{component}"
                            sop_folder = f"sop_{sop_main_id}"
                            stage_folder = f"stage_{sop_stage_id}"

                            upload_dir = os.path.join(
                                settings.MEDIA_ROOT,
                                folder_name,
                                today,
                                main_assembly_folder,
                                component_folder,
                                sop_folder,
                                stage_folder,
                            )
                            os.makedirs(upload_dir, exist_ok=True)

                            file_path_on_disk = os.path.join(
                                upload_dir, uploaded_file.name
                            )
                            with open(file_path_on_disk, "wb+") as f:
                                for chunk in uploaded_file.chunks():
                                    f.write(chunk)

                            relative_path = os.path.join(
                                folder_name,
                                today,
                                main_assembly_folder,
                                component_folder,
                                sop_folder,
                                stage_folder,
                                uploaded_file.name,
                            )
                            file_inserts.append(
                                (
                                    sop_main_id,
                                    sop_stage_id,
                                    relative_path,
                                    uploaded_file.content_type,
                                    uploaded_file.name,
                                    uploaded_file.size,
                                    is_active,
                                    True,  # is_media = True for images/videos
                                )
                            )

                        # --- DOCUMENT FILES ---
                        doc_files = request.FILES.getlist(f"stages[{idx}].documents")
                        for uploaded_file in doc_files:

                            # Assign Folder Path
                            folder_name = "documents"
                            main_assembly_folder = "main_assembly"
                            component_folder = f"component_{component}"
                            sop_folder = f"sop_{sop_main_id}"
                            stage_folder = f"stage_{sop_stage_id}"

                            upload_dir = os.path.join(
                                settings.MEDIA_ROOT,
                                folder_name,
                                today,
                                main_assembly_folder,
                                component_folder,
                                sop_folder,
                                stage_folder,
                            )
                            os.makedirs(upload_dir, exist_ok=True)

                            file_path_on_disk = os.path.join(
                                upload_dir, uploaded_file.name
                            )
                            with open(file_path_on_disk, "wb+") as f:
                                for chunk in uploaded_file.chunks():
                                    f.write(chunk)

                            relative_path = os.path.join(
                                folder_name,
                                today,
                                main_assembly_folder,
                                component_folder,
                                sop_folder,
                                stage_folder,
                                uploaded_file.name,
                            )
                            file_inserts.append(
                                (
                                    sop_main_id,
                                    sop_stage_id,
                                    relative_path,
                                    uploaded_file.content_type,
                                    uploaded_file.name,
                                    uploaded_file.size,
                                    is_active,
                                    False,  # is_media = False for documents
                                )
                            )
                    if file_inserts:
                        file_sql = """
                            INSERT INTO public.main_assembly_sop_files 
                            (sop_main_id, stage_id, file_path,filetype,file_name, file_size, is_active, is_media)
                            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                        """
                        with connection.cursor() as file_cursor:
                            file_cursor.executemany(file_sql, file_inserts)

            return JsonResponse(
                {
                    "status": "True",
                    "message": "SOP created successfully",
                    "sop_main_id": sop_main_id,
                },
                status=201,
            )

        except json.JSONDecodeError:
            return JsonResponse(
                {"status": "False", "message": "Invalid JSON in 'payload'"}, status=400
            )
        except Exception as e:
            return ApiResponse.exception_error("false", str(e))


# Update Main Assembly Standard Operating Procedure
class MainAssemblySOPUpdateAPI(APIView):
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        try:
            payload_str = request.data.get("payload")
            if not payload_str:
                return JsonResponse(
                    {"status": "False", "message": "Missing 'payload'"}, status=400
                )

            if isinstance(payload_str, list):
                payload_str = payload_str[0]

            try:
                data = json.loads(payload_str)
            except json.JSONDecodeError:
                return JsonResponse(
                    {"status": "False", "message": "Invalid JSON in 'payload'"},
                    status=400,
                )

            required_fields = [
                "plant",
                "main_assembly",
                "station",
                "vehicle",
                "components",
                "main_assembly_stages",
            ]
            for field in required_fields:
                if field not in data:
                    return JsonResponse(
                        {
                            "status": "False",
                            "message": f"Missing required field: {field}",
                        },
                        status=400,
                    )

            try:
                plant = int(data["plant"])
                main_assembly = int(data["main_assembly"])
                station = int(data["station"])
                vehicle = int(data["vehicle"])
                component = int(data["components"])
            except (ValueError, TypeError):
                return JsonResponse(
                    {
                        "status": "False",
                        "message": "plant, main_assembly, station, vehicle, components must be integers",
                    },
                    status=400,
                )

            stages_data = data.get("main_assembly_stages", [])
            if not isinstance(stages_data, list) or len(stages_data) == 0:
                return JsonResponse(
                    {
                        "status": "False",
                        "message": "main_assembly_stages must be a non-empty list",
                    },
                    status=400,
                )

            now = timezone.now()
            today = datetime.now().strftime("%d%m%Y")

            with transaction.atomic():
                with connection.cursor() as cursor:
                    # --- Find existing SOP main record ---
                    cursor.execute(
                        """
                        SELECT id FROM main_assembly_sop_main
                        WHERE plant=%s AND main_assembly=%s AND station=%s 
                        AND vehicle=%s AND component=%s
                    """,
                        [plant, main_assembly, station, vehicle, component],
                    )

                    row = cursor.fetchone()
                    if not row:
                        return JsonResponse(
                            {
                                "status": "False",
                                "message": "Main assembly SOP not found",
                            },
                            status=404,
                        )
                    sop_main_id = row[0]

                    # --- Helper: delete file from disk if exists ---
                    def safe_remove_file(relative_path):
                        full_path = os.path.join(settings.MEDIA_ROOT, relative_path)
                        if os.path.exists(full_path):
                            try:
                                os.remove(full_path)
                            except OSError:
                                pass  # Ignore if can't delete

                    # --- Process each stage ---
                    for idx, stage in enumerate(stages_data):
                        try:
                            stage_id = int(stage.get("stage_id"))
                        except (ValueError, TypeError):
                            continue

                        stage_description = str(
                            stage.get("stage_description", "")
                        ).strip()
                        is_active = bool(stage.get("is_active", True))

                        # --- Upsert stage (no deletion!) ---
                        cursor.execute(
                            """
                            SELECT id FROM main_assembly_sop_stages
                            WHERE sop_main_id = %s AND stage_id = %s
                        """,
                            [sop_main_id, stage_id],
                        )
                        stage_row = cursor.fetchone()

                        if stage_row:
                            # Update existing stage
                            cursor.execute(
                                """
                                UPDATE main_assembly_sop_stages
                                SET stage_description = %s, is_active = %s, updated_at = %s
                                WHERE id = %s
                            """,
                                [stage_description, is_active, now, stage_row[0]],
                            )
                            sop_stage_id = stage_row[0]
                        else:
                            # Insert new stage
                            cursor.execute(
                                """
                                INSERT INTO main_assembly_sop_stages (
                                    sop_main_id, stage_id, stage_description, is_active, created_at, updated_at
                                ) VALUES (%s, %s, %s, %s, %s, %s)
                                RETURNING id
                            """,
                                [
                                    sop_main_id,
                                    stage_id,
                                    stage_description,
                                    is_active,
                                    now,
                                    now,
                                ],
                            )
                            sop_stage_id = cursor.fetchone()[0]

                        # ========================
                        # PROCESS MEDIA FILES
                        # ========================
                        media_files = request.FILES.getlist(f"stages[{idx}].media")
                        for uploaded_file in media_files:
                            # Skip placeholder files (1-byte)
                            if uploaded_file.size <= 1:
                                continue

                            # Check if this filename already exists for this stage
                            cursor.execute(
                                """
                                SELECT id, file_path FROM main_assembly_sop_files
                                WHERE stage_id = %s AND file_name = %s AND is_media = TRUE
                            """,
                                [sop_stage_id, uploaded_file.name],
                            )
                            existing = cursor.fetchone()

                            if existing:
                                # Delete old file from disk
                                safe_remove_file(existing[1])
                                # Delete old DB record
                                cursor.execute(
                                    "DELETE FROM main_assembly_sop_files WHERE id = %s",
                                    [existing[0]],
                                )

                            # Save new file
                            def get_folder_name(uploaded_file):
                                content_type = uploaded_file.content_type
                                filename = uploaded_file.name.lower()
                                if content_type.startswith(
                                    "image/"
                                ) or filename.endswith(
                                    (".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp")
                                ):
                                    return "images"
                                elif content_type.startswith(
                                    "video/"
                                ) or filename.endswith(
                                    (".mp4", ".avi", ".mov", ".mkv", ".wmv")
                                ):
                                    return "videos"
                                else:
                                    return "media"

                            folder_name = get_folder_name(uploaded_file)
                            main_assembly_folder = "main_assembly"
                            component_folder = f"component_{component}"
                            sop_folder = f"sop_{sop_main_id}"
                            stage_folder = f"stage_{sop_stage_id}"

                            upload_dir = os.path.join(
                                settings.MEDIA_ROOT,
                                folder_name,
                                today,
                                main_assembly_folder,
                                component_folder,
                                sop_folder,
                                stage_folder,
                            )
                            os.makedirs(upload_dir, exist_ok=True)

                            file_path_on_disk = os.path.join(
                                upload_dir, uploaded_file.name
                            )
                            with open(file_path_on_disk, "wb+") as f:
                                for chunk in uploaded_file.chunks():
                                    f.write(chunk)

                            relative_path = os.path.join(
                                folder_name,
                                today,
                                main_assembly_folder,
                                component_folder,
                                sop_folder,
                                stage_folder,
                                uploaded_file.name,
                            )
                            actual_size = os.path.getsize(file_path_on_disk)

                            cursor.execute(
                                """
                                INSERT INTO main_assembly_sop_files 
                                (sop_main_id, stage_id, file_path, filetype, file_name, file_size, is_active, is_media)
                                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                            """,
                                [
                                    sop_main_id,
                                    sop_stage_id,
                                    relative_path,
                                    uploaded_file.content_type,
                                    uploaded_file.name,
                                    actual_size,
                                    is_active,
                                    True,
                                ],
                            )

                        # ========================
                        # PROCESS DOCUMENT FILES
                        # ========================
                        doc_files = request.FILES.getlist(f"stages[{idx}].documents")
                        for uploaded_file in doc_files:
                            if uploaded_file.size <= 1:
                                continue

                            cursor.execute(
                                """
                                SELECT id, file_path FROM main_assembly_sop_files
                                WHERE stage_id = %s AND file_name = %s AND is_media = FALSE
                            """,
                                [sop_stage_id, uploaded_file.name],
                            )
                            existing = cursor.fetchone()

                            if existing:
                                safe_remove_file(existing[1])
                                cursor.execute(
                                    "DELETE FROM main_assembly_sop_files WHERE id = %s",
                                    [existing[0]],
                                )

                            folder_name = "documents"
                            main_assembly_folder = "main_assembly"
                            component_folder = f"component_{component}"
                            sop_folder = f"sop_{sop_main_id}"
                            stage_folder = f"stage_{sop_stage_id}"

                            upload_dir = os.path.join(
                                settings.MEDIA_ROOT,
                                folder_name,
                                today,
                                main_assembly_folder,
                                component_folder,
                                sop_folder,
                                stage_folder,
                            )
                            os.makedirs(upload_dir, exist_ok=True)

                            file_path_on_disk = os.path.join(
                                upload_dir, uploaded_file.name
                            )
                            with open(file_path_on_disk, "wb+") as f:
                                for chunk in uploaded_file.chunks():
                                    f.write(chunk)

                            relative_path = os.path.join(
                                folder_name,
                                today,
                                main_assembly_folder,
                                component_folder,
                                sop_folder,
                                stage_folder,
                                uploaded_file.name,
                            )

                            cursor.execute(
                                """
                                INSERT INTO main_assembly_sop_files 
                                (sop_main_id, stage_id, file_path, filetype, file_name, file_size, is_active, is_media)
                                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                            """,
                                [
                                    sop_main_id,
                                    sop_stage_id,
                                    relative_path,
                                    uploaded_file.content_type,
                                    uploaded_file.name,
                                    uploaded_file.size,
                                    is_active,
                                    False,
                                ],
                            )

            return JsonResponse(
                {
                    "status": "True",
                    "message": "SOP updated successfully",
                    "sop_main_id": sop_main_id,
                },
                status=200,
            )

        except Exception as e:
            return ApiResponse.exception_error("false", str(e))


# Get Main Assembly SOP Data
class MainAssemblySOPEXistingAPI(APIView):
    def post(self, request):

        data = request.data
        required_fields = ["plant", "main_assembly", "station", "vehicle", "components"]
        for field in required_fields:
            if field not in data:
                return JsonResponse(
                    {"status": "False", "message": f"Missing required field: {field}"},
                    status=400,
                )

        try:
            plant = int(data["plant"])
            main_assembly = int(data["main_assembly"])
            station = int(data["station"])
            vehicle = int(data["vehicle"])
            component = int(data["components"])

        except (ValueError, TypeError):
            return JsonResponse(
                {
                    "status": "False",
                    "message": "plant, main_assembly, station, vehicle, components must be integers",
                },
                status=400,
            )

        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT id FROM main_assembly_sop_main
                    WHERE plant = %s
                      AND main_assembly = %s
                      AND station = %s
                      AND vehicle = %s
                      AND component = %s
                """,
                    [plant, main_assembly, station, vehicle, component],
                )

                row = cursor.fetchone()
                response_data = {
                    "status": "True",
                    "plant": plant,
                    "main_assembly": main_assembly,
                    "station": station,
                    "vehicle": vehicle,
                    "component": component,
                    "is_exist_sop": False,
                    "sop_stages": [],
                }
                if not row:
                    return JsonResponse(response_data)

                sop_main_id = row[0]
                cursor.execute(
                    """
                    SELECT id, sop_main_id, stage_id, stage_description, is_active
                    FROM main_assembly_sop_stages
                    WHERE sop_main_id = %s
                    ORDER BY stage_id
                """,
                    [sop_main_id],
                )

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
                        "is_existing_stage": True,
                        "files": [],
                        "documents": [],
                    }
                    cursor.execute(
                        """
                        SELECT id, file_path, file_name, filetype, is_active, is_media
                        FROM main_assembly_sop_files
                        WHERE sop_main_id = %s AND stage_id = %s
                        ORDER BY id
                    """,
                        [sop_main_id, sop_stages_id],
                    )

                    files = []
                    documents = []
                    for f in cursor.fetchall():
                        file_obj = {
                            "file_id": f[0],
                            "file_path": f[1],
                            "file_name": f[2],
                            "filetype": f[3],
                            "is_active": f[4],
                            "is_media": f[5],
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
            return ApiResponse.exception_error("false", str(e))


# Main Assembly SOP FILES
# class SOPFileViewAPI(APIView):
#     def post(self, request):
#         try:
#             # 1️⃣ Validate file ID
#             sop_files_id = request.data.get("sop_files_id")
#             try:
#                 sop_files_id = int(sop_files_id)
#                 if sop_files_id <= 0:
#                     raise ValueError
#             except (ValueError, TypeError):
#                 return ApiResponse.validation_error(
#                     "False", "Invalid or missing file ID"
#                 )

#             # 2️⃣ Fetch file record from DB
#             with connection.cursor() as cursor:
#                 cursor.execute(
#                     """
#                     SELECT file_path, file_name, filetype
#                     FROM main_assembly_sop_files
#                     WHERE id = %s
#                     """,
#                     [sop_files_id],
#                 )
#                 row = cursor.fetchone()

#             if not row:
#                 return ApiResponse.not_found_error(
#                     "False", "File not found in database"
#                 )

#             # Unpack values properly
#             file_path, file_name, file_type = row

#             # 3️⃣ Construct full file path
#             full_path = os.path.join(settings.MEDIA_ROOT, file_path)

#             if not os.path.exists(full_path):
#                 raise Http404("File not found on disk")

#             # 4️⃣ Serve file response
#             file = open(full_path, "rb")

#             content_type = file_type or "application/octet-stream"
#             response = FileResponse(file, content_type=content_type)

#             safe_filename = file_name.replace('"', "")

#             response["Content-Disposition"] = f'inline; filename="{safe_filename}"'
#             response["X-Filename"] = safe_filename
#             response["Access-Control-Expose-Headers"] = (
#                 "Content-Disposition, X-Filename"
#             )

#             return response

#         except Exception as e:
#             return ApiResponse.exception_error("False", str(e))




import os
from django.http import HttpResponse, FileResponse, Http404
from django.utils.html import escape
from django.conf import settings
from rest_framework.views import APIView
from rest_framework.response import Response
from django.db import connection
from docx import Document
import mimetypes

class SOPFileViewAPI(APIView):
    def post(self, request):
        try:
            # 1️⃣ Validate file ID
            sop_files_id = request.data.get("sop_files_id")
            if not sop_files_id:
                return ApiResponse.validation_error("False", "Missing file ID")
            try:
                sop_files_id = int(sop_files_id)
                if sop_files_id <= 0:
                    raise ValueError
            except (ValueError, TypeError):
                return ApiResponse.validation_error("False", "Invalid or missing file ID")

            # 2️⃣ Fetch DB file record
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT file_path, file_name, filetype
                    FROM main_assembly_sop_files
                    WHERE id = %s
                    """,
                    [sop_files_id],
                )
                row = cursor.fetchone()

            if not row:
                return ApiResponse.not_found_error("False", "File not found")

            file_path, file_name, file_type = row
            full_path = os.path.join(settings.MEDIA_ROOT, file_path)

            if not os.path.exists(full_path):
                raise Http404("File not found on disk")

            # Extract file extension
            ext = file_name.rsplit(".", 1)[-1].lower()

             # ================
            # 🔹 TXT PREVIEW
            # ================
            if ext == "txt":
                with open(full_path, "r", encoding="utf-8", errors="replace") as f:
                    content = f.read()
                html = f"""
                <html>
                <body>
                <pre style="white-space: pre-wrap; font-size:16px;">{content}</pre>
                </body>
                </html>
                """
                return HttpResponse(html, content_type="text/html")

            # ===================
            # 🔹 IMAGE PREVIEW
            # ===================
            if ext in ["jpg", "jpeg", "png", "gif", "bmp", "webp"]:
                with open(full_path, "rb") as f:
                    content = f.read()
                return HttpResponse(content, content_type=file_type)

            # ===================
            # 🔹 VIDEO PREVIEW
            # ===================
            if ext in ["mp4", "mov", "wmv", "avi", "mkv"]:
                response = FileResponse(open(full_path, "rb"), content_type=file_type)
                response["Content-Disposition"] = "inline"
                return response

            # ===================
            # 🔹 DOCX → HTML PREVIEW (IMPROVED)
            # ===================
            if ext == "docx":
                doc = Document(full_path)
                html_content = "<html><body>"

                # Helper: Extract text from paragraph safely
                def extract_paragraph_text(paragraph):
                    # Sometimes para.text is empty but runs have content
                    full_text = ''.join(run.text for run in paragraph.runs)
                    return full_text.strip()

                # Process paragraphs in body
                for para in doc.paragraphs:
                    text = extract_paragraph_text(para)
                    if text:  # Only include non-empty paragraphs
                        html_content += f"<p style='font-size:16px;'>{text}</p>"

                # Process tables (often where content is hidden!)
                for table in doc.tables:
                    for row in table.rows:
                        for cell in row.cells:
                            for para in cell.paragraphs:
                                text = extract_paragraph_text(para)
                                if text:
                                    html_content += f"<p style='font-size:16px;'>{text}</p>"

                html_content += "</body></html>"

                # If absolutely nothing found, show message
                if "<p style='font-size:16px;'>" not in html_content:
                    html_content = "<html><body><p style='font-size:16px;'>No readable text found in document.</p></body></html>"

                return HttpResponse(html_content, content_type="text/html")

            # ===================
            # 🔹 DOC (old Word format)
            # ===================
            if ext == "doc":
                try:
                    with open(full_path, "r", errors="ignore") as f:
                        content = f.read()
                    html = f"""
                    <html><body>
                    <pre style="white-space: pre-wrap; font-size:16px;">{content}</pre>
                    </body></html>
                    """
                    return HttpResponse(html, content_type="text/html")
                except Exception:
                    response = FileResponse(open(full_path, "rb"))
                    response["Content-Disposition"] = f'attachment; filename="{file_name}"'
                    return response

            # ===================
            # 🔹 OTHER FILE TYPES — fallback
            # ===================
            mime = file_type or mimetypes.guess_type(file_name)[0] or "application/octet-stream"
            response = FileResponse(open(full_path, "rb"), content_type=mime)
            response["Content-Disposition"] = f'inline; filename="{file_name}"'
            return response

        except Exception as e:
            return ApiResponse.exception_error("False", str(e))



# Get Main Assembly SOP GUIDE Instructions ::
class MainAssemblySOPGuideAPI(APIView):
    def post(self, request):

        data = request.data
        required_fields = ["plant", "main_assembly", "station", "vehicle", "components"]
        for field in required_fields:
            if field not in data:
                return JsonResponse(
                    {"status": "False", "message": f"Missing required field: {field}"},
                    status=400,
                )

        try:
            plant = int(data["plant"])
            main_assembly = int(data["main_assembly"])
            station = int(data["station"])
            vehicle = int(data["vehicle"])
            component = int(data["components"])

        except (ValueError, TypeError):
            return JsonResponse(
                {
                    "status": "False",
                    "message": "plant, main_assembly, station, vehicle, components must be integers",
                },
                status=400,
            )

        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT id FROM main_assembly_sop_main
                    WHERE plant = %s
                      AND main_assembly = %s
                      AND station = %s
                      AND vehicle = %s
                      AND component = %s
                """,
                    [plant, main_assembly, station, vehicle, component],
                )

                row = cursor.fetchone()
                response_data = {
                    "status": "True",
                    "plant": plant,
                    "main_assembly": main_assembly,
                    "station": station,
                    "vehicle": vehicle,
                    "component": component,
                    "is_exist_sop": False,
                    "sop_stages": [],
                }
                if not row:
                    return JsonResponse(response_data)

                sop_main_id = row[0]
                cursor.execute(
                    """
                    SELECT id, sop_main_id, stage_id, stage_description, is_active
                    FROM main_assembly_sop_stages
                    WHERE sop_main_id = %s
                    ORDER BY stage_id
                """,
                    [sop_main_id],
                )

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
                        "is_existing_stage": True,
                        "files": [],
                        "documents": [],
                    }
                    cursor.execute(
                        """
                        SELECT id, file_path, file_name, filetype, is_active, is_media
                        FROM main_assembly_sop_files
                        WHERE sop_main_id = %s AND stage_id = %s
                        ORDER BY id
                    """,
                        [sop_main_id, sop_stages_id],
                    )

                    files = []
                    documents = []
                    for f in cursor.fetchall():
                        file_obj = {
                            "file_id": f[0],
                            "file_path": f[1],
                            "file_name": f[2],
                            "filetype": f[3],
                            "is_active": f[4],
                            "is_media": f[5],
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
            return ApiResponse.exception_error("false", str(e))


# Default Station For Sub Assemblies ::
class StationForSubAssembliesAPI(APIView):

    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT id, station_name
                    FROM station_mst
                    WHERE is_sub_assembly = TRUE
                      AND is_active = TRUE
                    ORDER BY id ASC
                """
                )

                rows = cursor.fetchall()

            station_list = [{"id": row[0], "name": row[1]} for row in rows]

            return JsonResponse(
                {
                    "status": "True",
                    "message": "Station sub-assemblies fetched successfully",
                    "data": station_list,
                },
                status=200,
            )

        except Exception as e:
            return ApiResponse.exception_error("False", str(e))


# Get Sub Assembly SOP
class SubAssemblySOPEXistingAPI(APIView):
    def post(self, request):

        data = request.data
        required_fields = [
            "plant",
            "sub_assembly",
            "sub_assembly_station",
            "vehicle",
            "components",
        ]
        for field in required_fields:
            if field not in data:
                return JsonResponse(
                    {"status": "False", "message": f"Missing required field: {field}"},
                    status=400,
                )

        try:
            plant = int(data["plant"])
            # station = int(data['station'])
            sub_assembly = int(data["sub_assembly"])
            sub_assembly_station = int(data["sub_assembly_station"])
            vehicle = int(data["vehicle"])
            component = int(data["components"])

        except (ValueError, TypeError):
            return JsonResponse(
                {
                    "status": "False",
                    "message": "plant, sub_assembly, sub_assembly_station, vehicle, components must be integers",
                },
                status=400,
            )

        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT id FROM sub_assembly_sop_main
                    WHERE plant = %s
                      AND station = %s
                      AND sub_assembly = %s
                      AND vehicle = %s
                      AND component = %s
                """,
                    [plant, sub_assembly_station, sub_assembly, vehicle, component],
                )

                row = cursor.fetchone()
                response_data = {
                    "status": "True",
                    "plant": plant,
                    # "station": sub_assembly_station,
                    "sub_assembly": sub_assembly,
                    "sub_assembly_station": sub_assembly_station,
                    "vehicle": vehicle,
                    "component": component,
                    "is_exist_sop": False,
                    "sop_stages": [],
                }
                if not row:
                    return JsonResponse(response_data)

                sop_sub_id = row[0]
                cursor.execute(
                    """
                    SELECT id, sop_sub_id, stage_id, stage_description, is_active
                    FROM sub_assembly_sop_stages
                    WHERE sop_sub_id = %s
                    ORDER BY stage_id
                """,
                    [sop_sub_id],
                )

                stages = []
                for record in cursor.fetchall():
                    sop_stages_id = record[0]
                    stage_id = record[2]
                    stage_entry = {
                        "stage_id": stage_id,
                        "stage_description": record[3],
                        "is_active": record[4],
                        "sop_sub_id": record[1],
                        "sop_stages_id": sop_stages_id,
                        "is_existing_stage": True,
                        "files": [],
                        "documents": [],
                    }
                    cursor.execute(
                        """
                        SELECT id, file_path, file_name, filetype, is_active, is_media
                        FROM sub_assembly_sop_files
                        WHERE sop_sub_id = %s AND stage_id = %s
                        ORDER BY id
                    """,
                        [sop_sub_id, sop_stages_id],
                    )

                    files = []
                    documents = []
                    for f in cursor.fetchall():
                        file_obj = {
                            "file_id": f[0],
                            "file_path": f[1],
                            "file_name": f[2],
                            "filetype": f[3],
                            "is_active": f[4],
                            "is_media": f[5],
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
            return ApiResponse.exception_error("false", str(e))


# Create Sub Assembly Standard Operating Procedure
class SubAssemblySOPCreateAPI(APIView):
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        try:
            payload_str = request.data.get("payload")
            if not payload_str:
                return JsonResponse(
                    {"status": "False", "message": "Missing 'payload'"}, status=400
                )

            if isinstance(payload_str, list):
                payload_str = payload_str[0]
            data = json.loads(payload_str)

            required_fields = [
                "plant",
                "sub_assembly",
                "sub_assembly_station",
                "vehicle",
                "components",
                "sub_assembly_stages",
            ]
            for field in required_fields:
                if field not in data:
                    return JsonResponse(
                        {
                            "status": "False",
                            "message": f"Missing required field: {field}",
                        },
                        status=400,
                    )
            try:
                plant = int(data["plant"])
                # station = int(data["station"])
                sub_assembly = int(data["sub_assembly"])
                sub_assembly_station = int(data["sub_assembly_station"])
                vehicle = int(data["vehicle"])
                component = int(data["components"])

            except (ValueError, TypeError):
                return JsonResponse(
                    {
                        "status": "False",
                        "message": "plant, sub_assembly,sub_assembly_station, vehicle, components must be integers",
                    },
                    status=400,
                )

            stages_data = data.get("sub_assembly_stages", [])
            if not isinstance(stages_data, list) or len(stages_data) == 0:
                return JsonResponse(
                    {
                        "status": "False",
                        "message": "sub_assembly_stages must be a non-empty list",
                    },
                    status=400,
                )

            now = timezone.now()
            today = datetime.now().strftime("%d%m%Y")
            sub_assembly_station_value = None
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute(
                        """
                        INSERT INTO sub_assembly_sop_main (
                            plant, station, sub_assembly, vehicle, component, created_at, updated_at, sub_assembly_station
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s,%s)
                        RETURNING id
                    """,
                        [
                            plant,
                            sub_assembly_station,
                            sub_assembly,
                            vehicle,
                            component,
                            now,
                            now,
                            sub_assembly_station,
                        ],
                    )
                    sop_sub_id = cursor.fetchone()[0]

                    file_inserts = []

                    for idx, stage in enumerate(stages_data):
                        try:
                            stage_id = int(stage.get("stage_id"))
                        except (ValueError, TypeError):
                            continue

                        stage_description = str(
                            stage.get("stage_description", "")
                        ).strip()
                        is_active = bool(stage.get("is_active", True))

                        cursor.execute(
                            """
                            INSERT INTO sub_assembly_sop_stages (
                                sop_sub_id, stage_id, stage_description, is_active, created_at, updated_at
                            ) VALUES (%s, %s, %s, %s, %s, %s)
                            RETURNING id
                        """,
                            [
                                sop_sub_id,
                                stage_id,
                                stage_description,
                                is_active,
                                now,
                                now,
                            ],
                        )

                        sop_stage_id = cursor.fetchone()[0]

                        # --- MEDIA FILES ---
                        media_files = request.FILES.getlist(f"stages[{idx}].media")
                        for uploaded_file in media_files:
                            if uploaded_file.content_type.startswith("image/"):
                                folder_name = "images"
                            elif uploaded_file.content_type.startswith("video/"):
                                folder_name = "videos"
                            else:
                                folder_name = "media"

                            # Assign Folder Path
                            sub_assembly_folder = "sub_assembly"
                            component_folder = f"component_{component}"
                            sop_folder = f"sop_{sop_sub_id}"
                            stage_folder = f"stage_{sop_stage_id}"

                            upload_dir = os.path.join(
                                settings.MEDIA_ROOT,
                                folder_name,
                                today,
                                sub_assembly_folder,
                                component_folder,
                                sop_folder,
                                stage_folder,
                            )
                            os.makedirs(upload_dir, exist_ok=True)

                            file_path_on_disk = os.path.join(
                                upload_dir, uploaded_file.name
                            )
                            with open(file_path_on_disk, "wb+") as f:
                                for chunk in uploaded_file.chunks():
                                    f.write(chunk)

                            relative_path = os.path.join(
                                folder_name,
                                today,
                                sub_assembly_folder,
                                component_folder,
                                sop_folder,
                                stage_folder,
                                uploaded_file.name,
                            )
                            file_inserts.append(
                                (
                                    sop_sub_id,
                                    sop_stage_id,
                                    relative_path,
                                    uploaded_file.content_type,
                                    uploaded_file.name,
                                    uploaded_file.size,
                                    is_active,
                                    True,  # is_media = True for images/videos
                                )
                            )

                        # --- DOCUMENT FILES ---
                        doc_files = request.FILES.getlist(f"stages[{idx}].documents")
                        for uploaded_file in doc_files:

                            # Assign Folder Path
                            folder_name = "documents"
                            sub_assembly_folder = "sub_assembly"
                            component_folder = f"component_{component}"
                            sop_folder = f"sop_{sop_sub_id}"
                            stage_folder = f"stage_{sop_stage_id}"

                            upload_dir = os.path.join(
                                settings.MEDIA_ROOT,
                                folder_name,
                                today,
                                sub_assembly_folder,
                                component_folder,
                                sop_folder,
                                stage_folder,
                            )
                            os.makedirs(upload_dir, exist_ok=True)

                            file_path_on_disk = os.path.join(
                                upload_dir, uploaded_file.name
                            )
                            with open(file_path_on_disk, "wb+") as f:
                                for chunk in uploaded_file.chunks():
                                    f.write(chunk)

                            relative_path = os.path.join(
                                folder_name,
                                today,
                                sub_assembly_folder,
                                component_folder,
                                sop_folder,
                                stage_folder,
                                uploaded_file.name,
                            )
                            file_inserts.append(
                                (
                                    sop_sub_id,
                                    sop_stage_id,
                                    relative_path,
                                    uploaded_file.content_type,
                                    uploaded_file.name,
                                    uploaded_file.size,
                                    is_active,
                                    False,  # is_media = False for documents
                                )
                            )
                    if file_inserts:
                        file_sql = """
                            INSERT INTO public.sub_assembly_sop_files 
                            (sop_sub_id, stage_id, file_path,filetype,file_name, file_size, is_active, is_media)
                            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                        """
                        with connection.cursor() as file_cursor:
                            file_cursor.executemany(file_sql, file_inserts)

            return JsonResponse(
                {
                    "status": "True",
                    "message": " Sub Assembly SOP created successfully",
                    "sop_sub_id": sop_sub_id,
                },
                status=201,
            )

        except json.JSONDecodeError:
            return JsonResponse(
                {"status": "False", "message": "Invalid JSON in 'payload'"}, status=400
            )
        except Exception as e:
            return ApiResponse.exception_error("false", str(e))


# Update Sub Assembly Standard Operating Procedure
class SubAssemblySOPUpdateAPI(APIView):
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        try:
            payload_str = request.data.get("payload")
            if not payload_str:
                return JsonResponse(
                    {"status": "False", "message": "Missing 'payload'"}, status=400
                )

            if isinstance(payload_str, list):
                payload_str = payload_str[0]

            try:
                data = json.loads(payload_str)
            except json.JSONDecodeError:
                return JsonResponse(
                    {"status": "False", "message": "Invalid JSON in 'payload'"},
                    status=400,
                )

            required_fields = [
                "plant",
                "sub_assembly",
                "sub_assembly_station",
                "vehicle",
                "components",
            ]
            for field in required_fields:
                if field not in data:
                    return JsonResponse(
                        {
                            "status": "False",
                            "message": f"Missing required field: {field}",
                        },
                        status=400,
                    )

            try:
                plant = int(data["plant"])
                # station = int(data['station'])
                sub_assembly = int(data["sub_assembly"])
                sub_assembly_station = int(data["sub_assembly_station"])
                vehicle = int(data["vehicle"])
                component = int(data["components"])
            except (ValueError, TypeError):
                return JsonResponse(
                    {"status": "False", "message": "All ID fields must be integers"},
                    status=400,
                )

            stages_data = data.get("sub_assembly_stages", [])
            if not isinstance(stages_data, list) or len(stages_data) == 0:
                return JsonResponse(
                    {
                        "status": "False",
                        "message": "sub_assembly_stages must be a non-empty list",
                    },
                    status=400,
                )

            now = timezone.now()
            today = datetime.now().strftime("%d%m%Y")

            with transaction.atomic():
                with connection.cursor() as cursor:
                    # --- Find existing SOP record ---
                    cursor.execute(
                        """
                        SELECT id FROM sub_assembly_sop_main
                        WHERE plant=%s AND sub_assembly=%s 
                        AND station=%s AND vehicle=%s AND component=%s
                    """,
                        [plant, sub_assembly, sub_assembly_station, vehicle, component],
                    )

                    row = cursor.fetchone()
                    if not row:
                        return JsonResponse(
                            {
                                "status": "False",
                                "message": "Sub-assembly SOP not found",
                            },
                            status=404,
                        )
                    sop_sub_id = row[0]

                    # --- Helper to safely delete file from disk ---
                    def safe_remove_file(relative_path):
                        full_path = os.path.join(settings.MEDIA_ROOT, relative_path)
                        if os.path.exists(full_path):
                            try:
                                os.remove(full_path)
                            except OSError:
                                pass

                    # --- Process each stage ---
                    for idx, stage in enumerate(stages_data):
                        try:
                            stage_id = int(stage.get("stage_id"))
                        except (ValueError, TypeError):
                            continue

                        stage_description = str(
                            stage.get("stage_description", "")
                        ).strip()
                        is_active = bool(stage.get("is_active", True))

                        # --- Upsert stage (no deletion!) ---
                        cursor.execute(
                            """
                            SELECT id FROM sub_assembly_sop_stages
                            WHERE sop_sub_id = %s AND stage_id = %s
                        """,
                            [sop_sub_id, stage_id],
                        )
                        stage_row = cursor.fetchone()

                        if stage_row:
                            # Update existing
                            cursor.execute(
                                """
                                UPDATE sub_assembly_sop_stages
                                SET stage_description = %s, is_active = %s, updated_at = %s
                                WHERE id = %s
                            """,
                                [stage_description, is_active, now, stage_row[0]],
                            )
                            sop_stage_id = stage_row[0]
                        else:
                            # Insert new
                            cursor.execute(
                                """
                                INSERT INTO sub_assembly_sop_stages (
                                    sop_sub_id, stage_id, stage_description, is_active, created_at, updated_at
                                ) VALUES (%s, %s, %s, %s, %s, %s)
                                RETURNING id
                            """,
                                [
                                    sop_sub_id,
                                    stage_id,
                                    stage_description,
                                    is_active,
                                    now,
                                    now,
                                ],
                            )
                            sop_stage_id = cursor.fetchone()[0]

                        # ========================
                        # MEDIA FILES
                        # ========================
                        media_files = request.FILES.getlist(f"stages[{idx}].media")
                        for uploaded_file in media_files:
                            # Skip placeholder files (1-byte from frontend)
                            if uploaded_file.size <= 1:
                                continue

                            # Infer folder: images/videos/media
                            content_type = uploaded_file.content_type.lower()
                            filename = uploaded_file.name.lower()
                            image_exts = (
                                ".jpg",
                                ".jpeg",
                                ".png",
                                ".gif",
                                ".bmp",
                                ".webp",
                            )
                            video_exts = (
                                ".mp4",
                                ".avi",
                                ".mov",
                                ".mkv",
                                ".wmv",
                                ".webm",
                                ".flv",
                                ".m4v",
                            )

                            if content_type.startswith("image/") or any(
                                filename.endswith(ext) for ext in image_exts
                            ):
                                folder_name = "images"
                            elif content_type.startswith("video/") or any(
                                filename.endswith(ext) for ext in video_exts
                            ):
                                folder_name = "videos"
                            else:
                                folder_name = "media"

                            # Delete existing file with same name in this stage
                            cursor.execute(
                                """
                                SELECT id, file_path FROM sub_assembly_sop_files
                                WHERE stage_id = %s AND file_name = %s AND is_media = TRUE
                            """,
                                [sop_stage_id, uploaded_file.name],
                            )
                            existing = cursor.fetchone()

                            if existing:
                                safe_remove_file(existing[1])
                                cursor.execute(
                                    "DELETE FROM sub_assembly_sop_files WHERE id = %s",
                                    [existing[0]],
                                )

                            # Save new file
                            sub_assembly_folder = "sub_assembly"
                            component_folder = f"component_{component}"
                            sop_folder = f"sop_{sop_sub_id}"
                            stage_folder = f"stage_{sop_stage_id}"

                            upload_dir = os.path.join(
                                settings.MEDIA_ROOT,
                                folder_name,
                                today,
                                sub_assembly_folder,
                                component_folder,
                                sop_folder,
                                stage_folder,
                            )
                            os.makedirs(upload_dir, exist_ok=True)

                            file_path_on_disk = os.path.join(
                                upload_dir, uploaded_file.name
                            )
                            with open(file_path_on_disk, "wb+") as f:
                                for chunk in uploaded_file.chunks():
                                    f.write(chunk)

                            relative_path = os.path.join(
                                folder_name,
                                today,
                                sub_assembly_folder,
                                component_folder,
                                sop_folder,
                                stage_folder,
                                uploaded_file.name,
                            )
                            actual_size = os.path.getsize(file_path_on_disk)

                            cursor.execute(
                                """
                                INSERT INTO sub_assembly_sop_files 
                                (sop_sub_id, stage_id, file_path, filetype, file_name, file_size, is_active, is_media)
                                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                            """,
                                [
                                    sop_sub_id,
                                    sop_stage_id,
                                    relative_path,
                                    uploaded_file.content_type,
                                    uploaded_file.name,
                                    actual_size,
                                    is_active,
                                    True,
                                ],
                            )

                        # ========================
                        # DOCUMENT FILES
                        # ========================
                        doc_files = request.FILES.getlist(f"stages[{idx}].documents")
                        for uploaded_file in doc_files:
                            if uploaded_file.size <= 1:
                                continue

                            # Optional: validate doc type (txt, doc, docx)
                            ext = uploaded_file.name.split(".").pop().lower()
                            if ext not in ["txt", "doc", "docx"]:
                                # You can return error or skip — here we skip silently
                                # Or: raise ValueError(f"Invalid doc: {uploaded_file.name}")
                                continue

                            cursor.execute(
                                """
                                SELECT id, file_path FROM sub_assembly_sop_files
                                WHERE stage_id = %s AND file_name = %s AND is_media = FALSE
                            """,
                                [sop_stage_id, uploaded_file.name],
                            )
                            existing = cursor.fetchone()

                            if existing:
                                safe_remove_file(existing[1])
                                cursor.execute(
                                    "DELETE FROM sub_assembly_sop_files WHERE id = %s",
                                    [existing[0]],
                                )

                            folder_name = "documents"
                            sub_assembly_folder = "sub_assembly"
                            component_folder = f"component_{component}"
                            sop_folder = f"sop_{sop_sub_id}"
                            stage_folder = f"stage_{sop_stage_id}"

                            upload_dir = os.path.join(
                                settings.MEDIA_ROOT,
                                folder_name,
                                today,
                                sub_assembly_folder,
                                component_folder,
                                sop_folder,
                                stage_folder,
                            )
                            os.makedirs(upload_dir, exist_ok=True)

                            file_path_on_disk = os.path.join(
                                upload_dir, uploaded_file.name
                            )
                            with open(file_path_on_disk, "wb+") as f:
                                for chunk in uploaded_file.chunks():
                                    f.write(chunk)

                            relative_path = os.path.join(
                                folder_name,
                                today,
                                sub_assembly_folder,
                                component_folder,
                                sop_folder,
                                stage_folder,
                                uploaded_file.name,
                            )

                            cursor.execute(
                                """
                                INSERT INTO sub_assembly_sop_files 
                                (sop_sub_id, stage_id, file_path, filetype, file_name, file_size, is_active, is_media)
                                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                            """,
                                [
                                    sop_sub_id,
                                    sop_stage_id,
                                    relative_path,
                                    uploaded_file.content_type,
                                    uploaded_file.name,
                                    uploaded_file.size,
                                    is_active,
                                    False,
                                ],
                            )

            return JsonResponse(
                {
                    "status": "True",
                    "message": "Sub SOP updated successfully",
                    "sop_sub_id": sop_sub_id,
                },
                status=200,
            )

        except Exception as e:
            return JsonResponse({"status": "False", "message": str(e)}, status=500)


# Sub Assembly SOP FILES
# class SubSOPFileViewAPI(APIView):
#     def post(self, request):
#         try:
#             # 1️⃣ Validate file ID
#             sub_sop_files_id = request.data.get("sub_sop_files_id")

#             try:
#                 sub_sop_files_id = int(sub_sop_files_id)
#                 if sub_sop_files_id <= 0:
#                     raise ValueError
#             except (ValueError, TypeError):
#                 return ApiResponse.validation_error(
#                     "False", "Invalid or missing file ID"
#                 )

#             # 2️⃣ Fetch file record from DB
#             with connection.cursor() as cursor:
#                 cursor.execute(
#                     """
#                     SELECT file_path, file_name, filetype
#                     FROM sub_assembly_sop_files
#                     WHERE id = %s
#                     """,
#                     [sub_sop_files_id],
#                 )
#                 row = cursor.fetchone()

#             if not row:
#                 return ApiResponse.not_found_error(
#                     "False", "File not found in database"
#                 )

#             # Unpack values properly
#             file_path, file_name, file_type = row

#             # 3️⃣ Construct full file path
#             full_path = os.path.join(settings.MEDIA_ROOT, file_path)

#             if not os.path.exists(full_path):
#                 raise Http404("File not found on disk")

#             # 4️⃣ Serve file response
#             file = open(full_path, "rb")

#             content_type = file_type or "application/octet-stream"
#             response = FileResponse(file, content_type=content_type)

#             safe_filename = file_name.replace('"', "")

#             response["Content-Disposition"] = f'inline; filename="{safe_filename}"'
#             response["X-Filename"] = safe_filename
#             response["Access-Control-Expose-Headers"] = (
#                 "Content-Disposition, X-Filename"
#             )

#             return response

#         except Exception as e:
#             return ApiResponse.exception_error("False", str(e))
        

class SubSOPFileViewAPI(APIView):
    def post(self, request):
        try:
            # 1️⃣ Validate file ID
            sub_sop_files_id = request.data.get("sub_sop_files_id")

            try:
                sub_sop_files_id = int(sub_sop_files_id)
                if sub_sop_files_id <= 0:
                    raise ValueError
            except (ValueError, TypeError):
                return ApiResponse.validation_error(
                    "False", "Invalid or missing file ID"
                )

            # 2️⃣ Fetch file record from DB
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT file_path, file_name, filetype
                    FROM sub_assembly_sop_files
                    WHERE id = %s
                    """,
                    [sub_sop_files_id],
                )
                row = cursor.fetchone()

            if not row:
                return ApiResponse.not_found_error(
                    "False", "File not found in database"
                )

            # Unpack values properly
            file_path, file_name, file_type = row

            # 3️⃣ Construct full file path
            full_path = os.path.join(settings.MEDIA_ROOT, file_path)

            if not os.path.exists(full_path):
                raise Http404("File not found on disk")

            # Extract file extension
            ext = file_name.rsplit(".", 1)[-1].lower()

             # ================
            # 🔹 TXT PREVIEW
            # ================
            if ext == "txt":
                with open(full_path, "r", encoding="utf-8", errors="replace") as f:
                    content = f.read()
                html = f"""
                <html>
                <body>
                <pre style="white-space: pre-wrap; font-size:16px;">{content}</pre>
                </body>
                </html>
                """
                return HttpResponse(html, content_type="text/html")

            # ===================
            # 🔹 IMAGE PREVIEW
            # ===================
            if ext in ["jpg", "jpeg", "png", "gif", "bmp", "webp"]:
                with open(full_path, "rb") as f:
                    content = f.read()
                return HttpResponse(content, content_type=file_type)

            # ===================
            # 🔹 VIDEO PREVIEW
            # ===================
            if ext in ["mp4", "mov", "wmv", "avi", "mkv"]:
                response = FileResponse(open(full_path, "rb"), content_type=file_type)
                response["Content-Disposition"] = "inline"
                return response

            # ===================
            # 🔹 DOCX → HTML PREVIEW (IMPROVED)
            # ===================
            if ext == "docx":
                doc = Document(full_path)
                html_content = "<html><body>"

                # Helper: Extract text from paragraph safely
                def extract_paragraph_text(paragraph):
                    # Sometimes para.text is empty but runs have content
                    full_text = ''.join(run.text for run in paragraph.runs)
                    return full_text.strip()

                # Process paragraphs in body
                for para in doc.paragraphs:
                    text = extract_paragraph_text(para)
                    if text:  # Only include non-empty paragraphs
                        html_content += f"<p style='font-size:16px;'>{text}</p>"

                # Process tables (often where content is hidden!)
                for table in doc.tables:
                    for row in table.rows:
                        for cell in row.cells:
                            for para in cell.paragraphs:
                                text = extract_paragraph_text(para)
                                if text:
                                    html_content += f"<p style='font-size:16px;'>{text}</p>"

                html_content += "</body></html>"

                # If absolutely nothing found, show message
                if "<p style='font-size:16px;'>" not in html_content:
                    html_content = "<html><body><p style='font-size:16px;'>No readable text found in document.</p></body></html>"

                return HttpResponse(html_content, content_type="text/html")

            # ===================
            # 🔹 DOC (old Word format)
            # ===================
            if ext == "doc":
                try:
                    with open(full_path, "r", errors="ignore") as f:
                        content = f.read()
                    html = f"""
                    <html><body>
                    <pre style="white-space: pre-wrap; font-size:16px;">{content}</pre>
                    </body></html>
                    """
                    return HttpResponse(html, content_type="text/html")
                except Exception:
                    response = FileResponse(open(full_path, "rb"))
                    response["Content-Disposition"] = f'attachment; filename="{file_name}"'
                    return response

            # ===================
            # 🔹 OTHER FILE TYPES — fallback
            # ===================
            mime = file_type or mimetypes.guess_type(file_name)[0] or "application/octet-stream"
            response = FileResponse(open(full_path, "rb"), content_type=mime)
            response["Content-Disposition"] = f'inline; filename="{file_name}"'
            return response

        except Exception as e:
            return ApiResponse.exception_error("False", str(e))


# Sub assembly Vehicle Components
class SubAssemblyVehicleComponentsForSOPAPI(APIView):
    def post(self, request):
        try:
            data = json.loads(request.body)
            vehicle_id = data.get("vehicle_id")
            sub_assembly_station_id = data.get("sub_assembly_station_id")

            if not vehicle_id or not sub_assembly_station_id:
                return JsonResponse(
                    {
                        "status": "error",
                        "message": "vehicle_id and sub_assembly_station_id are required",
                    },
                    status=400,
                )

            with connection.cursor() as cursor:

                # Get mapping ID
                cursor.execute(
                    """
                    SELECT sasm.id
                    FROM sub_assembly_station_mapping sasm
                    WHERE sasm.vehicle_id = %s 
                    AND sasm.station_id = %s
                """,
                    [vehicle_id, sub_assembly_station_id],
                )

                mapping_result = cursor.fetchone()
                if not mapping_result:
                    return JsonResponse({"status": "success", "data": []})

                station_mapping_id = mapping_result[0]

                # Get ONLY id and name
                cursor.execute(
                    """
                    SELECT 
                        cm.id,
                        cm.name
                    FROM sub_assembly_station_mapping_component sasmc
                    INNER JOIN component_mst cm ON sasmc.component = cm.id
                    WHERE sasmc.sub_assembly_station_mapping = %s
                    AND cm.is_active = TRUE
                    ORDER BY 
                        COALESCE(sasmc.sequence, 999999),
                        cm.name
                """,
                    [station_mapping_id],
                )

                components = cursor.fetchall()

                components_list = []
                for row in components:
                    components_list.append({"id": row[0], "name": row[1]})

                return JsonResponse({"status": "success", "data": components_list})

        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=500)


# Get Sub Assembly SOP
class SubAssemblySOPGuideAPI(APIView):
    def post(self, request):

        data = request.data
        required_fields = [
            "plant",
            "station",
            "sub_assembly",
            "sub_assembly_station",
            "vehicle",
            "components",
        ]
        for field in required_fields:
            if field not in data:
                return JsonResponse(
                    {"status": "False", "message": f"Missing required field: {field}"},
                    status=400,
                )

        try:
            plant = int(data["plant"])
            station = int(data["station"])
            sub_assembly = int(data["sub_assembly"])
            sub_assembly_station = int(data["sub_assembly_station"])
            vehicle = int(data["vehicle"])
            component = int(data["components"])

        except (ValueError, TypeError):
            return JsonResponse(
                {
                    "status": "False",
                    "message": "plant, sub_assembly,sub_assembly_station, station, vehicle, components must be integers",
                },
                status=400,
            )

        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT id FROM sub_assembly_sop_main
                    WHERE plant = %s
                      AND station = %s
                      AND sub_assembly = %s
                      AND sub_assembly_station = %s
                      AND vehicle = %s
                      AND component = %s
                """,
                    [
                        plant,
                        station,
                        sub_assembly,
                        sub_assembly_station,
                        vehicle,
                        component,
                    ],
                )

                row = cursor.fetchone()
                response_data = {
                    "status": "True",
                    "plant": plant,
                    "station": station,
                    "sub_assembly": sub_assembly,
                    "sub_assembly_station": sub_assembly_station,
                    "vehicle": vehicle,
                    "component": component,
                    "is_exist_sop": False,
                    "sop_stages": [],
                }
                if not row:
                    return JsonResponse(response_data)

                sop_sub_id = row[0]
                cursor.execute(
                    """
                    SELECT id, sop_sub_id, stage_id, stage_description, is_active
                    FROM sub_assembly_sop_stages
                    WHERE sop_sub_id = %s
                    ORDER BY stage_id
                """,
                    [sop_sub_id],
                )

                stages = []
                for record in cursor.fetchall():
                    sop_stages_id = record[0]
                    stage_id = record[2]
                    stage_entry = {
                        "stage_id": stage_id,
                        "stage_description": record[3],
                        "is_active": record[4],
                        "sop_sub_id": record[1],
                        "sop_stages_id": sop_stages_id,
                        "is_existing_stage": True,
                        "files": [],
                        "documents": [],
                    }
                    cursor.execute(
                        """
                        SELECT id, file_path, file_name, filetype, is_active, is_media
                        FROM sub_assembly_sop_files
                        WHERE sop_sub_id = %s AND stage_id = %s
                        ORDER BY id
                    """,
                        [sop_sub_id, sop_stages_id],
                    )

                    files = []
                    documents = []
                    for f in cursor.fetchall():
                        file_obj = {
                            "file_id": f[0],
                            "file_path": f[1],
                            "file_name": f[2],
                            "filetype": f[3],
                            "is_active": f[4],
                            "is_media": f[5],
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
            return ApiResponse.exception_error("false", str(e))


# Main Assembly SOP FILES
class MainASSemblySOPFileGuideViewAPI(APIView):
    def post(self, request):
        try:
            # 1️⃣ Validate file ID
            sop_main_id = request.data.get("sop_main_id")
            sop_stage_id = request.data.get("sop_stage_id")

            try:
                sop_files_id = int(sop_files_id)
                if sop_files_id <= 0:
                    raise ValueError
            except (ValueError, TypeError):
                return ApiResponse.validation_error(
                    "False", "Invalid or missing file ID"
                )

            # 2️⃣ Fetch file record from DB
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT file_path, file_name, filetype,is_media
                    FROM main_assembly_sop_files
                    WHERE sop_main_id = %s AND stage_id = %s
                    """,
                    [sop_main_id, sop_stage_id],
                )
                row = cursor.fetchone()

            if not row:
                return ApiResponse.not_found_error(
                    "False", "File not found in database"
                )

            # Unpack values properly
            file_path, file_name, file_type = row

            # 3️⃣ Construct full file path
            full_path = os.path.join(settings.MEDIA_ROOT, file_path)

            if not os.path.exists(full_path):
                raise Http404("File not found on disk")

            # 4️⃣ Serve file response
            file = open(full_path, "rb")

            content_type = file_type or "application/octet-stream"
            response = FileResponse(file, content_type=content_type)

            safe_filename = file_name.replace('"', "")

            response["Content-Disposition"] = f'inline; filename="{safe_filename}"'
            response["X-Filename"] = safe_filename
            response["Access-Control-Expose-Headers"] = (
                "Content-Disposition, X-Filename"
            )

            return response

        except Exception as e:
            return ApiResponse.exception_error("False", str(e))


class PlantBasedSubAssemblyAPI(APIView):

    def post(self, request):
        try:
            plant_id = request.data.get("plant_id")
            if not plant_id:
                return Response(
                    {"status": "error", "message": "plant_id is required"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            with connection.cursor() as cursor:
                query = """
                SELECT DISTINCT
                    sam.id AS sub_assembly_id,
                    sam.name AS sub_assembly_name
                FROM main_assembly_mst mam
                JOIN station_mst sm 
                    ON sm.assembly_id = mam.id 
                    AND sm.is_sub_assembly = true
                JOIN sub_assembly_mst sam 
                    ON sam.station = sm.id
                WHERE mam.plant = %s
                  AND mam.is_active = true
                ORDER BY sam.name
                """
                cursor.execute(query, [plant_id])
                rows = cursor.fetchall()
            result = [
                {"sub_assembly_id": row[0], "sub_assembly_name": row[1]} for row in rows
            ]
            return Response(
                {"status": "success", "data": result}, status=status.HTTP_200_OK
            )

        except Exception as e:
            return ApiResponse.exception_error("False", str(e))


class SubAssemblySubStationAPI(APIView):

    def post(self, request):
        try:
            sub_assembly_id = request.data.get("sub_assembly_id")
            if not sub_assembly_id:
                return Response(
                    {"error": "sub_assembly_id is required"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT 
                        sa.is_station,
                        s.id AS sub_station_id,
                        s.name AS sub_station_name
                    FROM sub_assembly_mst sa
                    LEFT JOIN sub_assembly_station s ON s.id = sa.station
                    WHERE sa.id = %s
                    """,
                    [sub_assembly_id],
                )
                row = cursor.fetchone()

                if not row:
                    return Response(
                        {"error": "Sub-assembly not found"},
                        status=status.HTTP_404_NOT_FOUND,
                    )

                is_station, sub_station_id, sub_station_name = row
                if is_station and sub_station_id is not None:
                    return Response(
                        {
                            "sub_station": {
                                "sub_station_id": sub_station_id,
                                "sub_station_name": sub_station_name,
                            }
                        }
                    )
                else:
                    return Response({"sub_station": None})

        except Exception as e:
            logger.exception("Error in SubAssemblySubStationAPI")
            return Response(
                {"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class SubStationVehiclesAPI(APIView):
    """
    POST /api/sub-station-vehicles/
    Input: { "sub_station_id": 2 }

    Returns:
      List of vehicles that passed through this sub-station.
    """

    def post(self, request):
        try:
            sub_station_id = request.data.get("sub_station_id")
            if not sub_station_id:
                return Response(
                    {"error": "sub_station_id is required"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT DISTINCT
                        v.id AS vehicle_id,
                        v.model_id AS vehicle_name
                    FROM sub_assembly_station_mapping sasm
                    JOIN vehicle_mst v ON v.id = sasm.vehicle_id
                    WHERE sasm.station_id = %s
                    ORDER BY v.model_id
                    """,
                    [sub_station_id],
                )
                rows = cursor.fetchall()

            vehicles = [
                {
                    "vehicle_id": row[0],
                    "vehicle_name": row[1],  # model_id from vehicle_mst
                }
                for row in rows
            ]

            return Response({"vehicles": vehicles}, status=status.HTTP_200_OK)

        except Exception as e:
            logger.exception("Error in SubStationVehiclesAPI")
            return Response(
                {"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class SubAssemblyVehiclesAPI(APIView):
    """
    POST /api/sub-assembly-vehicles/
    Input: { "sub_assembly_id": 1 }

    Returns:
      - List of vehicles that went through the station linked to this sub-assembly
      - Uses sub_assembly_station_mapping
    """

    def post(self, request):
        try:
            sub_assembly_id = request.data.get("sub_assembly_id")
            if not sub_assembly_id:
                return Response(
                    {"error": "sub_assembly_id is required"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            with connection.cursor() as cursor:
                # Step 1: Get the station_id linked to this sub-assembly
                cursor.execute(
                    "SELECT station FROM sub_assembly_mst WHERE id = %s",
                    [sub_assembly_id],
                )
                station_row = cursor.fetchone()

                if not station_row:
                    return Response(
                        {"error": "Sub-assembly not found"},
                        status=status.HTTP_404_NOT_FOUND,
                    )

                station_id = station_row[0]
                if station_id is None:
                    return Response({"vehicles": []})

                # Step 2: Get all vehicles mapped to this station in sub-assembly context
                cursor.execute(
                    """
                    SELECT DISTINCT
                        v.id AS vehicle_id,
                        v.model_id AS vehicle_name
                    FROM sub_assembly_station_mapping sasm
                    JOIN vehicle_mst v ON v.id = sasm.vehicle_id
                    WHERE sasm.station_id = %s
                    ORDER BY v.model_id
                    """,
                    [station_id],
                )
                vehicle_rows = cursor.fetchall()

            vehicles = [
                {"vehicle_id": row[0], "vehicle_name": row[1]}  # model_id
                for row in vehicle_rows
            ]

            return Response({"vehicles": vehicles}, status=status.HTTP_200_OK)

        except Exception as e:
            logger.exception("Error in SubAssemblyVehiclesAPI")
            return Response(
                {"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class SubAssemblyForVehicleComponentsAPI(APIView):

    def post(self, request):
        try:
            vehicle_id = request.data.get("vehicle_id")
            if not vehicle_id:
                return Response(
                    {"error": "vehicle_id is required"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            with connection.cursor() as cursor:
                # Get all components for this vehicle via sub-assembly mappings
                cursor.execute(
                    """
                    SELECT DISTINCT
                        c.id AS component_id,
                        c.name AS component_name
                    FROM sub_assembly_station_mapping sasm
                    JOIN sub_assembly_station_mapping_component sasmc 
                        ON sasmc.sub_assembly_station_mapping = sasm.id
                    JOIN component_mst c 
                        ON c.id = sasmc.component
                    WHERE sasm.vehicle_id = %s
                    ORDER BY c.name
                    """,
                    [vehicle_id],
                )
                rows = cursor.fetchall()

            components = [
                {"component_id": row[0], "component_name": row[1]} for row in rows
            ]

            return Response({"components": components}, status=status.HTTP_200_OK)

        except Exception as e:
            logger.exception("Error in VehicleComponentsAPI")
            return Response(
                {"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


##############################################################################################################################

# Get Main Assembly By Plant
# class MainAssemblybyPlant(APIView):
#     def post(self,request):

#         plant=request.data.get("plant")
#         try:
#             if not plant:
#                 return ApiResponse.not_found_error('False','Plant IDs are required')
#             if isinstance(plant, str):
#                 try:
#                     plant = json.loads(plant)
#                 except json.JSONDecodeError:
#                     plant = [int(plant)] if plant.isdigit() else [plant]
#             elif isinstance(plant, int):
#                 plant = [plant]
#             elif not isinstance(plant, list):
#                 return ApiResponse.validation_error('False', 'Plants must be int or list of ints')

#             with connection.cursor()as cursor:
#                 cursor.execute("""SELECT
#                             mam.id,
#                             mam.main_assembly,
#                             mam.is_active,
#                             mam.plant,
#                             pm.plant_name
#                             FROM main_assembly_mst mam
#                             INNER JOIN plant_mst pm ON mam.plant= pm.plant_id
#                             WHERE mam.plant=ANY(%s)
#                             AND mam.is_active=true
#                             AND pm.is_active=true""",[plant])
#                 columns=[col[0] for col in cursor.description]
#                 rows=cursor.fetchall()
#                 data=[dict(zip(columns,row))for row in rows]
#                 return JsonResponse(data, safe=False)

#         except Exception as e:
#             return ApiResponse.exception_error('false',str(e))

# Get Station,Vehicle,Station By Main Assembly
# class MainAssemblyStationMappingAPI(APIView):
#     def post(self, request):
#         try:
#             assembly_id = request.data.get("assembly_id")
#             if not assembly_id:
#                 return JsonResponse(
#                     {"status": "False", "message": "Assembly ID is required"},
#                     status=400
#                 )
#             if isinstance(assembly_id, str):
#                 try:
#                     assembly_id = json.loads(assembly_id)
#                 except json.JSONDecodeError:
#                     if assembly_id.isdigit():
#                         assembly_id = [int(assembly_id)]
#                     else:
#                         return JsonResponse(
#                             {"status": "False", "message": "Invalid assembly_id format"},
#                             status=400
#                         )
#             elif isinstance(assembly_id, int):
#                 assembly_id = [assembly_id]
#             elif not isinstance(assembly_id, list):
#                 return JsonResponse(
#                     {"status": "False", "message": "assembly_id must be an int or list of ints"},
#                     status=400
#                 )
#             try:
#                 assembly_id = [int(x) for x in assembly_id]
#             except (ValueError, TypeError):
#                 return JsonResponse(
#                     {"status": "False", "message": "All assembly_id values must be integers"},
#                     status=400
#                 )
#             with connection.cursor() as cursor:
#                 cursor.execute("""
#                     SELECT
#                         vm.id AS vehicle_id,
#                         vm.name AS vehicle_name,
#                         sm.id AS station_id,
#                         sm.station_name,
#                         masm.id AS mapping_id
#                     FROM vehicle_mst vm
#                     LEFT JOIN main_assembly_station_mapping masm
#                         ON vm.id = masm.vehicle_id
#                     LEFT JOIN station_mst sm
#                         ON masm.station = sm.id
#                     WHERE vm.assembly_id = ANY(%s)
#                     AND vm.is_active = TRUE
#                     AND (sm.is_active = TRUE OR sm.id IS NULL)
#                 """, [assembly_id])

#                 rows = cursor.fetchall()
#                 if not rows:
#                     return JsonResponse({
#                         "vehicles": [],
#                         "stations": [],
#                         "components": []
#                     }, safe=False)

#                 vehicles_dict = {}
#                 stations_dict = {}
#                 mapping_ids = []

#                 for row in rows:
#                     vehicle_id = row[0]
#                     vehicle_name = row[1] or f"Vehicle {vehicle_id}"
#                     station_id = row[2]
#                     station_name = row[3] or (f"Station {station_id}" if station_id else None)
#                     mapping_id = row[4]

#                     # Store vehicle
#                     if vehicle_id not in vehicles_dict:
#                         vehicles_dict[vehicle_id] = {
#                             "vehicle": vehicle_id,
#                             "vehicle_name": vehicle_name
#                         }
#                     # Store station only if station exists
#                     if station_id is not None and station_id not in stations_dict:
#                         stations_dict[station_id] = {
#                             "station_id": station_id,
#                             "station_name": station_name
#                         }
#                     if mapping_id:
#                         mapping_ids.append(mapping_id)

#                 vehicles_list = sorted(vehicles_dict.values(), key=lambda x: x["vehicle"])
#                 stations_list = sorted(stations_dict.values(), key=lambda x: x["station_id"])

#                 # Step 2: Fetch components
#                 components = []
#                 if mapping_ids:
#                     cursor.execute("""
#                         SELECT DISTINCT
#                             smc.component AS component_id,
#                             cm.name AS component_name
#                         FROM station_mapping_component smc
#                         INNER JOIN component_mst cm
#                             ON smc.component = cm.id
#                         WHERE smc.station_mapping_id = ANY(%s)
#                     """, [mapping_ids])

#                     comp_rows = cursor.fetchall()
#                     components = [
#                         {"component_id": row[0], "name": row[1] or f"Component {row[0]}"}
#                         for row in comp_rows
#                     ]

#                 return JsonResponse({
#                     "vehicles": vehicles_list,
#                     "stations": stations_list,
#                     "components": components
#                 }, safe=False)

#         except Exception as e:
#             return ApiResponse.exception_error('false',str(e))


# Update Main Assembly Standard Operating Procedure
# class MainAssemblySOPUpdateAPI(APIView):
#     parser_classes = [MultiPartParser, FormParser]

#     def post(self, request):
#         try:
#             payload_str = request.data.get('payload')
#             if not payload_str:
#                 return JsonResponse({"status": "False", "message": "Missing 'payload'"}, status=400)

#             if isinstance(payload_str, list):
#                 payload_str = payload_str[0]

#             try:
#                 data = json.loads(payload_str)
#             except json.JSONDecodeError:
#                 return JsonResponse({"status": "False", "message": "Invalid JSON in 'payload'"}, status=400)

#             required_fields = ["plant", "main_assembly", "station", "vehicle", "components", "main_assembly_stages"]
#             for field in required_fields:
#                 if field not in data:
#                     return JsonResponse({
#                         "status": "False",
#                         "message": f"Missing required field: {field}"
#                     }, status=400)
#             try:
#                 plant = int(data["plant"])
#                 main_assembly = int(data["main_assembly"])
#                 station = int(data["station"])
#                 vehicle = int(data["vehicle"])
#                 component = int(data["components"])

#             except (ValueError, TypeError):
#                 return JsonResponse({
#                     "status": "False",
#                     "message": "plant, main_assembly, station, vehicle, components must be integers"
#                 }, status=400)

#             stages_data = data.get("main_assembly_stages", [])
#             if not isinstance(stages_data, list) or len(stages_data) == 0:
#                 return JsonResponse({
#                     "status": "False",
#                     "message": "main_assembly_stages must be a non-empty list"
#                 }, status=400)

#             now = timezone.now()
#             today = datetime.now().strftime("%d%m%Y")

#             with transaction.atomic():
#                 with connection.cursor() as cursor:
#                     cursor.execute("""
#                         SELECT id FROM main_assembly_sop_main
#                         WHERE plant=%s AND main_assembly=%s AND station=%s
#                         AND vehicle=%s AND component=%s
#                     """, [plant, main_assembly, station, vehicle, component])

#                     row = cursor.fetchone()
#                     if not row:
#                         return JsonResponse({
#                             "status": "False",
#                             "message": "main_assembly sop instruction is not available"
#                         }, status=400)
#                     sop_main_id = row[0]

#                     cursor.execute("DELETE FROM main_assembly_sop_files WHERE sop_main_id=%s", [sop_main_id])
#                     cursor.execute("DELETE FROM main_assembly_sop_stages WHERE sop_main_id=%s", [sop_main_id])

#                     file_inserts = []

#                     for idx, stage in enumerate(stages_data):
#                         try:
#                             stage_id = int(stage.get("stage_id"))
#                         except (ValueError, TypeError):
#                             continue

#                         stage_description = str(stage.get("stage_description", "")).strip()
#                         is_active = bool(stage.get("is_active", True))

#                         cursor.execute("""
#                             INSERT INTO main_assembly_sop_stages (
#                                 sop_main_id, stage_id, stage_description, is_active, created_at, updated_at
#                             ) VALUES (%s, %s, %s, %s, %s, %s)
#                             RETURNING id
#                         """, [sop_main_id, stage_id, stage_description, is_active, now, now])

#                         sop_stage_id = cursor.fetchone()[0]

#                         # --- MEDIA FILES ---
#                         media_files = request.FILES.getlist(f'stages[{idx}].media')

#                         def get_folder_name(uploaded_file):
#                             content_type = uploaded_file.content_type
#                             filename = uploaded_file.name.lower()

#                             if content_type.startswith('image/') or filename.endswith(('.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp')):
#                                 return 'images'
#                             elif content_type.startswith('video/') or filename.endswith(('.mp4', '.avi', '.mov', '.mkv', '.wmv')):
#                                 return 'videos'
#                             else:
#                                 return 'media'

#                         for uploaded_file in media_files:
#                             folder_name = get_folder_name(uploaded_file)

#                             # Assign Folder Path
#                             main_assembly_folder = "main_assembly"
#                             component_folder = f"component_{component}"
#                             sop_folder = f"sop_{sop_main_id}"
#                             stage_folder = f"stage_{sop_stage_id}"

#                             upload_dir = os.path.join(settings.MEDIA_ROOT, folder_name, today, main_assembly_folder,component_folder,sop_folder,stage_folder)
#                             os.makedirs(upload_dir, exist_ok=True)

#                             file_path_on_disk = os.path.join(upload_dir, uploaded_file.name)
#                             with open(file_path_on_disk, 'wb+') as f:
#                                 for chunk in uploaded_file.chunks():
#                                     f.write(chunk)

#                             relative_path = os.path.join(folder_name, today, main_assembly_folder,component_folder,sop_folder,stage_folder,uploaded_file.name)
#                             actual_size = os.path.getsize(file_path_on_disk)
#                             file_inserts.append((
#                                 sop_main_id,
#                                 sop_stage_id,
#                                 relative_path,
#                                 uploaded_file.content_type,
#                                 uploaded_file.name,
#                                 actual_size,
#                                 is_active,
#                                 True  # is_media = True for images/videos
#                             ))

#                         # --- DOCUMENT FILES ---
#                         doc_files = request.FILES.getlist(f'stages[{idx}].documents')
#                         for uploaded_file in doc_files:

#                             # Assign Folder Path
#                             folder_name = 'documents'
#                             main_assembly_folder = "main_assembly"
#                             component_folder = f"component_{component}"
#                             sop_folder = f"sop_{sop_main_id}"
#                             stage_folder = f"stage_{sop_stage_id}"

#                             upload_dir = os.path.join(settings.MEDIA_ROOT, folder_name, today, main_assembly_folder,component_folder,sop_folder,stage_folder)
#                             os.makedirs(upload_dir, exist_ok=True)

#                             file_path_on_disk = os.path.join(upload_dir, uploaded_file.name)
#                             with open(file_path_on_disk, 'wb+') as f:
#                                 for chunk in uploaded_file.chunks():
#                                     f.write(chunk)

#                             relative_path = os.path.join(folder_name, today, main_assembly_folder,component_folder,sop_folder,stage_folder,uploaded_file.name)
#                             file_inserts.append((
#                                 sop_main_id,
#                                 sop_stage_id,
#                                 relative_path,
#                                 uploaded_file.content_type,
#                                 uploaded_file.name,
#                                 uploaded_file.size,
#                                 is_active,
#                                 False  # is_media = False for documents
#                             ))
#                     if file_inserts:
#                         file_sql = """
#                             INSERT INTO public.main_assembly_sop_files
#                             (sop_main_id, stage_id, file_path,filetype,file_name, file_size, is_active, is_media)
#                             VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
#                         """
#                         with connection.cursor() as file_cursor:
#                             file_cursor.executemany(file_sql, file_inserts)

#             return JsonResponse({
#                 "status": "True",
#                 "message": "SOP updated successfully",
#                 "sop_main_id": sop_main_id
#             }, status=201)

#         except json.JSONDecodeError:
#             return JsonResponse({"status": "False", "message": "Invalid JSON in 'payload'"}, status=400)
#         except Exception as e:
#             return ApiResponse.exception_error('false',str(e))


# Update Sub Assembly Standard Operating Procedure
# class SubAssemblySOPUpdateAPI(APIView):
#     parser_classes = [MultiPartParser, FormParser]

#     def post(self, request):
#         try:
#             payload_str = request.data.get('payload')
#             if not payload_str:
#                 return JsonResponse({"status": "False", "message": "Missing 'payload'"}, status=400)

#             if isinstance(payload_str, list):
#                 payload_str = payload_str[0]

#             try:
#                 data = json.loads(payload_str)
#             except json.JSONDecodeError:
#                 return JsonResponse({"status": "False", "message": "Invalid JSON in 'payload'"}, status=400)

#             required_fields = ['plant','station','sub_assembly', 'sub_assembly_station', 'vehicle', 'components']
#             for field in required_fields:
#                 if field not in data:
#                     return JsonResponse({
#                         "status": "False",
#                         "message": f"Missing required field: {field}"
#                     }, status=400)
#             try:
#                 plant = int(data['plant'])
#                 station = int(data['station'])
#                 sub_assembly = int(data['sub_assembly'])
#                 sub_assembly_station = int(data['sub_assembly_station'])
#                 vehicle = int(data['vehicle'])
#                 component = int(data['components'])

#             except (ValueError, TypeError):
#                 return JsonResponse({
#                     "status": "False",
#                     "message": "plant, sub_assembly,sub_assembly_station,station, vehicle, components must be integers"
#                 }, status=400)

#             stages_data = data.get("sub_assembly_stages", [])
#             if not isinstance(stages_data, list) or len(stages_data) == 0:
#                 return JsonResponse({
#                     "status": "False",
#                     "message": "sub_assembly_stages must be a non-empty list"
#                 }, status=400)

#             now = timezone.now()
#             today = datetime.now().strftime("%d%m%Y")

#             with transaction.atomic():
#                 with connection.cursor() as cursor:
#                     cursor.execute("""
#                         SELECT id FROM sub_assembly_sop_main
#                         WHERE plant=%s AND sub_assembly=%s AND sub_assembly_station=%s AND station=%s
#                         AND vehicle=%s AND component=%s
#                     """, [plant, sub_assembly,sub_assembly_station,station, vehicle, component])

#                     row = cursor.fetchone()
#                     if not row:
#                         return JsonResponse({
#                             "status": "False",
#                             "message": "Sub_assembly sop instruction is not available"
#                         }, status=400)
#                     sop_sub_id = row[0]

#                     cursor.execute("DELETE FROM sub_assembly_sop_files WHERE sop_sub_id=%s", [sop_sub_id])
#                     cursor.execute("DELETE FROM sub_assembly_sop_stages WHERE sop_sub_id=%s", [sop_sub_id])

#                     file_inserts = []

#                     for idx, stage in enumerate(stages_data):
#                         try:
#                             stage_id = int(stage.get("stage_id"))
#                         except (ValueError, TypeError):
#                             continue

#                         stage_description = str(stage.get("stage_description", "")).strip()
#                         is_active = bool(stage.get("is_active", True))

#                         cursor.execute("""
#                             INSERT INTO sub_assembly_sop_stages (
#                                 sop_sub_id, stage_id, stage_description, is_active, created_at, updated_at
#                             ) VALUES (%s, %s, %s, %s, %s, %s)
#                             RETURNING id
#                         """, [sop_sub_id, stage_id, stage_description, is_active, now, now])

#                         sop_stage_id = cursor.fetchone()[0]

#                         # --- MEDIA FILES ---
#                         media_files = request.FILES.getlist(f'stages[{idx}].media')
#                         for uploaded_file in media_files:
#                             if uploaded_file.content_type.startswith('image/'):
#                                 folder_name = 'images'
#                             elif uploaded_file.content_type.startswith('video/'):
#                                 folder_name = 'videos'
#                             else:
#                                 folder_name = 'media'

#                             # Assign Folder Path
#                             sub_assembly_folder = "sub_assembly"
#                             component_folder = f"component_{component}"
#                             sop_folder = f"sop_{sop_sub_id}"
#                             stage_folder = f"stage_{sop_stage_id}"

#                             upload_dir = os.path.join(settings.MEDIA_ROOT, folder_name, today, sub_assembly_folder,component_folder,sop_folder,stage_folder)
#                             os.makedirs(upload_dir, exist_ok=True)

#                             file_path_on_disk = os.path.join(upload_dir, uploaded_file.name)
#                             with open(file_path_on_disk, 'wb+') as f:
#                                 for chunk in uploaded_file.chunks():
#                                     f.write(chunk)

#                             relative_path = os.path.join(folder_name, today, sub_assembly_folder,component_folder,sop_folder,stage_folder,uploaded_file.name)
#                             file_inserts.append((
#                                 sop_sub_id,
#                                 sop_stage_id,
#                                 relative_path,
#                                 uploaded_file.content_type,
#                                 uploaded_file.name,
#                                 uploaded_file.size,
#                                 is_active,
#                                 True  # is_media = True for images/videos
#                             ))

#                         # --- DOCUMENT FILES ---
#                         doc_files = request.FILES.getlist(f'stages[{idx}].documents')
#                         for uploaded_file in doc_files:

#                             # Assign Folder Path
#                             folder_name = 'documents'
#                             sub_assembly_folder = "sub_assembly"
#                             component_folder = f"component_{component}"
#                             sop_folder = f"sop_{sop_sub_id}"
#                             stage_folder = f"stage_{sop_stage_id}"

#                             upload_dir = os.path.join(settings.MEDIA_ROOT, folder_name, today, sub_assembly_folder,component_folder,sop_folder,stage_folder)
#                             os.makedirs(upload_dir, exist_ok=True)

#                             file_path_on_disk = os.path.join(upload_dir, uploaded_file.name)
#                             with open(file_path_on_disk, 'wb+') as f:
#                                 for chunk in uploaded_file.chunks():
#                                     f.write(chunk)

#                             relative_path = os.path.join(folder_name, today, sub_assembly_folder,component_folder,sop_folder,stage_folder,uploaded_file.name)
#                             file_inserts.append((
#                                 sop_sub_id,
#                                 sop_stage_id,
#                                 relative_path,
#                                 uploaded_file.content_type,
#                                 uploaded_file.name,
#                                 uploaded_file.size,
#                                 is_active,
#                                 False  # is_media = False for documents
#                             ))
#                     if file_inserts:
#                         file_sql = """
#                             INSERT INTO public.sub_assembly_sop_files
#                             (sop_sub_id, stage_id, file_path,filetype,file_name, file_size, is_active, is_media)
#                             VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
#                         """
#                         with connection.cursor() as file_cursor:
#                             file_cursor.executemany(file_sql, file_inserts)

#             return JsonResponse({
#                 "status": "True",
#                 "message": "Sub SOP updated successfully",
#                 "sop_sub_id": sop_sub_id
#             }, status=201)

#         except json.JSONDecodeError:
#             return JsonResponse({"status": "False", "message": "Invalid JSON in 'payload'"}, status=400)
#         except Exception as e:
#             return ApiResponse.exception_error('false',str(e))
