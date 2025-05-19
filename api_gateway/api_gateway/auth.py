from ninja.security import HttpBearer
from jwt import decode, PyJWTError
from django.conf import settings


class GatewayAuth(HttpBearer):
    def authenticate(self, request, token):
        try:
            payload = decode(token, settings.SECRET_KEY, algorithms=["HS256"])
            return payload
        except PyJWTError:
            return None


# Apply to all routes
router = Router(auth=GatewayAuth())
