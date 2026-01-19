# api_gateway/middleware/jwt_auth.py
import jwt
from django.conf import settings
from django.http import JsonResponse
from jwt import PyJWTError, ExpiredSignatureError
import logging
from datetime import datetime

logger = logging.getLogger(__name__)


class JWTAuthMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response
        self.exempt_paths = [
            "/api/users/auth/create_user",
            "/api/users/auth/login_user",
            "/api/users/auth/refresh_token",
            "/api/health/",
            "/admin/",
            "/docs/",
            "/api/maintenance/upsert-item/getotp",
            "/api/maintenance/upsert-item/verifyotp",
            "/api/maintenance/upsert-item/updatepassword",
            "/api/utility/utility_dashboard/insert-iot-data",
            # AI proxy endpoints (public, proxied to FastAPI services)
            "/api/v1/chat/ask",
            "/api/v1/file_manager",
            # aliases without v1
            "/api/chat/ask",
            "/api/file_manager",
            "/api/maintenance/fetch-item/get_machine_by_id",
            "/api/maintenance/upsert-item/app-version",
            "/api/maintenance/fetch-item/apk-file-path"
        ]

    def __call__(self, request):
        if self._should_exempt_request(request):
            return self.get_response(request)

        try:
            auth_header = request.headers.get("Authorization", "")
            if not auth_header.startswith("Bearer "):
                raise ValueError("Missing or invalid Authorization header")

            token = auth_header.split(" ")[1]

            unverified = jwt.decode(token, options={"verify_signature": False})

            exp = unverified.get("exp")
            if not exp:
                raise ValueError("Token has no expiration claim")

            if datetime.utcnow() > datetime.utcfromtimestamp(exp):
                raise ExpiredSignatureError("Token has expired")

            if settings.VERIFY_JWT_SIGNATURE:
                payload = jwt.decode(
                    token,
                    settings.SECRET_KEY,
                    algorithms=["HS256"],
                    options={"verify_exp": True},
                )
            else:
                payload = unverified

            line_ids = payload.get("line_ids")
            if not line_ids:  
                single_line_id = payload.get("line_id")
                line_ids = [single_line_id] if single_line_id else []    

            request.user_info = {
                "user_id": payload.get("user_id") or payload.get("sub"),
                "username": payload.get("username")
                or payload.get("preferred_username"),
                "usertype": payload.get("usertype"),
                "line_ids":line_ids,
                "roles": payload.get("roles", []),
                "original_token": token,
                "expires_at": datetime.utcfromtimestamp(exp).isoformat(),
            }

        except ExpiredSignatureError as e:
            return JsonResponse(
                {"error": "Token expired", "detail": str(e)}, status=401
            )
        except (ValueError, PyJWTError) as e:
            return JsonResponse(
                {"error": "Authentication failed", "detail": str(e)}, status=401
            )

        return self.get_response(request)

    def _should_exempt_request(self, request):
        path = request.path.lower()

        # Fix double prefix issue: /api/api/ → /api/
        if path.startswith("/api/api/"):
            path = path[4:]

        return (
            any(path.startswith(exempt.lower()) for exempt in self.exempt_paths)
            or request.method == "OPTIONS"
        )



class UserContextMiddleware:
    """
    Middleware to propagate user context to microservices
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)

        if hasattr(request, "user_info"):
            self._add_user_headers(request)

        return response

    def _add_user_headers(self, request):
        """Add standardized user headers"""
        user_info = request.user_info
        headers = { 
            "X-User-ID": user_info["user_id"],
            "X-Username": user_info["username"],
            "X-USERTYPE": user_info["usertype"],
            "X-User-Roles": ",".join(user_info["roles"]),
            "X-Auth-Token": user_info["original_token"],
            "X-Request-From-Gateway": "true",
        }

        for key, value in headers.items():
            meta_key = f"HTTP_{key.replace('-', '_').upper()}"
            request.META[meta_key] = value
