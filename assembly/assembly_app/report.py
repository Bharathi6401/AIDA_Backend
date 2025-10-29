import logging
from django.db import connection
from rest_framework import status
from rest_framework.views import APIView
from .response import *
logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)
from.utils.report_utils import *
from rest_framework.views import APIView
from rest_framework import status
# from .utils import ApiResponse, get_all_station_reports  # Example imports

class StationCombinedReportView(APIView):
    def get(self, request):
        try:
            usertype = request.headers.get("X-USERTYPE")
            user_id = request.headers.get("X-USER-ID")

            if not user_id or usertype is None:
                return ApiResponse.response_data(
                    "Missing X-USERTYPE or X-USER-ID header",
                    status.HTTP_401_UNAUTHORIZED
                )

            try:
                usertype = int(usertype)
                user_id = int(user_id)
            except ValueError:
                return ApiResponse.response_data(
                    "Invalid X-USERTYPE or X-USER-ID header values",
                    status.HTTP_400_BAD_REQUEST
                )

            report_data = get_all_station_reports()

            return ApiResponse.success(
                "true",
                "Combined Station Report fetched successfully",
                report_data
            )

        except Exception as e:
            return ApiResponse.exception_error("false", str(e))



