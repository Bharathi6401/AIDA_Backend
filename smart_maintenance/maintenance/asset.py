from django.http import JsonResponse, FileResponse, Http404
from rest_framework.views import APIView
from rest_framework.parsers import MultiPartParser, FormParser
from django.utils import timezone
from django.conf import settings
from datetime import datetime
import logging
import os
from maintenance.utils.asset_utils import *
from django.db import connection


logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.DEBUG)


# class ModelMasterView(APIView):
#     def get(self, request):
#         data = get_model_master_data()
#         return JsonResponse(data, safe=False)


class ModelMasterView(APIView):
    def get(self, request):
        try:
            data = get_model_master_data()
            return JsonResponse(data, safe=False)
        except Exception as e:
           
            print("Error:", str(e))
            return JsonResponse({"error": "Failed to fetch data"}, status=500)


class FilePathView(APIView):
    def post(self, request):
        try:
            asset_id = request.data.get("asset_id")
            if not asset_id:
                return JsonResponse({"error": "Missing asset_id"}, status=400)

            row = get_file_by_asset_id(asset_id)
            if not row:
                return JsonResponse({"error": "File not found"}, status=404)

            file_path, file_name, file_type = row
            full_path = os.path.join(settings.MEDIA_ROOT, file_path)

            if not os.path.exists(full_path):
                raise Http404("File not found")

            file = open(full_path, "rb")
            response = FileResponse(
                file, content_type=file_type or "application/octet-stream"
            )
            safe_filename = file_name.replace('"', "")
            response["Content-Disposition"] = f'attachment; filename="{safe_filename}"'
            response["X-Filename"] = safe_filename
            response["Access-Control-Expose-Headers"] = (
                "Content-Disposition, X-Filename"
            )
            return response

        except Exception as e:
            logger.error(f"Error retrieving file: {str(e)}")
            return JsonResponse({"error": str(e)}, status=500)


class ModelMasterUploadView(APIView):
    parser_classes = [MultiPartParser, FormParser]

    def save_file(self, file, asset_id, name):
        if not file:
            return None
        date_folder = timezone.now().strftime("%d%m%Y")
        upload_dir = os.path.join(settings.MEDIA_ROOT, date_folder, str(asset_id), name)
        os.makedirs(upload_dir, exist_ok=True)
        filename = file.name
        file_path = os.path.join(upload_dir, filename)

        with open(file_path, "wb+") as destination:
            for chunk in file.chunks():
                destination.write(chunk)

        return {
            "filename": file.name,
            "filetype": file.content_type,
            "filepath": f"{date_folder}/{str(asset_id)}/{name}/{filename}",
            "file_size": file.size,
        }

    def parse_date(self, date_str):
        return datetime.strptime(date_str, "%Y-%m-%d").date() if date_str else None

    def parse_int_field(self, value):
        """Helper function to convert empty strings to None for integer fields"""
        if value == "" or value is None:
            return None
        try:
            return int(value)
        except (ValueError, TypeError):
            return None

    def post(self, request):
        try:
            data = request.data
            id = data.get("id")

            parsed_data = {
                "model_id": str(data.get("model_id")),
                "machine_name": data.get("machine_name"),
                "oem": data.get("oem"),
                "oem_contact": data.get("oem_contact"),
                "amc_start_date": self.parse_date(data.get("amc_start_date")),
                "amc_end_date": self.parse_date(data.get("amc_end_date")),
                "renewal_date": self.parse_date(data.get("renewal_date")),
                "oem_visit_date": self.parse_date(data.get("oem_visit_date")),
                "warranty_renewal_date": self.parse_date(
                    data.get("warranty_renewal_date")
                ),
                "model_plant": self.parse_int_field(data.get("model_plant")),
                "model_line": self.parse_int_field(data.get("model_line")),
                # "location": data.get("location"),
                "status": data.get("status", "true").lower() == "true",
                "department": data.get("department"),
                "area_id": self.parse_int_field(
                    data.get("area_id")
                ),  # Fixed: Handle empty string,
                "asset_category_id": self.parse_int_field(
                    data.get("asset_category_id")
                ),
            }

            pdf_file = request.FILES.get("pdf_file")

            if pdf_file and pdf_file.size > settings.MAX_MANUAL_SIZE:
                return JsonResponse(
                    {"message": "File is too large, contact admin."}, status=400
                )

            logger.info(request.user.id)

            logger_user_id = request.META.get("HTTP_X_USER_ID")
            logger_user = request.META.get("HTTP_X_USERNAME", "System")

            if id:
                if not pdf_file:
                    return JsonResponse(
                        {
                            "status": "error",
                            "message": "PDF file is required for update.",
                        },
                        status=400,
                    )
                update_model_master(
                    parsed_data,
                    id,
                    logger_user=logger_user,
                    logger_user_id=logger_user_id,
                )
                deactivate_old_files(id)
                asset_db_id = id
            else:
                asset_db_id = insert_model_master(
                    parsed_data, logger_user=logger_user, logger_user_id=logger_user_id
                )

            if pdf_file:
                file_info = self.save_file(
                    pdf_file, asset_db_id, parsed_data["machine_name"]
                )
                version = get_max_version_for_asset(asset_db_id) + 1
                insert_file_record(asset_db_id, file_info, version)

            return JsonResponse(
                {
                    "status": "success",
                    "message": (
                        "Model updated successfully."
                        if id
                        else "Model created successfully."
                    ),
                }
            )

        except Exception as e:
            logger.exception("Error in ModelMasterUploadView")
            return JsonResponse({"status": "error", "message": str(e)}, status=400)


class MachineDetailView(APIView):
    def get(self, request):
        machine_id = request.GET.get("machine_id")
        if not machine_id:
            return JsonResponse({"error": "Machine id is required"}, status=400)

        # ---- Get machine data from model_master ----
        with connection.cursor() as cursor:
            cursor.execute("SELECT * FROM model_master WHERE id = %s", [machine_id])
            machine_row = cursor.fetchone()
            machine_desc = cursor.description

        if not machine_row:
            return JsonResponse({"error": "Machine not found"}, status=404)

        machine_data = {
            machine_desc[i][0]: machine_row[i] for i in range(len(machine_desc))
        }

        # ---- Get File Data from file_manager ----
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT file_name, file_type, version, isactive, id, asset_id
                FROM file_manager 
                WHERE asset_id = %s
                ORDER BY version DESC LIMIT 1
                """,
                [machine_id],
            )
            file_row = cursor.fetchone()
            file_desc = cursor.description if file_row else []

        file_data = (
            {file_desc[i][0]: file_row[i] for i in range(len(file_desc))}
            if file_row
            else {}
        )

        # ---- Get Line Name ----
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT line_name FROM line_mst WHERE line_id = %s",
                [machine_data.get("model_line")],
            )
            line_row = cursor.fetchone()
        line_name = line_row[0] if line_row else None

        # ---- Get Plant Name ----
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT plant_name FROM plant_mst WHERE plant_id = %s",
                [machine_data.get("model_plant")],
            )
            plant_row = cursor.fetchone()
        plant_name = plant_row[0] if plant_row else None

        # ---- Build Final Response ----
        response = {
            **machine_data,
            "filename": file_data.get("file_name"),
            "pdf_file_path": (
                f"{machine_id}/{file_data.get('file_name')}" if file_data else None
            ),
            "line_name": line_name,
            "plant_name": plant_name,
            "isEditing": False,
            "isPdf": (
                file_data.get("file_name", "").lower().endswith(".pdf")
                if file_data
                else False
            ),
        }

        return JsonResponse(response, safe=False, status=200)
