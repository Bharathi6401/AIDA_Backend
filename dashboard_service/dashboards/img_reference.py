from rest_framework.views import APIView
from rest_framework.parsers import MultiPartParser, FormParser
from django.http import JsonResponse, FileResponse, Http404
from django.utils import timezone
from django.conf import settings
import os
from django.db import connection
from datetime import datetime
import logging
from .img_ref_utils import insert_image_filemanager, insert_image_reference



# logger = logging.getLogger(__name__)

# class ImageUploadView(APIView):
#     parser_classes = [MultiPartParser, FormParser]

#     def save_image(self, image_file):
#         if not image_file:
#             return None

#         date_folder = timezone.now().strftime("%d%m%Y")
#         upload_dir = os.path.join(settings.MEDIA_ROOT, 'images', date_folder)
#         os.makedirs(upload_dir, exist_ok=True)

#         filename = image_file.name
#         file_path = os.path.join(upload_dir, filename)

#         with open(file_path, "wb+") as destination:
#             for chunk in image_file.chunks():
#                 destination.write(chunk)

#         relative_path = f"images/{date_folder}/{filename}"
#         return {
#             "image_name": filename,
#             "file_path": relative_path,
#             "file_type": image_file.content_type,
#         }

#     def post(self, request):
#         try:
#             image_file = request.FILES.get("image_file")
#             isactive = request.data.get("isactive", "true").lower() == "true"

#             if not image_file:
#                 return JsonResponse({"error": "No image file provided"}, status=400)

#             image_info = self.save_image(image_file)
#             uploaded_at = timezone.now()
#             created_at = timezone.now()

#             with connection.cursor() as cursor:
#                 cursor.execute(
#                     """
#                     INSERT INTO img_filemanager (image_name, image_file_path, uploaded_at, filetype, isactive, created_at)
#                     VALUES (%s, %s, %s, %s, %s, %s)
#                     """,
#                     [
#                         image_info["image_name"],
#                         image_info["file_path"],
#                         uploaded_at,
#                         image_info["file_type"],
#                         isactive,
#                         created_at,
#                     ],
#                 )

#             return JsonResponse({"status": "success", "message": "Image uploaded successfully."})
#         except Exception as e:
#             logger.exception("Error uploading image")
#             return JsonResponse({"status": "error", "message": str(e)}, status=500)







class ImageView(APIView):
    def post(self, request):
        try:
            image_id = request.data.get("id") 

            if not image_id:
                return JsonResponse({"error": "Missing image ID"}, status=400)

            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT image_file_path, image_name, filetype 
                    FROM img_filemanager
                    WHERE id = %s AND isactive = TRUE
                    """,
                    [image_id],
                )
                row = cursor.fetchone()

            if not row:
                return JsonResponse({"error": "File not found in database"}, status=404)

            file_path, file_name, file_type = row
            full_path = os.path.join(settings.MEDIA_ROOT, file_path)

            if not os.path.exists(full_path):
                raise Http404("File not found on disk")

            file = open(full_path, "rb")
            content_type = file_type if file_type else "application/octet-stream"
            response = FileResponse(file, content_type=content_type)

            safe_filename = file_name.replace('"', '')
            response["Content-Disposition"] = f'inline; filename="{safe_filename}"'
            response["X-Filename"] = safe_filename
            response["Access-Control-Expose-Headers"] = "Content-Disposition, X-Filename"

            return response

        except Exception as e:
            logger.exception("Error retrieving image")
            return JsonResponse({"error": str(e)}, status=500)







logger = logging.getLogger(__name__)


class ImageUploadView(APIView):
    parser_classes = [MultiPartParser, FormParser]

    def save_image_file(self, file):
        date_folder = timezone.now().strftime("%d%m%Y")
        upload_dir = os.path.join(settings.MEDIA_ROOT, "images", date_folder)
        os.makedirs(upload_dir, exist_ok=True)

        filename = file.name
        file_path = os.path.join(upload_dir, filename)

        with open(file_path, "wb+") as destination:
            for chunk in file.chunks():
                destination.write(chunk)

        relative_path = os.path.join("images", date_folder, filename)

        return {
            "image_name": filename,
            "file_path": relative_path,
            "file_type": file.content_type,
            "file_size": file.size,
            "uploaded_at": timezone.now(),
        }

    def post(self, request):
        try:
            key=request.data.get("key")
            image_file = request.FILES.get("image")
            description = request.data.get("description", "")
            isactive = request.data.get("isactive", "true").lower() == "true"
            
            if not key:
             return JsonResponse({"error": "Key is required"}, status=400)

            if not image_file:
                return JsonResponse({"error": "No image file provided"}, status=400)
            
            max_size = 1 * 1024 * 1024  
            if image_file.size > max_size:
             return JsonResponse({"error": "File size too large. Contact admin."}, status=400)

            image_info = self.save_image_file(image_file)

            img_id = insert_image_filemanager(image_info)
            insert_image_reference(img_id, description, isactive,key)

            return JsonResponse({"status": "Image uploaded successfully", "img_id": img_id}, status=201)

        except Exception as e:
            logger.exception("Error uploading image")
            return JsonResponse({"error": str(e)}, status=500)



class GetKeys(APIView):
    def get(self,request):
        with connection.cursor() as cursor:
            cursor.execute("SELECT id, key,description FROM public.image_reference ")
            columns=[col[0] for col in cursor.description]
            rows=cursor.fetchall()
        data=[dict(zip(columns,row)) for row in rows]
        return JsonResponse(data,safe=False)
