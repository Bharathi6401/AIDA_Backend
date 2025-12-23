from django.db import connection
from datetime import timedelta
from rest_framework.views import APIView
from rest_framework.response import Response
from django.http import JsonResponse
from django.utils import timezone
import logging
import pytz
from collections import defaultdict
from assembly.response import *

logger = logging.getLogger(__name__)
from datetime import datetime, timedelta




# class ShiftWiseProductionAPIView(APIView):

#     def post(self, request):
#         try:
#             plant_id = request.data.get("plant_id")

#             if not plant_id:
#                 return Response({
#                     "status": "false",
#                     "message": "plant_id is required"
#                 }, status=status.HTTP_400_BAD_REQUEST)

#             query = """
#                 WITH

#                 main_asm AS (
#                     SELECT id, main_assembly AS name
#                     FROM main_assembly_mst
#                     WHERE plant = %s
#                 ),

#                 sub_asm AS (
#                     SELECT sam.id, sam.name
#                     FROM sub_assembly_mst sam
#                     JOIN station_mst sm ON sm.id = sam.station
#                     JOIN main_assembly_mst mam ON mam.id = sm.assembly_id
#                     WHERE mam.plant = %s
#                 ),

#                 shifts AS (
#                     SELECT shift_name, start_time, end_time
#                     FROM shift_mst
#                     WHERE plant = %s
#                 ),

#                 production AS (
#                     SELECT 
#                         CASE WHEN ap.assembly_type = 1 THEN 'MAIN' ELSE 'SUB' END AS a_type,
#                         ap.assembly_id,
#                         sh.shift_name,
#                         COUNT(*) AS prod_count
#                     FROM assembly_process ap
#                     JOIN shift_mst sh 
#                         ON sh.plant = %s 
#                        AND (
#                             (sh.start_time < sh.end_time AND ap.start_time::time BETWEEN sh.start_time AND sh.end_time)
#                             OR
#                             (sh.start_time > sh.end_time AND 
#                                 (ap.start_time::time >= sh.start_time OR ap.start_time::time <= sh.end_time)
#                             )
#                         )
#                     WHERE ap.status = 3
#                     GROUP BY a_type, ap.assembly_id, sh.shift_name
#                 )

#                 SELECT 
#                     'MAIN' AS type,
#                     m.name AS assembly_name,
#                     s.shift_name,
#                     COALESCE(p.prod_count, 0) AS production_count
#                 FROM main_asm m
#                 CROSS JOIN shifts s
#                 LEFT JOIN production p 
#                        ON p.a_type = 'MAIN' 
#                       AND p.assembly_id = m.id 
#                       AND p.shift_name = s.shift_name

#                 UNION ALL

#                 SELECT 
#                     'SUB' AS type,
#                     sasm.name AS assembly_name,
#                     s.shift_name,
#                     COALESCE(p.prod_count, 0) AS production_count
#                 FROM sub_asm sasm
#                 CROSS JOIN shifts s
#                 LEFT JOIN production p 
#                        ON p.a_type = 'SUB'
#                       AND p.assembly_id = sasm.id
#                       AND p.shift_name = s.shift_name

#                 ORDER BY type, assembly_name, shift_name;
#             """

#             with connection.cursor() as cursor:
#                 cursor.execute(query, [plant_id, plant_id, plant_id, plant_id])
#                 rows = cursor.fetchall()

#             main_output = []
#             sub_output = []

#             main_labels = set()
#             sub_labels = set()
#             shift_labels = set()

#             for row in rows:
#                 a_type, assembly_name, shift_name, prod_count = row

#                 shift_labels.add(shift_name)

#                 item = {
#                     "assembly_name": assembly_name,
#                     "shift_name": shift_name,
#                     "production_count": prod_count
#                 }

#                 if a_type == "MAIN":
#                     main_labels.add(assembly_name)
#                     main_output.append(item)
#                 else:
#                     sub_labels.add(assembly_name)
#                     sub_output.append(item)

#             return JsonResponse({
#                 "status": "true",
#                 "message": "Shift wise production fetched successfully",
#                 "data": {
#                     "labels": {
#                         "main_assemblies": sorted(list(main_labels)),
#                         "sub_assemblies": sorted(list(sub_labels)),
#                         "shifts": sorted(list(shift_labels))
#                     },
#                     "counts": {
#                         "main_assembly": main_output,
#                         "sub_assembly": sub_output
#                     }
#                 }
#             }, status=status.HTTP_200_OK)

#         except Exception as e:
#             return Response({
#                 "status": "false",
#                 "message": str(e)
#             }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class MainAssemblyShiftWiseProductionAPIView(APIView):

    def post(self, request):
        try:
            plant_id = request.data.get("plant_id")

            if not plant_id:
                return Response({"status": "false", "message": "plant_id is required"},
                                status=status.HTTP_400_BAD_REQUEST)

            query = """
                WITH

                -- all main assembly stations for the plant
                main_stations AS (
                    SELECT 
                        sm.id AS station_id,
                        mam.id AS assembly_id,
                        mam.main_assembly AS assembly_name
                    FROM station_mst sm
                    JOIN main_assembly_mst mam 
                        ON mam.id = sm.assembly_id
                    WHERE mam.plant = %s
                ),

                -- how many stations each main assembly has
                station_count AS (
                    SELECT assembly_id, COUNT(*) AS total_stations
                    FROM main_stations
                    GROUP BY assembly_id
                ),

                -- for each vehicle & assembly: how many distinct station records are completed (status = 2)
                vehicle_station_status AS (
                    SELECT 
                        ap.vehicle_id,
                        ms.assembly_id,
                        COUNT(DISTINCT ap.assembly_id) FILTER (WHERE ap.status = 2) AS completed_stations,
                        MIN(ap.start_time) AS first_start_time
                    FROM assembly_process ap
                    JOIN main_stations ms ON ms.assembly_id = ap.assembly_id
                    WHERE ap.assembly_type = 1
                    GROUP BY ap.vehicle_id, ms.assembly_id
                ),

                -- vehicles that completed all stations for that assembly
                completed_vehicles AS (
                    SELECT vss.assembly_id, vss.vehicle_id, vss.first_start_time
                    FROM vehicle_station_status vss
                    JOIN station_count sc ON sc.assembly_id = vss.assembly_id
                    WHERE vss.completed_stations = sc.total_stations
                ),

                -- map each completed vehicle to the shift using the vehicle's earliest start_time for that assembly
                vehicle_shifts AS (
                    SELECT 
                        cv.assembly_id,
                        cv.vehicle_id,
                        sh.shift_name
                    FROM completed_vehicles cv
                    JOIN shift_mst sh
                      ON sh.plant = %s
                     AND (
                          (sh.start_time < sh.end_time
                            AND cv.first_start_time::time BETWEEN sh.start_time AND sh.end_time)
                          OR
                          (sh.start_time > sh.end_time
                            AND (cv.first_start_time::time >= sh.start_time
                                 OR cv.first_start_time::time <= sh.end_time))
                      )
                )

                -- final: for each assembly and each shift, count distinct vehicles
                SELECT 
                    mam.id AS assembly_id,
                    mam.main_assembly AS assembly_name,
                    s.shift_name,
                    COALESCE(COUNT(DISTINCT vs.vehicle_id), 0) AS prod_count
                FROM main_assembly_mst mam
                CROSS JOIN shift_mst s
                LEFT JOIN vehicle_shifts vs
                       ON vs.assembly_id = mam.id
                      AND vs.shift_name = s.shift_name
                WHERE mam.plant = %s
                  AND s.plant = %s
                GROUP BY mam.id, mam.main_assembly, s.shift_name
                ORDER BY mam.main_assembly, s.shift_name;
            """

            # placeholders: [plant_id for main_stations, plant_id for vehicle_shifts.shift_mst,
            #                plant_id for final WHERE s.plant, plant_id for final mam.plant]
            with connection.cursor() as cursor:
                cursor.execute(query, [plant_id, plant_id, plant_id, plant_id])
                rows = cursor.fetchall()

            assembly_map = {}
            for asm_id, asm_name, shift, count in rows:
                if asm_id not in assembly_map:
                    assembly_map[asm_id] = {
                        "assembly_name": asm_name,
                        "shifts": []
                    }
                assembly_map[asm_id]["shifts"].append({
                    "shift_name": shift,
                    "production_count": count
                })

            return JsonResponse({
                "status": "true",
                "message": "Main assembly shift wise production fetched successfully",
                "data": list(assembly_map.values())
            })

        except Exception as e:
            return Response({"status": "false", "message": str(e)},
                            status=status.HTTP_500_INTERNAL_SERVER_ERROR)




class SubAssemblyShiftWiseProductionAPIView(APIView):

    def post(self, request):
        try:
            plant_id = request.data.get("plant_id")

            if not plant_id:
                return Response({"status": "false", "message": "plant_id is required"},
                                status=status.HTTP_400_BAD_REQUEST)

            query = """
                WITH

                -- all sub-assembly stations that belong to sub assemblies under main assemblies in the plant
                sub_stations AS (
                    SELECT 
                        sas.id AS station_id,
                        sam.id AS sub_assembly_id,
                        sam.name AS sub_assembly_name
                    FROM sub_assembly_station sas
                    JOIN sub_assembly_mst sam 
                        ON sam.id = sas.sub_assembly_id
                    -- join up to station_mst -> main_assembly_mst to filter by plant
                    JOIN station_mst sm ON sm.id = sam.station
                    JOIN main_assembly_mst mam ON mam.id = sm.assembly_id
                    WHERE mam.plant = %s
                ),

                -- how many stations each sub assembly has
                station_count AS (
                    SELECT sub_assembly_id, COUNT(*) AS total_stations
                    FROM sub_stations
                    GROUP BY sub_assembly_id
                ),

                -- for each vehicle & sub-assembly: how many distinct station records are completed (status = 2)
                vehicle_station_status AS (
                    SELECT 
                        ap.vehicle_id,
                        ss.sub_assembly_id,
                        COUNT(DISTINCT ap.assembly_id) FILTER (WHERE ap.status = 2) AS completed_stations,
                        MIN(ap.start_time) AS first_start_time
                    FROM assembly_process ap
                    JOIN sub_stations ss ON ss.station_id = ap.assembly_id
                    WHERE ap.assembly_type = 2
                    GROUP BY ap.vehicle_id, ss.sub_assembly_id
                ),

                -- vehicles that completed all stations for that sub-assembly
                completed_vehicles AS (
                    SELECT vss.sub_assembly_id AS assembly_id, vss.vehicle_id, vss.first_start_time
                    FROM vehicle_station_status vss
                    JOIN station_count sc ON sc.sub_assembly_id = vss.sub_assembly_id
                    WHERE vss.completed_stations = sc.total_stations
                ),

                -- map each completed vehicle to the shift using first_start_time
                vehicle_shifts AS (
                    SELECT 
                        cv.assembly_id,
                        cv.vehicle_id,
                        sh.shift_name
                    FROM completed_vehicles cv
                    JOIN shift_mst sh
                      ON sh.plant = %s
                     AND (
                          (sh.start_time < sh.end_time
                            AND cv.first_start_time::time BETWEEN sh.start_time AND sh.end_time)
                          OR
                          (sh.start_time > sh.end_time
                            AND (cv.first_start_time::time >= sh.start_time
                                 OR cv.first_start_time::time <= sh.end_time))
                      )
                )

                -- final: for each sub-assembly and each shift, count distinct vehicles
                SELECT 
                    sa.id AS sub_assembly_id,
                    sa.name AS sub_assembly_name,
                    s.shift_name,
                    COALESCE(COUNT(DISTINCT vs.vehicle_id), 0) AS prod_count
                FROM sub_assembly_mst sa
                JOIN station_mst sm ON sm.id = sa.station
                JOIN main_assembly_mst mam ON mam.id = sm.assembly_id
                CROSS JOIN shift_mst s
                LEFT JOIN vehicle_shifts vs
                       ON vs.assembly_id = sa.id
                      AND vs.shift_name = s.shift_name
                WHERE mam.plant = %s
                  AND s.plant = %s
                GROUP BY sa.id, sa.name, s.shift_name
                ORDER BY sa.name, s.shift_name;
            """

            # placeholders order: [plant_id for sub_stations mam.plant,
            #                      plant_id for vehicle_shifts.shift_mst,
            #                      plant_id for final mam.plant,
            #                      plant_id for final s.plant]
            with connection.cursor() as cursor:
                cursor.execute(query, [plant_id, plant_id, plant_id, plant_id])
                rows = cursor.fetchall()

            sub_map = {}
            for sub_id, sub_name, shift, count in rows:
                if sub_id not in sub_map:
                    sub_map[sub_id] = {
                        "sub_assembly_name": sub_name,
                        "shifts": []
                    }
                sub_map[sub_id]["shifts"].append({
                    "shift_name": shift,
                    "production_count": count
                })

            return JsonResponse({
                "status": "true",
                "message": "Sub assembly shift wise production fetched successfully",
                "data": list(sub_map.values())
            })

        except Exception as e:
            return Response({"status": "false", "message": str(e)},
                            status=status.HTTP_500_INTERNAL_SERVER_ERROR)






# class TargetActualProductionAPIView(APIView):

#     def post(self, request):
#         try:
#             plant_id = request.data.get("plant_id")

#             if not plant_id:
#                 return Response({
#                     "status": "false",
#                     "message": "plant_id is required"
#                 }, status=status.HTTP_400_BAD_REQUEST)

#             query = """
#                 ---------------------------------------------------------------------
#                 -- MAIN ASSEMBLY (Show all even if no production)
#                 ---------------------------------------------------------------------
#                 SELECT 
#                     'MAIN' AS type,
#                     mam.id AS assembly_id,
#                     mam.main_assembly AS assembly_name,
#                     COALESCE(COUNT(ap.id), 0) AS target_production,
#                     COALESCE(COUNT(CASE WHEN ap.status = 3 THEN 1 END), 0) AS actual_production
#                 FROM main_assembly_mst mam
#                 LEFT JOIN assembly_process ap
#                        ON ap.assembly_id = mam.id
#                       AND ap.assembly_type = 1
#                 WHERE mam.plant = %s
#                 GROUP BY mam.id, mam.main_assembly

#                 UNION ALL

#                 ---------------------------------------------------------------------
#                 -- SUB ASSEMBLY (Show all even if no production)
#                 ---------------------------------------------------------------------
#                 SELECT 
#                     'SUB' AS type,
#                     sam.id AS assembly_id,
#                     sam.name AS assembly_name,
#                     COALESCE(COUNT(ap.id), 0) AS target_production,
#                     COALESCE(COUNT(CASE WHEN ap.status = 3 THEN 1 END), 0) AS actual_production
#                 FROM sub_assembly_mst sam
#                 JOIN station_mst sm ON sm.id = sam.station
#                 JOIN main_assembly_mst mam ON mam.id = sm.assembly_id
#                 LEFT JOIN assembly_process ap 
#                        ON ap.assembly_id = sam.id
#                       AND ap.assembly_type = 2
#                 WHERE mam.plant = %s
#                 GROUP BY sam.id, sam.name
#                 ORDER BY type, assembly_name;
#             """

#             with connection.cursor() as cursor:
#                 cursor.execute(query, [plant_id, plant_id])
#                 rows = cursor.fetchall()

#             main_labels = []
#             sub_labels = []

#             main_data = []
#             sub_data = []

#             for row in rows:
#                 a_type, assembly_id, assembly_name, target, actual = row

#                 if a_type == "MAIN":
#                     main_labels.append(assembly_name)
#                     main_data.append({
#                         "assembly_id": assembly_id,
#                         "name": assembly_name,
#                         "target": target,
#                         "actual": actual
#                     })
#                 else:
#                     sub_labels.append(assembly_name)
#                     sub_data.append({
#                         "assembly_id": assembly_id,
#                         "name": assembly_name,
#                         "target": target,
#                         "actual": actual
#                     })

#             return Response({
#                 "status": "true",
#                 "message": "All assemblies production fetched successfully",
#                 "data": {
#                     "labels": {
#                         "main": main_labels,
#                         "sub": sub_labels
#                     },
#                     "counts": {
#                         "main": main_data,
#                         "sub": sub_data
#                     }
#                 }
#             }, status=status.HTTP_200_OK)

#         except Exception as e:
#             return Response({
#                 "status": "false",
#                 "message": str(e)
#             }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class MainAssemblyProductionAPIView(APIView):
    def post(self, request):
        try:
            plant_id = request.data.get("plant_id")

            if not plant_id:
                return Response({
                    "status": "false",
                    "message": "plant_id is required"
                }, status=status.HTTP_400_BAD_REQUEST)

            query = """
                WITH required_stations AS (
                    SELECT 
                        mam.id AS assembly_id,
                        COUNT(sm.id) AS total_stations
                    FROM main_assembly_mst mam
                    JOIN station_mst sm ON sm.assembly_id = mam.id
                    WHERE mam.plant = %s
                    GROUP BY mam.id
                ),

                vehicle_station_status AS (
                    SELECT
                        ap.vehicle_id,
                        ap.assembly_id,
                        COUNT(*) FILTER (WHERE ap.status = 2) AS completed_stations
                    FROM assembly_process ap
                    WHERE ap.assembly_type = 1
                    GROUP BY ap.vehicle_id, ap.assembly_id
                ),

                actual_production AS (
                    SELECT
                        vss.assembly_id,
                        COUNT(*) AS actual_count
                    FROM vehicle_station_status vss
                    JOIN required_stations rs
                        ON rs.assembly_id = vss.assembly_id
                       AND vss.completed_stations = rs.total_stations
                    GROUP BY vss.assembly_id
                )

                SELECT  
                    mam.id AS assembly_id,
                    mam.main_assembly AS assembly_name,
                    COUNT(ap.id) AS target_production,
                    COALESCE(apd.actual_count, 0) AS actual_production
                FROM main_assembly_mst mam
                LEFT JOIN assembly_process ap
                    ON ap.assembly_id = mam.id
                    AND ap.assembly_type = 1
                LEFT JOIN actual_production apd
                    ON apd.assembly_id = mam.id
                WHERE mam.plant = %s
                GROUP BY mam.id, mam.main_assembly, apd.actual_count
                ORDER BY mam.main_assembly;
            """

            with connection.cursor() as cursor:
                cursor.execute(query, [plant_id, plant_id])
                rows = cursor.fetchall()

            labels = []
            counts = []

            for assembly_id, assembly_name, target, actual in rows:
                labels.append(assembly_name)
                counts.append({
                    "assembly_id": assembly_id,
                    "name": assembly_name,
                    "target": target,
                    "actual": actual
                })

            return Response({
                "status": "true",
                "message": "Main assembly production fetched successfully",
                "data": {"labels": labels, "counts": counts}
            })

        except Exception as e:
            return Response({
                "status": "false",
                "message": str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)



class SubAssemblyProductionAPIView(APIView):
    def post(self, request):
        try:
            plant_id = request.data.get("plant_id")

            if not plant_id:
                return Response({
                    "status": "false",
                    "message": "plant_id is required"
                }, status=status.HTTP_400_BAD_REQUEST)

            query = """
                WITH required_stations AS (
                    SELECT 
                        sam.id AS sub_assembly_id,
                        COUNT(sas.id) AS total_stations
                    FROM sub_assembly_mst sam
                    JOIN station_mst sm ON sm.id = sam.station
                    JOIN main_assembly_mst mam ON mam.id = sm.assembly_id
                    JOIN sub_assembly_station sas 
                        ON sas.sub_assembly_id = sam.id   -- FIXED COLUMN
                    WHERE mam.plant = %s
                    GROUP BY sam.id
                ),

                vehicle_station_status AS (
                    SELECT
                        ap.vehicle_id,
                        ap.assembly_id AS sub_assembly_id,
                        COUNT(*) FILTER (WHERE ap.status = 2) AS completed_stations
                    FROM assembly_process ap
                    WHERE ap.assembly_type = 2
                    GROUP BY ap.vehicle_id, ap.assembly_id
                ),

                actual_production AS (
                    SELECT
                        vss.sub_assembly_id,
                        COUNT(*) AS actual_count
                    FROM vehicle_station_status vss
                    JOIN required_stations rs
                      ON rs.sub_assembly_id = vss.sub_assembly_id
                     AND vss.completed_stations = rs.total_stations
                    GROUP BY vss.sub_assembly_id
                )

                SELECT
                    sam.id AS assembly_id,
                    sam.name AS assembly_name,
                    COUNT(ap.id) AS target_production,
                    COALESCE(apd.actual_count, 0) AS actual_production
                FROM sub_assembly_mst sam
                JOIN station_mst sm ON sm.id = sam.station
                JOIN main_assembly_mst mam ON mam.id = sm.assembly_id
                LEFT JOIN assembly_process ap
                       ON ap.assembly_id = sam.id
                      AND ap.assembly_type = 2
                LEFT JOIN actual_production apd
                       ON apd.sub_assembly_id = sam.id
                WHERE mam.plant = %s
                GROUP BY sam.id, sam.name, apd.actual_count
                ORDER BY sam.name;
            """

            with connection.cursor() as cursor:
                cursor.execute(query, [plant_id, plant_id])
                rows = cursor.fetchall()

            labels = []
            counts = []

            for assembly_id, assembly_name, target, actual in rows:
                labels.append(assembly_name)
                counts.append({
                    "assembly_id": assembly_id,
                    "name": assembly_name,
                    "target": target,
                    "actual": actual
                })

            return Response({
                "status": "true",
                "message": "Sub assembly production fetched successfully",
                "data": {
                    "labels": labels,
                    "counts": counts
                }
            })

        except Exception as e:
            return Response({
                "status": "false",
                "message": str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)




# class LossCountAPIView(APIView):

#     def post(self, request):
#         try:
#             plant_id = request.data.get("plant_id")

#             if not plant_id:
#                 return Response({
#                     "status": "false",
#                     "message": "plant_id is required"
#                 }, status=status.HTTP_400_BAD_REQUEST)

#             query = """
#                 ---------------------------------------------------------------------
#                 -- MAIN ASSEMBLY LOSS COUNTS (4M)
#                 ---------------------------------------------------------------------
#                 SELECT 
#                     'MAIN' AS type,
#                     mam.id AS assembly_id,
#                     mam.main_assembly AS assembly_name,
#                     lt.loss_name,
#                     COALESCE(COUNT(al.id), 0) AS loss_count
#                 FROM main_assembly_mst mam
#                 LEFT JOIN assembly_process ap
#                        ON ap.assembly_id = mam.id
#                       AND ap.assembly_type = 1
#                 LEFT JOIN assembly_losses al 
#                        ON al.assembly_process_id = ap.id
#                 LEFT JOIN loss_type lt 
#                        ON lt.id = al.loss_type_id
#                 WHERE mam.plant = %s
#                 GROUP BY mam.id, mam.main_assembly, lt.loss_name

#                 UNION ALL
#                 SELECT 
#                     'SUB' AS type,
#                     sam.id AS assembly_id,
#                     sam.name AS assembly_name,
#                     lt.loss_name,
#                     COALESCE(COUNT(al.id), 0) AS loss_count
#                 FROM sub_assembly_mst sam
#                 JOIN station_mst sm ON sm.id = sam.station
#                 JOIN main_assembly_mst mam ON mam.id = sm.assembly_id
#                 LEFT JOIN assembly_process ap
#                        ON ap.assembly_id = sam.id
#                       AND ap.assembly_type = 2
#                 LEFT JOIN assembly_losses al 
#                        ON al.assembly_process_id = ap.id
#                 LEFT JOIN loss_type lt 
#                        ON lt.id = al.loss_type_id
#                 WHERE mam.plant = %s
#                 GROUP BY sam.id, sam.name, lt.loss_name

#                 ORDER BY type, assembly_name, loss_name;
#             """

#             with connection.cursor() as cursor:
#                 cursor.execute(query, [plant_id, plant_id])
#                 rows = cursor.fetchall()

#             main_output = {}
#             sub_output = {}

#             for type_, assembly_id, name, loss_name, loss_count in rows:
#                 loss_name = loss_name if loss_name else "No Loss"

#                 entry = {
#                     "assembly_id": assembly_id,
#                     "assembly_name": name,
#                     "loss_name": loss_name,
#                     "loss_count": loss_count
#                 }

#                 if type_ == "MAIN":
#                     main_output.setdefault(name, []).append(entry)
#                 else:
#                     sub_output.setdefault(name, []).append(entry)

#             return Response({
#                 "status": "true",
#                 "message": "4M loss count fetched successfully",
#                 "data": {
#                     "main_assembly": main_output,
#                     "sub_assembly": sub_output
#                 }
#             }, status=status.HTTP_200_OK)

#         except Exception as e:
#             return JsonResponse({
#                 "status": "false",
#                 "message": str(e)
#             }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class MainAssemblyLossCountAPIView(APIView):
    def post(self, request):
        try:
            plant_id = request.data.get("plant_id")

            if not plant_id:
                return Response({
                    "status": "false",
                    "message": "plant_id is required"
                }, status=status.HTTP_400_BAD_REQUEST)

            # Get all loss types
            loss_query = "SELECT loss_name FROM loss_type ORDER BY id ASC"
            with connection.cursor() as cursor:
                cursor.execute(loss_query)
                loss_rows = cursor.fetchall()

            loss_name_map = {row[0].lower(): row[0] for row in loss_rows}
            main_assembly_losses = {key: 0 for key in loss_name_map.keys()}

            # Query for MAIN assembly losses (assembly_type = 1)
            # Uses: assembly_losses → station_mst → main_assembly_mst → plant
            main_query = """
                SELECT 
                    lt.loss_name,
                    COUNT(al.id) AS loss_count
                FROM assembly_losses al
                JOIN loss_type lt ON lt.id = al.loss_type_id
                JOIN station_mst sm ON sm.id = al.station
                JOIN main_assembly_mst mam ON mam.id = sm.assembly_id
                WHERE mam.plant = %s AND al.assembly_type = 1
                GROUP BY lt.loss_name
                ORDER BY lt.loss_name;
            """

            with connection.cursor() as cursor:
                # Get main assembly losses
                cursor.execute(main_query, [plant_id])
                main_rows = cursor.fetchall()

            # Process main assembly results
            for loss_name, count in main_rows:
                key = loss_name.lower()
                if key in main_assembly_losses:
                    main_assembly_losses[key] = count

            # Format output
            main_output = [
                {"loss_name": loss_name_map[k], "loss_count": v}
                for k, v in main_assembly_losses.items()
            ]

            return Response({
                "status": "true",
                "message": "Main assembly 4M loss count fetched successfully",
                "data": {
                    "main_assembly": main_output
                }
            }, status=status.HTTP_200_OK)

        except Exception as e:
            return Response({
                "status": "false",
                "message": str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# class LossCountAPIView(APIView):

#     def post(self, request):
#         try:
#             plant_id = request.data.get("plant_id")

#             if not plant_id:
#                 return Response({
#                     "status": "false",
#                     "message": "plant_id is required"
#                 }, status=status.HTTP_400_BAD_REQUEST)

#             loss_query = "SELECT loss_name FROM loss_type ORDER BY id ASC"
#             with connection.cursor() as cursor:
#                 cursor.execute(loss_query)
#                 loss_rows = cursor.fetchall()

#             loss_name_map = {row[0].lower(): row[0] for row in loss_rows}

#             default_losses = {key: 0 for key in loss_name_map.keys()}

#             main = default_losses.copy()
#             sub = default_losses.copy()


#             query = """
#                 SELECT 
#                     CASE 
#                         WHEN al.assembly_type = 1 THEN 'MAIN'
#                         WHEN al.assembly_type = 2 THEN 'SUB'
#                     END AS type,
#                     lt.loss_name,
#                     COUNT(al.id) AS loss_count
#                 FROM assembly_losses al
#                 JOIN loss_type lt 
#                     ON lt.id = al.loss_type_id
#                 JOIN main_assembly_mst am 
#                     ON am.id = al.station
#                 WHERE am.plant = %s
#                 GROUP BY type, lt.loss_name
#                 ORDER BY type, lt.loss_name;
#             """

#             with connection.cursor() as cursor:
#                 cursor.execute(query, [plant_id])
#                 rows = cursor.fetchall()

#             for assembly_type, loss_name, loss_count in rows:
#                 key = loss_name.lower()

#                 if assembly_type == "MAIN" and key in main:
#                     main[key] = loss_count

#                 if assembly_type == "SUB" and key in sub:
#                     sub[key] = loss_count

#             main_output = [
#                 {"loss_name": loss_name_map[k], "loss_count": v}
#                 for k, v in main.items()
#             ]

#             sub_output = [
#                 {"loss_name": loss_name_map[k], "loss_count": v}
#                 for k, v in sub.items()
#             ]

#             return Response({
#                 "status": "true",
#                 "message": "4M loss count fetched successfully",
#                 "data": {
#                     "main_assembly": main_output,
#                     "sub_assembly": sub_output
#                 }
#             }, status=status.HTTP_200_OK)

#         except Exception as e:
#             return JsonResponse({
#                 "status": "false",
#                 "message": str(e)
#             }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class SubAssemblyLossCountAPIView(APIView):
    def post(self, request):
        try:
            plant_id = request.data.get("plant_id")

            if not plant_id:
                return Response({
                    "status": "false",
                    "message": "plant_id is required"
                }, status=status.HTTP_400_BAD_REQUEST)

            # Get all loss types
            loss_query = "SELECT loss_name FROM loss_type ORDER BY id ASC"
            with connection.cursor() as cursor:
                cursor.execute(loss_query)
                loss_rows = cursor.fetchall()

            loss_name_map = {row[0].lower(): row[0] for row in loss_rows}
            sub_assembly_losses = {key: 0 for key in loss_name_map.keys()}

            # Query for SUB assembly losses (assembly_type = 2)
            # Uses: assembly_losses → sub_assembly_station → sub_assembly_mst → station_mst → main_assembly_mst → plant
            sub_query = """
                SELECT 
                    lt.loss_name,
                    COUNT(al.id) AS loss_count
                FROM assembly_losses al
                JOIN loss_type lt ON lt.id = al.loss_type_id
                JOIN sub_assembly_station sas ON sas.id = al.station
                JOIN sub_assembly_mst sam ON sam.id = sas.sub_assembly_id
                JOIN station_mst sm ON sm.id = sam.station  -- This links sub_assembly_mst to station_mst
                JOIN main_assembly_mst mam ON mam.id = sm.assembly_id
                WHERE mam.plant = %s AND al.assembly_type = 2
                GROUP BY lt.loss_name
                ORDER BY lt.loss_name;
            """

            with connection.cursor() as cursor:
                # Get sub assembly losses  
                cursor.execute(sub_query, [plant_id])
                sub_rows = cursor.fetchall()

            # Process sub assembly results
            for loss_name, count in sub_rows:
                key = loss_name.lower()
                if key in sub_assembly_losses:
                    sub_assembly_losses[key] = count

            # Format output
            sub_output = [
                {"loss_name": loss_name_map[k], "loss_count": v}
                for k, v in sub_assembly_losses.items()
            ]

            return Response({
                "status": "true",
                "message": "Sub assembly 4M loss count fetched successfully",
                "data": {
                    "sub_assembly": sub_output
                }
            }, status=status.HTTP_200_OK)

        except Exception as e:
            return Response({
                "status": "false",
                "message": str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class PlantDashboardAPIView(APIView):

    def post(self, request):
        try:
            plant_id = request.data.get("plant_id")

            if not plant_id:
                return Response({
                    "status": "false",
                    "message": "plant_id is required"
                }, status=status.HTTP_400_BAD_REQUEST)

            query = """
                WITH main_req AS (
                    SELECT 
                        mam.id AS main_id,
                        COUNT(sm.id) AS total_main_stations
                    FROM main_assembly_mst mam
                    JOIN station_mst sm ON sm.assembly_id = mam.id
                    WHERE mam.plant = %s
                    GROUP BY mam.id
                ),

                sub_req AS (
                    SELECT
                        sam.id AS sub_id,
                        COUNT(sas.id) AS total_sub_stations
                    FROM sub_assembly_mst sam
                    JOIN station_mst sm ON sm.id = sam.station
                    JOIN main_assembly_mst mam ON mam.id = sm.assembly_id
                    JOIN sub_assembly_station sas ON sas.sub_assembly_id = sam.id
                    WHERE mam.plant = %s
                    GROUP BY sam.id
                ),

                vehicle_main_completed AS (
                    SELECT
                        ap.vehicle_id,
                        ap.assembly_id AS main_id,
                        COUNT(*) FILTER (WHERE ap.status = 2) AS completed_stations
                    FROM assembly_process ap
                    WHERE ap.assembly_type = 1
                    GROUP BY ap.vehicle_id, ap.assembly_id
                ),

                vehicle_main_ok AS (
                    SELECT vmc.vehicle_id
                    FROM vehicle_main_completed vmc
                    JOIN main_req mr 
                      ON mr.main_id = vmc.main_id
                     AND vmc.completed_stations = mr.total_main_stations
                ),

                vehicle_sub_completed AS (
                    SELECT
                        ap.vehicle_id,
                        ap.assembly_id AS sub_id,
                        COUNT(*) FILTER (WHERE ap.status = 2) AS completed_stations
                    FROM assembly_process ap
                    WHERE ap.assembly_type = 2
                    GROUP BY ap.vehicle_id, ap.assembly_id
                ),

                vehicle_sub_ok AS (
                    SELECT vsc.vehicle_id
                    FROM vehicle_sub_completed vsc
                    JOIN sub_req sr 
                      ON sr.sub_id = vsc.sub_id
                     AND vsc.completed_stations = sr.total_sub_stations
                ),

                fully_completed AS (
                    SELECT DISTINCT vehicle_id
                    FROM vehicle_main_ok
                    INTERSECT
                    SELECT DISTINCT vehicle_id
                    FROM vehicle_sub_ok
                ),

                total_vehicles AS (
                    SELECT COUNT(DISTINCT vehicle_id) AS total_count
                    FROM assembly_process
                ),

                loss_data AS (
                    SELECT COUNT(*) AS loss_count
                    FROM assembly_losses al
                    JOIN station_mst sm ON sm.id = al.station
                    JOIN main_assembly_mst mam ON mam.id = sm.assembly_id
                    WHERE mam.plant = %s
                ),

                high_loss AS (
                    SELECT 
                        lt.id AS loss_type_id,
                        lt.loss_name,
                        COUNT(*) AS cnt
                    FROM assembly_losses al
                    JOIN loss_type lt ON lt.id = al.loss_type_id
                    JOIN station_mst sm ON sm.id = al.station
                    JOIN main_assembly_mst mam ON mam.id = sm.assembly_id
                    WHERE mam.plant = %s
                    GROUP BY lt.id, lt.loss_name
                    ORDER BY cnt DESC
                    LIMIT 1
                )

                SELECT 
                    (SELECT COUNT(*) FROM fully_completed) AS total_produced,
                    (SELECT loss_count FROM loss_data) AS loss_count,
                    (SELECT total_count FROM total_vehicles) AS total,
                    hl.loss_type_id,
                    hl.loss_name,
                    hl.cnt
                FROM high_loss hl;
            """

            with connection.cursor() as cursor:
                cursor.execute(query, [plant_id, plant_id, plant_id, plant_id])
                row = cursor.fetchone()

            total_produced, loss_count, total_count, loss_type_id, loss_name, high_loss_count = row

            completion_rate = round((total_produced / total_count) * 100, 2) if total_count else 0

            return JsonResponse({
                "status": "true",
                "message": "Plant dashboard data fetched successfully",
                "data": {
                    "total_produced": total_produced,
                    "loss_count": loss_count,
                    "completion_rate": completion_rate,
                    "high_value_loss": {
                        "loss_type_id": loss_type_id,
                        "loss_name": loss_name,
                        "count": high_loss_count
                    }
                }
            })

        except Exception as e:
            return JsonResponse({
                "status": "false",
                "message": str(e)
            })
