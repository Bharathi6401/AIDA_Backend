from django.urls import path
from ninja import NinjaAPI
from django.http import HttpResponse, JsonResponse, StreamingHttpResponse
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import os
import io
import json

api = NinjaAPI()


def health_check(request):
    return JsonResponse({"status": "healthy", "service": "API-GATEWAY"})


SERVICE_MAPPING = {
    "users": os.getenv("USER_SERVICE_URL", "http://user-service:8000"),
    "maintenance": os.getenv("SMART_MAINTENANCE_URL", "http://smart_maintenance:8000"),
    "utility": os.getenv("UTILITY_SERVICE_URL", "http://utility:8000"),
    "ai_chat": os.getenv("AI_CHAT_URL", "http://ai-chat:8000"),
    "ai_extractor": os.getenv("AI_EXTRACTOR_URL", "http://ai-extractor:8000"),
    "ai_agent": os.getenv("AI_AGENT_URL", "http://ai-agent:8000"),
    "assembly":os.getenv("ASSEMBLY_SERVICE_URL","http://assembly:8000"),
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
        # headers = {
        #     k: v
        #     for k, v in request.headers.items()
        #     if k.lower() not in ["host", "x-auth-token"]
        # }

        # hop_by_hop = {"host", "x-auth-token", "content-length", "transfer-encoding", "connection"}
        # headers = {k: v for k, v in request.headers.items() if k.lower() not in hop_by_hop}

        hop_by_hop = {"host", "x-auth-token", "connection"}

        # Keep Content-Length and Transfer-Encoding so file uploads work
        headers = {
            k: v for k, v in request.headers.items() if k.lower() not in hop_by_hop
        }

        if hasattr(request, "user_info"):
            user_info = request.user_info
            headers["Authorization"] = f"Bearer {user_info['original_token']}"
            headers["X-User-ID"] = str(user_info.get("user_id", ""))
            headers["X-Username"] = user_info.get("username", "")
            headers["X-User-Roles"] = ",".join(user_info.get("roles", []))
            headers["X-Request-From-Gateway"] = "true"
            headers["X-Usertype"] = str(user_info.get("usertype", ""))
            headers["X-Line"] = json.dumps(user_info.get("line_ids", []))

        session = get_retry_session()

        method = request.method.upper()

        timeout_map = {
            "ai_agent": 180,
            "ai_chat": 120,
            "ai_extractor": 90,
            "utility": 60,
        }

        timeout = timeout_map.get(service_name, 30)
        request_kwargs = {
            "method": method,
            "url": f"{service_url}/{path}",
            "headers": headers,
            "params": request.GET,
            "timeout": timeout,
            "stream": True,
        }

        if method in ["POST", "PUT", "PATCH"]:
            content_type = request.headers.get("Content-Type", "").lower()

            if "application/json" in content_type:
                request_kwargs["data"] = request.body
            else:
                request_kwargs["data"] = request.body
                request_kwargs["headers"]["Content-Type"] = request.headers.get(
                    "Content-Type", ""
                )

        response = session.request(**request_kwargs)

        content_type = response.headers.get("content-type", "").lower()
        file_size = int(response.headers.get("content-length", 0))

        if content_type.startswith("video/"):
            range_header = request.headers.get("Range", "").strip()
            if range_header:
                byte_range = range_header.split("=")[1]
                start_str, end_str = byte_range.split("-")
                start = int(start_str)
                end = int(end_str) if end_str else file_size - 1
                length = end - start + 1

                def range_stream():
                    response.raw.seek(start)
                    remaining = length
                    while remaining > 0:
                        chunk = response.raw.read(min(8192, remaining))
                        if not chunk:
                            break
                        remaining -= len(chunk)
                        yield chunk

                django_response = StreamingHttpResponse(
                    range_stream(), status=206, content_type=content_type
                )
                django_response["Content-Range"] = f"bytes {start}-{end}/{file_size}"
                django_response["Content-Length"] = str(length)
                django_response["Accept-Ranges"] = "bytes"
                return django_response
            else:

                def full_stream():
                    for chunk in response.iter_content(chunk_size=8192):
                        if chunk:
                            yield chunk

                django_response = StreamingHttpResponse(
                    full_stream(), content_type=content_type
                )
                django_response["Content-Length"] = str(file_size)
                django_response["Accept-Ranges"] = "bytes"
                return django_response

        if any(
            ft in content_type
            for ft in [
                "application/pdf",
                "application/octet-stream",
                "application/msword",
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",  # <-- Excel .xlsx
                "application/vnd.ms-excel",                                           # <-- old Excel
                "text/csv",                                                           # <-- CSV exports
                "image/",
                "application/zip",
            ]
        ):
            def stream_response(resp, chunk_size=8192):
                for chunk in resp.iter_content(chunk_size=chunk_size):
                    if chunk:
                        yield chunk

            django_response = StreamingHttpResponse(
                stream_response(response),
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















# from django.urls import path
# from ninja import NinjaAPI
# from django.http import HttpResponse, JsonResponse, StreamingHttpResponse
# import requests
# from requests.adapters import HTTPAdapter
# from urllib3.util.retry import Retry
# import os
# import io
# import json

# api = NinjaAPI()


# def health_check(request):
#     return JsonResponse({"status": "healthy", "service": "API-GATEWAY"})


# SERVICE_MAPPING = {
#     "users": os.getenv("USER_SERVICE_URL", "http://user-service:8000"),
#     "maintenance": os.getenv("SMART_MAINTENANCE_URL", "http://smart_maintenance:8000"),
#     "utility": os.getenv("UTILITY_SERVICE_URL", "http://utility:8000"),
#     "ai_chat": os.getenv("AI_CHAT_URL", "http://ai-chat:8000"),
#     "ai_extractor": os.getenv("AI_EXTRACTOR_URL", "http://ai-extractor:8000"),
#     "ai_agent": os.getenv("AI_AGENT_URL", "http://ai-agent:8000"),
#     "assembly":os.getenv("ASSEMBLY_SERVICE_URL","http://assembly:8000"),
# }


# def get_retry_session(
#     retries=3, backoff_factor=0.5, status_forcelist=(500, 502, 503, 504), session=None
# ):
#     session = session or requests.Session()
#     retry = Retry(
#         total=retries,
#         read=retries,
#         connect=retries,
#         backoff_factor=backoff_factor,
#         status_forcelist=status_forcelist,
#         raise_on_status=False,
#     )
#     adapter = HTTPAdapter(max_retries=retry)
#     session.mount("http://", adapter)
#     session.mount("https://", adapter)
#     return session


# @api.api_operation(
#     ["GET", "POST", "PUT", "PATCH", "DELETE"], "/{service_name}/{path:path}"
# )
# def api_router(request, service_name: str, path: str):
#     return forward_request(service_name, path, request)


# def forward_request(service_name: str, path: str, request):
#     if service_name not in SERVICE_MAPPING:
#         return JsonResponse({"error": "Service not found"}, status=404)

#     service_url = SERVICE_MAPPING[service_name]
#     if path.startswith("api/"):
#         path = path[4:]

#     try:
#         # headers = {
#         #     k: v
#         #     for k, v in request.headers.items()
#         #     if k.lower() not in ["host", "x-auth-token"]
#         # }

#         # hop_by_hop = {"host", "x-auth-token", "content-length", "transfer-encoding", "connection"}
#         # headers = {k: v for k, v in request.headers.items() if k.lower() not in hop_by_hop}

#         hop_by_hop = {"host", "x-auth-token", "connection"}

#         # Keep Content-Length and Transfer-Encoding so file uploads work
#         headers = {
#             k: v for k, v in request.headers.items() if k.lower() not in hop_by_hop
#         }

#         if hasattr(request, "user_info"):
#             user_info = request.user_info
#             headers["Authorization"] = f"Bearer {user_info['original_token']}"
#             headers["X-User-ID"] = str(user_info.get("user_id", ""))
#             headers["X-Username"] = user_info.get("username", "")
#             headers["X-User-Roles"] = ",".join(user_info.get("roles", []))
#             headers["X-Request-From-Gateway"] = "true"
#             headers["X-Usertype"] = str(user_info.get("usertype", ""))
#             headers["X-Line"] = json.dumps(user_info.get("line_ids", []))

#         session = get_retry_session()

#         method = request.method.upper()

#         timeout_map = {
#             "ai_agent": 180,
#             "ai_chat": 120,
#             "ai_extractor": 90,
#             "utility": 60,
#         }

#         timeout = timeout_map.get(service_name, 30)
#         request_kwargs = {
#             "method": method,
#             "url": f"{service_url}/{path}",
#             "headers": headers,
#             "params": request.GET,
#             "timeout": timeout,
#             "stream": True,
#         }

#         if method in ["POST", "PUT", "PATCH"]:
#             content_type = request.headers.get("Content-Type", "").lower()

#             if "application/json" in content_type:
#                 request_kwargs["data"] = request.body
#             else:
#                 request_kwargs["data"] = request.body
#                 request_kwargs["headers"]["Content-Type"] = request.headers.get(
#                     "Content-Type", ""
#                 )

#         response = session.request(**request_kwargs)

#         content_type = response.headers.get("content-type", "").lower()
#         file_size = int(response.headers.get("content-length", 0))

#         if content_type.startswith("video/"):
#             range_header = request.headers.get("Range", "").strip()
#             if range_header:
#                 byte_range = range_header.split("=")[1]
#                 start_str, end_str = byte_range.split("-")
#                 start = int(start_str)
#                 end = int(end_str) if end_str else file_size - 1
#                 length = end - start + 1

#                 def range_stream():
#                     response.raw.seek(start)
#                     remaining = length
#                     while remaining > 0:
#                         chunk = response.raw.read(min(8192, remaining))
#                         if not chunk:
#                             break
#                         remaining -= len(chunk)
#                         yield chunk

#                 django_response = StreamingHttpResponse(
#                     range_stream(), status=206, content_type=content_type
#                 )
#                 django_response["Content-Range"] = f"bytes {start}-{end}/{file_size}"
#                 django_response["Content-Length"] = str(length)
#                 django_response["Accept-Ranges"] = "bytes"
#                 return django_response
#             else:

#                 def full_stream():
#                     for chunk in response.iter_content(chunk_size=8192):
#                         if chunk:
#                             yield chunk

#                 django_response = StreamingHttpResponse(
#                     full_stream(), content_type=content_type
#                 )
#                 django_response["Content-Length"] = str(file_size)
#                 django_response["Accept-Ranges"] = "bytes"
#                 return django_response

#         if any(
#             ft in content_type
#             for ft in [
#                 "application/pdf",
#                 "application/octet-stream",
#                 "application/msword",
#                 "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
#                 "image/",
#                 "application/zip",
#             ]
#         ):

#             def stream_response(resp, chunk_size=8192):
#                 for chunk in resp.iter_content(chunk_size=chunk_size):
#                     if chunk:
#                         yield chunk

#             django_response = StreamingHttpResponse(
#                 stream_response(response),
#                 content_type=content_type,
#                 status=response.status_code,
#             )

#             for header, value in response.headers.items():
#                 if header.lower() in [
#                     "content-disposition",
#                     "x-filename",
#                     "content-length",
#                 ]:
#                     django_response[header] = value
#             return django_response

#         elif "application/json" in content_type:
#             return JsonResponse(
#                 response.json(), status=response.status_code, safe=False
#             )

#         else:
#             return JsonResponse(
#                 {"content": response.text}, status=response.status_code, safe=False
#             )

#     except requests.exceptions.Timeout:
#         return JsonResponse({"error": "Service timeout"}, status=504)
#     except requests.exceptions.RequestException as e:
#         return JsonResponse({"error": f"Service unavailable: {str(e)}"}, status=503)


# urlpatterns = [
#     path("api/", api.urls),
#     path("health/", health_check),
# ]
