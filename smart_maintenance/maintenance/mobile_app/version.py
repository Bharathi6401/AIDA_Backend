from django.http import JsonResponse
from rest_framework.views import APIView
from django.db import connection
from smart_maintenance.response import *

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
          