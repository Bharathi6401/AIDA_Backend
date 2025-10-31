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
                sm.plant,
                pm.plant_name,
                ap.status,
                ap.component_id,
                cm.name AS component_name,
                ap.torque_spec,
                ap.tool_id,
                tm.name,
                ap.start_time,
                ap.end_time,
                CASE 
                    WHEN ap.end_time IS NOT NULL THEN
                        (TRUNC(EXTRACT(EPOCH FROM (ap.end_time - ap.start_time)) / 86400) || 'd ' ||
                        TO_CHAR(justify_hours(justify_days(ap.end_time - ap.start_time)), 'HH24"h" MI"m" SS"s"'))
                    ELSE NULL
                END AS time_taken,
                TO_CHAR(ap.created_at, 'DD-MM-YYYY') AS date
            FROM public.assembly_process ap
            INNER JOIN vehicle_mst vm ON ap.vehicle_id =vm.id
            INNER JOIN sub_assembly_mst asm ON ap.sub_assembly_id=asm.id
            INNER JOIN station_mst sm ON ap.station_id=sm.id
            INNER JOIN component_mst cm ON ap.component_id=cm.id
            INNER JOIN tool_mst tm ON ap.tool_id=tm.id
            INNER JOIN plant_mst pm ON sm.plant=pm.plant_id 
            ORDER BY id ASC;
        """)
        rows = cursor.fetchall()
        columns = [col[0] for col in cursor.description]

    return [dict(zip(columns, row)) for row in rows]


def get_report_filter_data(status, sub_assembly, station, vehicle, from_date=None, to_date=None):
    query = """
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
                WHEN ap.end_time IS NOT NULL THEN
                    (TRUNC(EXTRACT(EPOCH FROM (ap.end_time - ap.start_time)) / 86400) || 'd ' ||
                    TO_CHAR(justify_hours(justify_days(ap.end_time - ap.start_time)), 'HH24\"h\" MI\"m\" SS\"s\"'))
                ELSE NULL
            END AS time_taken,
            TO_CHAR(ap.created_at, 'DD-MM-YYYY') AS date
        FROM public.assembly_process ap
        INNER JOIN vehicle_mst vm ON ap.vehicle_id = vm.id
        INNER JOIN sub_assembly_mst asm ON ap.sub_assembly_id = asm.id
        INNER JOIN station_mst sm ON ap.station_id = sm.id
        INNER JOIN component_mst cm ON ap.component_id = cm.id
        INNER JOIN tool_mst tm ON ap.tool_id = tm.id
        WHERE 1=1
    """
    params = []

    if status:
        if len(status) == 1:
            query += " AND ap.status=%s"
            params.append(status[0])
        else:
            placeholders = ','.join(['%s'] * len(status))
            query += f" AND ap.status IN ({placeholders})"
            params.extend(status)

    # if plant:
    #     if len(plant) == 1:
    #         query += " AND sm.plant=%s"
    #         params.append(plant[0])
    #     else:
    #         placeholders = ','.join(['%s'] * len(plant))
    #         query += f" AND sm.plant IN ({placeholders})"
    #         params.extend(plant)

    if sub_assembly:
        if len(sub_assembly) == 1:
            query += " AND ap.sub_assembly_id=%s"
            params.append(sub_assembly[0])
        else:
            placeholders = ','.join(['%s'] * len(sub_assembly))
            query += f" AND ap.sub_assembly_id IN ({placeholders})"
            params.extend(sub_assembly)

    if station:
        if len(station) == 1:
            query += " AND ap.station_id=%s"
            params.append(station[0])
        else:
            placeholders = ','.join(['%s'] * len(station))
            query += f" AND ap.station_id IN ({placeholders})"
            params.extend(station)

    if vehicle:
        if len(vehicle) == 1:
            query += " AND ap.vehicle_id=%s"
            params.append(vehicle[0])
        else:
            placeholders = ','.join(['%s'] * len(vehicle))
            query += f" AND ap.vehicle_id IN ({placeholders})"
            params.extend(vehicle)

    if from_date and to_date:
        query += " AND DATE(ap.created_at) BETWEEN %s AND %s"
        params.extend([from_date, to_date])
    elif from_date:
        query += " AND DATE(ap.created_at) >= %s"
        params.append(from_date)
    elif to_date:
        query += " AND DATE(ap.created_at) <= %s"
        params.append(to_date)

    query += " ORDER BY ap.id ASC;"

    with connection.cursor() as cursor:
        cursor.execute(query, params)
        rows = cursor.fetchall()
        columns = [col[0] for col in cursor.description]

    return [dict(zip(columns, row)) for row in rows]
