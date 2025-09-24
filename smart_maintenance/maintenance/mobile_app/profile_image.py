from rest_framework.views import APIView
from rest_framework.parsers import MultiPartParser, FormParser
from django.http import JsonResponse, Http404, FileResponse
from django.utils import timezone
from django.conf import settings
import os
import logging
from maintenance.utils.get_profile_img_utils import *
from maintenance.mobile_app.utils.img_profile_utils import *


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
        
        
class UserProfileImageUploadView(APIView):
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        try:
            user_id = request.data.get("user_id")
            image_file = request.FILES.get("profile_image")

            if not user_id or not image_file:
                return JsonResponse(
                    {"error": "user_id and profile_image are required"}, status=400
                )

            max_size =  settings.MAX_IMAGE_SIZE
            if image_file.size > max_size:
                return JsonResponse(
                    {"error": "File size too large. Contact admin."}, status=400
                )

            deactivate_existing_images(user_id)

            today_folder = timezone.now().strftime("%d%m%Y")
            upload_path = os.path.join(
                settings.MEDIA_ROOT, "user_images", today_folder, str(user_id)
            )
            os.makedirs(upload_path, exist_ok=True)

            filename = image_file.name
            full_path = os.path.join(upload_path, filename)

            with open(full_path, "wb+") as destination:
                for chunk in image_file.chunks():
                    destination.write(chunk)

            public_path = f"user_images/{today_folder}/{user_id}/{filename}"

            insert_user_image(
                user_id=user_id,
                filename=filename,
                public_path=public_path,
                size=image_file.size,
                content_type=image_file.content_type,
            )

            username=request.META.get("HTTP_X_USERNAME","unknown")
            user_id=request.META.get("HTTP_X_USER_ID")
            log_msg=f"{username} updated profile"
            user_log_activity(user_id,log_msg)

            return JsonResponse(
                {"message": "Profile image uploaded successfully."}, status=201
            )

        except Exception as e:
            logger.error(f"Error uploading file: {str(e)}")
            return JsonResponse({"error": str(e)}, status=500)
