
from django.http import JsonResponse
from rest_framework.views import APIView
from django.db import connection
from rest_framework.parsers import MultiPartParser, FormParser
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
            cursor.execute("SELECT * FROM model_master;")
            columns = [c[0] for c in cursor.description]
            rows = cursor.fetchall()

        def clean(col, value):
            if col == "pdf_file":
                return None
            return value

        data = [
            {col: clean(col, val) for col, val in zip(columns, row)} for row in rows
        ]
        return JsonResponse(data, safe=False)


class ModelMasterUploadView(APIView):
    parser_classes = [MultiPartParser, FormParser]

    def save_file(self, file, asset_id):
        if not file:
            return None

        date_folder = timezone.now().strftime("%d%m%Y")
        upload_dir = os.path.join(settings.MEDIA_ROOT, date_folder, str(asset_id))
        os.makedirs(upload_dir, exist_ok=True)

        filename = file.name
        file_path = os.path.join(upload_dir, filename)

        with open(file_path, "wb+") as destination:
            for chunk in file.chunks():
                destination.write(chunk)

        relative_path = os.path.relpath(file_path, settings.MEDIA_ROOT)
        public_path = f"/media/{relative_path.replace(os.sep, '/')}"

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
            logger.info(id)
            model_id = str(data.get("model_id"))
            machine_name = data.get("machine_name")
            oem = data.get("oem")
            oem_contact = data.get("oem_contact")
            amc_start_date = self.parse_date(data.get("amc_start_date"))
            amc_end_date = self.parse_date(data.get("amc_end_date"))
            renewal_date = self.parse_date(data.get("renewal_date"))
            oem_visit_date = self.parse_date(data.get("oem_visit_date"))
            warranty_renewal_date = self.parse_date(data.get("warranty_renewal_date"))
            model_incharge = data.get("model_incharge")
            model_plant = data.get("model_plant")
            model_line = data.get("model_line")
            location = data.get("location")
            status = data.get("status", "true").lower() == "true"
            pdf_file = request.FILES.get("pdfFile")

            with connection.cursor() as cursor:
                if id:
                    logger.info(id)
                    cursor.execute(
                        """
                        UPDATE model_master SET
                            oem = %s, oem_contact = %s,
                            amc_start_date = %s, amc_end_date = %s, renewal_date = %s,
                            oem_visit_date = %s, warranty_renewal_date = %s,
                            model_incharge = %s, model_plant = %s, model_line = %s,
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
                            model_incharge,
                            model_plant,
                            model_line,
                            location,
                            status,
                            id,
                        ],
                    )
                    asset_db_id = id
                else:
                    logger.info('kkkkkkkkkkkkkkk')
                    cursor.execute(
                        """
                        INSERT INTO model_master (
                            model_id, machine_name, oem, oem_contact,
                            amc_start_date, amc_end_date, renewal_date,
                            oem_visit_date, warranty_renewal_date,
                            model_incharge, model_plant, model_line,
                            location, status
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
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
                            model_incharge,
                            model_plant,
                            model_line,
                            location,
                            status,
                        ],
                    )
                    asset_db_id = cursor.fetchone()[0]

            if pdf_file:
                file_info = self.save_file(pdf_file, asset_db_id)
                with connection.cursor() as cursor:
                    cursor.execute(
                        """
                        INSERT INTO file_manager (asset_id, file_name, file_type, file_path, file_size)
                        VALUES (%s, %s, %s, %s, %s)
                        """,
                        [
                            asset_db_id,
                            file_info["filename"],
                            file_info["filetype"],
                            file_info["filepath"],
                            file_info["file_size"],
                        ],
                    )

            if id:
                return JsonResponse({"status": "success", "message": "Model updated successfully."})
            else:
                return JsonResponse({"status": "success", "message": "Model created successfully."})
        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=400)
