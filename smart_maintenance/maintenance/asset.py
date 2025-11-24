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
from smart_maintenance.response import *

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
            return ApiResponse.success('True','type_2',data)
        except Exception as e:
           return ApiResponse.exception_error('false',str(e))

class FilePathView(APIView):
    def post(self, request):
        try:
            asset_id = request.data.get("asset_id")
            if not asset_id:
                return ApiResponse.validation_error('False', 'Missing asset_id' )
                
            row = get_file_by_asset_id(asset_id)
            if not row:
                return ApiResponse.not_found_error('False', 'File not found')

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
            return ApiResponse.exception_error('false',str(e))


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
            print(id,'-------j-----------')
            
            logger_user_id = request.META.get("HTTP_X_USER_ID")
            logger_user = request.META.get("HTTP_X_USERNAME", "System")
            
            user_display_name = logger_user
            if logger_user_id:
                user_info = get_user_info_with_type(logger_user_id)
                if user_info:
                    user_display_name = f"{user_info['username']}({user_info['user_type_name']})"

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
                "status": data.get("status", "true").lower() == "true",
                "department": data.get("department"),
                "area_id": self.parse_int_field(data.get("area_id")),
                "asset_category_id": self.parse_int_field(data.get("asset_category_id")),
            }

            pdf_file = request.FILES.get("pdf_file")
            department_id = self.parse_int_field(data.get("department"))

            # Check if PDF is required based on department
            is_pdf_required = department_id == 1

            if pdf_file and pdf_file.size > settings.MAX_MANUAL_SIZE:
                return ApiResponse.validation_error('False', 'File is too large, contact admin.')

            logger.info(request.user.id)

            # Validate PDF requirement based on department
            if is_pdf_required and not pdf_file:
                return ApiResponse.validation_error('False', 'PDF file is required for this department.')

            if id:
                update_model_master(
                    parsed_data,
                    id,
                    logger_user=user_display_name,
                    logger_user_id=logger_user_id,
                )
                
                # Only deactivate old files and process new file if department requires PDF
                if is_pdf_required:
                    deactivate_old_files(id)
                    asset_db_id = id
                    
                    # Log document update specifically
                    if pdf_file and logger_user_id:
                        with connection.cursor() as cursor:
                            activity = f'{user_display_name} updated document for machine {parsed_data["machine_name"]}: {pdf_file.name}'
                            cursor.execute("""
                                INSERT INTO user_activity_log (user_id, activity, updated_at)
                                VALUES (%s, %s, NOW())
                            """, [logger_user_id, activity])
                    
                    # Process the PDF file
                    if pdf_file:
                        file_info = self.save_file(
                            pdf_file, asset_db_id, parsed_data["machine_name"]
                        )
                        version = get_max_version_for_asset(asset_db_id) + 1
                        insert_file_record(asset_db_id, file_info, version)
                else:
                    # For non-PDF departments, still update but don't process files
                    asset_db_id = id
                    
            else:
                asset_db_id = insert_model_master(
                    parsed_data, logger_user=user_display_name, logger_user_id=logger_user_id
                )
                
                # Only process PDF file if department requires it
                if is_pdf_required:
                    # Log new document upload specifically
                    if pdf_file and logger_user_id:
                        with connection.cursor() as cursor:
                            activity = f'{user_display_name} uploaded new document for machine {parsed_data["machine_name"]}: {pdf_file.name}'
                            cursor.execute("""
                                INSERT INTO user_activity_log (user_id, activity, updated_at)
                                VALUES (%s, %s, NOW())
                            """, [logger_user_id, activity])

                    # Process the PDF file
                    if pdf_file:
                        file_info = self.save_file(
                            pdf_file, asset_db_id, parsed_data["machine_name"]
                        )
                        version = get_max_version_for_asset(asset_db_id) + 1
                        insert_file_record(asset_db_id, file_info, version)

            response_data = {
                "status": "success",
                "message": (
                    "Model updated successfully."
                    if id
                    else "Model created successfully."
                ),
            }
            return ApiResponse.success('True','type_2',response_data)

        except Exception as e:
            logger.exception("Error in ModelMasterUploadView")
            return ApiResponse.exception_error('false',str(e))




class MachineDetailView(APIView):
    def get(self, request):
        machine_id = request.GET.get("machine_id")
        if not machine_id:
            return ApiResponse.validation_error('False','Machine id is required.')
           

        # ---- Get machine data from model_master ----
        with connection.cursor() as cursor:
            cursor.execute("SELECT * FROM model_master WHERE id = %s", [machine_id])
            machine_row = cursor.fetchone()
            machine_desc = cursor.description

        if not machine_row:
            return ApiResponse.not_found_error('False', 'Machine not found')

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

        return ApiResponse.success('True','type_2',response)
    
    def post(self, request):
        machine_id = request.data.get("machine_id")
        if not machine_id:
            return ApiResponse.validation_error('False', 'Machine id is required.')

        # ---- Get machine data from model_master ----
        with connection.cursor() as cursor:
            cursor.execute("SELECT * FROM model_master WHERE id = %s", [machine_id])
            machine_row = cursor.fetchone()
            machine_desc = cursor.description

        if not machine_row:
            return ApiResponse.not_found_error('False', 'Machine not found')

        machine_data = {
            machine_desc[i][0]: machine_row[i] for i in range(len(machine_desc))
        }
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
            # "filename": file_data.get("file_name"),
            # "pdf_file_path": (
            #     f"{machine_id}/{file_data.get('file_name')}" if file_data else None
            # ),
            "line_name": line_name,
            "plant_name": plant_name,
            # "isEditing": False,
            # "isPdf": (
                # file_data.get("file_name", "").lower().endswith(".pdf")
                # if file_data
                # else False
            # ),
        }

        return ApiResponse.success('True', 'type_2', response)
