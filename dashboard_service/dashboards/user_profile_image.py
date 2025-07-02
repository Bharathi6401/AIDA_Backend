from rest_framework.views import APIView
from rest_framework.parsers import MultiPartParser, FormParser
from django.http import JsonResponse, Http404, FileResponse
from django.utils import timezone
from django.conf import settings
from django.db import connection
import os
import logging

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.DEBUG)


class UserProfileImage(APIView):
    def post(self, request):
        try:
            user_id = request.data.get("user_id")

            if not user_id:
                return JsonResponse({"error": "Missing user_id"}, status=400)

            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT file_path, file_name, file_type 
                    FROM user_image_manager 
                    WHERE user_id = %s AND isactive = TRUE
                    """,
                    [user_id],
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
            response["Content-Disposition"] = f'inline; filename="{safe_filename}"'

            response["X-Filename"] = safe_filename
            response["Access-Control-Expose-Headers"] = (
                "Content-Disposition, X-Filename"
            )

            return response

        except Exception as e:
            logger.error(f"Error retrieving file: {str(e)}")
            return JsonResponse({"error": str(e)}, status=500)

        # try:
        #     with connection.cursor() as cursor:
        #         cursor.execute(
        #             """
        #             SELECT id, file_path
        #             FROM user_image_manager
        #             WHERE user_id = %s AND isactive = TRUE
        #             ORDER BY uploaded_at DESC
        #             LIMIT 1
        #             """,
        #             [user_id],
        #         )
        #         row = cursor.fetchone()

        #     if not row:
        #         return JsonResponse(
        #             {"message": "No active profile image found"}, status=404
        #         )

        #     return JsonResponse({"id": row[0], "file_path": row[1]}, status=200)

        # except Exception as e:
        #     return JsonResponse({"error": str(e)}, status=500)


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
            
            max_size = 1 * 1024 * 1024  
            if image_file.size > max_size:
                return JsonResponse(
                    {"error": "File size too large. Contact admin."}, status=400
                )

            with connection.cursor() as cursor:
                cursor.execute(
                    "UPDATE user_image_manager SET isactive = FALSE WHERE user_id = %s",
                    [user_id],
                )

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

            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO user_image_manager (user_id, file_name, file_path, file_size, file_type)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    [
                        user_id,
                        filename,
                        public_path,
                        image_file.size,
                        image_file.content_type,
                    ],
                )

            return JsonResponse(
                {"message": "Profile image uploaded successfully."}, status=201
            )

        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)
