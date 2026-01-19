from django.http import JsonResponse, FileResponse
from rest_framework.views import APIView
from django.db import connection
from smart_maintenance.response import *
from django.conf import settings
import os
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class AppVersionCheckView(APIView):
    """
    Check the app version and respond if an update is needed.
    """

    def post(self, request):
        client_version = request.data.get("version")

        if not client_version:
            return ApiResponse.validation_error('False', 'version parameter required')
           
        # Fetch latest version info from DB
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT version, apk_url, force_update
                FROM app_versions
                ORDER BY created_at DESC
                LIMIT 1
            """)
            row = cursor.fetchone() 

        if not row:
            return ApiResponse.not_found_error('False','No version info found in database')
           
        CURRENT_VERSION, APK_URL, FORCE_UPDATE = row
    
        # Compare versions
        def version_greater(v1, v2):
            try:
                return tuple(map(int, v1.split("."))) > tuple(map(int, v2.split(".")))
            except:
                return False

        if version_greater(CURRENT_VERSION, client_version):
            response_data = {
                 "update": True,
                "version": CURRENT_VERSION,
                "apkUrl": APK_URL,
                "forceUpdate": FORCE_UPDATE,
                "message": "A new version is available. Please update your app."
            }
            return ApiResponse.success('True','type_2',response_data)
        else:
            response_data ={
                "update": False,
                "message": "You are on the latest version."
            }
            return ApiResponse.success('True','type_2',response_data)


from datetime import datetime

from django.http import JsonResponseok
from django.db import connection
from datetime import datetime
from django.conf import settings
import os


class AppVersionAPIView(APIView):
    def get(self, request, *args, **kwargs):
        try:
            query = """
            SELECT 
                av.id,
                av.app_name,
                av.version,
                av.apk_url,
                av.force_update,
                av.description,
                av.file_size,
                av.category,
                av.created_at,
                av.last_updated,
                av.is_active,
                av.module_id,
                mm.is_active AS module_active
            FROM public.app_versions av
            LEFT JOIN public.module_master mm ON av.module_id = mm.id
            WHERE av.is_active = TRUE
            ORDER BY av.app_name ASC
            """

            with connection.cursor() as cursor:
                cursor.execute(query)
                columns = [col[0] for col in cursor.description]
                results = []

                for row in cursor.fetchall():
                    row_dict = dict(zip(columns, row))

                    # Convert datetimes to ISO format
                    for key, value in row_dict.items():
                        if isinstance(value, datetime):
                            row_dict[key] = value.isoformat()

                    module_active = row_dict.get("module_active")

                    # If module is NOT active or null -> deny access
                    if not module_active:
                        row_dict["message"] = "Purchase this module"
                        row_dict.pop("apk_url", None)
                        results.append(row_dict)
                        continue

                    # Clean APK path
                    apk_url = row_dict.get("apk_url")
                    if apk_url:
                        apk_url = apk_url.strip().lstrip("/")

                        # Build full filesystem path using MEDIA_ROOT + apk_url
                        full_path = os.path.join(settings.MEDIA_ROOT, apk_url)
                        row_dict["full_path"] = full_path

                    results.append(row_dict)

            return JsonResponse({
                "success": True,
                "count": len(results),
                "data": results
            }, status=200)

        except Exception as e:
            return JsonResponse({"success": False, "error": str(e)}, status=500)



def get_apk_file_path(app_version_id):
    query = """
        SELECT av.apk_url, mm.is_active AS module_active
        FROM public.app_versions av
        LEFT JOIN public.module_master mm ON av.module_id = mm.id
        WHERE av.id = %s AND av.is_active = TRUE
    """
    with connection.cursor() as cursor:
        cursor.execute(query, [app_version_id])
        row = cursor.fetchone()
        if not row:
            return None, None
        
        apk_url, module_active = row
        return apk_url, module_active


import os
from django.conf import settings
from django.http import StreamingHttpResponse, JsonResponse
from rest_framework.views import APIView
import mimetypes

CHUNK_SIZE = 1024 * 1024  # 1 MB


class DownloadAppVersionAPIView(APIView):

    def post(self, request):
        try:
            version_id = request.data.get("id")
            if not version_id:
                return JsonResponse({"success": False, "error": "Missing id"}, status=400)

            apk_url, module_active = get_apk_file_path(version_id)

            if apk_url is None:
                return JsonResponse({"success": False, "error": "App version not found"}, status=404)

            if not module_active:
                return JsonResponse({"success": False, "message": "Purchase this module"}, status=403)

            # Clean and resolve path
            apk_url = apk_url.strip().lstrip("/")
            file_path = os.path.join(settings.MEDIA_ROOT, apk_url)

            if not os.path.exists(file_path):
                return JsonResponse({"success": False, "error": "APK file not found"}, status=404)

            file_size = os.path.getsize(file_path)
            filename = os.path.basename(file_path)

            def file_stream_generator(path):
                with open(path, "rb") as f:
                    while True:
                        chunk = f.read(CHUNK_SIZE)
                        if not chunk:
                            break
                        yield chunk

            content_type, _ = mimetypes.guess_type(filename)
            content_type = content_type or "application/vnd.android.package-archive"

            response = StreamingHttpResponse(
                streaming_content=file_stream_generator(file_path),
                content_type=content_type,
            )

            response["Content-Length"] = str(file_size)
            response["Accept-Ranges"] = "bytes"
            response["Cache-Control"] = "no-cache, no-store, must-revalidate"
            response["Pragma"] = "no-cache"
            response["Expires"] = "0"
            response["X-Content-Type-Options"] = "nosniff"

            # Set inline disposition for direct download
            response["Content-Disposition"] = f'inline; filename="{filename}"'

            return response

        except Exception as e:
            print(f"Streaming error: {str(e)}")
            return JsonResponse(
                {"success": False, "error": "Download failed"},
                status=500
            )