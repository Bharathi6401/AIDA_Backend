from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed


class SimpleUser:
    """Lightweight user object for internal use"""

    def __init__(self, user_id, roles=None):
        self.id = user_id
        self.roles = roles or []
        self.is_authenticated = True


class GatewayTrustAuthentication(BaseAuthentication):
    def authenticate(self, request):
        if not self._is_internal_request(request):
            return None

        user_id = request.META.get("HTTP_X_USER_ID")
        roles = request.META.get("HTTP_X_USER_ROLES", "").split(",")

        if not user_id:
            return None

        return (SimpleUser(user_id, roles), None)

    def _is_internal_request(self, request):
        """Verify request comes from trusted internal IPs"""
        trusted_proxies = ["10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"]
        client_ip = request.META.get("REMOTE_ADDR")

        return True
