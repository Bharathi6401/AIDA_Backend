class UserContextMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)

        if hasattr(request, "user_info"):
            request.META["HTTP_X_USER_ID"] = str(request.user_info["user_id"])
            request.META["HTTP_X_USER_ROLES"] = ",".join(request.user_info["roles"])

        return response
