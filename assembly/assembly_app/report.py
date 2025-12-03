import logging
from django.db import connection
from rest_framework import status
from rest_framework.views import APIView
from  assembly.response  import *
logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)
from.utils.report_utils import *
from rest_framework.views import APIView
from datetime import datetime
from django.http import JsonResponse

class StationCombinedReportView(APIView):
    def post(self, request):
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

            search_list = request.data.get("id", [])

            if not search_list:
                return ApiResponse.response_data(
                    "search list cannot be empty",
                    status.HTTP_400_BAD_REQUEST
                )

            report_data = get_all_assembly_process(search_list)

            return ApiResponse.success(
                "true",
                "Combined Station Report fetched successfully",
                report_data
            )

        except Exception as e:
            return ApiResponse.exception_error("false", str(e))



# class StationCombinedReportView(APIView):
#     def get(self, request):
#         try:
#             usertype = request.headers.get("X-USERTYPE")
#             user_id = request.headers.get("X-USER-ID")

#             if not user_id or usertype is None:
#                 return ApiResponse.response_data(
#                     "Missing X-USERTYPE or X-USER-ID header",
#                     status.HTTP_401_UNAUTHORIZED
#                 )

#             try:
#                 usertype = int(usertype)
#                 user_id = int(user_id)
#             except ValueError:
#                 return ApiResponse.response_data(
#                     "Invalid X-USERTYPE or X-USER-ID header values",
#                     status.HTTP_400_BAD_REQUEST
#                 )

#             report_data = get_all_assembly_process()

#             return ApiResponse.success(
#                 "true",
#                 "Combined Station Report fetched successfully",
#                 report_data
#             )

#         except Exception as e:
#             return ApiResponse.exception_error("false", str(e))




class AssemblyReportFilter(APIView):
    def post(self, request):
        try:
            data = request.data

            status = data.get("Status", [])
            assembly = data.get("Assembly", [])
            station = data.get("Station", [])
            vehicle = data.get("Vehicle", [])
            assembly_type = data.get("AssemblyType", [])  
            component = data.get("Component", [])         
            tool = data.get("Tool", [])                    

            date_filters = data.get("date", [])

            from_date = None
            to_date = None
            for date_filter in date_filters:
                if date_filter.get("id") == "fromDate":
                    from_date = datetime.strptime(date_filter.get("fromDate"), "%d/%m/%Y").date()
                elif date_filter.get("id") == "toDate":
                    to_date = datetime.strptime(date_filter.get("toDate"), "%d/%m/%Y").date()

            status_ids = [s["id"] for s in status] if status else []
            assembly_ids = [a["id"] for a in assembly] if assembly else []
            station_ids = [s["id"] for s in station] if station else []
            vehicle_ids = [v["id"] for v in vehicle] if vehicle else []
            assembly_type_ids = [t["id"] for t in assembly_type] if assembly_type else [] 
            component_ids = [c["id"] for c in component] if component else []             
            tool_ids = [t["id"] for t in tool] if tool else []                             

            result = get_report_filter_data(
                status_ids,
                assembly_ids,
                station_ids,
                vehicle_ids,
                assembly_type_ids,   
                component_ids,       
                tool_ids,            
                from_date=from_date,
                to_date=to_date
            )

            return ApiResponse.success("true", "Filtered assembly report fetched successfully", result)

        except Exception as e:
            return ApiResponse.exception_error("false", str(e))
