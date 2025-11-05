from rest_framework.views import APIView
from rest_framework.response import Response
from django.db import connection
from rest_framework import status

from datetime import datetime, timedelta, timezone
import pytz

# class LiveStreamAPIView(APIView):
#     def post(self, request):
#         try:
#             with connection.cursor() as cursor:
#                 # --- Aggregated counts ---
#                 cursor.execute("SELECT COUNT(*) FROM assembly_process WHERE status = 2 AND DATE(end_time) = CURRENT_DATE")
#                 total_count = cursor.fetchone()[0]

#                 cursor.execute("SELECT COUNT(*) FROM station_mst")
#                 total_station = cursor.fetchone()[0]

#                 cursor.execute("SELECT COUNT(*) FROM station_mst WHERE is_active = true")
#                 active_station = cursor.fetchone()[0]

#                 cursor.execute("SELECT COUNT(*) FROM assembly_process WHERE status = 3 AND DATE(end_time) = CURRENT_DATE")
#                 total_rejected = cursor.fetchone()[0]

#                 # --- Latest process per station (based on created_at DESC) ---
#                 cursor.execute("""
#                     WITH latest_process AS (
#                         SELECT DISTINCT ON (ap.station_id)
#                             ap.id,
#                             ap.vehicle_id,
#                             ap.station_id,
#                             ap.start_time,
#                             ap.end_time,
#                             ap.created_at,
#                             ap.status
#                         FROM assembly_process ap
#                         WHERE ap.status = 2
#                         AND DATE(end_time) = CURRENT_DATE
#                         ORDER BY ap.station_id, ap.created_at DESC
#                     )
#                     SELECT 
#                         sm.station_name,
#                         smp.time AS planned_time,
#                         lp.station_id,
#                         lp.vehicle_id,
#                         lp.start_time,
#                         lp.end_time,
#                         lp.status,
#                         lp.created_at,
#                         ROUND(
#                             EXTRACT(EPOCH FROM (lp.end_time - lp.start_time)) / 60, 
#                         2) AS actual_minutes
#                     FROM latest_process lp
#                     JOIN station_mst sm ON lp.station_id = sm.id
#                     LEFT JOIN station_mapping smp 
#                         ON smp.station_id = lp.station_id 
#                         AND smp.vehicle_id = lp.vehicle_id
#                     ORDER BY sm.id;
#                 """)

#                 # --- Convert SQL result to JSON-friendly dict list ---
#                 columns = [col[0] for col in cursor.description]
#                 live_data = [dict(zip(columns, row)) for row in cursor.fetchall()]

#                 cursor.execute("""
#                     WITH latest_process AS (
#                         SELECT ap.*
#                         FROM assembly_process ap
#                         INNER JOIN (
#                             SELECT station_id, MAX(created_at) AS latest_created_at
#                             FROM assembly_process
                           
#                             GROUP BY station_id
#                         ) latest
#                         ON ap.station_id = latest.station_id
#                         AND ap.created_at = latest.latest_created_at
#                         WHERE ap.status = 1
#                         AND DATE(start_time) = CURRENT_DATE
                        
#                     ),
#                     latest_component AS (
#                         SELECT 
#                             smc.id AS smc_id,
#                             smc.station_mapping_id,
#                             smc.component,
#                             ROW_NUMBER() OVER (PARTITION BY smc.station_mapping_id ORDER BY smc.id DESC) AS rn
#                         FROM station_mapping_component smc
#                     )
#                     SELECT 
#                         sm.station_name,
#                         sm.id AS station_id,
#                         lp.vehicle_id,
#                         cm.part_number,
#                         cm.name AS component_name,
#                         cm.description,
#                         smc.count AS total_required,
#                         COUNT(ass.scanned_serial_number) AS scanned_count,
#                         ROUND(
#                             CASE 
#                                 WHEN smc.count > 0 THEN 
#                                     (COUNT(ass.scanned_serial_number)::decimal / smc.count) * 100
#                                 ELSE 0 
#                             END, 
#                         2) AS completion_percentage
#                     FROM latest_process lp
#                     JOIN station_mst sm 
#                         ON lp.station_id = sm.id
#                     LEFT JOIN station_mapping smp 
#                         ON smp.station_id = sm.id 
#                         AND smp.vehicle_id = lp.vehicle_id
#                     LEFT JOIN latest_component lc 
#                         ON lc.station_mapping_id = smp.id AND lc.rn = 1
#                     LEFT JOIN station_mapping_component smc 
#                         ON smc.id = lc.smc_id
#                     LEFT JOIN component_mst cm 
#                         ON cm.id = smc.component
#                     LEFT JOIN assembly_scanned_status ass 
#                         ON ass.assembly_process_id = lp.id
#                         AND ass.scanned_serial_number = cm.part_number
#                     GROUP BY 
#                         sm.station_name, sm.id, lp.vehicle_id,
#                         cm.part_number, cm.name, cm.description, smc.count
#                     ORDER BY sm.id;
#                 """)

#                 columns = [col[0] for col in cursor.description]
#                 data_completed_percentage = [dict(zip(columns, row)) for row in cursor.fetchall()]


#                 cursor.execute("""
#                     WITH total_stations AS (
#                         -- total number of stations mapped for each vehicle
#                         SELECT 
#                             sm.vehicle_id,
#                             COUNT(DISTINCT sm.station_id) AS total_stations
#                         FROM station_mapping sm
#                         GROUP BY sm.vehicle_id
#                     ),
#                     completed_stations_today AS (
#                         -- stations actually completed today (status=2 AND end_time not null)
#                         SELECT
#                             ap.vehicle_id,
#                             COUNT(DISTINCT ap.station_id) AS completed_stations,
#                             MAX(ap.end_time) AS last_end_time
#                         FROM assembly_process ap
#                         WHERE ap.status = 2
#                         AND ap.end_time IS NOT NULL
#                         AND DATE(ap.end_time) = CURRENT_DATE
#                         GROUP BY ap.vehicle_id
#                     ),
#                     fully_completed_today AS (
#                         -- only vehicles where all mapped stations are completed today
#                         SELECT 
#                             ts.vehicle_id,
#                             cs.last_end_time
#                         FROM total_stations ts
#                         JOIN completed_stations_today cs 
#                             ON ts.vehicle_id = cs.vehicle_id
#                         WHERE ts.total_stations = cs.completed_stations
#                     )
#                     SELECT 
#                         DATE_TRUNC('hour', fc.last_end_time) AS hour_slot,
#                         COUNT(fc.vehicle_id) AS completed_vehicle_count
#                     FROM fully_completed_today fc
#                     GROUP BY hour_slot
#                     ORDER BY hour_slot;
#                 """)

#                 columns = [col[0] for col in cursor.description]
#                 hourly_data = [dict(zip(columns, row)) for row in cursor.fetchall()]



#                 cursor.execute("""
#                     SELECT 
#                         sm.station_name,
#                         ap.station_id,
#                         ap.vehicle_id,
#                         ap.id AS assembly_process_id,
#                         al.remarks,
#                         al.created_at AS loss_reported_at
#                     FROM assembly_process ap
#                     JOIN station_mst sm ON ap.station_id = sm.id
#                     LEFT JOIN assembly_losses al ON al.assembly_process_id = ap.id
#                     WHERE ap.status = 1
#                     AND DATE(start_time) = CURRENT_DATE
#                     ORDER BY ap.station_id;
#                 """)

#                 columns = [col[0] for col in cursor.description]
#                 stations_delay = [dict(zip(columns, row)) for row in cursor.fetchall()]


              
#                 cursor.execute("""
#                     WITH latest_active AS (
#                         SELECT
#                             ap.station_id,
#                             ap.vehicle_id,
#                             ap.start_time,
#                             ROW_NUMBER() OVER (PARTITION BY ap.station_id ORDER BY ap.start_time DESC) AS rn
#                         FROM assembly_process ap
#                         WHERE ap.status = 1  -- only active
#                         AND DATE(ap.start_time) = CURRENT_DATE       
#                     )
#                     SELECT
#                         sm.id AS station_id,
#                         sm.station_name,
#                         vm.id AS vehicle_id,
#                         vm.model_id AS current_machine,
#                         'active' AS status,
#                         la.start_time AS last_start_time,

#                         -- Completed count today
#                         COALESCE((
#                             SELECT COUNT(DISTINCT ap2.vehicle_id)
#                             FROM assembly_process ap2
#                             WHERE ap2.station_id = sm.id
#                             AND ap2.status = 2
#                             AND DATE(ap2.end_time) = CURRENT_DATE
#                         ), 0) AS completed_today,

#                         -- Average time per completed unit (in minutes)
#                         COALESCE(
#                             ROUND(
#                                 AVG(EXTRACT(EPOCH FROM (ap3.end_time - ap3.start_time)) / 60)::numeric, 
#                             2), 
#                         0) AS avg_time_per_unit
#                     FROM station_mst sm
#                     LEFT JOIN latest_active la 
#                         ON la.station_id = sm.id AND la.rn = 1  -- only the most recent active record per station
#                     LEFT JOIN vehicle_mst vm 
#                         ON vm.id = la.vehicle_id
#                     LEFT JOIN assembly_process ap3
#                         ON ap3.station_id = sm.id 
#                         AND ap3.status = 2 
#                         AND DATE(ap3.end_time) = CURRENT_DATE
#                     WHERE la.vehicle_id IS NOT NULL  -- show only stations currently running something
#                     GROUP BY sm.id, sm.station_name, vm.id, vm.model_id, la.start_time
#                     ORDER BY sm.id;
#                 """)

#                 columns = [col[0] for col in cursor.description]
#                 station_performance_details = [dict(zip(columns, row)) for row in cursor.fetchall()]

#             return Response({
#                 "completed_count": total_count,
#                 "total_station": total_station,
#                 "active_station": active_station,
#                 "total_rejected": total_rejected,
#                 "live_stations": live_data,
#                 "data_completed_precentage":data_completed_percentage,
#                 "hourly_completed_vehicles": hourly_data,
#                 "stations_delay": stations_delay,
#                 "station_performance_details": station_performance_details
#             })
#         except Exception as e:
#             return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)



class LiveStreamAPIView(APIView):
    def post(self, request):
        try:
            # ------------------------------------------------------
            # 1️⃣  Aggregate counts
            # ------------------------------------------------------
            with connection.cursor() as cursor:

                print('1111------')
                # cursor.execute("""
                #     SELECT COUNT(*) FROM assembly_process 
                #     WHERE status = 2 AND DATE(end_time) = CURRENT_DATE
                # """)
                # total_count = cursor.fetchone()[0]


                cursor.execute("""
                    WITH total_stations AS (
                        -- total stations configured per vehicle
                        SELECT vehicle_id, COUNT(DISTINCT station_id) AS total_stations
                        FROM station_mapping
                        GROUP BY vehicle_id
                    ),
                    completed_stations_today AS (
                        -- how many stations completed today per vehicle (only status=2)
                        SELECT vehicle_id, COUNT(DISTINCT station_id) AS completed_stations
                        FROM assembly_process
                        WHERE status = 2
                        AND end_time IS NOT NULL
                        AND DATE(end_time) = CURRENT_DATE
                        GROUP BY vehicle_id
                    ),
                    rejected_or_incomplete AS (
                        -- vehicles with any rejected or active station today
                        SELECT DISTINCT vehicle_id
                        FROM assembly_process
                        WHERE DATE(start_time) = CURRENT_DATE
                        AND status IN (1, 3)
                    ),
                    fully_completed_today AS (
                        -- vehicles that finished all required stations today with no rejections/incomplete
                        SELECT ts.vehicle_id
                        FROM total_stations ts
                        JOIN completed_stations_today cs
                        ON ts.vehicle_id = cs.vehicle_id
                        WHERE ts.total_stations = cs.completed_stations
                        AND ts.vehicle_id NOT IN (SELECT vehicle_id FROM rejected_or_incomplete)
                    )
                    SELECT COUNT(vehicle_id) AS fully_completed_vehicle_count
                    FROM fully_completed_today;
                """)

                total_count = cursor.fetchone()[0]

                print(total_count,'total_count-------')

                cursor.execute("SELECT CURRENT_DATE FROM assembly_process")
                time = cursor.fetchone()
                print("time", time)

                cursor.execute("SELECT COUNT(*) FROM station_mst")
                total_station = cursor.fetchone()[0]

                cursor.execute("SELECT COUNT(*) FROM station_mst WHERE is_active = true")
                active_station = cursor.fetchone()[0]

                cursor.execute("""
                    SELECT COUNT(*) FROM assembly_process 
                    WHERE status = 3 AND DATE(end_time) = CURRENT_DATE
                """)
                total_rejected = cursor.fetchone()[0]

            # ------------------------------------------------------
            # 2️⃣  Latest completed process per station
            # ------------------------------------------------------
            with connection.cursor() as cursor:
                cursor.execute("""
                    WITH latest_process AS (
                        SELECT DISTINCT ON (ap.station_id)
                            ap.id,
                            ap.vehicle_id,
                            ap.station_id,
                            ap.start_time,
                            ap.end_time,
                            ap.created_at,
                            ap.status
                        FROM assembly_process ap
                        WHERE ap.status = 2
                        AND DATE(ap.end_time) = CURRENT_DATE
                        ORDER BY ap.station_id, ap.created_at DESC
                    )
                    SELECT 
                        sm.station_name,
                        smp.time AS planned_time,
                        lp.station_id,
                        lp.vehicle_id,
                        lp.start_time,
                        lp.end_time,
                        lp.status,
                        lp.created_at,
                        ROUND(EXTRACT(EPOCH FROM (lp.end_time - lp.start_time)) / 60, 2) AS actual_minutes
                    FROM latest_process lp
                    JOIN station_mst sm ON lp.station_id = sm.id
                    LEFT JOIN station_mapping smp 
                        ON smp.station_id = lp.station_id 
                        AND smp.vehicle_id = lp.vehicle_id
                    ORDER BY sm.id;
                """)
                columns = [col[0] for col in cursor.description]
                live_data = [dict(zip(columns, row)) for row in cursor.fetchall()]

            # ------------------------------------------------------
            # 3️⃣  Completion percentage (per active process)
            # ------------------------------------------------------
          
          
          
            # with connection.cursor() as cursor:
            #     cursor.execute("""
            #         WITH latest_process AS (
            #             SELECT ap.*
            #             FROM assembly_process ap
            #             INNER JOIN (
            #                 SELECT station_id, MAX(created_at) AS latest_created_at
            #                 FROM assembly_process
            #                 GROUP BY station_id
            #             ) latest
            #             ON ap.station_id = latest.station_id
            #             AND ap.created_at = latest.latest_created_at
            #             WHERE ap.status = 1
            #             AND DATE(ap.start_time) = CURRENT_DATE
            #         ),
            #         latest_component AS (
            #             SELECT 
            #                 smc.id AS smc_id,
            #                 smc.station_mapping_id,
            #                 smc.component,
            #                 ROW_NUMBER() OVER (PARTITION BY smc.station_mapping_id ORDER BY smc.id DESC) AS rn
            #             FROM station_mapping_component smc
            #         )
            #         SELECT 
            #             sm.station_name,
            #             sm.id AS station_id,
            #             lp.vehicle_id,
            #             cm.part_number,
            #             cm.name AS component_name,
            #             cm.description,
            #             smc.count AS total_required,
            #             COUNT(ass.scanned_serial_number) AS scanned_count,
            #             ROUND(
            #                 CASE 
            #                     WHEN smc.count > 0 THEN 
            #                         (COUNT(ass.scanned_serial_number)::decimal / smc.count) * 100
            #                     ELSE 0 
            #                 END, 
            #             2) AS completion_percentage
            #         FROM latest_process lp
            #         JOIN station_mst sm 
            #             ON lp.station_id = sm.id
            #         LEFT JOIN station_mapping smp 
            #             ON smp.station_id = sm.id 
            #             AND smp.vehicle_id = lp.vehicle_id
            #         LEFT JOIN latest_component lc 
            #             ON lc.station_mapping_id = smp.id AND lc.rn = 1
            #         LEFT JOIN station_mapping_component smc 
            #             ON smc.id = lc.smc_id
            #         LEFT JOIN component_mst cm 
            #             ON cm.id = smc.component
            #         LEFT JOIN assembly_scanned_status ass 
            #             ON ass.assembly_process_id = lp.id
            #             AND ass.scanned_serial_number = cm.part_number
            #         GROUP BY 
            #             sm.station_name, sm.id, lp.vehicle_id,
            #             cm.part_number, cm.name, cm.description, smc.count
            #         ORDER BY sm.id;
            #     """)
            #     columns = [col[0] for col in cursor.description]
            #     data_completed_percentage = [dict(zip(columns, row)) for row in cursor.fetchall()]


            with connection.cursor() as cursor:
                cursor.execute("""
                    WITH latest_process AS (
                        SELECT ap.*
                        FROM assembly_process ap
                        INNER JOIN (
                            SELECT station_id, MAX(created_at) AS latest_created_at
                            FROM assembly_process
                            WHERE DATE(start_time) = CURRENT_DATE
                            GROUP BY station_id
                        ) latest
                        ON ap.station_id = latest.station_id
                        AND ap.created_at = latest.latest_created_at
                        WHERE ap.status = 1
                    ),
                    latest_component AS (
                        SELECT 
                            smc.id AS smc_id,
                            smc.station_mapping_id,
                            smc.component,
                            ROW_NUMBER() OVER (PARTITION BY smc.station_mapping_id ORDER BY smc.id DESC) AS rn
                        FROM station_mapping_component smc
                    )
                    SELECT 
                        sm.station_name,
                        sm.id AS station_id,
                        COALESCE(lp.vehicle_id, NULL) AS vehicle_id,
                        COALESCE(cm.part_number, '') AS part_number,
                        COALESCE(cm.name, '') AS component_name,
                        COALESCE(cm.description, '') AS description,
                        COALESCE(smc.count, 0) AS total_required,
                        COALESCE(COUNT(ass.scanned_serial_number), 0) AS scanned_count,
                        COALESCE(ROUND(
                            CASE 
                                WHEN smc.count > 0 THEN 
                                    (COUNT(ass.scanned_serial_number)::decimal / smc.count) * 100
                                ELSE 0 
                            END, 
                        2), 0) AS completion_percentage
                    FROM station_mst sm
                    LEFT JOIN latest_process lp 
                        ON lp.station_id = sm.id
                    LEFT JOIN station_mapping smp 
                        ON smp.station_id = sm.id 
                        AND smp.vehicle_id = lp.vehicle_id
                    LEFT JOIN latest_component lc 
                        ON lc.station_mapping_id = smp.id AND lc.rn = 1
                    LEFT JOIN station_mapping_component smc 
                        ON smc.id = lc.smc_id
                    LEFT JOIN component_mst cm 
                        ON cm.id = smc.component
                    LEFT JOIN assembly_scanned_status ass 
                        ON ass.assembly_process_id = lp.id
                        AND ass.scanned_serial_number = cm.part_number
                    GROUP BY 
                        sm.station_name, sm.id, lp.vehicle_id,
                        cm.part_number, cm.name, cm.description, smc.count
                    ORDER BY sm.id;
                """)
                columns = [col[0] for col in cursor.description]
                data_completed_percentage = [dict(zip(columns, row)) for row in cursor.fetchall()]


            # ------------------------------------------------------
            # 4️⃣  Hourly completed vehicles (finished all stations)
            # ------------------------------------------------------




          # ------------------------------------------------------
            # 4️⃣  Hourly completed vehicles (finished all stations)
            # ------------------------------------------------------
            with connection.cursor() as cursor:
                cursor.execute("""
                    WITH total_stations AS (
                        SELECT vehicle_id, COUNT(DISTINCT station_id) AS total_stations
                        FROM station_mapping
                        GROUP BY vehicle_id
                    ),
                    completed_stations_today AS (
                        SELECT vehicle_id, COUNT(DISTINCT station_id) AS completed_stations
                        FROM assembly_process
                        WHERE status = 2
                        AND end_time IS NOT NULL
                        AND DATE(end_time AT TIME ZONE 'Asia/Kolkata') = CURRENT_DATE
                        GROUP BY vehicle_id
                    ),
                    rejected_vehicles AS (
                        SELECT DISTINCT vehicle_id
                        FROM assembly_process
                        WHERE status = 3
                        AND DATE(start_time AT TIME ZONE 'Asia/Kolkata') = CURRENT_DATE
                    ),
                    fully_completed_today AS (
                        SELECT ts.vehicle_id
                        FROM total_stations ts
                        JOIN completed_stations_today cs ON ts.vehicle_id = cs.vehicle_id
                        WHERE ts.total_stations = cs.completed_stations
                        AND ts.vehicle_id NOT IN (SELECT vehicle_id FROM rejected_vehicles)
                    ),
                    last_station_time AS (
                        SELECT ap.vehicle_id, MAX(ap.end_time) AS last_end_time
                        FROM assembly_process ap
                        WHERE ap.status = 2
                        AND ap.end_time IS NOT NULL
                        AND DATE(ap.end_time AT TIME ZONE 'Asia/Kolkata') = CURRENT_DATE
                        GROUP BY ap.vehicle_id
                    )
                    SELECT 
                        DATE_TRUNC('hour', (lst.last_end_time AT TIME ZONE 'Asia/Kolkata')) AS hour_start_ist,
                        COUNT(fct.vehicle_id) AS completed_vehicle_count,
                        MAX(lst.last_end_time) AS last_completed_time
                    FROM fully_completed_today fct
                    JOIN last_station_time lst ON fct.vehicle_id = lst.vehicle_id
                    GROUP BY DATE_TRUNC('hour', (lst.last_end_time AT TIME ZONE 'Asia/Kolkata'))
                    ORDER BY hour_start_ist;
                """)
                columns = [col[0] for col in cursor.description]
                hourly_data = [dict(zip(columns, row)) for row in cursor.fetchall()]

            # ✅ Format time slots as "09:00-10:00" in IST
            ist = pytz.timezone("Asia/Kolkata")
            hourly_completed_vehicles = []

            for item in hourly_data:
                hour_start_local = item["hour_start_ist"].replace(tzinfo=None)
                hour_end_local = hour_start_local + timedelta(hours=1)
                last_completed_time_utc = item["last_completed_time"].replace(tzinfo=timezone.utc)
                last_completed_time_local = last_completed_time_utc.astimezone(ist)

                # Format the slot
                formatted_slot = f"{hour_start_local.strftime('%H:%M')}-{hour_end_local.strftime('%H:%M')}"

                hourly_completed_vehicles.append({
                    "time_slot": formatted_slot,
                    "completed_vehicle_count": int(item["completed_vehicle_count"]),
                    "last_completed_time": last_completed_time_local.isoformat()
                })



                
            # 5️⃣  Stations with active losses/delays
            # ------------------------------------------------------
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT 
                        sm.station_name,
                        ap.station_id,
                        ap.vehicle_id,
                        ap.id AS assembly_process_id,
                        al.remarks,
                        al.created_at AS loss_reported_at
                    FROM assembly_process ap
                    JOIN station_mst sm ON ap.station_id = sm.id
                    LEFT JOIN assembly_losses al ON al.assembly_process_id = ap.id
                    WHERE ap.status = 1
                    AND DATE(ap.start_time) = CURRENT_DATE
                    ORDER BY ap.station_id;
                """)
                columns = [col[0] for col in cursor.description]
                stations_delay = [dict(zip(columns, row)) for row in cursor.fetchall()]

            # ------------------------------------------------------
            # 6️⃣  Current active station performance
            # ------------------------------------------------------
            with connection.cursor() as cursor:
                cursor.execute("""
                    WITH latest_active AS (
                        SELECT
                            ap.station_id,
                            ap.vehicle_id,
                            ap.start_time,
                            ROW_NUMBER() OVER (PARTITION BY ap.station_id ORDER BY ap.start_time DESC) AS rn
                        FROM assembly_process ap
                        WHERE ap.status = 1
                        AND DATE(ap.start_time) = CURRENT_DATE
                    ),
                    latest_component AS (
                        SELECT 
                            smc.id AS smc_id,
                            smc.station_mapping_id,
                            smc.component,
                            smc.count AS total_required,
                            ROW_NUMBER() OVER (PARTITION BY smc.station_mapping_id ORDER BY smc.id DESC) AS rn
                        FROM station_mapping_component smc
                    ),
                    completion_progress AS (
                        SELECT 
                            lp.station_id,
                            lp.vehicle_id,
                            ROUND(
                                CASE 
                                    WHEN smc.count > 0 THEN 
                                        (COUNT(ass.scanned_serial_number)::decimal / smc.count) * 100
                                    ELSE 0 
                                END, 
                            2) AS completion_percentage
                        FROM assembly_process lp
                        JOIN station_mst sm ON lp.station_id = sm.id
                        LEFT JOIN station_mapping smp 
                            ON smp.station_id = sm.id 
                            AND smp.vehicle_id = lp.vehicle_id
                        LEFT JOIN latest_component lc 
                            ON lc.station_mapping_id = smp.id AND lc.rn = 1
                        LEFT JOIN station_mapping_component smc 
                            ON smc.id = lc.smc_id
                        LEFT JOIN component_mst cm 
                            ON cm.id = smc.component
                        LEFT JOIN assembly_scanned_status ass 
                            ON ass.assembly_process_id = lp.id
                            AND ass.scanned_serial_number = cm.part_number
                        WHERE lp.status = 1
                        AND DATE(lp.start_time) = CURRENT_DATE
                        GROUP BY lp.station_id, lp.vehicle_id, smc.count
                    )
                    SELECT
                        sm.id AS station_id,
                        sm.station_name,
                        COALESCE(vm.id, NULL) AS vehicle_id,
                        COALESCE(vm.model_id, '') AS current_machine,
                        CASE 
                            WHEN la.vehicle_id IS NOT NULL THEN 'active'
                            ELSE 'idle'
                        END AS status,
                        la.start_time AS last_start_time,
                        COALESCE((
                            SELECT COUNT(*) 
                            FROM (
                                SELECT DISTINCT ON (ap2.vehicle_id)
                                    ap2.vehicle_id, ap2.status
                                FROM assembly_process ap2
                                WHERE ap2.station_id = sm.id
                                AND DATE(ap2.start_time) = CURRENT_DATE
                                ORDER BY ap2.vehicle_id, ap2.end_time DESC NULLS LAST
                            ) latest
                            WHERE latest.status = 2
                        ), 0) AS completed_today,

                        COALESCE(
                            ROUND(
                                (
                                    SELECT AVG(EXTRACT(EPOCH FROM (ap_sub.end_time - ap_sub.start_time)) / 60)
                                    FROM (
                                        SELECT DISTINCT ON (ap_inner.vehicle_id)
                                            ap_inner.vehicle_id,
                                            ap_inner.start_time,
                                            ap_inner.end_time
                                        FROM assembly_process ap_inner
                                        WHERE ap_inner.station_id = sm.id
                                        AND ap_inner.status = 2
                                        AND ap_inner.end_time IS NOT NULL
                                        AND DATE(ap_inner.end_time) = CURRENT_DATE
                                        ORDER BY ap_inner.vehicle_id, ap_inner.end_time DESC
                                    ) AS ap_sub
                                )::numeric, 
                            2), 
                        0) AS avg_time_per_unit,

                               
                        COALESCE(cp.completion_percentage, 0) AS completion_percentage
                    FROM station_mst sm
                    LEFT JOIN latest_active la 
                        ON la.station_id = sm.id AND la.rn = 1
                    LEFT JOIN vehicle_mst vm 
                        ON vm.id = la.vehicle_id
                    LEFT JOIN assembly_process ap3
                        ON ap3.station_id = sm.id 
                        AND ap3.status = 2 
                        AND DATE(ap3.end_time) = CURRENT_DATE
                    LEFT JOIN completion_progress cp
                        ON cp.station_id = sm.id AND cp.vehicle_id = vm.id
                    GROUP BY sm.id, sm.station_name, vm.id, vm.model_id, la.start_time, la.vehicle_id, cp.completion_percentage
                    ORDER BY sm.id;
                """)
                columns = [col[0] for col in cursor.description]
                station_performance_details = [dict(zip(columns, row)) for row in cursor.fetchall()]

            target_value = 100  # Daily target (can make configurable later)
            target_percentage = round((total_count / target_value) * 100, 2) if target_value > 0 else 0

            # ------------------------------------------------------
            # ✅  Final API Response
            # ------------------------------------------------------
            return Response({
                "completed_count": total_count,
                "target": target_value,
                "target_percentage": target_percentage,
                "total_station": total_station,
                "active_station": active_station,
                "total_rejected": total_rejected,
                "live_stations": live_data,
                "data_completed_precentage": data_completed_percentage,
                "hourly_completed_vehicles": hourly_completed_vehicles,
                "stations_delay": stations_delay,
                "station_performance_details": station_performance_details
            })

        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)






