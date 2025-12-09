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


# class ProductionDashboard(APIView):
    # def get(self, request):
    #     try:
    #         kolkata_tz = pytz.timezone("Asia/Kolkata")
    #         now = timezone.now().astimezone(kolkata_tz)
    #         today = now.date()
    #         current_time = now.time()

    #         # Helper functions for safe conversions
    #         def safe_float(value, default=0.0):
    #             try:
    #                 return float(value) if value is not None else default
    #             except (TypeError, ValueError):
    #                 return default

    #         def safe_int(value, default=0):
    #             try:
    #                 return int(value) if value is not None else default
    #             except (TypeError, ValueError):
    #                 return default

    #         # --- Assembly Line Efficiency ---
    #         assembly_line_efficiency = 0.0
    #         with connection.cursor() as cursor:
    #             cursor.execute(
    #                 """
    #                 WITH process_data AS (
    #                     SELECT 
    #                         ap.station_id,
    #                         SUM(EXTRACT(EPOCH FROM (ap.end_time - ap.start_time)) / 60.0) AS task_time
    #                     FROM assembly_process ap
    #                     JOIN vehicle_mst vm ON ap.vehicle_id = vm.id
    #                     WHERE ap.end_time IS NOT NULL
    #                     AND DATE(ap.start_time) = %s
    #                     AND vm.is_active = TRUE
    #                     GROUP BY ap.station_id
    #                 )
    #                 SELECT 
    #                     SUM(task_time) AS total_task_time,
    #                     COUNT(DISTINCT station_id) AS total_workstations
    #                 FROM process_data;
    #                 """,
    #                 [today],
    #             )

    #             row = cursor.fetchone()
    #             total_task_time = safe_float(row[0]) if row else 0.0
    #             total_workstations = safe_int(row[1]) if row else 0

    #             cursor.execute("SELECT AVG(time) FROM station_mapping;")
    #             cycle_time_row = cursor.fetchone()
    #             cycle_time = safe_float(cycle_time_row[0]) if cycle_time_row else 0.0

    #             if total_workstations > 0 and cycle_time > 0:
    #                 assembly_line_efficiency = (
    #                     total_task_time / (total_workstations * cycle_time)
    #                 ) * 100
    #             else:
    #                 assembly_line_efficiency = 0.0

    #         # --- APQ Percentage ---
    #         availability = 0.0
    #         performance = 0.0
    #         quality = 0.0
    #         apq_percentage = 0.0
            
    #         with connection.cursor() as cursor:
    #             # Planned time calculation
    #             cursor.execute(
    #                 """
    #                 SELECT 
    #                     SUM(
    #                         CASE 
    #                             WHEN end_time < start_time THEN 
    #                                 EXTRACT(EPOCH FROM (end_time - start_time + INTERVAL '1 day'))
    #                             ELSE 
    #                                 EXTRACT(EPOCH FROM (end_time - start_time))
    #                         END
    #                     ) AS total_planned_seconds
    #                 FROM shift_mst
    #                 WHERE is_active = TRUE;
    #                 """
    #             )
    #             row = cursor.fetchone()
    #             planned_seconds = safe_float(row[0])
    #             planned_minutes = planned_seconds / 60.0 if planned_seconds > 0 else 0.0

    #             # Operating time calculation
    #             cursor.execute(
    #                 """
    #                 SELECT 
    #                     SUM(EXTRACT(EPOCH FROM (ap.end_time - ap.start_time))) AS total_actual_seconds
    #                 FROM assembly_process ap
    #                 JOIN vehicle_mst vm ON ap.vehicle_id = vm.id
    #                 WHERE ap.status = 2
    #                 AND ap.end_time IS NOT NULL
    #                 AND DATE(ap.start_time) = %s
    #                 AND vm.is_active = TRUE;
    #                 """,
    #                 [today],
    #             )
    #             row = cursor.fetchone()
    #             operating_seconds = safe_float(row[0])
    #             operating_minutes = operating_seconds / 60.0 if operating_seconds > 0 else 0.0

    #             # Total pieces calculation
    #             cursor.execute(
    #                 """
    #                 SELECT COUNT(DISTINCT ap.vehicle_id)
    #                 FROM assembly_process ap
    #                 JOIN vehicle_mst vm ON ap.vehicle_id = vm.id
    #                 WHERE ap.status = 2
    #                 AND ap.end_time IS NOT NULL
    #                 AND DATE(ap.start_time) = %s
    #                 AND vm.is_active = TRUE;
    #                 """,
    #                 [today],
    #             )
    #             row = cursor.fetchone()
    #             total_pieces = safe_int(row[0])

    #             # Ideal time calculation
    #             cursor.execute(
    #                 """
    #                 SELECT 
    #                     SUM(sm.time) AS total_ideal_minutes
    #                 FROM assembly_process ap
    #                 JOIN station_mapping sm 
    #                     ON ap.station_id = sm.station_id 
    #                     AND ap.vehicle_id = sm.vehicle_id
    #                 JOIN vehicle_mst vm ON ap.vehicle_id = vm.id
    #                 WHERE ap.status = 2
    #                 AND ap.end_time IS NOT NULL
    #                 AND DATE(ap.start_time) = %s
    #                 AND vm.is_active = TRUE;
    #                 """,
    #                 [today],
    #             )
    #             row = cursor.fetchone()
    #             total_ideal_minutes = safe_float(row[0])

    #             # Good pieces calculation
    #             cursor.execute(
    #                 """
    #                 SELECT COUNT(DISTINCT ap.vehicle_id)
    #                 FROM assembly_process ap
    #                 JOIN vehicle_mst vm ON ap.vehicle_id = vm.id
    #                 WHERE ap.status = 2
    #                 AND ap.end_time IS NOT NULL
    #                 AND DATE(ap.start_time) = %s
    #                 AND vm.is_active = TRUE
    #                 AND ap.vehicle_id NOT IN (
    #                     SELECT DISTINCT vehicle_id
    #                     FROM assembly_process
    #                     WHERE status = 3
    #                         AND DATE(start_time) = %s
    #                 );
    #                 """,
    #                 [today, today],
    #             )
    #             row = cursor.fetchone()
    #             good_pieces = safe_int(row[0])

    #             # APQ Calculations
    #             availability = (
    #                 min(operating_minutes / planned_minutes, 1.0)
    #                 if planned_minutes > 0
    #                 else 0.0
    #             )
    #             performance = (
    #                 min(total_ideal_minutes / operating_minutes, 1.0)
    #                 if operating_minutes > 0
    #                 else 0.0
    #             )
    #             quality = good_pieces / total_pieces if total_pieces > 0 else 0.0

    #             apq_percentage = round(availability * performance * quality * 100, 2)

    #         # --- Alerts ---
    #         alerts = []
    #         with connection.cursor() as cursor:
    #             cursor.execute(
    #                 """
    #                 SELECT 
    #                     sm.station_name,
    #                     al.remarks
    #                 FROM assembly_losses al
    #                 JOIN assembly_process ap ON al.assembly_process_id = ap.id
    #                 JOIN station_mst sm ON ap.station_id = sm.id
    #                 WHERE al.remarks IS NOT NULL 
    #                 AND TRIM(al.remarks) != ''
    #                 AND DATE(al.updated_at) = %s 
    #                 ORDER BY al.updated_at DESC
    #                 LIMIT 5;
    #                 """,
    #                 [today],
    #             )
    #             rows = cursor.fetchall()
    #             for row in rows:
    #                 if row:
    #                     station_name = row[0] or "Unknown Station"
    #                     remarks = (row[1] or "No details").strip()
    #                     alerts.append({"station": station_name, "issue": remarks})

    #         # --- Active Shifts & Shift-wise Production ---
    #         active_shifts = []
    #         with connection.cursor() as cursor:
    #             cursor.execute(
    #                 """
    #                 SELECT id, shift_name, start_time, end_time
    #                 FROM shift_mst
    #                 WHERE is_active = TRUE
    #                 ORDER BY id
    #             """
    #             )
    #             for row in cursor.fetchall():
    #                 shift_id, shift_name, start_time, end_time = row
    #                 if isinstance(start_time, datetime):
    #                     start_time = start_time.time()
    #                 if isinstance(end_time, datetime):
    #                     end_time = end_time.time()
    #                 crosses_midnight = end_time < start_time if end_time and start_time else False
    #                 is_current = False
                    
    #                 if start_time and end_time:
    #                     if (
    #                         not crosses_midnight and start_time <= current_time <= end_time
    #                     ) or (
    #                         crosses_midnight
    #                         and (current_time >= start_time or current_time <= end_time)
    #                     ):
    #                         is_current = True
                    
    #                 active_shifts.append(
    #                     {
    #                         "id": shift_id,
    #                         "name": shift_name,
    #                         "start_time": (
    #                             start_time.isoformat() if start_time else None
    #                         ),
    #                         "end_time": end_time.isoformat() if end_time else None,
    #                         "crosses_midnight": crosses_midnight,
    #                         "is_current": is_current,
    #                     }
    #                 )

    #         station_id_to_name = {}
    #         with connection.cursor() as cursor:
    #             cursor.execute("SELECT id, station_name FROM station_mst")
    #             for sid, sname in cursor.fetchall():
    #                 station_id_to_name[sid] = sname

    #         station_shift_counts = defaultdict(dict)
    #         for shift in active_shifts:
    #             with connection.cursor() as cursor:
    #                 if shift["crosses_midnight"]:
    #                     cursor.execute(
    #                         """
    #                         SELECT station_id, COUNT(*)
    #                         FROM assembly_process
    #                         WHERE (start_time::time >= %s AND DATE(start_time) = %s)
    #                            OR (start_time::time <= %s AND DATE(start_time) = %s)
    #                         GROUP BY station_id
    #                     """,
    #                         [
    #                             shift["start_time"],
    #                             today,
    #                             shift["end_time"],
    #                             today + timedelta(days=1),
    #                         ],
    #                     )
    #                 else:
    #                     cursor.execute(
    #                         """
    #                         SELECT station_id, COUNT(*)
    #                         FROM assembly_process
    #                         WHERE start_time::time BETWEEN %s AND %s
    #                           AND DATE(start_time) = %s
    #                         GROUP BY station_id
    #                     """,
    #                         [shift["start_time"], shift["end_time"], today],
    #                     )
    #                 rows = cursor.fetchall()
    #                 for station_id, count in rows:
    #                     station_shift_counts[station_id][shift["name"]] = count

    #         shift_wise_production = {}
    #         for station_id, shift_data in station_shift_counts.items():
    #             station_name = station_id_to_name.get(
    #                 station_id, f"Station{station_id}"
    #             )
    #             shift_wise_production[station_name] = shift_data

    #         # --- Total Units Produced ---
    #         with connection.cursor() as cursor:
    #             cursor.execute(
    #                 "SELECT COUNT(*) FROM assembly_process WHERE status = 2;"
    #             )
    #             total_units = safe_int(cursor.fetchone()[0])

    #         # --- Target vs Actual Production ---
    #         with connection.cursor() as cursor:
    #             cursor.execute(
    #                 "SELECT id, station_name FROM station_mst WHERE is_active = TRUE ORDER BY id;"
    #             )
    #             stations = cursor.fetchall()
    #             station_names = {row[0]: row[1] for row in stations}

    #             cursor.execute(
    #                 """
    #                 SELECT ap.station_id, COUNT(*)
    #                 FROM assembly_process ap
    #                 JOIN vehicle_mst vm ON ap.vehicle_id = vm.id
    #                 WHERE ap.status = 2 AND vm.is_active = TRUE
    #                 GROUP BY ap.station_id;
    #             """
    #             )
    #             actual_counts = dict(cursor.fetchall())

    #             cursor.execute(
    #                 """
    #                 SELECT ap.station_id, COUNT(*)
    #                 FROM assembly_process ap
    #                 JOIN vehicle_mst vm ON ap.vehicle_id = vm.id
    #                 WHERE vm.is_active = TRUE
    #                 GROUP BY ap.station_id;
    #             """
    #             )
    #             target_counts = dict(cursor.fetchall())

    #             target_vs_actual = [
    #                 {
    #                     "station_id": sid,
    #                     "station": station_names.get(sid, f"Station{sid}"),
    #                     "target": target_counts.get(sid, 0),
    #                     "actual": actual_counts.get(sid, 0),
    #                 }
    #                 for sid in station_names.keys()
    #             ]

    #         # --- Cycle Time Analysis (Last 7 Days) ---
    #         now_date = datetime.now().date()
    #         monday = now_date - timedelta(days=now_date.weekday())
    #         week_days = [monday + timedelta(days=i) for i in range(7)]
    #         day_names = [day.strftime("%a") for day in week_days]

    #         cycle_time_analysis = []
    #         try:
    #             with connection.cursor() as cursor:
    #                 cursor.execute(
    #                     """
    #                     SELECT 
    #                         DATE(ap.start_time) AS process_date,
    #                         ap.station_id,
    #                         ap.id,
    #                         smt.station_name, 
    #                         EXTRACT(EPOCH FROM (ap.end_time - ap.start_time)) / 60.0 AS actual_minutes,
    #                         sm.time AS standard_minutes
    #                     FROM assembly_process ap
    #                     JOIN station_mapping sm 
    #                         ON ap.station_id = sm.station_id 
    #                         AND ap.vehicle_id = sm.vehicle_id
    #                     JOIN station_mst smt 
    #                         ON ap.station_id = smt.id
    #                     WHERE ap.status = 2
    #                     AND ap.end_time IS NOT NULL
    #                     AND DATE(ap.start_time) >= %s
    #                     AND DATE(ap.start_time) <= %s
    #                     ORDER BY DATE(ap.start_time), ap.station_id;
    #                     """,
    #                     [monday, monday + timedelta(days=6)],
    #                 )
    #                 records = cursor.fetchall()

    #             # Group by day → list of station records
    #             data_by_day = defaultdict(list)
    #             for row in records:
    #                 process_date = row[0]
    #                 station_id = row[1]
    #                 assemblyprocess_id = row[2]
    #                 station_name = row[3] or f"Station-{station_id}"
    #                 actual = safe_float(row[4])
    #                 standard = safe_float(row[5])

    #                 data_by_day[process_date].append({
    #                     "assemblyprocess_id": assemblyprocess_id,
    #                     "station_id": station_id,
    #                     "station_name": station_name,
    #                     "actual_time": actual,
    #                     "standard_time": standard,
    #                 })

    #             # Build final response for Mon–Sun
    #             for day, day_name in zip(week_days, day_names):
    #                 cycle_time_analysis.append({
    #                     "day": day_name,
    #                     "stations": data_by_day.get(day, [])
    #                 })
    #         except Exception as e:
    #             logger.error(f"Error in cycle time analysis: {str(e)}")
    #             # Provide default structure if there's an error
    #             for day_name in day_names:
    #                 cycle_time_analysis.append({
    #                     "day": day_name,
    #                     "stations": []
    #                 })

    #         # --- 4M Loss Distribution ---
    #         with connection.cursor() as cursor:
    #             cursor.execute(
    #                 """
    #                 SELECT 
    #                     lt.id,
    #                     lt.loss_name,
    #                     COUNT(al.id) AS value
    #                 FROM loss_type lt
    #                 LEFT JOIN assembly_losses al ON al.loss_type_id = lt.id
    #                 GROUP BY lt.id, lt.loss_name
    #                 ORDER BY lt.id;
    #             """
    #             )
    #             rows = cursor.fetchall()

    #         four_m_loss_distribution = [
    #             {
    #                 "loss_type_id": row[0],
    #                 "loss_name": row[1],
    #                 "total_loss_count": safe_int(row[2]),
    #             }
    #             for row in rows
    #         ]

    #         colour_code = ["#FF8A65", "#70bfc1ff", "#81C784", "#64B5F6"]
    #         for i, item in enumerate(four_m_loss_distribution):
    #             item["color"] = (
    #                 colour_code[i] if i < len(colour_code) else colour_code[-1]
    #             )

    #         # --- Rework Units by Shift ---
    #         stations = []
    #         with connection.cursor() as cursor:
    #             cursor.execute(
    #                 "SELECT id, station_name FROM station_mst WHERE is_active = TRUE ORDER BY id;"
    #             )
    #             stations = [{"id": row[0], "name": row[1]} for row in cursor.fetchall()]

    #         shifts = []
    #         with connection.cursor() as cursor:
    #             cursor.execute(
    #                 """
    #                 SELECT shift_name, start_time, end_time
    #                 FROM shift_mst
    #                 WHERE is_active = TRUE
    #                 ORDER BY start_time
    #                 LIMIT 3;
    #             """
    #             )
    #             for row in cursor.fetchall():
    #                 shift_name, start_time, end_time = row
    #                 if isinstance(start_time, datetime):
    #                     start_time = start_time.time()
    #                 if isinstance(end_time, datetime):
    #                     end_time = end_time.time()
    #                 shifts.append(
    #                     {
    #                         "name": shift_name,
    #                         "start_time": start_time,
    #                         "end_time": end_time,
    #                         "crosses_midnight": end_time < start_time if end_time and start_time else False,
    #                     }
    #                 )

    #         rework_units_by_shift = [
    #             {"station_id": s["id"], "station_name": s["name"]} for s in stations
    #         ]
    #         station_index = {s["id"]: i for i, s in enumerate(stations)}

    #         for idx, shift in enumerate(shifts):
    #             st = shift["start_time"]
    #             et = shift["end_time"]
    #             crosses_midnight = shift["crosses_midnight"]

    #             with connection.cursor() as cursor:
    #                 if crosses_midnight:
    #                     cursor.execute(
    #                         """
    #                         SELECT ap.station_id, COUNT(*)
    #                         FROM assembly_process ap
    #                         JOIN vehicle_mst vm ON ap.vehicle_id = vm.id
    #                         WHERE ap.status = 3
    #                         AND vm.is_active = TRUE
    #                         AND (
    #                             (ap.start_time::time >= %s AND DATE(ap.start_time) = %s)
    #                             OR
    #                             (ap.start_time::time <= %s AND DATE(ap.start_time) = %s)
    #                         )
    #                         GROUP BY ap.station_id;
    #                     """,
    #                         [st, today, et, today + timedelta(days=1)],
    #                     )
    #                 else:
    #                     cursor.execute(
    #                         """
    #                         SELECT ap.station_id, COUNT(*)
    #                         FROM assembly_process ap
    #                         JOIN vehicle_mst vm ON ap.vehicle_id = vm.id
    #                         WHERE ap.status = 3
    #                         AND vm.is_active = TRUE
    #                         AND ap.start_time::time >= %s
    #                         AND ap.start_time::time <= %s
    #                         AND DATE(ap.start_time) = %s
    #                         GROUP BY ap.station_id;
    #                     """,
    #                         [st, et, today],
    #                     )
    #                 counts = {row[0]: safe_int(row[1]) for row in cursor.fetchall()}
    #                 shift_key = f"shift{idx + 1}"
    #                 for station in stations:
    #                     sid = station["id"]
    #                     count = counts.get(sid, 0)
    #                     rework_units_by_shift[station_index[sid]][shift_key] = count

    #         # --- Top Performing Station ---
    #         top_performing = []
    #         with connection.cursor() as cursor:
    #             cursor.execute(
    #                 """
    #                 SELECT 
    #                     ap.vehicle_id,
    #                     vm.name,
    #                     vm.model_id,
    #                     EXTRACT(EPOCH FROM (ap.end_time - ap.start_time)) / 60.0 AS actual_minutes,
    #                     sm.time AS standard_minutes
    #                 FROM assembly_process ap
    #                 JOIN station_mapping sm 
    #                     ON ap.station_id = sm.station_id 
    #                     AND ap.vehicle_id = sm.vehicle_id
    #                 JOIN vehicle_mst vm 
    #                     ON ap.vehicle_id = vm.id
    #                 WHERE ap.status = 2
    #                 AND ap.end_time IS NOT NULL
    #                 AND vm.is_active = TRUE;
    #                 """
    #             )
    #             for row in cursor.fetchall():
    #                 vehicle_id = row[0]
    #                 vehicle_name = row[1] or "Unknown Vehicle"
    #                 model_id = row[2] or "Unknown Model"
    #                 actual = safe_float(row[3])
    #                 standard = safe_float(row[4])
                    
    #                 if actual > 0 and standard > 0 and actual <= standard:
    #                     performance_percent = round((standard / actual) * 100, 2)
    #                     top_performing.append(
    #                         {
    #                             "vehicle_id": str(vehicle_id),
    #                             "vehicle_model_id": model_id,
    #                             "vehicle_name": vehicle_name,
    #                             "performance": f"{performance_percent:.0f}%",
    #                         }
    #                     )

    #         top_performing.sort(
    #             key=lambda x: float(x["performance"].rstrip("%")), reverse=True
    #         )
    #         top_performing = top_performing[:5]

    #         # --- Inefficient Station ---
    #         inefficient = []
    #         seen_vehicle_ids = set()
    #         with connection.cursor() as cursor:
    #             cursor.execute(
    #                 """
    #                 SELECT 
    #                     ap.vehicle_id,
    #                     vm.name,
    #                     vm.model_id,
    #                     EXTRACT(EPOCH FROM (ap.end_time - ap.start_time)) / 60.0 AS actual_minutes,
    #                     sm.time AS standard_minutes,
    #                     ap.id AS assembly_process_id
    #                 FROM assembly_process ap
    #                 JOIN station_mapping sm 
    #                     ON ap.station_id = sm.station_id 
    #                     AND ap.vehicle_id = sm.vehicle_id
    #                 JOIN vehicle_mst vm 
    #                     ON ap.vehicle_id = vm.id
    #                 WHERE ap.status = 2
    #                 AND ap.end_time IS NOT NULL                            
    #                 AND vm.is_active = TRUE;
    #                 """
    #             )
    #             for row in cursor.fetchall():
    #                 vehicle_id = row[0]
    #                 vehicle_name = row[1] or "Unknown Vehicle"
    #                 model_id = row[2] or "Unknown Model"
    #                 actual = safe_float(row[3])
    #                 standard = safe_float(row[4])
    #                 assembly_process_id = row[5]

    #                 if actual > standard and vehicle_id not in seen_vehicle_ids:
    #                     seen_vehicle_ids.add(vehicle_id)
    #                     idle_time = round(actual - standard, 2)
    #                     cursor.execute(
    #                         """
    #                         SELECT remarks
    #                         FROM assembly_losses
    #                         WHERE assembly_process_id = %s
    #                         AND remarks IS NOT NULL
    #                         AND TRIM(remarks) != ''
    #                         ORDER BY id DESC
    #                         LIMIT 1;
    #                         """,
    #                         [assembly_process_id],
    #                     )
    #                     remark_row = cursor.fetchone()
    #                     reason = remark_row[0] if remark_row else "Cycle Time Exceeded"
    #                     inefficient.append(
    #                         {
    #                             "vehicle_id": str(vehicle_id),
    #                             "vehicle_model_id": model_id,
    #                             "vehicle_name": vehicle_name,
    #                             "idle_Time": f"{idle_time} mins",
    #                             "reason": reason,
    #                         }
    #                     )

    #             cursor.execute(
    #                 """
    #                 SELECT DISTINCT
    #                     ap.vehicle_id,
    #                     vm.name,
    #                     vm.model_id,
    #                     al.remarks
    #                 FROM assembly_losses al
    #                 JOIN assembly_process ap ON al.assembly_process_id = ap.id
    #                 JOIN vehicle_mst vm ON ap.vehicle_id = vm.id
    #                 WHERE vm.is_active = TRUE                           
    #                 AND al.remarks IS NOT NULL
    #                 AND TRIM(al.remarks) != '';
    #                 """,
    #             )
    #             for row in cursor.fetchall():
    #                 vehicle_id = row[0]
    #                 vehicle_name = row[1] or "Unknown Vehicle"
    #                 model_id = row[2] or "Unknown Model"
    #                 remarks = row[3] or "No reason provided"
    #                 if vehicle_id not in seen_vehicle_ids:
    #                     seen_vehicle_ids.add(vehicle_id)
    #                     inefficient.append(
    #                         {
    #                             "vehicle_id": str(vehicle_id),
    #                             "vehicle_model_id": model_id,
    #                             "vehicle_name": vehicle_name,
    #                             "idle_Time": "0 mins",
    #                             "reason": remarks,
    #                         }
    #                     )

    #         inefficient.sort(
    #             key=lambda x: (
    #                 float(x["idle_Time"].split()[0])
    #                 if "mins" in x["idle_Time"]
    #                 else 0
    #             ),
    #             reverse=True,
    #         )
    #         inefficient = inefficient[:5]

    #         data = {
    #             "total_units_produced": total_units,
    #             "assembly_line_efficiency": f"{assembly_line_efficiency:.0f}%",
    #             "apq": f"{apq_percentage:.0f}%",
    #             "alerts": alerts,
    #             "shift_wise_production": shift_wise_production,
    #             "target_vs_actual_production": target_vs_actual,
    #             "cycle_time_analysis": cycle_time_analysis,
    #             "four_m_loss_distribution": four_m_loss_distribution,
    #             "rework_units_by_shift": rework_units_by_shift,
    #             "top_performing_station": top_performing,
    #             "inefficient_station": inefficient,
    #         }

    #         return ApiResponse.success("Dashboard Data Fetch Successfully", "type_1", data)

    #     except Exception as e:
    #         logger.exception("ProductionDashboard API failed")
    #         return ApiResponse.exception_error("false", str(e))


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
                return Response({
                    "status": "false",
                    "message": "plant_id is required"
                }, status=status.HTTP_400_BAD_REQUEST)

            query = """
                WITH

                main_asm AS (
                    SELECT id, main_assembly AS name
                    FROM main_assembly_mst
                    WHERE plant = %s
                ),

                sub_asm AS (
                    SELECT sam.id, sam.name
                    FROM sub_assembly_mst sam
                    JOIN station_mst sm ON sm.id = sam.station
                    JOIN main_assembly_mst mam ON mam.id = sm.assembly_id
                    WHERE mam.plant = %s
                ),

                shifts AS (
                    SELECT shift_name, start_time, end_time
                    FROM shift_mst
                    WHERE plant = %s
                ),

                production AS (
                    SELECT 
                        CASE WHEN ap.assembly_type = 1 THEN 'MAIN' ELSE 'SUB' END AS a_type,
                        ap.assembly_id,
                        sh.shift_name,
                        COUNT(*) AS prod_count
                    FROM assembly_process ap
                    JOIN shift_mst sh 
                        ON sh.plant = %s 
                       AND (
                            (sh.start_time < sh.end_time AND ap.start_time::time BETWEEN sh.start_time AND sh.end_time)
                            OR
                            (sh.start_time > sh.end_time AND 
                                (ap.start_time::time >= sh.start_time OR ap.start_time::time <= sh.end_time)
                            )
                        )
                    WHERE ap.status = 3
                    GROUP BY a_type, ap.assembly_id, sh.shift_name
                )

                SELECT 
                    'MAIN' AS type,
                    m.name AS assembly_name,
                    s.shift_name,
                    COALESCE(p.prod_count, 0) AS production_count
                FROM main_asm m
                CROSS JOIN shifts s
                LEFT JOIN production p 
                       ON p.a_type = 'MAIN' 
                      AND p.assembly_id = m.id 
                      AND p.shift_name = s.shift_name

                ORDER BY assembly_name, shift_name;
            """

            with connection.cursor() as cursor:
                cursor.execute(query, [plant_id, plant_id, plant_id, plant_id])
                rows = cursor.fetchall()

            main_output = []
            main_labels = set()
            shift_labels = set()

            for row in rows:
                a_type, assembly_name, shift_name, prod_count = row
                shift_labels.add(shift_name)
                main_labels.add(assembly_name)

                main_output.append({
                    "assembly_name": assembly_name,
                    "shift_name": shift_name,
                    "production_count": prod_count
                })

            return JsonResponse({
                "status": "true",
                "message": "Main assembly shift wise production fetched successfully",
                "data": {
                    "labels": {
                        "main_assemblies": sorted(list(main_labels)),
                        "shifts": sorted(list(shift_labels))
                    },
                    "counts": main_output
                }
            }, status=status.HTTP_200_OK)

        except Exception as e:
            return Response({
                "status": "false",
                "message": str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class SubAssemblyShiftWiseProductionAPIView(APIView):

    def post(self, request):
        try:
            plant_id = request.data.get("plant_id")

            if not plant_id:
                return Response({
                    "status": "false",
                    "message": "plant_id is required"
                }, status=status.HTTP_400_BAD_REQUEST)

            query = """
                WITH

                main_asm AS (
                    SELECT id, main_assembly AS name
                    FROM main_assembly_mst
                    WHERE plant = %s
                ),

                sub_asm AS (
                    SELECT sam.id, sam.name
                    FROM sub_assembly_mst sam
                    JOIN station_mst sm ON sm.id = sam.station
                    JOIN main_assembly_mst mam ON mam.id = sm.assembly_id
                    WHERE mam.plant = %s
                ),

                shifts AS (
                    SELECT shift_name, start_time, end_time
                    FROM shift_mst
                    WHERE plant = %s
                ),

                production AS (
                    SELECT 
                        CASE WHEN ap.assembly_type = 1 THEN 'MAIN' ELSE 'SUB' END AS a_type,
                        ap.assembly_id,
                        sh.shift_name,
                        COUNT(*) AS prod_count
                    FROM assembly_process ap
                    JOIN shift_mst sh 
                        ON sh.plant = %s 
                       AND (
                            (sh.start_time < sh.end_time AND ap.start_time::time BETWEEN sh.start_time AND sh.end_time)
                            OR
                            (sh.start_time > sh.end_time AND 
                                (ap.start_time::time >= sh.start_time OR ap.start_time::time <= sh.end_time)
                            )
                        )
                    WHERE ap.status = 3
                    GROUP BY a_type, ap.assembly_id, sh.shift_name
                )

                SELECT 
                    'SUB' AS type,
                    sasm.name AS assembly_name,
                    s.shift_name,
                    COALESCE(p.prod_count, 0) AS production_count
                FROM sub_asm sasm
                CROSS JOIN shifts s
                LEFT JOIN production p 
                       ON p.a_type = 'SUB'
                      AND p.assembly_id = sasm.id
                      AND p.shift_name = s.shift_name

                ORDER BY assembly_name, shift_name;
            """

            with connection.cursor() as cursor:
                cursor.execute(query, [plant_id, plant_id, plant_id, plant_id])
                rows = cursor.fetchall()

            sub_output = []
            sub_labels = set()
            shift_labels = set()

            for row in rows:
                a_type, assembly_name, shift_name, prod_count = row
                shift_labels.add(shift_name)
                sub_labels.add(assembly_name)

                sub_output.append({
                    "assembly_name": assembly_name,
                    "shift_name": shift_name,
                    "production_count": prod_count
                })

            return JsonResponse({
                "status": "true",
                "message": "Sub assembly shift wise production fetched successfully",
                "data": {
                    "labels": {
                        "sub_assemblies": sorted(list(sub_labels)),
                        "shifts": sorted(list(shift_labels))
                    },
                    "counts": sub_output
                }
            }, status=status.HTTP_200_OK)

        except Exception as e:
            return Response({
                "status": "false",
                "message": str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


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
                SELECT  
                    'MAIN' AS type,
                    mam.id AS assembly_id,
                    mam.main_assembly AS assembly_name,
                    COALESCE(COUNT(ap.id), 0) AS target_production,
                    COALESCE(COUNT(CASE WHEN ap.status = 3 THEN 1 END), 0) AS actual_production
                FROM main_assembly_mst mam
                LEFT JOIN assembly_process ap
                    ON ap.assembly_id = mam.id
                    AND ap.assembly_type = 1
                WHERE mam.plant = %s
                GROUP BY mam.id, mam.main_assembly
                ORDER BY assembly_name;
            """

            with connection.cursor() as cursor:
                cursor.execute(query, [plant_id])
                rows = cursor.fetchall()

            labels = []
            counts = []

            for row in rows:
                _, assembly_id, assembly_name, target, actual = row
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
                "data": {
                    "labels": labels,
                    "counts": counts
                }
            }, status=status.HTTP_200_OK)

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
                SELECT
                    'SUB' AS type,
                    sam.id AS assembly_id,
                    sam.name AS assembly_name,
                    COALESCE(COUNT(ap.id), 0) AS target_production,
                    COALESCE(COUNT(CASE WHEN ap.status = 3 THEN 1 END), 0) AS actual_production
                FROM sub_assembly_mst sam
                JOIN station_mst sm ON sm.id = sam.station
                JOIN main_assembly_mst mam ON mam.id = sm.assembly_id
                LEFT JOIN assembly_process ap
                    ON ap.assembly_id = sam.id
                    AND ap.assembly_type = 2
                WHERE mam.plant = %s
                GROUP BY sam.id, sam.name
                ORDER BY assembly_name;
            """

            with connection.cursor() as cursor:
                cursor.execute(query, [plant_id])
                rows = cursor.fetchall()

            labels = []
            counts = []

            for row in rows:
                _, assembly_id, assembly_name, target, actual = row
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

            loss_query = "SELECT loss_name FROM loss_type ORDER BY id ASC"
            with connection.cursor() as cursor:
                cursor.execute(loss_query)
                loss_rows = cursor.fetchall()

            loss_name_map = {row[0].lower(): row[0] for row in loss_rows}
            main = {key: 0 for key in loss_name_map.keys()}

            query = """
                SELECT 
                    lt.loss_name,
                    COUNT(al.id) AS loss_count
                FROM assembly_losses al
                JOIN loss_type lt 
                    ON lt.id = al.loss_type_id
                JOIN main_assembly_mst am 
                    ON am.id = al.station
                WHERE am.plant = %s AND al.assembly_type = 1
                GROUP BY lt.loss_name
                ORDER BY lt.loss_name;
            """

            with connection.cursor() as cursor:
                cursor.execute(query, [plant_id])
                rows = cursor.fetchall()

            for loss_name, count in rows:
                key = loss_name.lower()
                if key in main:
                    main[key] = count

            main_output = [
                {"loss_name": loss_name_map[k], "loss_count": v}
                for k, v in main.items()
            ]

            return Response({
                "status": "true",
                "message": "Main assembly 4M loss count fetched successfully",
                "data": {
                    "main_assembly": main_output
                }
            }, status=status.HTTP_200_OK)

        except Exception as e:
            return JsonResponse({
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

            loss_query = "SELECT loss_name FROM loss_type ORDER BY id ASC"
            with connection.cursor() as cursor:
                cursor.execute(loss_query)
                loss_rows = cursor.fetchall()

            loss_name_map = {row[0].lower(): row[0] for row in loss_rows}
            sub = {key: 0 for key in loss_name_map.keys()}

            query = """
                SELECT 
                    lt.loss_name,
                    COUNT(al.id) AS loss_count
                FROM assembly_losses al
                JOIN loss_type lt 
                    ON lt.id = al.loss_type_id
                JOIN main_assembly_mst am 
                    ON am.id = al.station
                WHERE am.plant = %s AND al.assembly_type = 2
                GROUP BY lt.loss_name
                ORDER BY lt.loss_name;
            """

            with connection.cursor() as cursor:
                cursor.execute(query, [plant_id])
                rows = cursor.fetchall()

            for loss_name, count in rows:
                key = loss_name.lower()
                if key in sub:
                    sub[key] = count

            sub_output = [
                {"loss_name": loss_name_map[k], "loss_count": v}
                for k, v in sub.items()
            ]

            return Response({
                "status": "true",
                "message": "Sub assembly 4M loss count fetched successfully",
                "data": {
                    "sub_assembly": sub_output
                }
            }, status=status.HTTP_200_OK)

        except Exception as e:
            return JsonResponse({
                "status": "false",
                "message": str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# class PlantDashboardAPIView(APIView):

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
#                 ap_all AS (
#                     SELECT ap.*
#                     FROM assembly_process ap
#                     LEFT JOIN main_assembly_mst mam 
#                         ON mam.id = ap.assembly_id AND ap.assembly_type = 1
#                     LEFT JOIN sub_assembly_mst sam 
#                         ON sam.id = ap.assembly_id AND ap.assembly_type = 2
#                     LEFT JOIN station_mst sm 
#                         ON sm.id = sam.station
#                     LEFT JOIN main_assembly_mst mam2 
#                         ON mam2.id = sm.assembly_id
#                     WHERE 
#                         (mam.plant = %s OR mam2.plant = %s)
#                 ),

#                 total_produced AS (
#                     SELECT COUNT(*) AS produced_count
#                     FROM ap_all
#                     WHERE status = 3
#                 ),

#                 total_processes AS (
#                     SELECT COUNT(*) AS process_count
#                     FROM ap_all
#                 ),

#                 loss_data AS (
#                     SELECT COUNT(*) AS loss_count
#                     FROM assembly_losses al
#                     JOIN station_mst sm ON sm.id = al.station
#                     JOIN main_assembly_mst mam ON mam.id = sm.assembly_id
#                     WHERE mam.plant = %s
#                 ),

#                 high_loss AS (
#                     SELECT 
#                         lt.id AS loss_type_id,
#                         lt.loss_name,
#                         COUNT(*) AS cnt
#                     FROM assembly_losses al
#                     JOIN loss_type lt ON lt.id = al.loss_type_id
#                     JOIN station_mst sm ON sm.id = al.station
#                     JOIN main_assembly_mst mam ON mam.id = sm.assembly_id
#                     WHERE mam.plant = %s
#                     GROUP BY lt.id, lt.loss_name
#                     ORDER BY cnt DESC
#                     LIMIT 1
#                 )

#                 SELECT 
#                     tp.produced_count,
#                     lp.loss_count,
#                     tpr.process_count,
#                     hl.loss_type_id,
#                     hl.loss_name,
#                     hl.cnt
#                 FROM total_produced tp
#                 CROSS JOIN loss_data lp
#                 CROSS JOIN total_processes tpr
#                 LEFT JOIN high_loss hl ON TRUE;
#             """

#             with connection.cursor() as cursor:
#                 cursor.execute(query, [plant_id, plant_id, plant_id, plant_id])
#                 row = cursor.fetchone()

#             if not row:
#                 row = (0, 0, 0, None, None, 0)

#             produced_count, loss_count, process_count, loss_type_id, loss_name, high_loss_count = row

#             completion_rate = (
#                 round((produced_count / process_count) * 100, 2)
#                 if process_count else 0
#             )

#             return JsonResponse({
#                 "status": "true",
#                 "message": "Plant dashboard data fetched successfully",
#                 "data": {
#                     "total_produced": produced_count,
#                     "loss_count": loss_count,
#                     "completion_rate": completion_rate,
#                     "high_value_loss": {
#                         "loss_type_id": loss_type_id,
#                         "loss_name": loss_name,
#                         "count": high_loss_count
#                     }
#                 }
#             }, status=status.HTTP_200_OK)

#         except Exception as e:
#             return JsonResponse({
#                 "status": "false",
#                 "message": str(e)
#             }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
