from django.http import JsonResponse, Http404, FileResponse
from rest_framework.views import APIView
from maintenance.utils.version_utils import *
from django.db import connection
from django.conf import settings
import os
import logging

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.DEBUG)


class MachinePDFVersionView(APIView):
    def get(self, request):
        try:
            data = get_machine_pdf_versions()
            return JsonResponse(data, safe=False, status=200)
        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)
        
class FileView(APIView):
    def post(self, request):
        try:
            pdf_id = request.data.get("pdf_id")
            if not pdf_id:
                return JsonResponse({"error": "Missing pdf_id"}, status=400)

            file_data = get_pdf_file_by_id(pdf_id)

            if not file_data:
                return JsonResponse({"error": "File not found"}, status=401)

            full_path = file_data["file_path"]

            if not os.path.exists(full_path):
                raise Http404("File not found")

            file = open(full_path, "rb")
            response = FileResponse(file, content_type=file_data["file_type"])

            safe_filename = file_data["file_name"].replace('"', "")
            response["Content-Disposition"] = f'attachment; filename="{safe_filename}"'
            response["X-Filename"] = safe_filename
            response["Access-Control-Expose-Headers"] = (
                "Content-Disposition, X-Filename"
            )
            return response

        except Exception as e:
            logger.error(f"Error retrieving file by ID: {str(e)}")
            return JsonResponse({"error": str(e)}, status=500)

