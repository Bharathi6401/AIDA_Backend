from rest_framework.views import APIView
from rest_framework.response import Response
from django.db import connection
from rest_framework import status
from django.http import JsonResponse


from datetime import datetime, timedelta, timezone
import pytz


class plantDropDown(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT plant_id, plant_name FROM plant_mst WHERE is_active = true ORDER BY plant_id ASC"
            )
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()
            print(rows, "rows")
        data = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(data, safe=False)


class oldLiveStreamAPIView(APIView):
    def get(self, request):
        try:
            # ------------------------------------------------------
            # 1️⃣  Aggregate counts
            # ------------------------------------------------------
            with connection.cursor() as cursor:

                print("1111------")

                cursor.execute(
                    """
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
                """
                )

                total_count = cursor.fetchone()[0]

                print(total_count, "total_count-------")

                # cursor.execute("SELECT CURRENT_DATE FROM assembly_process")
                # time = cursor.fetchone()
                # print("time", time)

                cursor.execute(
                    """
                    SELECT 
                        COUNT(*) AS total_station,
                        COUNT(*) FILTER (WHERE is_active = TRUE) AS active_station
                    FROM station_mst
                """
                )
                row = cursor.fetchone()
                total_station, active_station = row

                cursor.execute(
                    """
                    SELECT COUNT(*) FROM assembly_process 
                    WHERE status = 3 AND DATE(end_time) = CURRENT_DATE
                """
                )
                total_rejected = cursor.fetchone()[0]

            # ------------------------------------------------------
            # 2️⃣  Latest completed process per station
            # ------------------------------------------------------
            with connection.cursor() as cursor:
                cursor.execute(
                    """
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
                """
                )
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

                # with connection.cursor() as cursor:
                cursor.execute(
                    """
                    WITH active_process AS (
                        SELECT ap.*
                        FROM assembly_process ap
                        WHERE ap.status = 1
                        AND DATE(ap.start_time) = CURRENT_DATE
                    ),
                    latest_process_component AS (
                        SELECT DISTINCT ON (ap.station_id, ap.component_id)
                            ap.id AS ap_id,
                            ap.station_id,
                            ap.vehicle_id,
                            ap.component_id,
                            ap.created_at
                        FROM active_process ap
                        ORDER BY ap.station_id, ap.component_id, ap.created_at DESC
                    )
                    SELECT 
                        sm.station_name,
                        sm.id AS station_id,
                        lpc.vehicle_id,
                        cm.part_number,
                        cm.name AS component_name,
                        cm.description,
                        smc.count AS total_required,

                        COUNT(ass.scanned_serial_number) AS scanned_count,

                        ROUND(
                            CASE WHEN smc.count > 0 THEN
                                (COUNT(ass.scanned_serial_number)::decimal / smc.count) * 100
                            ELSE 0 END, 2
                        ) AS completion_percentage

                    FROM station_mst sm

                    -- Join the correct process per component
                    LEFT JOIN latest_process_component lpc
                        ON lpc.station_id = sm.id

                    LEFT JOIN station_mapping smp
                        ON smp.station_id = sm.id
                        AND smp.vehicle_id = lpc.vehicle_id

                    LEFT JOIN station_mapping_component smc
                        ON smc.station_mapping_id = smp.id
                        AND smc.component = lpc.component_id

                    LEFT JOIN component_mst cm
                        ON cm.id = smc.component

                    LEFT JOIN assembly_scanned_status ass
                        ON ass.assembly_process_id = lpc.ap_id
                        AND ass.scanned_serial_number = cm.part_number

                    GROUP BY sm.station_name, sm.id, lpc.vehicle_id,
                            cm.part_number, cm.name, cm.description, smc.count

                    ORDER BY sm.id, cm.part_number;

                """
                )
                columns = [col[0] for col in cursor.description]
                data_completed_percentage = [
                    dict(zip(columns, row)) for row in cursor.fetchall()
                ]

                cursor.execute(
                    """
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
                """
                )
                columns = [col[0] for col in cursor.description]
                hourly_data = [dict(zip(columns, row)) for row in cursor.fetchall()]

                ist = pytz.timezone("Asia/Kolkata")
                hourly_completed_vehicles = []

                for item in hourly_data:
                    hour_start_local = item["hour_start_ist"].replace(tzinfo=None)
                    hour_end_local = hour_start_local + timedelta(hours=1)
                    last_completed_time_utc = item["last_completed_time"].replace(
                        tzinfo=timezone.utc
                    )
                    last_completed_time_local = last_completed_time_utc.astimezone(ist)

                    formatted_slot = f"{hour_start_local.strftime('%H:%M')}-{hour_end_local.strftime('%H:%M')}"

                    hourly_completed_vehicles.append(
                        {
                            "time_slot": formatted_slot,
                            "completed_vehicle_count": int(
                                item["completed_vehicle_count"]
                            ),
                            "last_completed_time": last_completed_time_local.isoformat(),
                        }
                    )

                cursor.execute(
                    """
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
                """
                )
                columns = [col[0] for col in cursor.description]
                stations_delay = [dict(zip(columns, row)) for row in cursor.fetchall()]


                cursor.execute(
                    """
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
                """
                )
                columns = [col[0] for col in cursor.description]
                station_performance_details = [
                    dict(zip(columns, row)) for row in cursor.fetchall()
                ]

            target_value = 100 
            target_percentage = (
                round((total_count / target_value) * 100, 2) if target_value > 0 else 0
            )


            return Response(
                {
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
                    "station_performance_details": station_performance_details,
                }
            )

        except Exception as e:
            return Response(
                {"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class LiveStreamAPIView(APIView):
    def post(self, request):
        try:
            plant_id = request.data.get("plant_id")
            print(plant_id,'plant_id------->')

            with connection.cursor() as cursor:


                if plant_id:
                    plant_filter = "WHERE pm.plant_id = %s"
                    main_filter = "AND m.plant = %s"
                    params = [plant_id]
                    Plant_params = [plant_id,plant_id]
                else:
                    plant_filter = ""
                    main_filter = ""    # no filter
                    params = []
                    Plant_params = [None, None]



                cursor.execute(
                    """
                    SELECT 
                        COUNT(*) AS total_station,
                        COUNT(*) FILTER (WHERE is_active = TRUE) AS active_station
                    FROM station_mst
                """
                )
                row = cursor.fetchone()
                total_station, active_station = row



                # cursor.execute("""
                #     WITH

                #     -- 1️⃣ Get TRUE main assemblies (assembly_type = 1)
                #     vehicle_main AS (
                #         SELECT DISTINCT vehicle_id, assembly_id AS main_assembly_id
                #         FROM assembly_process
                #         WHERE assembly_type = 1
                #     ),

                #     -- 2️⃣ Apply plant filter
                #     vehicle_main_filtered AS (
                #         SELECT vm.vehicle_id, vm.main_assembly_id
                #         FROM vehicle_main vm
                #         JOIN main_assembly_mst m ON m.id = vm.main_assembly_id
                #         WHERE (m.plant = %s)
                #     ),

                #     -- 3️⃣ Required main stations
                #     req_main AS (
                #         SELECT vm.vehicle_id, s.id AS req_node
                #         FROM vehicle_main_filtered vm
                #         JOIN station_mst s ON s.assembly_id = vm.main_assembly_id
                #     ),

                #     --cheked           

                #     -- 4️⃣ Required sub assemblies
                #     req_sub AS (
                #         SELECT vm.vehicle_id, sa.id AS req_node
                #         FROM vehicle_main_filtered vm
                #         JOIN station_mst s ON s.assembly_id = vm.main_assembly_id
                #         LEFT JOIN sub_assembly_mst sa ON sa.station = s.id
                #         WHERE sa.id IS NOT NULL
                #     ),
                #     --cheked
                                  
                #     -- 5️⃣ Required sub stations
                #     req_sub_station AS (
                #         SELECT vm.vehicle_id, vm.main_assembly_id,s.id AS station_mst_id, sa.id AS sub_as_id,
                #         CASE 
                #             WHEN sa.is_station = TRUE THEN sas.id          -- if station → use station id
                #             ELSE 0                                          -- if not station → set to 0
                #         END AS req_node
                #         FROM vehicle_main_filtered vm
                #         JOIN station_mst s ON s.assembly_id = vm.main_assembly_id
                #         JOIN sub_assembly_mst sa ON sa.station = s.id
                #         JOIN sub_assembly_station sas ON sas.sub_assembly_id = sa.id AND sa.is_station = TRUE 
                #     ),
                               
                              

                #     -- 6️⃣ Combine all required nodes
                #     required AS (
                #         # SELECT vehicle_id, req_node FROM req_main
                #         # UNION ALL
                #         # SELECT vehicle_id, req_node FROM req_sub
                #         # UNION ALL
                #         SELECT vehicle_id, req_node FROM req_sub_station
                #     ),

                #     required_count AS (
                #         SELECT vehicle_id, COUNT(*) AS total_required
                #         FROM required
                #         GROUP BY vehicle_id
                #     ),

                #     -- 7️⃣ Completed nodes
                #     completed AS (
                #         SELECT 
                #             vehicle_id,
                #             CASE
                #                 WHEN assembly_type = 1 AND station_id IN (SELECT id FROM station_mst) THEN station_id
                #                 WHEN assembly_type = 2 AND station_id IN (SELECT id FROM sub_assembly_station)
                #                     THEN station_id
                #                 WHEN assembly_type = 2 THEN assembly_id
                #             END AS done_node
                #         FROM assembly_process
                #         WHERE status = 2
                #     ),

                #     completed_count AS (
                #         SELECT vehicle_id, COUNT(DISTINCT done_node) AS total_done
                #         FROM completed
                #         WHERE done_node IS NOT NULL
                #         GROUP BY vehicle_id
                #     )

                #     SELECT COUNT(*)
                #     FROM required_count r
                #     JOIN completed_count c ON r.vehicle_id = c.vehicle_id
                #     WHERE r.total_required = c.total_done;
                #     """, [plant_id, plant_id])

                # row = cursor.fetchone()
                # completed_count = row[0] if row else 0


                cursor.execute("""
                   

                    WITH vehicle_main AS (
                        SELECT DISTINCT
                            vehicle_id,
                            assembly_id AS main_assembly_id
                        FROM assembly_process

                    ),

                    vehicle_main_filtered AS (
                        SELECT
                            vm.vehicle_id,
                            vm.main_assembly_id
                        FROM vehicle_main vm
                        JOIN main_assembly_mst m
                            ON m.id = vm.main_assembly_id
                        WHERE (%s IS NULL OR m.plant = %s)
                    ),

                    /* =========================
                    REQUIRED NODES
                    ========================= */

                    required_nodes AS (
                        SELECT DISTINCT
                            vm.vehicle_id,
                            CASE
                                -- if sub-assembly is a station, use station id
                                WHEN sa.is_station = TRUE THEN sas.id
                                -- otherwise use sub-assembly id
                                ELSE sa.id
                            END AS node_id
                        FROM vehicle_main_filtered vm
                        JOIN station_mst s
                            ON s.assembly_id = vm.main_assembly_id
                        JOIN sub_assembly_mst sa
                            ON sa.station = s.id
                        LEFT JOIN sub_assembly_station sas
                            ON sas.sub_assembly_id = sa.id
                    ),

                    required_count AS (
                        SELECT
                            vehicle_id,
                            COUNT(node_id) AS total_required
                        FROM required_nodes
                        GROUP BY vehicle_id
                    ),

                    /* =========================
                    COMPLETED NODES
                    ========================= */

                    completed_nodes AS (
                        SELECT DISTINCT
                            ap.vehicle_id,
                            CASE
                                -- main assembly → station
                                WHEN ap.assembly_type = 1
                                    AND ap.station_id IN (SELECT id FROM station_mst)
                                    THEN ap.station_id

                                -- sub assembly → station
                                WHEN ap.assembly_type = 2
                                    AND ap.station_id IN (SELECT id FROM sub_assembly_station)
                                    THEN ap.station_id

                                -- sub assembly → sub-assembly id
                                WHEN ap.assembly_type = 2
                                    THEN ap.assembly_id
                            END AS node_id
                        FROM assembly_process ap
                        WHERE ap.status = 2
                    ),

                    /* =========================
                    COUNT ONLY COMPLETED THAT
                    ARE ACTUALLY REQUIRED
                    ========================= */

                    completed_count AS (
                        SELECT
                            r.vehicle_id,
                            COUNT(c.node_id) AS total_completed
                        FROM required_nodes r
                        LEFT JOIN completed_nodes c
                            ON c.vehicle_id = r.vehicle_id
                        AND c.node_id   = r.node_id
                        GROUP BY r.vehicle_id
                    )

                    /* =========================
                    FINAL RESULT
                    ========================= */



                    SELECT COUNT(*)
                        FROM required_count r
                        JOIN completed_count c ON r.vehicle_id = c.vehicle_id
                        WHERE r.total_required = c.total_completed;

                    """, [plant_id,plant_id])

                row = cursor.fetchone()
                completed_count = row[0] if row else 0



                cursor.execute(
                    """
                    WITH latest_time AS (
                        SELECT 
                            station_id,
                            vehicle_id,
                            MAX(end_time) AS last_completed_time
                        FROM assembly_process
                        WHERE status = 2 AND assembly_type = 1
                        GROUP BY station_id, vehicle_id
                    ),

                    required_components AS (
                        SELECT 
                            sm.id AS station_id,
                            sm.station_name,
                            masm.vehicle_id,
                            COUNT(*) AS total_required
                        FROM main_assembly_station_mapping masm
                        JOIN station_mst sm ON masm.station = sm.id
                        GROUP BY sm.id, sm.station_name, masm.vehicle_id
                    ),

                    assembled_components AS (
                        SELECT
                            ap.station_id,
                            ap.vehicle_id,
                            COUNT(
                                DISTINCT CASE
                                    WHEN ap.status = 2 THEN ap.vehicle_id
                                END
                            ) AS total_assembled
                        FROM assembly_process ap
                        JOIN latest_time lt
                        ON ap.station_id = lt.station_id
                        AND ap.vehicle_id = lt.vehicle_id
                        AND ap.end_time <= lt.last_completed_time   -- 🔥 only count up to last completed
                        WHERE ap.assembly_type = 1
                        GROUP BY ap.station_id, ap.vehicle_id
                    )

                    SELECT
                        rc.station_id,
                        rc.station_name,
                        rc.vehicle_id,
                        rc.total_required,
                        COALESCE(ac.total_assembled, 0) AS total_assembled,
                        ROUND(
                            (COALESCE(ac.total_assembled, 0)::DECIMAL / rc.total_required) * 100,
                            2
                        ) AS completion_percentage
                    FROM required_components rc
                    LEFT JOIN assembled_components ac 
                        ON rc.station_id = ac.station_id
                    AND rc.vehicle_id = ac.vehicle_id
                    ORDER BY rc.station_id, rc.vehicle_id;
                """
                )

                columns = [col[0] for col in cursor.description]
                main_progress = [dict(zip(columns, row)) for row in cursor.fetchall()]

               
               
                cursor.execute(
                    """
                    WITH latest_time AS (
                        SELECT 
                            assembly_id AS sub_assembly_id,
                            station_id AS sub_station_id,
                            vehicle_id,
                            MAX(end_time) AS last_completed_time
                        FROM assembly_process
                        WHERE status = 2 AND assembly_type = 2
                        GROUP BY assembly_id, station_id, vehicle_id
                    ),

                    required_components AS (
                        SELECT
                            sam.id AS sub_assembly_id,
                            sam.name AS sub_assembly_name,
                            sas.id AS sub_station_id,
                            sas.name AS sub_station_name,
                            sasm.vehicle_id,
                            COUNT(*) AS total_required
                        FROM sub_assembly_station_mapping sasm
                        JOIN sub_assembly_station sas ON sasm.station_id = sas.id
                        JOIN sub_assembly_mst sam ON sas.sub_assembly_id = sam.id
                        GROUP BY
                            sam.id, sam.name,
                            sas.id, sas.name,
                            sasm.vehicle_id
                    ),

                    assembled_components AS (
                        SELECT
                            ap.assembly_id AS sub_assembly_id,
                            ap.station_id AS sub_station_id,
                            ap.vehicle_id,
                            COUNT(DISTINCT ap.component_id) AS total_assembled
                        FROM assembly_process ap
                        JOIN latest_time lt
                        ON ap.assembly_id = lt.sub_assembly_id
                        AND ap.station_id = lt.sub_station_id
                        AND ap.vehicle_id = lt.vehicle_id
                        AND ap.end_time <= lt.last_completed_time   -- 🔥 only count up to last completed
                        WHERE ap.status = 2 AND ap.assembly_type = 2
                        GROUP BY ap.assembly_id, ap.station_id, ap.vehicle_id
                    )

                    SELECT
                        rc.sub_assembly_id,
                        rc.sub_assembly_name,
                        rc.sub_station_id,
                        rc.sub_station_name,
                        rc.vehicle_id,
                        rc.total_required,
                        COALESCE(ac.total_assembled, 0) AS total_assembled,
                        ROUND(
                            (COALESCE(ac.total_assembled, 0)::DECIMAL / rc.total_required) * 100,
                            2
                        ) AS completion_percentage
                    FROM required_components rc
                    LEFT JOIN assembled_components ac
                        ON rc.sub_assembly_id = ac.sub_assembly_id
                    AND rc.sub_station_id = ac.sub_station_id
                    AND rc.vehicle_id = ac.vehicle_id
                    ORDER BY rc.sub_assembly_id, rc.sub_station_id, rc.vehicle_id;
                """
                )
                columns = [col[0] for col in cursor.description]
                sub_progress = [dict(zip(columns, row)) for row in cursor.fetchall()]

                cursor.execute(
                    """
                    WITH latest_process AS (
                        SELECT DISTINCT ON (ap.station_id)
                            ap.id,ap.vehicle_id,ap.station_id,
                            ap.assembly_id,ap.start_time,
                            ap.end_time,ap.created_at,ap.status
                        FROM assembly_process ap
                        WHERE ap.status = 2
                        AND ap.assembly_type = 1
                        AND DATE(ap.end_time) = CURRENT_DATE
                        ORDER BY ap.station_id, ap.end_time DESC
                    )
                    SELECT 
                        sm.station_name,
                        masm.time AS planned_time,
                        lp.station_id,
                        lp.vehicle_id,
                        lp.start_time,
                        lp.end_time,
                        lp.status,
                        lp.created_at,
                        ROUND(
                            EXTRACT(EPOCH FROM (lp.end_time - lp.start_time)) / 60,
                            2
                        ) AS actual_minutes
                    FROM latest_process lp
                    JOIN main_assembly_mst mam
                        ON lp.assembly_id = mam.id
                    JOIN station_mst sm
                        ON sm.id = lp.station_id
                    JOIN plant_mst pm
                        ON mam.plant = pm.plant_id
                    LEFT JOIN main_assembly_station_mapping masm
                        ON masm.station = lp.station_id
                    AND masm.vehicle_id = lp.vehicle_id
                    WHERE (%s IS NULL OR mam.plant = %s)
                    ORDER BY sm.id;
                    """,
                    [plant_id, plant_id],
                )

                columns = [col[0] for col in cursor.description]
                live_stations = [dict(zip(columns, row)) for row in cursor.fetchall()]

                # cursor.execute(
                #     f"""
                #     WITH latest_process AS (
                #         SELECT 
                #             ap.id, ap.vehicle_id, ap.station_id,ap.assembly_id,
                #             ap.start_time, ap.end_time, ap.created_at, ap.status
                #         FROM assembly_process ap
                #         WHERE ap.status = 2
                #           AND ap.assembly_type = 2
                #           AND DATE(ap.end_time) = CURRENT_DATE
                #         ORDER BY ap.station_id, ap.end_time DESC
                #     )
                #     SELECT 
                #         COALESCE(sas.name, sam.name) AS sub_assembly_or_station,
                #         sm.station_name AS main_station_name,
                #         sasm.time AS planned_time,
                #         lp.station_id, lp.vehicle_id,
                #         lp.start_time, lp.end_time, lp.status, lp.created_at,
                #         sas.id AS sub_station_id,
                #         sas.name AS sub_assembly_station_name,
                #         sam.id AS sub_assembly_id,
                #         sam.name AS sub_assembly_name,
                #         mam.main_assembly,
                #         ROUND(EXTRACT(EPOCH FROM (lp.end_time - lp.start_time)) / 60, 2)
                #             AS actual_minutes
                #     FROM latest_process lp
                #     JOIN sub_assembly_mst sam
                #         ON lp.assembly_id = sam.id AND sam.is_station = TRUE
                #     JOIN sub_assembly_station sas 
                #         ON lp.station_id = sas.id
                #     LEFT JOIN sub_assembly_station sas 
                #         ON sam.id = sas.sub_assembly_id AND sas.is_active = TRUE
                #     JOIN plant_mst pm 
                #         ON mam.plant = pm.plant_id
                #     LEFT JOIN sub_assembly_station_mapping sasm 
                #         ON sasm.station_id = lp.station_id 
                #         AND sasm.vehicle_id = lp.vehicle_id
                #     {plant_filter}
                #     ORDER BY sm.id;
                # """,
                #     params,
                # )

                # columns = [col[0] for col in cursor.description]
                # sub_live_data = [dict(zip(columns, row)) for row in cursor.fetchall()]

                cursor.execute(
                    """
                    WITH latest_process AS (
                        SELECT DISTINCT ON (ap.station_id, ap.vehicle_id)
                            ap.id,
                            ap.vehicle_id,
                            ap.station_id,
                            ap.assembly_id,
                            ap.start_time,
                            ap.end_time,
                            ap.created_at,
                            ap.status
                        FROM assembly_process ap
                        WHERE ap.status = 2
                        AND ap.assembly_type = 2
                        AND DATE(ap.end_time) = CURRENT_DATE
                        ORDER BY
                            ap.station_id,
                            ap.vehicle_id,
                            ap.end_time DESC
                    )

                    SELECT
                        COALESCE(sas.name, sam.name) AS sub_assembly_or_station,
                        sm.station_name              AS main_station_name,
                        sasm.time                    AS planned_time,

                        lp.station_id,
                        lp.vehicle_id,
                        lp.start_time,
                        lp.end_time,
                        lp.status,
                        lp.created_at,

                        sas.id   AS sub_station_id,
                        sas.name AS sub_assembly_station_name,
                        sam.id   AS sub_assembly_id,
                        sam.name AS sub_assembly_name,

                        mam.main_assembly,

                        ROUND(
                            EXTRACT(EPOCH FROM (lp.end_time - lp.start_time)) / 60,
                            2
                        ) AS actual_minutes

                    FROM latest_process lp

                    /* Sub-assembly */
                    JOIN sub_assembly_mst sam
                        ON lp.assembly_id = sam.id

                    /* Sub-assembly station */
                    LEFT JOIN sub_assembly_station sas
                        ON sas.id = lp.station_id
                        AND sas.sub_assembly_id = sam.id
                        AND sas.is_active = TRUE

                    /* Main station */
                    JOIN station_mst sm
                        ON sm.id = sam.station

                    /* Main assembly */
                    JOIN main_assembly_mst mam
                        ON mam.id = sm.assembly_id

                    /* Plant */
                    JOIN plant_mst pm
                        ON pm.plant_id = mam.plant

                    /* Planned time */
                    LEFT JOIN sub_assembly_station_mapping sasm
                        ON sasm.station_id = lp.station_id
                    AND sasm.vehicle_id = lp.vehicle_id

                    WHERE (%s IS NULL OR mam.plant = %s)

                    ORDER BY sas.id;
                    """,
                    [plant_id, plant_id],
                )

                columns = [col[0] for col in cursor.description]
                sub_live_data = [dict(zip(columns, row)) for row in cursor.fetchall()]



                cursor.execute(
                    """
                    WITH latest_process AS (
                        SELECT DISTINCT ON (job_card_id)
                            job_card_id,
                            station_id as station
                        FROM assembly_process
                        ORDER BY job_card_id, created_at DESC
                    )
                    SELECT 
                        lt.id AS loss_type_id,
                        lt.loss_name,
                        COUNT(al.id) AS total_losses
                    FROM assembly_losses al
                    JOIN loss_type lt ON al.loss_type_id = lt.id
                    JOIN latest_process lp ON lp.job_card_id = al.job_card_id
                    GROUP BY lt.id, lt.loss_name
                    ORDER BY total_losses DESC
                    LIMIT 5;
                """
                )

                cols = [c[0] for c in cursor.description]
                hot_losses = [dict(zip(cols, row)) for row in cursor.fetchall()]


                cursor.execute(
                    """
                    WITH latest_process AS (
                        SELECT DISTINCT ON (job_card_id)
                            job_card_id,
                            station_id as station
                        FROM assembly_process
                        ORDER BY job_card_id, created_at DESC
                    )
                    SELECT 
                        al.id AS loss_id,
                        lt.loss_name,
                        al.remarks,
                        al.created_at,
                        sm.station_name,
                        lp.job_card_id
                    FROM assembly_losses al
                    JOIN loss_type lt ON al.loss_type_id = lt.id
                    JOIN latest_process lp ON al.job_card_id = lp.job_card_id
                    JOIN station_mst sm ON lp.station = sm.id
                    ORDER BY al.created_at DESC
                    LIMIT 10;
                """
                )

                cols = [c[0] for c in cursor.description]
                latest_losses = [dict(zip(cols, row)) for row in cursor.fetchall()]

                target_value = 100 
                target_percentage = (
                    round((completed_count / target_value) * 100, 2) if target_value > 0 else 0
                )

            return JsonResponse(
                {
                    "completed_count": completed_count,
                    "target_percentage": target_percentage,
                    "total_station": total_station,
                    "active_station": active_station,
                    "live_stations": live_stations,
                    "sub_live_data": sub_live_data,
                    "main_progress": main_progress,
                    "sub_progress": sub_progress,
                   
                    "hot_losses": hot_losses,
                    "latest_losses": latest_losses,
                }
            )

        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)



