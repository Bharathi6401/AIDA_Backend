from rest_framework.views import APIView
from rest_framework.response import Response
from django.db import connection
from rest_framework import status

class LiveStreamAPIView(APIView):
    def post(self, request):
        try:
            with connection.cursor() as cursor:
                # --- Aggregated counts ---
                cursor.execute("SELECT COUNT(*) FROM assembly_process WHERE status = 2 AND DATE(end_time) = CURRENT_DATE")
                total_count = cursor.fetchone()[0]

                cursor.execute("SELECT COUNT(*) FROM station_mst")
                total_station = cursor.fetchone()[0]

                cursor.execute("SELECT COUNT(*) FROM station_mst WHERE is_active = true")
                active_station = cursor.fetchone()[0]

                cursor.execute("SELECT COUNT(*) FROM assembly_process WHERE status = 3 AND DATE(end_time) = CURRENT_DATE")
                total_rejected = cursor.fetchone()[0]

                # --- Latest process per station (based on created_at DESC) ---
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
                        ROUND(
                            EXTRACT(EPOCH FROM (lp.end_time - lp.start_time)) / 60, 
                        2) AS actual_minutes
                    FROM latest_process lp
                    JOIN station_mst sm ON lp.station_id = sm.id
                    LEFT JOIN station_mapping smp 
                        ON smp.station_id = lp.station_id 
                        AND smp.vehicle_id = lp.vehicle_id
                    ORDER BY sm.id;
                """)

                # --- Convert SQL result to JSON-friendly dict list ---
                columns = [col[0] for col in cursor.description]
                live_data = [dict(zip(columns, row)) for row in cursor.fetchall()]

                cursor.execute("""
                    WITH latest_process AS (
                        SELECT ap.*
                        FROM assembly_process ap
                        INNER JOIN (
                            SELECT station_id, MAX(created_at) AS latest_created_at
                            FROM assembly_process
                           
                            GROUP BY station_id
                        ) latest
                        ON ap.station_id = latest.station_id
                        AND ap.created_at = latest.latest_created_at
                        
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
                        lp.vehicle_id,
                        cm.part_number,
                        cm.name AS component_name,
                        cm.description,
                        smc.count AS total_required,
                        COUNT(ass.scanned_serial_number) AS scanned_count,
                        ROUND(
                            CASE 
                                WHEN smc.count > 0 THEN 
                                    (COUNT(ass.scanned_serial_number)::decimal / smc.count) * 100
                                ELSE 0 
                            END, 
                        2) AS completion_percentage
                    FROM latest_process lp
                    JOIN station_mst sm 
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


                # Vehicles that have finished all stations (based on status or completion)
                cursor.execute(f"""
                    WITH vehicle_completion AS (
                        SELECT
                            ap.vehicle_id,
                            COUNT(DISTINCT ap.station_id) AS completed_stations,
                            MAX(ap.end_time) AS last_end_time
                        FROM assembly_process ap
                        WHERE ap.status = 2  -- completed status for that station
                        AND DATE(ap.end_time) = CURRENT_DATE
                        GROUP BY ap.vehicle_id
                    )
                    SELECT 
                        DATE_TRUNC('hour', vc.last_end_time) AS hour_slot,
                        COUNT(vc.vehicle_id) AS completed_vehicle_count
                    FROM vehicle_completion vc
                    WHERE vc.completed_stations = {active_station}
                    GROUP BY hour_slot
                    ORDER BY hour_slot;
                """)

                columns = [col[0] for col in cursor.description]
                hourly_data = [dict(zip(columns, row)) for row in cursor.fetchall()]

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
                    ORDER BY ap.station_id;
                """)

                columns = [col[0] for col in cursor.description]
                stations_delay = [dict(zip(columns, row)) for row in cursor.fetchall()]


              
                cursor.execute("""
                    WITH station_stats AS (
                        SELECT 
                            sm.id AS station_id,
                            sm.station_name,

                            -- Current active vehicle (status = 1)
                            vm.id AS vehicle_id,
                            vm.model_id AS current_machine,
                            CASE 
                                WHEN ap.id IS NOT NULL THEN 'active'
                                ELSE 'idle'
                            END AS status,

                            -- Completed count today
                            COALESCE((
                                SELECT COUNT(DISTINCT ap2.vehicle_id)
                                FROM assembly_process ap2
                                WHERE ap2.station_id = sm.id
                                AND ap2.status = 2
                                AND DATE(ap2.end_time) = CURRENT_DATE
                            ), 0) AS completed_today,

                            -- Average time per completed unit (in minutes)
                            COALESCE(ROUND(AVG(EXTRACT(EPOCH FROM (ap3.end_time - ap3.start_time)) / 60)::numeric, 2), 0) AS avg_time_per_unit
                        FROM station_mst sm
                        LEFT JOIN assembly_process ap
                            ON ap.station_id = sm.id AND ap.status = 1
                        LEFT JOIN vehicle_mst vm
                            ON vm.id = ap.vehicle_id
                        LEFT JOIN assembly_process ap3
                            ON ap3.station_id = sm.id AND ap3.status = 2 AND DATE(ap3.end_time) = CURRENT_DATE
                        GROUP BY sm.id, sm.station_name, vm.id, vm.model_id, ap.id
                        ORDER BY sm.id
                    )
                    SELECT * FROM station_stats;
                """)

                columns = [col[0] for col in cursor.description]
                station_performance_details = [dict(zip(columns, row)) for row in cursor.fetchall()]

            return Response({
                "completed_count": total_count,
                "total_station": total_station,
                "active_station": active_station,
                "total_rejected": total_rejected,
                "live_stations": live_data,
                "data_completed_precentage":data_completed_percentage,
                "hourly_completed_vehicles": hourly_data,
                "stations_delay": stations_delay,
                "station_performance_details": station_performance_details
            })
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)



