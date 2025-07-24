from django.urls import path
from ninja import NinjaAPI
from django.http import HttpResponse, JsonResponse
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import os
import io

api = NinjaAPI()


def health_check(request):
    return JsonResponse({"status": "healthy", "service": "API-GATEWAY"})


SERVICE_MAPPING = {
    "users": os.getenv("USER_SERVICE_URL", "http://user-service:8000"),
    "maintenance": os.getenv("SMART_MAINTENANCE_URL", "http://smart_maintenance:8000"),
    "utility": os.getenv("UTILITY_SERVICE_URL", "http://utility:8000"),
}


def get_retry_session(
    retries=3, backoff_factor=0.5, status_forcelist=(500, 502, 503, 504), session=None
):
    session = session or requests.Session()
    retry = Retry(
        total=retries,
        read=retries,
        connect=retries,
        backoff_factor=backoff_factor,
        status_forcelist=status_forcelist,
        raise_on_status=False,
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    return session


@api.api_operation(
    ["GET", "POST", "PUT", "PATCH", "DELETE"], "/{service_name}/{path:path}"
)
def api_router(request, service_name: str, path: str):
    return forward_request(service_name, path, request)


def forward_request(service_name: str, path: str, request):
    if service_name not in SERVICE_MAPPING:
        return JsonResponse({"error": "Service not found"}, status=404)

    service_url = SERVICE_MAPPING[service_name]
    if path.startswith("api/"):
        path = path[4:]

    try:
        headers = {
            k: v
            for k, v in request.headers.items()
            if k.lower() not in ["host", "x-auth-token"]
        }

        if hasattr(request, "user_info"):
            user_info = request.user_info
            headers["Authorization"] = f"Bearer {user_info['original_token']}"
            headers["X-User-ID"] = str(user_info.get("user_id", ""))
            headers["X-Username"] = user_info.get("username", "")
            headers["X-User-Roles"] = ",".join(user_info.get("roles", []))
            headers["X-Request-From-Gateway"] = "true"

        session = get_retry_session()

        method = request.method.upper()
        request_kwargs = {
            "method": method,
            "url": f"{service_url}/{path}",
            "headers": headers,
            "params": request.GET,
            "timeout": 30,
            "stream": True,
        }

        if method in ["POST", "PUT", "PATCH"]:
            content_type = request.headers.get("Content-Type", "").lower()
            if "application/json" in content_type:
                request_kwargs["data"] = request.body
            else:
                request_kwargs["data"] = request.META["wsgi.input"]

        response = session.request(**request_kwargs)

        content_type = response.headers.get("content-type", "").lower()
        if any(
            ft in content_type
            for ft in [
                "application/pdf",
                "application/octet-stream",
                "application/msword",
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                "image/",
                "application/zip",
            ]
        ):
            django_response = HttpResponse(
                response.raw.read(),
                content_type=content_type,
                status=response.status_code,
            )
            for header, value in response.headers.items():
                if header.lower() in [
                    "content-disposition",
                    "x-filename",
                    "content-length",
                ]:
                    django_response[header] = value
            return django_response

        elif "application/json" in content_type:
            return JsonResponse(
                response.json(), status=response.status_code, safe=False
            )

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
