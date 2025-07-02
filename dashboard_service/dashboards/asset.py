from django.http import JsonResponse, FileResponse, Http404
from rest_framework.views import APIView
from django.db import connection
from rest_framework.parsers import MultiPartParser, FormParser
from django.http import HttpResponse, JsonResponse, Http404
from datetime import datetime
import os
from django.conf import settings
from django.utils import timezone
import logging


logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.DEBUG)


class ModelMasterView(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT 
                    mm.*, 
                    fm.file_name AS pdf_file_name,
                    fm.file_path AS pdf_file_path
                FROM model_master mm
                LEFT JOIN file_manager fm ON mm.id = fm.asset_id
                where fm.isactive = TRUE
            """
            )
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()

        data = [{col: val for col, val in zip(columns, row)} for row in rows]
        return JsonResponse(data, safe=False)


class FilePathView(APIView):
    def post(self, request):
        try:
            asset_id = request.data.get("asset_id")
            if not asset_id:
                return JsonResponse({"error": "Missing asset_id"}, status=400)

            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT file_path, file_name, file_type
                    FROM file_manager
                    WHERE asset_id = %s AND isactive = TRUE
                    """,
                    [asset_id],
                )
                row = cursor.fetchone()

            if not row:
                return JsonResponse({"error": "File not found"}, status=404)

            file_path, file_name, file_type = row
            full_path = os.path.join(settings.MEDIA_ROOT, file_path)

            if not os.path.exists(full_path):
                raise Http404("File not found")

            content_type = file_type if file_type else "application/octet-stream"

            file = open(full_path, "rb")
            response = FileResponse(file, content_type=content_type)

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
        logger.info("Upload directory: %s", upload_dir)

        filename = file.name
        file_path = os.path.join(upload_dir, filename)

        with open(file_path, "wb+") as destination:
            for chunk in file.chunks():
                destination.write(chunk)

        public_path = f"{date_folder}/{str(asset_id)}/{name}/{filename}"

        return {
            "filename": file.name,
            "filetype": file.content_type,
            "filepath": public_path,
            "file_size": file.size,
        }

    def parse_date(self, date_str):
        return datetime.strptime(date_str, "%Y-%m-%d").date() if date_str else None

    def post(self, request):
        try:
            data = request.data
            id = data.get("id")
            model_id = str(data.get("model_id"))
            machine_name = data.get("machine_name")
            oem = data.get("oem")
            oem_contact = data.get("oem_contact")
            amc_start_date = self.parse_date(data.get("amc_start_date"))
            amc_end_date = self.parse_date(data.get("amc_end_date"))
            renewal_date = self.parse_date(data.get("renewal_date"))
            oem_visit_date = self.parse_date(data.get("oem_visit_date"))
            warranty_renewal_date = self.parse_date(data.get("warranty_renewal_date"))
            model_plant = data.get("model_plant")
            model_line = data.get("model_line")
            location = data.get("location")
            status = data.get("status", "true").lower() == "true"
            pdf_file = request.FILES.get("pdf_file")
            logger.info(request.FILES)

            if id:
                if not pdf_file:
                    return JsonResponse(
                        {
                            "status": "error",
                            "message": "PDF file is required for update.",
                        },
                        status=400,
                    )

            with connection.cursor() as cursor:
                if id:
                    logger.info(id)
                    cursor.execute(
                        """
                        UPDATE model_master SET
                            oem = %s, oem_contact = %s,
                            amc_start_date = %s, amc_end_date = %s, renewal_date = %s,
                            oem_visit_date = %s, warranty_renewal_date = %s,
                            model_plant = %s, model_line = %s,
                            location = %s, status = %s
                        WHERE id = %s
                        """,
                        [
                            oem,
                            oem_contact,
                            amc_start_date,
                            amc_end_date,
                            renewal_date,
                            oem_visit_date,
                            warranty_renewal_date,
                            model_plant,
                            model_line,
                            location,
                            status,
                            id,
                        ],
                    )
                    asset_db_id = id
                    cursor.execute(
                        "UPDATE file_manager SET isactive = FALSE WHERE asset_id = %s",
                        [asset_db_id],
                    )

                else:
                    cursor.execute(
                        """
                        INSERT INTO model_master (
                            model_id, machine_name, oem, oem_contact,
                            amc_start_date, amc_end_date, renewal_date,
                            oem_visit_date, warranty_renewal_date,
                            model_plant, model_line,
                            location, status
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        RETURNING id
                        """,
                        [
                            model_id,
                            machine_name,
                            oem,
                            oem_contact,
                            amc_start_date,
                            amc_end_date,
                            renewal_date,
                            oem_visit_date,
                            warranty_renewal_date,
                            model_plant,
                            model_line,
                            location,
                            status,
                        ],
                    )
                    asset_db_id = cursor.fetchone()[0]

            if pdf_file:
                file_info = self.save_file(pdf_file, asset_db_id, machine_name)

                with connection.cursor() as cursor:
                    cursor.execute(
                        "SELECT COALESCE(MAX(version), 0) FROM file_manager WHERE asset_id = %s",
                        [asset_db_id],
                    )
                    current_max_version = cursor.fetchone()[0]
                    new_version = current_max_version + 1

                    cursor.execute(
                        """
            INSERT INTO file_manager (asset_id, file_name, file_type, file_path, file_size, version)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
                        [
                            asset_db_id,
                            file_info["filename"],
                            file_info["filetype"],
                            file_info["filepath"],
                            file_info["file_size"],
                            new_version,
                        ],
                    )

            # if pdf_file:
            #     file_info = self.save_file(pdf_file, asset_db_id, machine_name)
            #     with connection.cursor() as cursor:
            #         cursor.execute(
            #             """
            #             INSERT INTO file_manager (asset_id, file_name, file_type, file_path, file_size)
            #             VALUES (%s, %s, %s, %s, %s)
            #             """,
            #             [
            #                 asset_db_id,
            #                 file_info["filename"],
            #                 file_info["filetype"],
            #                 file_info["filepath"],
            #                 file_info["file_size"],
            #             ],
            #         )

            if id:
                return JsonResponse(
                    {"status": "success", "message": "Model updated successfully."}
                )
            else:
                return JsonResponse(
                    {"status": "success", "message": "Model created successfully."}
                )
        except Exception as e:
            logger.exception("Error in ModelMasterUploadView")
            return JsonResponse({"status": "error", "message": str(e)}, status=400)
