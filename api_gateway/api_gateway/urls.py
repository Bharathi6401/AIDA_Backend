from django.urls import path
from ninja import NinjaAPI
from django.http import HttpResponse, JsonResponse
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import os

api = NinjaAPI()


def health_check(request):
    return JsonResponse({"status": "healthy", "service": "API-GATEWAY"})


SERVICE_MAPPING = {
    "users": os.getenv("USER_SERVICE_URL", "http://user-service:8000"),
    "dashboards": os.getenv("DASHBOARD_SERVICE_URL", "http://dashboard-service:8000"),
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
    """Forward requests with retry support"""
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

        session = get_retry_session()
        response = session.request(
            method=request.method,
            url=f"{service_url}/{path}",
            headers=headers,
            params=request.GET,
            data=request.body,
            timeout=5,
            stream=True,
        )

        if "application/pdf" in response.headers.get(
            "content-type", ""
        ) or "application/octet-stream" in response.headers.get("content-type", ""):
            django_response = HttpResponse(
                response.content,
                content_type=response.headers["content-type"],
                status=response.status_code,
            )
            for header, value in response.headers.items():
                if header.lower() in ["content-disposition", "x-filename"]:
                    django_response[header] = value
            return django_response
        elif response.headers.get("content-type") == "application/json":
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
