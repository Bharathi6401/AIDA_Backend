from django.db import connection
from datetime import timedelta
from rest_framework.views import APIView
from rest_framework.response import Response
from django.utils import timezone
import logging
import pytz

logger = logging.getLogger(__name__)
from datetime import datetime, timedelta


class ProductionDashboard(APIView):
    def get(self, request):
        try:

            kolkata_tz = pytz.timezone("Asia/Kolkata")
            now = timezone.now().astimezone(kolkata_tz)
            today = now.date()
            current_time = now.time()

            active_shifts = []
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT id, shift_name, start_time, end_time
                    FROM shift_mst
                    WHERE is_active = TRUE
                    ORDER BY id
                """
                )
                for row in cursor.fetchall():
                    shift_id, shift_name, start_time, end_time = row

                    if isinstance(start_time, datetime):
                        start_time = start_time.time()
                    if isinstance(end_time, datetime):
                        end_time = end_time.time()

                    crosses_midnight = end_time < start_time

                    is_current = False
                    if (
                        not crosses_midnight and start_time <= current_time <= end_time
                    ) or (
                        crosses_midnight
                        and (current_time >= start_time or current_time <= end_time)
                    ):
                        is_current = True

                    active_shifts.append(
                        {
                            "id": shift_id,
                            "name": shift_name,
                            "start_time": start_time,
                            "end_time": end_time,
                            "crosses_midnight": crosses_midnight,
                            "is_current": is_current,
                        }
                    )

            station_shift_counts = {}

            for shift in active_shifts:
                with connection.cursor() as cursor:
                    if shift["crosses_midnight"]:
                        cursor.execute(
                            """
                            SELECT station_id, COUNT(*)
                            FROM assembly_process
                            WHERE (start_time::time >= %s AND start_time::date = %s)
                               OR (end_time::time <= %s AND end_time::date = %s)
                            GROUP BY station_id
                        """,
                            [
                                shift["start_time"],
                                today,
                                shift["end_time"],
                                today + timedelta(days=1),
                            ],
                        )
                    else:
                        cursor.execute(
                            """
                            SELECT station_id, COUNT(*)
                            FROM assembly_process
                            WHERE start_time::time BETWEEN %s AND %s
                              AND start_time::date = %s
                            GROUP BY station_id
                        """,
                            [shift["start_time"], shift["end_time"], today],
                        )

                    rows = cursor.fetchall()
                    for station_id, count in rows:
                        if station_id not in station_shift_counts:
                            station_shift_counts[station_id] = {}
                        station_shift_counts[station_id][shift["name"]] = count

            shift_wise_production = {}
            for station_id, shift_data in station_shift_counts.items():
                shift_wise_production[f"Station{station_id}"] = shift_data

            ########################################################################################

            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT COUNT(*) 
                    FROM assembly_process 
                    WHERE status = 2;  -- All completed units, regardless of date or station
                """
                )
                total_units = cursor.fetchone()[0] or 0

            ################################################################################################################
            # TARGET VS ACTUAL PRODUCTION
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT id, station_name
                    FROM station_mst
                    WHERE is_active = TRUE
                    ORDER BY id;
                """
                )
                stations = cursor.fetchall()
                station_names = {row[0]: row[1] for row in stations}

                cursor.execute(
                    """
                    SELECT ap.station_id, COUNT(*)
                    FROM assembly_process ap
                    JOIN vehicle_mst vm ON ap.vehicle_id = vm.id
                    WHERE ap.status = 2
                    AND vm.is_active = TRUE
                    GROUP BY ap.station_id;
                """
                )
                actual_counts = dict(cursor.fetchall())

                cursor.execute(
                    """
                    SELECT ap.station_id, COUNT(*)
                    FROM assembly_process ap
                    JOIN vehicle_mst vm ON ap.vehicle_id = vm.id
                    WHERE vm.is_active = TRUE
                    GROUP BY ap.station_id;
                """
                )
                target_counts = dict(cursor.fetchall())

                target_vs_actual = [
                    {
                        "station_id": sid,
                        "station": station_names.get(sid, f"Station{sid}"),
                        "target": target_counts.get(sid, 0),
                        "actual": actual_counts.get(sid, 0),
                    }
                    for sid in station_names.keys()
                ]
            ##############################################################################################

            # CYCLE TIME ANALYSIS

            now = datetime.now().date()
            monday = now - timedelta(days=now.weekday())
            week_days = [monday + timedelta(days=i) for i in range(7)]
            day_names = [day.strftime("%a") for day in week_days]

            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT 
                        ap.start_time::date AS process_date,
                        EXTRACT(EPOCH FROM (ap.end_time - ap.start_time)) / 60.0 AS actual_minutes,
                        sm.time AS standard_minutes
                    FROM assembly_process ap
                    JOIN station_mapping sm 
                    ON ap.station_id = sm.station_id 
                    AND ap.vehicle_id = sm.vehicle_id
                    WHERE ap.status = 2
                    AND ap.end_time IS NOT NULL
                    AND ap.start_time::date >= %s
                    AND ap.start_time::date <= %s;
                """,
                    [monday, monday + timedelta(days=6)],
                )

                records = cursor.fetchall()

            from collections import defaultdict

            data_by_day = defaultdict(list)
            for row in records:
                process_date = row[0]
                actual = round(float(row[1]), 2) if row[1] is not None else 0.0
                standard = round(float(row[2]), 2) if row[2] is not None else 0.0
                data_by_day[process_date].append((actual, standard))

            cycle_time_data = []
            for day, day_name in zip(week_days, day_names):
                if day in data_by_day:

                    for actual, standard in data_by_day[day]:
                        cycle_time_data.append(
                            {
                                "day": day_name,
                                "actual_time": actual,
                                "standard_time": standard,
                            }
                        )
                else:

                    cycle_time_data.append(
                        {"day": day_name, "actual_time": 0, "standard_time": 0}
                    )
            ############################################################################################################

            # 4M LOSS DISTRIBUTION
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT 
                        lt.id,
                        lt.loss_name,
                        COUNT(al.id) AS value
                    FROM loss_type lt
                    LEFT JOIN assembly_losses al ON al.loss_type_id = lt.id
                    GROUP BY lt.id, lt.loss_name
                    ORDER BY lt.id;
                """
                )
                rows = cursor.fetchall()

            four_m_loss_distribution = [
                {
                    "loss_type_id": row[0],
                    "loss_name": row[1],
                    "total_loss_count": row[2],
                }
                for row in rows
            ]

            colour_code = [
                "#FF8A65",
                "#70bfc1ff",
                "#81C784",
                "#64B5F6",
            ]

            if len(four_m_loss_distribution) == len(colour_code):
                for item, color in zip(four_m_loss_distribution, colour_code):
                    item["color"] = color
            else:

                for i, item in enumerate(four_m_loss_distribution):
                    item["color"] = (
                        colour_code[i] if i < len(colour_code) else colour_code[-1]
                    )

            #############################################################################################################

            # REWORK UNITS BY SHIFT

            today = datetime.now().date()

            stations = []
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT id, station_name
                    FROM station_mst
                    WHERE is_active = TRUE
                    ORDER BY id;
                """
                )
                stations = [{"id": row[0], "name": row[1]} for row in cursor.fetchall()]

            shifts = []
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT shift_name, start_time, end_time
                    FROM shift_mst
                    WHERE is_active = TRUE
                    ORDER BY start_time
                    LIMIT 3;
                """
                )
                for row in cursor.fetchall():
                    shift_name, start_time, end_time = row
                    shifts.append(
                        {
                            "name": shift_name,
                            "start_time": start_time,
                            "end_time": end_time,
                            "crosses_midnight": end_time < start_time,
                        }
                    )

            if not shifts:
                rework_units_by_shift = [
                    {"station_id": s["id"], "station": s["name"]} for s in stations
                ]
            else:
                rework_units_by_shift = [
                    {"station_id": s["id"], "station": s["name"]} for s in stations
                ]

                station_index = {s["id"]: i for i, s in enumerate(stations)}

                for idx, shift in enumerate(shifts):
                    st = shift["start_time"]
                    et = shift["end_time"]
                    crosses_midnight = shift["crosses_midnight"]

                    with connection.cursor() as cursor:
                        if crosses_midnight:
                            cursor.execute(
                                """
                                SELECT ap.station_id, COUNT(*)
                                FROM assembly_process ap
                                JOIN vehicle_mst vm ON ap.vehicle_id = vm.id
                                WHERE ap.status = 3
                                AND vm.is_active = TRUE
                                AND (
                                    (ap.start_time::time >= %s AND ap.start_time::date = %s)
                                    OR
                                    (ap.start_time::time <= %s AND ap.start_time::date = %s)
                                )
                                GROUP BY ap.station_id;
                            """,
                                [st, today, et, today + timedelta(days=1)],
                            )
                        else:
                            cursor.execute(
                                """
                                SELECT ap.station_id, COUNT(*)
                                FROM assembly_process ap
                                JOIN vehicle_mst vm ON ap.vehicle_id = vm.id
                                WHERE ap.status = 3
                                AND vm.is_active = TRUE
                                AND ap.start_time::time >= %s
                                AND ap.start_time::time <= %s
                                AND ap.start_time::date = %s
                                GROUP BY ap.station_id;
                            """,
                                [st, et, today],
                            )

                        counts = {row[0]: row[1] for row in cursor.fetchall()}

                        for station in stations:
                            sid = station["id"]
                            count = counts.get(sid, 0)
                            shift_key = f"shift{idx + 1}"  # shift1, shift2, ...
                            rework_units_by_shift[station_index[sid]][shift_key] = count

                    #################################################################################################################

                    # TOP PERFORMING STATION
                    top_performing = []
                    with connection.cursor() as cursor:
                        cursor.execute(
                            """
                            SELECT 
                                ap.vehicle_id,
                                vm.name, 
                                EXTRACT(EPOCH FROM (ap.end_time - ap.start_time)) / 60.0 AS actual_minutes,
                                sm.time AS standard_minutes
                            FROM assembly_process ap
                            JOIN station_mapping sm 
                                ON ap.station_id = sm.station_id 
                                AND ap.vehicle_id = sm.vehicle_id
                            JOIN vehicle_mst vm 
                                ON ap.vehicle_id = vm.id
                            WHERE ap.status = 2
                            AND vm.is_active = TRUE;
                            """,
                        )

                        for row in cursor.fetchall():
                            vehicle_id = row[0]
                            vehicle_name = row[1]
                            actual = float(row[2])
                            standard = float(row[3])

                            if actual > 0 and standard > 0:

                                if actual <= standard:
                                    performance_percent = round(
                                        (standard / actual) * 100, 2
                                    )
                                    top_performing.append(
                                        {
                                            "id": str(vehicle_id),
                                            "name": vehicle_name,
                                            "performance": f"{performance_percent}%",
                                        }
                                    )

                    top_performing.sort(
                        key=lambda x: float(x["performance"].rstrip("%")), reverse=True
                    )

                    top_performing = top_performing[:5]

                    ####################################################################################
                    # INEFFICIENT STATION
                    inefficient = []
                    seen_vehicle_ids = set()

                    with connection.cursor() as cursor:

                        # --- PART 1: Delayed vehicles (actual > standard) ---
                        cursor.execute(
                            """
                            SELECT 
                                ap.vehicle_id,
                                vm.name,  
                                EXTRACT(EPOCH FROM (ap.end_time - ap.start_time)) / 60.0 AS actual_minutes,
                                sm.time AS standard_minutes,
                                ap.id AS assembly_process_id
                            FROM assembly_process ap
                            JOIN station_mapping sm 
                                ON ap.station_id = sm.station_id 
                                AND ap.vehicle_id = sm.vehicle_id
                            JOIN vehicle_mst vm 
                                ON ap.vehicle_id = vm.id
                            WHERE ap.status = 2                            
                            AND vm.is_active = TRUE;
                            """,
                        )

                        for row in cursor.fetchall():
                            vehicle_id = row[0]
                            vehicle_name = row[1]
                            actual = float(row[2])
                            standard = float(row[3])
                            assembly_process_id = row[4]

                            if actual > standard and vehicle_id not in seen_vehicle_ids:
                                seen_vehicle_ids.add(vehicle_id)
                                idle_time = round(actual - standard, 2)
                            
                                cursor.execute(
                                    """
                                    SELECT remarks
                                    FROM assembly_losses
                                    WHERE assembly_process_id = %s
                                    AND remarks IS NOT NULL
                                    AND TRIM(remarks) != ''
                                    ORDER BY id DESC
                                    LIMIT 1;
                                    """,
                                    [assembly_process_id],
                                )
                                remark_row = cursor.fetchone()
                                reason = (
                                    remark_row[0]
                                    if remark_row
                                    else "Cycle Time Exceeded"
                                )

                                inefficient.append(
                                    {
                                        "vehicle_id": str(vehicle_id),
                                        "vehicle_name": vehicle_name,
                                        "idle_Time": f"{idle_time} mins",
                                        "reason": reason,
                                    }
                                )
                     
                        cursor.execute(
                            """
                            SELECT DISTINCT
                                ap.vehicle_id,
                                vm.name,
                                al.remarks
                            FROM assembly_losses al
                            JOIN assembly_process ap ON al.assembly_process_id = ap.id
                            JOIN vehicle_mst vm ON ap.vehicle_id = vm.id
                            WHERE vm.is_active = TRUE                           
                            AND al.remarks IS NOT NULL
                            AND TRIM(al.remarks) != '';
                            """,
                        )

                        for row in cursor.fetchall():
                            vehicle_id = row[0]
                            vehicle_name = row[1]
                            remarks = row[2]

                            if vehicle_id not in seen_vehicle_ids:
                                seen_vehicle_ids.add(vehicle_id)
                                inefficient.append(
                                    {
                                        "vehicle_id": str(vehicle_id),
                                        "vehicle_name": vehicle_name,
                                        "idle_Time": "0 mins",
                                        "reason": remarks,
                                    }
                                )

                        inefficient.sort(
                        key=lambda x: (
                            float(x["idle_Time"].split()[0])
                            if "mins" in x["idle_Time"]
                            else 0
                        ),
                        reverse=True,
                    )

                    inefficient = inefficient[:5]
            data = {
                "total_units_produced": total_units,
                "assembly_line_efficiency": 0,
                "apq": 0,
                "alerts": [{"station": 0, "issue": 0}],
                "shift_wise_production": shift_wise_production,
                "target_vs_actual_production": target_vs_actual,
                "cycle_time_analysis": cycle_time_data,
                "four_m_loss_distribution": four_m_loss_distribution,
                "rework_units_by_shift": rework_units_by_shift,
                "top_performing_station": top_performing,
                "inefficient_station": inefficient,
            }

            return Response({"data": data}, status=200)

        except Exception as e:
            logger.exception("ProductionDashboard API failed")
            return Response({"status": "false", "error": str(e)}, status=500)
