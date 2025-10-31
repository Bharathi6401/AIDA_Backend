from django.db import connection


def get_all_assembly_process():
    """
    Fetch all assembly process records with calculated time_taken.
    """
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT  
                ap.id,
                ap.vehicle_id,
                vm.name AS vehicle_name,
                ap.sub_assembly_id,
                asm.sub_assembly_name,
                ap.station_id,
                sm.station_name,
                ap.status,
                ap.component_id,
                cm.name AS component_name,
                ap.torque_spec,
                ap.tool_id,
                tm.name,
                ap.start_time,
                ap.end_time,
                CASE 
                    WHEN end_time IS NOT NULL THEN
                        (TRUNC(EXTRACT(EPOCH FROM (end_time - start_time)) / 86400) || 'd ' ||
                        TO_CHAR(justify_hours(justify_days(end_time - start_time)), 'HH24"h" MI"m" SS"s"'))
                    ELSE NULL
                END AS time_taken,
                TO_CHAR(ap.created_at, 'DD-MM-YYYY') AS date
            FROM public.assembly_process ap
            INNER JOIN vehicle_mst vm ON ap.vehicle_id =vm.id
            INNER JOIN sub_assembly_mst asm ON ap.sub_assembly_id=asm.id
            INNER JOIN station_mst sm ON ap.station_id=sm.id
            INNER JOIN component_mst cm ON ap.component_id=cm.id
            INNER JOIN tool_mst tm ON ap.tool_id=tm.id
            ORDER BY id ASC;
        """)
        rows = cursor.fetchall()
        columns = [col[0] for col in cursor.description]

    return [dict(zip(columns, row)) for row in rows]
