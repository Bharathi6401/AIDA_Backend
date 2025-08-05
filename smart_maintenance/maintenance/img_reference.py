from rest_framework.views import APIView
from rest_framework.parsers import MultiPartParser, FormParser
from django.http import JsonResponse, FileResponse, Http404
from django.utils import timezone
from django.conf import settings
import os
from django.db import connection
from datetime import datetime
import logging
from maintenance.utils.img_ref_utils import *



class ImageView(APIView):
    def post(self, request):
        try:
            image_id = request.data.get("id")

            try:
                image_id = int(image_id)
                if image_id <= 0:
                    raise ValueError
            except (ValueError, TypeError):
                return JsonResponse({"error": "Invalid or missing image ID"}, status=400)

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


# class ImageUploadView(APIView):
#     parser_classes = [MultiPartParser, FormParser]

#     def save_image_file(self, file):
#         date_folder = timezone.now().strftime("%d%m%Y")
#         upload_dir = os.path.join(settings.MEDIA_ROOT, "images", date_folder)
#         os.makedirs(upload_dir, exist_ok=True)

#         filename = file.name
#         file_path = os.path.join(upload_dir, filename)

#         with open(file_path, "wb+") as destination:
#             for chunk in file.chunks():
#                 destination.write(chunk)

#         relative_path = os.path.join("images", date_folder, filename)

#         return {
#             "image_name": filename,
#             "file_path": relative_path,
#             "file_type": file.content_type,
#             "file_size": file.size,
#             "uploaded_at": timezone.now(),
#         }

#     def post(self, request):
#         try:
#             key=request.data.get("key")
#             image_file = request.FILES.get("image")
#             description = request.data.get("description", "")
#             isactive = request.data.get("isactive", "true").lower() == "true"
            
#             if not key:
#              return JsonResponse({"error": "Key is required"}, status=400)

#             if not image_file:
#                 return JsonResponse({"error": "No image file provided"}, status=400)


#             if image_file.size > settings.MAX_IMAGE_SIZE:
#              return JsonResponse({"error": "File size too large. Contact admin."}, status=400)


#             image_info = self.save_image_file(image_file)

#             img_id = insert_image_filemanager(image_info)
#             insert_image_reference(img_id, description, isactive,key)

#             return JsonResponse({"status": "Image uploaded successfully", "img_id": img_id}, status=201)

#         except Exception as e:
#             logger.exception("Error uploading image")
#             return JsonResponse({"error": str(e)}, status=500)



class GetKeys(APIView):
    def get(self,request):
        with connection.cursor() as cursor:
            cursor.execute("SELECT id, key,description, machine_id FROM public.image_reference ")
            columns=[col[0] for col in cursor.description]
            rows=cursor.fetchall()
        data=[dict(zip(columns,row)) for row in rows]
        return JsonResponse(data,safe=False)



class FileUploadView(APIView):
    parser_classes = [MultiPartParser, FormParser]

    def save_uploaded_file(self, file, folder_name):
        date_folder = timezone.now().strftime("%d%m%Y")
        upload_dir = os.path.join(settings.MEDIA_ROOT, folder_name, date_folder)
        os.makedirs(upload_dir, exist_ok=True)

        filename = file.name
        file_path = os.path.join(upload_dir, filename)

        with open(file_path, "wb+") as destination:
            for chunk in file.chunks():
                destination.write(chunk)

        relative_path = os.path.join(folder_name, date_folder, filename)

        return {
            "image_name": filename,
            "file_path": relative_path,
            "file_type": file.content_type,
            "file_size": file.size,
            "uploaded_at": timezone.now(),
        }



class ImageUploadView(APIView):
    parser_classes = [MultiPartParser, FormParser]

    def save_uploaded_file(self, file, folder_name):
        date_folder = timezone.now().strftime("%d%m%Y")
        upload_dir = os.path.join(settings.MEDIA_ROOT, folder_name, date_folder)
        os.makedirs(upload_dir, exist_ok=True)

        filename = file.name
        file_path = os.path.join(upload_dir, filename)

        with open(file_path, "wb+") as destination:
            for chunk in file.chunks():
                destination.write(chunk)

        relative_path = os.path.join(folder_name, date_folder, filename)

        return {
            "image_name": filename,
            "file_path": relative_path,
            "file_type": file.content_type,
            "file_size": file.size,
            "uploaded_at": timezone.now(),
        }


    def post(self, request):
        try:

            print(request.data,'dataaaVideooo')

            key = request.data.get("key")
            description = request.data.get("description", "")
            isactive = request.data.get("isactive", "true").lower() == "true"
            files = request.FILES.getlist("files")
            machine_id = request.data.get("machine_id")
            dept_id = request.data.get("dept_id")
            existing_reference_id = request.data.get("id")

            if not all([key, machine_id, dept_id]):
                return JsonResponse({"error": "key, machine_id, and dept_id are required"}, status=400)

            if not files:
                return JsonResponse({"error": "No files provided"}, status=400)

            if existing_reference_id:
                deactivate_old_records_with_img(existing_reference_id)

            uploaded = []

            reference_id = None
            if existing_reference_id:
                update_image_reference(existing_reference_id, description, isactive, key, machine_id, dept_id)
                reference_id = existing_reference_id
            else:
                reference_id = insert_image_reference(description, isactive, key, machine_id, dept_id)

            for uploaded_file in files:
                file_type = uploaded_file.content_type.lower()
                allowed_types = ["image/jpeg", "image/png", "application/pdf","video/mp4"]

                if file_type not in allowed_types:
                    continue  # skip unsupported files

                # Determine folder and size limit
                if file_type == "application/pdf":
                    folder = "pdf"
                    max_size = settings.MAX_MANUAL_SIZE
                elif file_type == "video/mp4":
                    folder = "videos"
                    max_size = settings.MAX_VIDEO_SIZE   
                    max_size = getattr(settings, 'MAX_VIDEO_SIZE', 100 * 1024 * 1024)  # default to 100MB
 
                else:
                    folder = "images"
                    max_size = settings.MAX_IMAGE_SIZE

                if uploaded_file.size > max_size:
                    continue  

                file_info = self.save_uploaded_file(uploaded_file, folder)
                # img_id = insert_image_filemanager(file_info)

                insert_image_filemanager(file_info, reference_id)

                
                username=request.META.get("HTTP_X_USERNAME","unknown")
                user_id=request.META.get("HTTP_X_USER_ID")
                log_msg=f"{username} uploaded '{uploaded_file.name}' to machine ID-{machine_id},department ID-{dept_id} with key-'{key}'"
                log_user_actitvity(user_id,log_msg)

                uploaded.append({
                    "filename": uploaded_file.name,
                    # "img_id": img_id,
                    "machine_id":machine_id,
                    "dept_id":dept_id,
                    "type": file_type,
                    "path": file_info["file_path"],
                    "category": "video" if file_type.startswith("video/") else "other"
                })

            return JsonResponse({"status": "Key uploaded successfully"}, status=201)

        except Exception as e:
            logger.exception("Upload failed")
            return JsonResponse({"error": str(e)}, status=500)


    
class GetFiles(APIView):
    def get(self, request):
        flat_data = get_all_image_references()
        grouped_data = group_image_references(flat_data)
        return JsonResponse(grouped_data, safe=False)
