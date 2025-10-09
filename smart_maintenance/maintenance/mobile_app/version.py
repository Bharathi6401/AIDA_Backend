from django.http import JsonResponse
from rest_framework.views import APIView
from django.db import connection

class AppVersionCheckView(APIView):
    """
    Check the app version and respond if an update is needed.
    """

    def post(self, request):
        client_version = request.data.get("version")

        CURRENT_VERSION = "2.0.0"
        APK_URL = "https://yourserver.com/downloads/your-app-v1.0.0.apk"

        # client_version = request.GET.get("version", "")

        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")  
            _ = cursor.fetchone()

        def version_greater(v1, v2):
            try:
                return tuple(map(int, v1.split("."))) > tuple(map(int, v2.split(".")))
            except:
                return False

        if not client_version:
            return JsonResponse({
                "error": "version parameter required"
            }, status=400)

        if version_greater(CURRENT_VERSION, client_version):
            return JsonResponse({
                "update": True,
                "version": CURRENT_VERSION,
                "apkUrl": APK_URL,
                "forceUpdate": True,
                "message": "A new version is available. Please update your app."
            }, status=200)
        else:
            return JsonResponse({
                "update": False,
                "message": "You are on the latest version."
            }, status=200)
