from django.http import JsonResponse, FileResponse, Http404
from rest_framework.views import APIView
from rest_framework.parsers import MultiPartParser, FormParser
from django.utils import timezone
from django.conf import settings
from datetime import datetime
import logging
import os
from maintenance.utils.asset_utils import *


logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.DEBUG)


class ModelMasterView(APIView):
    def get(self, request):
        data = get_model_master_data()
        return JsonResponse(data, safe=False)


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
            response = FileResponse(file, content_type=file_type or "application/octet-stream")
            safe_filename = file_name.replace('"', "")
            response["Content-Disposition"] = f'attachment; filename="{safe_filename}"'
            response["X-Filename"] = safe_filename
            response["Access-Control-Expose-Headers"] = "Content-Disposition, X-Filename"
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
                "warranty_renewal_date": self.parse_date(data.get("warranty_renewal_date")),
                "model_plant": data.get("model_plant"),
                "model_line": data.get("model_line"),
                "location": data.get("location"),
                "status": data.get("status", "true").lower() == "true",
                "department":data.get("department")
            }

            pdf_file = request.FILES.get("pdf_file")

            
            if pdf_file.size>settings.MAX_MANUAL_SIZE:
                return JsonResponse({"message": "File is too large, contact admin."}, status=400)
            
            logger.info(request.user.id)

            logger_user_id = request.META.get("HTTP_X_USER_ID") 
            logger_user = request.META.get("HTTP_X_USERNAME", "System")



            if id:
                if not pdf_file:
                    return JsonResponse({"status": "error", "message": "PDF file is required for update."}, status=400)
                update_model_master(parsed_data, id, logger_user=logger_user, logger_user_id=logger_user_id)
                deactivate_old_files(id)
                asset_db_id = id
            else:
                asset_db_id = insert_model_master(parsed_data , logger_user=logger_user, logger_user_id=logger_user_id)

            if pdf_file:
                file_info = self.save_file(pdf_file, asset_db_id, parsed_data["machine_name"])
                version =get_max_version_for_asset(asset_db_id) + 1
                insert_file_record(asset_db_id, file_info, version)

            return JsonResponse(
                {"status": "success", "message": "Model updated successfully." if id else "Model created successfully."}
            )

        except Exception as e:
            logger.exception("Error in ModelMasterUploadView")
            return JsonResponse({"status": "error", "message": str(e)}, status=400)
