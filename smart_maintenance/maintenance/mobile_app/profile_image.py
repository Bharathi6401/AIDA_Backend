from rest_framework.views import APIView
from django.http import FileResponse, JsonResponse, Http404
from django.conf import settings
import os
import logging
from maintenance.utils.get_profile_img_utils import *

logger = logging.getLogger(__name__)


class ProfileImageGetApi(APIView):
    def get(self, request):
        try:
            user_id = request.META.get("HTTP_X_USER_ID")

            if not user_id:
                return JsonResponse({"error": "Missing user information"}, status=400)

            row = get_user_profile_image_getapi(user_id)

            if not row:
                return JsonResponse({"error": "Profile image not found"}, status=404)

            file_path, file_name, file_type = row
            full_path = os.path.join(settings.MEDIA_ROOT, file_path)

            if not os.path.exists(full_path):
                raise Http404("File does not exist")

            content_type = file_type or "application/octet-stream"

            # Use 'with' to ensure the file is properly closed after reading
            response = FileResponse(open(full_path, "rb"), content_type=content_type)

            safe_filename = file_name.replace('"', "")
            response["Content-Disposition"] = f'inline; filename="{safe_filename}"'
            response["X-Filename"] = safe_filename
            response["Access-Control-Expose-Headers"] = "Content-Disposition, X-Filename"

            return response

        except Exception as e:
            logger.error(f"Error retrieving file: {str(e)}", exc_info=True)
            return JsonResponse({"error": str(e)}, status=500)