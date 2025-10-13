from django.http import JsonResponse
from rest_framework.views import APIView
from django.db import connection


class AppVersionCheckView(APIView):
    """
    Check the app version and respond if an update is needed.
    """

    def post(self, request):
        client_version = request.data.get("version")

        if not client_version:
            return JsonResponse({
                "error": "version parameter required"
            }, status=400)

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
            return JsonResponse({
                "error": "No version info found in database"
            }, status=500)

        CURRENT_VERSION, APK_URL, FORCE_UPDATE = row

        # Compare versions
        def version_greater(v1, v2):
            try:
                return tuple(map(int, v1.split("."))) > tuple(map(int, v2.split(".")))
            except:
                return False

        if version_greater(CURRENT_VERSION, client_version):
            return JsonResponse({
                "update": True,
                "version": CURRENT_VERSION,
                "apkUrl": APK_URL,
                "forceUpdate": FORCE_UPDATE,
                "message": "A new version is available. Please update your app."
            }, status=200)
        else:
            return JsonResponse({
                "update": False,
                "message": "You are on the latest version."
            }, status=200)
