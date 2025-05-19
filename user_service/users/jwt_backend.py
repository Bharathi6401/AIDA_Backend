from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.authentication import JWTAuthentication
from django.contrib.auth.hashers import check_password


class RawSQLUser:
    """
    Minimal user-like object for use with RefreshToken.for_user().
    Must have at least 'id', 'is_active', and 'password'.
    """

    def __init__(self, user_id, password):
        self.id = user_id
        self.password = password
        self.is_active = True


class CustomJWTAuthentication(JWTAuthentication):
    def get_user(self, validated_token):
        user_id = validated_token["user_id"]
        return RawSQLUser(user_id)


from rest_framework_simplejwt.state import token_backend


def custom_get_token(user):
    refresh = RefreshToken.for_user(user)
    return {
        "refresh": str(refresh),
        "access": str(refresh.access_token),
    }


token_backend.get_token = custom_get_token
