from venv import logger
from django.http import JsonResponse
from rest_framework.views import APIView
from rest_framework import status
from django.contrib.auth.hashers import make_password
from django.core.mail import send_mail
from django.db import connection
from django.core.cache import cache
from django.utils.timezone import now
import random
from smart_maintenance.response import *


class GetOtpView(APIView):
    def post(self, request):
        email = request.data.get("email")
        if not email:
            # return JsonResponse({"message": "Email is required"}, status=status.HTTP_400_BAD_REQUEST)
            return ApiResponse.validation_error('False', "Email is required")
        with connection.cursor() as cursor:
            cursor.execute("SELECT email, isactive FROM users_mst WHERE email = %s", [email])
            row = cursor.fetchone()
            if not row:
                return ApiResponse.not_found_error('False','Email not registered')
             
            if not row[1]:
                return ApiResponse.forbidden_error('False','user is not active')
              
        otp = random.randint(1000, 9999)

        timeout = 180
        cache.set(f"otp_{email}", otp, timeout)

        send_mail(
            "Your OTP for Password Reset",
            f"Your OTP is {otp}. It is valid for 180 seconds.",
            "noreply@yourdomain.com",
            [email],
            fail_silently=False,
        )
        response_data = {"message": "OTP sent to your email", 'timeout':timeout}
        return ApiResponse.success("True", "type_2", response_data)
        
# class VerifyOtpAndUpdatePasswordView(APIView):
#     def post(self, request):
#         email = request.data.get("email")
#         otp = request.data.get("otp")
#         new_password = request.data.get("new_password")

#         if not email or not otp or not new_password:
#             return JsonResponse(
#                 {"message": "Email, OTP, and new_password are required"},
#                 status=status.HTTP_400_BAD_REQUEST
#             )

#         cached_otp = cache.get(f"otp_{email}")
#         if cached_otp is None:
#             return JsonResponse(
#                 {"message": "OTP expired or not requested"},
#                 status=status.HTTP_400_BAD_REQUEST
#             )

#         if str(cached_otp) != str(otp):
#             return JsonResponse(
#                 {"message": "Invalid OTP"},
#                 status=status.HTTP_400_BAD_REQUEST
#             )

#         hashed_pw = make_password(new_password)

#         with connection.cursor() as cursor:
#             cursor.execute(
#                 """
#                 UPDATE users_mst
#                 SET password = %s
#                 WHERE email = %s
#                 """,
#                 [hashed_pw, email]
#             )

#             if cursor.rowcount == 0:
#                 return JsonResponse(
#                     {"message": "Email not found"},
#                     status=status.HTTP_404_NOT_FOUND
#                 )

#         cache.delete(f"otp_{email}")
#         cache.delete(f"otp_verified_{email}")
#         return JsonResponse({"message": "OTP verified and password updated successfully."},status=status.HTTP_200_OK)

class VerifyOtpView(APIView):
    def post(self,request):
        
        try:
            email=request.data.get("email")
            otp=request.data.get("otp")
            logger.info(request.data)
            if not email or not otp:
                return ApiResponse.validation_error('False', 'Email and OTP are required')
                
            cached_otp=cache.get(f"otp_{email}")
            if cached_otp is None:
                return ApiResponse.validation_error('False', 'OTP expired or not requested')
                # return JsonResponse({"message":"OTP expired or not requested"},status=status.HTTP_400_BAD_REQUEST)
            
            if str(cached_otp)!= str(otp):
                return ApiResponse.validation_error('False', 'Invalid OTP')
                # return JsonResponse({"message":"Invalid OTP"},status=status.HTTP_400_BAD_REQUEST)
            
            cache.set(f"otp_verified_{email}",True,timeout=300)
            response_data = {"message":"OTP Verified.You can reset the password"}
            return ApiResponse.success('true','type_2',response_data)

        except Exception as e:
            return ApiResponse.exception_error('false',str(e))
            
    


class UpdatePasswordView(APIView):
    def post(self, request):
        email = request.data.get("email")
        new_password = request.data.get("new_password")

        if not email or not new_password:
            # return JsonResponse({"message": "Email and new_password are required"}, status=status.HTTP_400_BAD_REQUEST)
            return ApiResponse.validation_error('False', 'Email and new_password are required')

        otp_verified = cache.get(f"otp_verified_{email}")
        if not otp_verified:
            # return JsonResponse({"message": "OTP not verified or expired"}, status=status.HTTP_400_BAD_REQUEST)
            return ApiResponse.validation_error('False', 'OTP not verified or expired')

        hashed_pw = make_password(new_password)


        with connection.cursor() as cursor:
            cursor.execute("SELECT id, username FROM users_mst WHERE email = %s", [email])
            result = cursor.fetchone()

        if not result:
            # return JsonResponse({"message": "User not found for the given email"}, status=status.HTTP_404_NOT_FOUND)
            return ApiResponse.not_found_error('False','User not found for the given email')

        user_id, username = result
        log_msg = f"{username} reset the password successfully"
        log_user_activity(user_id, log_msg)

        with connection.cursor() as cursor:
            cursor.execute("""
                UPDATE users_mst
                SET password = %s
                WHERE email = %s
            """, [hashed_pw, email])

        cache.delete(f"otp_{email}")
        cache.delete(f"otp_verified_{email}")

        response_data = {"message": "Password updated successfully"}
        return ApiResponse.success('true','type_2',response_data)

    


def log_user_activity(user_id,activity):
        with connection.cursor() as cursor:
         cursor.execute("""INSERT INTO user_activity_log(user_id,activity,updated_at) VALUES(%s,%s,%s) """,[user_id,activity,now()])

