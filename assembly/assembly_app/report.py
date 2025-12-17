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

            flat_rows = get_all_assembly_process(search_list)
            report_data = build_station_combined_report(flat_rows)

            return ApiResponse.success(
                "true",
                "Combined Station Report fetched successfully",
                report_data
            )

        except Exception as e:
            return ApiResponse.exception_error("false", str(e))



class StationCombinedReportAll(APIView):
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
                int(usertype)
                int(user_id)
            except ValueError:
                return ApiResponse.response_data(
                    "Invalid X-USERTYPE or X-USER-ID header values",
                    status.HTTP_400_BAD_REQUEST
                )

            report_data = get_all_assembly_process_all()

            return ApiResponse.success(
                "true",
                "All Assembly Process Records Fetched Successfully",
                report_data
            )

        except Exception as e:
            return ApiResponse.exception_error("false", str(e))


# class AssemblyReportFilter(APIView):
#     def post(self, request):
#         try:
#             data = request.data

#             status = data.get("Status", [])
#             # plant= data.get("Plant", [])
#             assembly = data.get("Assembly", [])
#             station = data.get("Station", [])
#             vehicle = data.get("Vehicle", [])
#             date_filters = data.get("date", [])

#             from_date = None
#             to_date = None
#             for date_filter in date_filters:
#                 if date_filter.get("id") == "fromDate":
#                     from_date = datetime.strptime(date_filter.get("fromDate"), "%d/%m/%Y").date()
#                 elif date_filter.get("id") == "toDate":
#                     to_date = datetime.strptime(date_filter.get("toDate"), "%d/%m/%Y").date()

#             status_ids = [s["id"] for s in status] if status else []
#             # plant_ids = [p["id"] for p in plant] if plant else []
#             vehicle_ids = [v["id"] for v in vehicle] if vehicle else []
#             station_ids = [s["id"] for s in station] if station else []
#             assembly_ids = [a["id"] for a in assembly] if assembly else []

#             result = get_report_filter_data(
#                 status_ids,
#                 # plant_ids,
#                 assembly_ids,
#                 station_ids,
#                 vehicle_ids,
#                 from_date=from_date,
#                 to_date=to_date
#             )

#             return ApiResponse.success("true", "Filtered assembly report fetched successfully", result)

#         except Exception as e:
#             return ApiResponse.exception_error("false", str(e))
from rest_framework.views import APIView
from rest_framework.response import Response
from django.db import connection


class ReportMap(APIView):


    def post(self, request):
        try:
            vehicle_id = request.data.get("vehicle_id")
            if not vehicle_id:
                return Response({"error": "vehicle_id is required"}, status=400)

            final_output = []

            # --------------------------------------------------------
            # 1. GET MAIN ASSEMBLIES
            # --------------------------------------------------------
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT id, main_assembly 
                    FROM main_assembly_mst 
                    WHERE is_active = TRUE
                    ORDER BY id
                """)
                main_assemblies = cursor.fetchall()

            for main in main_assemblies:
                main_id, main_name = main

                main_block = {
                    "assembly_id": main_id,
                    "assembly_name": main_name,
                    "assembly_type": "Main Assembly",
                    "stations": []
                }

                # --------------------------------------------------------
                # 2. GET STATIONS FOR MAIN ASSEMBLY
                # --------------------------------------------------------
                with connection.cursor() as cursor:
                    cursor.execute("""
                        SELECT id, station_name, is_sub_assembly
                        FROM station_mst
                        WHERE assembly_id = %s AND is_active = TRUE
                        ORDER BY id
                    """, [main_id])
                    stations = cursor.fetchall()

                for st in stations:
                    station_id, station_name, is_sub_flag = st

                    # --------------------------------------------------------
                    # CHECK IF SUB-ASSEMBLIES EXIST FOR THIS STATION
                    # --------------------------------------------------------
                    with connection.cursor() as cursor:
                        cursor.execute("""
                            SELECT COUNT(*) 
                            FROM sub_assembly_mst 
                            WHERE station = %s AND is_active = TRUE
                        """, [station_id])
                        sub_count = cursor.fetchone()[0]

                    # --------------------------------------------------------
                    # CASE 1: NO SUB-ASSEMBLY → DIRECT COMPONENT MODE
                    # --------------------------------------------------------
                    if sub_count == 0:
                        station_block = {
                            "station_id": station_id,
                            "station_name": station_name,
                            "node_type": "component",
                            "components": []
                        }

                        with connection.cursor() as cursor:
                            cursor.execute("""
                                SELECT ap.component_id, cm.name, cm.part_number,
                                       ap.torque_spec, ap.start_time, ap.end_time, ap.status
                                FROM assembly_process ap
                                LEFT JOIN component_mst cm 
                                ON ap.component_id = cm.id
                                WHERE ap.station_id = %s AND ap.vehicle_id = %s
                            """, [station_id, vehicle_id])
                            components = cursor.fetchall()

                        for c in components:
                            comp_id, cname, part, tq, start, end, status = c
                            station_block["components"].append({
                                "component_id": comp_id,
                                "component_name": cname,
                                "part_number": part,
                                "torque_spec": tq,
                                "start_time": start,
                                "end_time": end,
                                "status": status
                            })

                        main_block["stations"].append(station_block)
                        continue

                    # --------------------------------------------------------
                    # CASE 2: SUB-ASSEMBLIES EXIST → SUB-ASSEMBLY MODE
                    # --------------------------------------------------------
                    station_block = {
                        "station_id": station_id,
                        "station_name": station_name,
                        "node_type": "sub_assembly",
                        "sub_assemblies": []
                    }

                    # --------------------------------------------------------
                    # 2A. FETCH SUB-ASSEMBLIES
                    # --------------------------------------------------------
                    with connection.cursor() as cursor:
                        cursor.execute("""
                            SELECT id, name
                            FROM sub_assembly_mst
                            WHERE station = %s AND is_active = TRUE
                            ORDER BY id
                        """, [station_id])
                        subassemblies = cursor.fetchall()

                    for sub in subassemblies:
                        sub_id, sub_name = sub

                        sub_block = {
                            "assembly_id": sub_id,
                            "assembly_name": sub_name,
                            "assembly_type": "Sub Assembly",
                            "stations": []
                        }

                        # --------------------------------------------------------
                        # 2B. FETCH SUB-ASSEMBLY STATIONS
                        # --------------------------------------------------------
                        with connection.cursor() as cursor:
                            cursor.execute("""
                                SELECT id, name
                                FROM sub_assembly_station
                                WHERE sub_assembly_id = %s AND is_active = TRUE
                                ORDER BY id
                            """, [sub_id])
                            sub_stations = cursor.fetchall()

                        for ss in sub_stations:
                            ss_id, ss_name = ss

                            ss_block = {
                                "station_id": ss_id,
                                "station_name": ss_name,
                                "node_type": "component",
                                "components": []
                            }

                            # --------------------------------------------------------
                            # 2C. FETCH COMPONENTS FOR SUB-ASSEMBLY STATION
                            # --------------------------------------------------------
                            with connection.cursor() as cursor:
                                cursor.execute("""
                                    SELECT ap.component_id, cm.name, cm.part_number,
                                           ap.torque_spec, ap.start_time, ap.end_time, ap.status
                                    FROM assembly_process ap
                                    LEFT JOIN component_mst cm 
                                    ON ap.component_id = cm.id
                                    WHERE ap.station_id = %s AND ap.vehicle_id = %s
                                """, [ss_id, vehicle_id])
                                components = cursor.fetchall()

                            for c in components:
                                comp_id, cname, part, tq, start, end, status = c
                                ss_block["components"].append({
                                    "component_id": comp_id,
                                    "component_name": cname,
                                    "part_number": part,
                                    "torque_spec": tq,
                                    "start_time": start,
                                    "end_time": end,
                                    "status": status
                                })

                            sub_block["stations"].append(ss_block)

                        station_block["sub_assemblies"].append(sub_block)

                    main_block["stations"].append(station_block)

                final_output.append(main_block)

            return Response(final_output)

        except Exception as e:
            return Response({"error": str(e)}, status=500) 