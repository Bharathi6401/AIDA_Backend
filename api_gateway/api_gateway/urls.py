from django.urls import path
from ninja import NinjaAPI
from django.http import JsonResponse
import requests
import os

api = NinjaAPI()


def health_check():
    return JsonResponse({"status": "healthy", "service": "API-GATEWAY"})


SERVICE_MAPPING = {
    "users": os.getenv("USER_SERVICE_URL", "http://user-service:8000"),
    "dashboards":os.getenv("DASHBOARD_SERVICE_URL","http://dashboard-service:8000")
}


@api.api_operation(
    ["GET", "POST", "PUT", "PATCH", "DELETE"], "/{service_name}/{path:path}"
)
def api_router(request, service_name: str, path: str):
    return forward_request(service_name, path, request)


def forward_request(service_name: str, path: str, request):
    """Helper to forward requests to services"""
    if service_name not in SERVICE_MAPPING:
        return JsonResponse({"error": "Service not found"}, status=404)

    service_url = SERVICE_MAPPING[service_name]
    if path.startswith("api/"):
        path = path[4:]

    try:
        headers = {
            k: v
            for k, v in request.headers.items()
            if k.lower() not in ["host", "content-length"]
        }

        response = requests.request(
            method=request.method,
            url=f"{service_url}/{path}",
            headers=headers,
            params=request.GET,
            data=request.body,
            timeout=5,
        )

        if response.headers.get("content-type") == "application/json":
            return JsonResponse(response.json(), status=response.status_code, safe=False)
        else:
            return JsonResponse(
                {"content": response.text}, status=response.status_code, safe=False
            )

    except requests.exceptions.Timeout:
        return JsonResponse({"error": "Service timeout"}, status=504)
    except requests.exceptions.RequestException as e:
        return JsonResponse({"error": f"Service unavailable: {str(e)}"}, status=503)


urlpatterns = [
    path("api/", api.urls),
    path("health/", health_check),
]
