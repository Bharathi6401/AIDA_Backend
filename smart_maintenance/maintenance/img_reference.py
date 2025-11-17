from rest_framework.views import APIView
from rest_framework.parsers import MultiPartParser, FormParser
from django.http import JsonResponse, FileResponse, Http404
from django.utils import timezone
from django.conf import settings
import os
import io
import zipfile
from django.db import connection
from datetime import datetime
import logging
from maintenance.utils.img_ref_utils import *
from smart_maintenance.response import *
logger = logging.getLogger(__name__)


class ImageView(APIView):
    def post(self, request):
        try:
            reference_id = request.data.get("id")

            try:
                reference_id = int(reference_id)
                if reference_id <= 0:
                    raise ValueError
            except (ValueError, TypeError):
                return ApiResponse.validation_error('False', 'Invalid or missing image ID')
                
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT image_file_path, image_name, filetype ,file_size, uploaded_at
                    FROM img_filemanager
                    WHERE id = %s AND isactive = TRUE
                    ORDER BY uploaded_at DESC
                    """,
                    [reference_id],
                )
                row = cursor.fetchone()

            if not row:
                return ApiResponse.not_found_error('False','File not found in database')

            image_file_path, image_name, file_type, file_size, uploaded_at = row
            full_path = os.path.join(settings.MEDIA_ROOT, image_file_path)

            if not os.path.exists(full_path):
                raise Http404("File not found on disk")

            file = open(full_path, "rb")
            content_type = file_type if file_type else "application/octet-stream"
            response = FileResponse(file, content_type=content_type)

            safe_filename = image_name.replace('"', "")
            response["Content-Disposition"] = f'inline; filename="{safe_filename}"'
            response["X-Filename"] = safe_filename
            response["Access-Control-Expose-Headers"] = (
                "Content-Disposition, X-Filename"
            )

            return response

        except Exception as e:
            logger.exception("Error retrieving image")
            return ApiResponse.exception_error('false',str(e))


# for multiple file view
# class ImageView(APIView):
#     def post(self, request):
#         try:
#             reference_id = request.data.get("id")
#             try:
#                 reference_id = int(reference_id)
#                 if reference_id <= 0:
#                     raise ValueError
#             except (ValueError, TypeError):
#                 return JsonResponse({"error": "Invalid or missing image ID"}, status=400)

#             with connection.cursor() as cursor:
#                 cursor.execute(
#                     """
#                     SELECT image_file_path, image_name, filetype ,file_size, uploaded_at
#                     FROM img_filemanager
#                     WHERE reference_id = %s AND isactive = TRUE
#                     ORDER BY uploaded_at DESC """, [reference_id])
#                 rows = cursor.fetchall()

#             if not rows:
#                 return JsonResponse({"error": "No files found"}, status=404)

#             # Build full URLs for each image
#             image_urls = []
#             for image_file_path, image_name, file_type, file_size, uploaded_at in rows:
#                 relative_url = os.path.join(settings.MEDIA_URL, image_file_path).replace("\\", "/")
#                 full_url = request.build_absolute_uri(relative_url)
#                 image_urls.append({
#                     "name": image_name,
#                     "url": full_url,
#                     "filetype": file_type,
#                     "size": file_size,
#                     "uploaded_at": uploaded_at
#                 })

#             return JsonResponse({"images": image_urls}, status=200)

#         except Exception as e:
#             return JsonResponse({"error": str(e)}, status=500)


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
    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT id, key,description, machine_id FROM public.image_reference "
                )
                columns = [col[0] for col in cursor.description]
                rows = cursor.fetchall()
            data = [dict(zip(columns, row)) for row in rows]
            return JsonResponse(data, safe=False)
        
        except Exception as e:
            return ApiResponse.exception_error('false',str(e))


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
            # key = request.data.get("key")
            description = request.data.get("description", "")
            isactive = "true"
            files = request.FILES.getlist("files")
            machine_id = request.data.get("machine_id")
            plant_id = request.data.get("plant_id")
            area_id = request.data.get("area_id")
            line_id = request.data.get("line_id")
            fault_id = request.data.get("fault_id")
            # dept_id = request.data.get("dept_id")
            existing_reference_id = request.data.get("id")

            print("files count:", len(files))

            # if not all([key, machine_id, dept_id]):
            #     return JsonResponse({"error": "key, machine_id, and dept_id are required"}, status=400)

            if not files:
                return ApiResponse.validation_error('False', 'No files provided')

            uploaded = []
            reference_id = None
            file_infos = []  # <-- reintroduce just for update

            if existing_reference_id:
                reference_id = int(existing_reference_id)
                logger.info(f"Updating existing reference ID: {reference_id}")

                # Process and save uploaded files
                for uploaded_file in files:
                    file_type = uploaded_file.content_type.lower()
                    allowed_types = [
                        "image/jpeg",
                        "image/png",
                        "application/pdf",
                        "video/mp4",
                    ]

                    if file_type not in allowed_types:
                        continue

                    if file_type == "application/pdf":
                        folder = "pdf"
                        max_size = settings.MAX_MANUAL_SIZE
                    elif file_type == "video/mp4":
                        folder = "videos"
                        max_size = getattr(
                            settings, "MAX_VIDEO_SIZE", 100 * 1024 * 1024
                        )
                    else:
                        folder = "images"
                        max_size = settings.MAX_IMAGE_SIZE

                    if uploaded_file.size > max_size:
                        continue

                    file_info = self.save_uploaded_file(uploaded_file, folder)
                    file_infos.append(file_info)

                    uploaded.append(
                        {
                            "filename": uploaded_file.name,
                            "plant_id": plant_id,
                            "area_id": area_id,
                            "line_id": line_id,
                            "machine_id": machine_id,
                            # "dept_id": dept_id,
                            "fault_id":fault_id,
                            "type": file_type,
                            "path": file_info["file_path"],
                            "file_size": file_info["file_size"],
                            "uploaded_at": file_info["uploaded_at"],
                            "category": (
                                "video" if file_type.startswith("video/") else "other"
                            ),
                        }
                    )

                    username = request.META.get("HTTP_X_USERNAME", "unknown")
                    user_id = request.META.get("HTTP_X_USER_ID")
                    log_msg = f"{username} uploaded '{uploaded_file.name}' to machine ID-{machine_id}'"
                    log_user_actitvity(user_id, log_msg)

                # Call update function with the collected file_infos
                update_image_and_reference(file_infos, description, reference_id)

            else:
                logger.info("Creating new image_reference")
                reference_id = insert_image_reference(
                    description, isactive, machine_id,fault_id,plant_id,area_id,line_id
                )

                for uploaded_file in files:
                    file_type = uploaded_file.content_type.lower()
                    allowed_types = [
                        "image/jpeg",
                        "image/png",
                        "application/pdf",
                        "video/mp4",
                    ]

                    if file_type not in allowed_types:
                        continue

                    if file_type == "application/pdf":
                        folder = "pdf"
                        max_size = settings.MAX_MANUAL_SIZE
                    elif file_type == "video/mp4":
                        folder = "videos"
                        max_size = getattr(
                            settings, "MAX_VIDEO_SIZE", 100 * 1024 * 1024
                        )
                    else:
                        folder = "images"
                        max_size = settings.MAX_IMAGE_SIZE

                    if uploaded_file.size > max_size:
                        continue

                    file_info = self.save_uploaded_file(uploaded_file, folder)
                    insert_image_filemanager(file_info, reference_id)

                    uploaded.append(
                        {
                            "filename": uploaded_file.name,
                            "plant_id": plant_id,
                            "area_id": area_id,
                            "line_id": line_id,
                            "machine_id": machine_id,
                            # "dept_id": dept_id,
                            "fault_id":fault_id,
                            "type": file_type,
                            "path": file_info["file_path"],
                            "file_size": file_info["file_size"],
                            "uploaded_at": file_info["uploaded_at"],
                            "category": (
                                "video" if file_type.startswith("video/") else "other"
                            ),
                        }
                    )

                    username = request.META.get("HTTP_X_USERNAME", "unknown")
                    user_id = request.META.get("HTTP_X_USER_ID")
                    log_msg = f"{username} uploaded '{uploaded_file.name}' to machine ID-{machine_id}'"
                    log_user_actitvity(user_id, log_msg)

            if not uploaded:
                return ApiResponse.validation_error('False', 'No valid files uploaded')

            response_data = {"status": "Key uploaded successfully"}
            return ApiResponse.created('true','type_2',response_data)
        
        except Exception as e:
            logger.exception("Upload failed")
            return ApiResponse.exception_error('false',str(e))





class GetFiles(APIView):
    def get(self, request):
        flat_data = get_all_image_references()
        # return JsonResponse(flat_data, safe=False)
        return ApiResponse.success('true','type_2',flat_data)

    def post(self, request):
        machine_id = request.data.get("id")
        if machine_id is None:
            return ApiResponse.validation_error('False', "Missing 'id' in request")
        print("jjjjjjjjjjjjjjjjjjjjjjjjjjjjj",machine_id)

        data = get_machineWise_img_ref(machine_id)
        # return JsonResponse(data, safe=False)
        return ApiResponse.success('true','type_1',data)

class UpdateKeyStatus(APIView):
    def post(self, request):
        id = request.data.get("id")
        is_completed = request.data.get("is_completed")

        if id is None or is_completed is None:
            return ApiResponse.validation_error('False', "Missing fields")
        
        with connection.cursor() as cursor:
            cursor.execute(
                """UPDATE public.image_reference
                           SET is_completed=%s
                           WHERE id=%s""",
                [is_completed, id],
            )
        return JsonResponse({"success": True})
