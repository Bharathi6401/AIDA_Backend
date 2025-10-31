from django.db import connection
from datetime import timedelta
from rest_framework.views import APIView
from rest_framework.response import Response
from django.utils import timezone
import logging
import pytz
from collections import defaultdict

logger = logging.getLogger(__name__)
from datetime import datetime, timedelta


class ProductionDashboard(APIView):
    def get(self, request):
        try:

            kolkata_tz = pytz.timezone("Asia/Kolkata")
            now = timezone.now().astimezone(kolkata_tz)
            today = now.date()
            current_time = now.time()

            assembly_line_efficiency = 0.0
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    WITH process_data AS (
                        SELECT 
                            ap.station_id,
                            SUM(EXTRACT(EPOCH FROM (ap.end_time - ap.start_time)) / 60.0) AS task_time
                        FROM assembly_process ap
                        JOIN vehicle_mst vm ON ap.vehicle_id = vm.id
                        WHERE ap.end_time IS NOT NULL
                        AND DATE(ap.start_time) = %s
                        AND vm.is_active = TRUE
                        GROUP BY ap.station_id
                    )
                    SELECT 
                        SUM(task_time) AS total_task_time,
                        COUNT(DISTINCT station_id) AS total_workstations
                    FROM process_data;
                    """,
                    [today],
                )

                row = cursor.fetchone()
                total_task_time = row[0] or 0.0
                total_workstations = row[1] or 0

                cursor.execute("SELECT AVG(time) FROM station_mapping;")
                cycle_time_row = cursor.fetchone()
                cycle_time = cycle_time_row[0] or 0.0

                if total_workstations > 0 and cycle_time > 0:
                    # assembly_line_efficiency = round(
                    #     (total_task_time / (total_workstations * cycle_time)) * 100, 2
                    # )

                    assembly_line_efficiency = (
                        total_task_time / (total_workstations * cycle_time)
                    ) * 100
                else:
                    assembly_line_efficiency = 0.0

            ###############################################################################################################

            from decimal import Decimal

            apq_percentage = 0.0

            with connection.cursor() as cursor:

                cursor.execute(
                    """
                    SELECT 
                        SUM(
                            CASE 
                                WHEN end_time < start_time THEN 
                                    EXTRACT(EPOCH FROM (end_time - start_time + INTERVAL '1 day'))
                                ELSE 
                                    EXTRACT(EPOCH FROM (end_time - start_time))
                            END
                        ) AS total_planned_seconds
                    FROM shift_mst
                    WHERE is_active = TRUE;
                    """
                )
                row = cursor.fetchone()
                planned_seconds = float(row[0]) if row[0] is not None else 0.0
                planned_minutes = planned_seconds / 60.0

                cursor.execute(
                    """
                    SELECT 
                        SUM(EXTRACT(EPOCH FROM (ap.end_time - ap.start_time))) AS total_actual_seconds
                    FROM assembly_process ap
                    JOIN vehicle_mst vm ON ap.vehicle_id = vm.id
                    WHERE ap.status = 2
                    AND ap.end_time IS NOT NULL
                    AND DATE(ap.start_time) = %s
                    AND vm.is_active = TRUE;
                    """,
                    [today],
                )
                row = cursor.fetchone()
                operating_seconds = float(row[0]) if row[0] is not None else 0.0
                operating_minutes = operating_seconds / 60.0

                cursor.execute(
                    """
                    SELECT COUNT(DISTINCT ap.vehicle_id)
                    FROM assembly_process ap
                    JOIN vehicle_mst vm ON ap.vehicle_id = vm.id
                    WHERE ap.status = 2
                    AND ap.end_time IS NOT NULL
                    AND DATE(ap.start_time) = %s
                    AND vm.is_active = TRUE;
                    """,
                    [today],
                )
                row = cursor.fetchone()
                total_pieces = int(row[0]) if row[0] is not None else 0

                cursor.execute(
                    """
                    SELECT 
                        SUM(sm.time) AS total_ideal_minutes
                    FROM assembly_process ap
                    JOIN station_mapping sm 
                        ON ap.station_id = sm.station_id 
                        AND ap.vehicle_id = sm.vehicle_id
                    JOIN vehicle_mst vm ON ap.vehicle_id = vm.id
                    WHERE ap.status = 2
                    AND ap.end_time IS NOT NULL
                    AND DATE(ap.start_time) = %s
                    AND vm.is_active = TRUE;
                    """,
                    [today],
                )
                row = cursor.fetchone()
                total_ideal_minutes = float(row[0]) if row[0] is not None else 0.0

                cursor.execute(
                    """
                    SELECT COUNT(DISTINCT ap.vehicle_id)
                    FROM assembly_process ap
                    JOIN vehicle_mst vm ON ap.vehicle_id = vm.id
                    WHERE ap.status = 2
                    AND ap.end_time IS NOT NULL
                    AND DATE(ap.start_time) = %s
                    AND vm.is_active = TRUE
                    AND ap.vehicle_id NOT IN (
                        SELECT DISTINCT vehicle_id
                        FROM assembly_process
                        WHERE status = 3
                            AND DATE(start_time) = %s
                    );
                    """,
                    [today, today],
                )
                row = cursor.fetchone()
                good_pieces = int(row[0]) if row[0] is not None else 0

                availability = (
                    min(operating_minutes / planned_minutes, 1.0)
                    if planned_minutes > 0
                    else 0.0
                )
                performance = (
                    min(total_ideal_minutes / operating_minutes, 1.0)
                    if operating_minutes > 0
                    else 0.0
                )
                quality = good_pieces / total_pieces if total_pieces > 0 else 0.0

                apq_percentage = round(availability * performance * quality * 100, 2)

            #######################################################################################################

            alerts = []

            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT 
                        sm.station_name,
                        al.remarks
                    FROM assembly_losses al
                    JOIN assembly_process ap ON al.assembly_process_id = ap.id
                    JOIN station_mst sm ON ap.station_id = sm.id
                    WHERE al.remarks IS NOT NULL 
                    AND TRIM(al.remarks) != ''
                    AND al.updated_at::date = %s 
                    ORDER BY al.updated_at DESC
                    LIMIT 1;
                    """,
                    [today],
                )

                row = cursor.fetchone()

                if row:
                    station_name = row[0] or "Unknown Station"
                    remarks = (row[1] or "No details").strip()

                    alerts.append({"station": station_name, "issue": remarks})
                else:
                    return alerts

            ##############################################################################################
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
            station_id_to_name = {}
            with connection.cursor() as cursor:
                cursor.execute("SELECT id, station_name FROM station_mst")
                for sid, sname in cursor.fetchall():
                    station_id_to_name[sid] = sname

            station_shift_counts = defaultdict(dict)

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
                        station_shift_counts[station_id][shift["name"]] = count

            shift_wise_production = {}

            for station_id, shift_data in station_shift_counts.items():
                station_name = station_id_to_name.get(
                    station_id, f"Station{station_id}"
                )
                shift_wise_production[station_name] = shift_data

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
                    {"station_id": s["id"], "station_name": s["name"]} for s in stations
                ]
            else:
                rework_units_by_shift = [
                    {"station_id": s["id"], "station_name": s["name"]} for s in stations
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
                                vm.name,vm.model_id,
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
                            print("-------rowppppppppppppppp----------", row)
                            vehicle_id = row[0]
                            vehicle_name = row[1]
                            model_id = row[2]
                            actual = float(row[3])
                            standard = float(row[4])

                            if actual > 0 and standard > 0:

                                if actual <= standard:
                                    performance_percent = round(
                                        (standard / actual) * 100, 2
                                    )
                                    top_performing.append(
                                        {
                                            "vehicle_id": str(vehicle_id),
                                            "vehicle_model_id": model_id,
                                            "vehicle_name": vehicle_name,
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

                        cursor.execute(
                            """
                            SELECT 
                                ap.vehicle_id,
                                vm.name,vm.model_id,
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
                            print("----------rowzzz-----", row)
                            vehicle_id = row[0]
                            vehicle_name = row[1]
                            model_id = row[2]
                            actual = float(row[3])
                            standard = float(row[4])
                            assembly_process_id = row[5]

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
                                        "vehicle_model_id": model_id,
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
                "assembly_line_efficiency": f"{int(assembly_line_efficiency)}%",
                "apq": f"{int(apq_percentage)}%",
                "alerts": alerts,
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
