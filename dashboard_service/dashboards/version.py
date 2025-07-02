from django.http import JsonResponse, Http404, FileResponse
from rest_framework.views import APIView
from dashboards.version_utils import get_machine_pdf_versions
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

            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT file_path, file_name, file_type
                    FROM file_manager
                    WHERE id = %s
                    """,
                    [pdf_id],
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
            logger.error(f"Error retrieving file by ID: {str(e)}")
            return JsonResponse({"error": str(e)}, status=500)

