from django.http import JsonResponse
from rest_framework.views import APIView
from rest_framework import status
from django.contrib.auth.hashers import make_password
from django.core.mail import send_mail
from django.db import connection
from django.core.cache import cache
import random



class GetOtpView(APIView):
    def post(self, request):
        email = request.data.get("email")
        if not email:
            return JsonResponse({"message": "Email is required"}, status=status.HTTP_400_BAD_REQUEST)

        
        with connection.cursor() as cursor:
            cursor.execute("SELECT email FROM users_mst WHERE email = %s", [email])
            row = cursor.fetchone()
            if not row:
                return JsonResponse({"message": "Email not registered"}, status=status.HTTP_404_NOT_FOUND)

        otp = random.randint(1000, 9999)

        
        cache.set(f"otp_{email}", otp, timeout=60)

        send_mail(
            "Your OTP for Password Reset",
            f"Your OTP is {otp}. It is valid for 60 seconds.",
            "noreply@yourdomain.com",
            [email],
            fail_silently=False,
        )

        return JsonResponse({"message": f"OTP sent to your email-{otp}"}, status=status.HTTP_200_OK)


class VerifyOtpAndUpdatePasswordView(APIView):
    def post(self, request):
        email = request.data.get("email")
        otp = request.data.get("otp")
        new_password = request.data.get("new_password")

        if not email or not otp or not new_password:
            return JsonResponse(
                {"message": "Email, OTP, and new_password are required"},
                status=status.HTTP_400_BAD_REQUEST
            )

        cached_otp = cache.get(f"otp_{email}")
        if cached_otp is None:
            return JsonResponse(
                {"message": "OTP expired or not requested"},
                status=status.HTTP_400_BAD_REQUEST
            )

        if str(cached_otp) != str(otp):
            return JsonResponse(
                {"message": "Invalid OTP"},
                status=status.HTTP_400_BAD_REQUEST
            )

        hashed_pw = make_password(new_password)

        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE users_mst
                SET password = %s
                WHERE email = %s
                """,
                [hashed_pw, email]
            )

            if cursor.rowcount == 0:
                return JsonResponse(
                    {"message": "Email not found"},
                    status=status.HTTP_404_NOT_FOUND
                )

        cache.delete(f"otp_{email}")
        cache.delete(f"otp_verified_{email}")
        return JsonResponse({"message": "OTP verified and password updated successfully."},status=status.HTTP_200_OK)
