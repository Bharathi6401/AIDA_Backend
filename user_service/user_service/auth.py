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
        """Allow all requests as internal"""
        return True
