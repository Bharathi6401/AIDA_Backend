from django.db import connection

def get_all_assembly_process(search_list):
    placeholders = ",".join(["%s"] * len(search_list))

    query = f"""
        SELECT  
            ap.id,
            ap.vehicle_id,
            vm.name AS vehicle_name,
            vm.model_id,
            ap.assembly_type AS assembly_type_id,
            at.name AS assembly_type,
            ap.assembly_id,
            
            CASE 
                WHEN ap.assembly_type = 1 THEN mam.main_assembly
                WHEN ap.assembly_type = 2 THEN sam.name
                ELSE NULL
            END AS assembly_name,

            ap.station_id,
            CASE
                WHEN ap.assembly_type = 1 THEN sm.station_name
                WHEN ap.assembly_type = 2 THEN sas.name
                ELSE NULL
            END AS station_name,

            ap.status,
            ap.component_id,
            cm.name AS component_name,
            cm.part_number,
            ap.torque_spec,
            ap.tool_id,
            tm.name AS tool_name,

            ap.start_time,
            ap.end_time,
            CASE 
                WHEN ap.end_time IS NOT NULL THEN
                    (TRUNC(EXTRACT(EPOCH FROM (ap.end_time - ap.start_time)) / 86400) 
                    || 'd ' ||
                    TO_CHAR(justify_hours(justify_days(ap.end_time - ap.start_time)),
                    'HH24"h" MI"m" SS"s"'))
                ELSE NULL
            END AS time_taken,

            TO_CHAR(ap.created_at, 'DD-MM-YYYY') AS date

        FROM public.assembly_process ap

        LEFT JOIN vehicle_mst vm ON ap.vehicle_id = vm.id
        LEFT JOIN component_mst cm ON ap.component_id = cm.id
        LEFT JOIN tool_mst tm ON ap.tool_id = tm.id

        LEFT JOIN main_assembly_mst mam
            ON ap.assembly_type = 1 AND ap.assembly_id = mam.id
        LEFT JOIN station_mst sm
            ON ap.assembly_type = 1 AND ap.station_id = sm.id

        LEFT JOIN sub_assembly_mst sam
            ON ap.assembly_type = 2 AND ap.assembly_id = sam.id
        LEFT JOIN sub_assembly_station sas
            ON ap.assembly_type = 2 AND ap.station_id = sas.id

        LEFT JOIN assembly_type at 
            ON ap.assembly_type = at.id

        WHERE 
            ap.job_card_id IN ({placeholders})
            OR ap.vehicle_id IN (
                SELECT id FROM vehicle_mst 
                WHERE model_id IN ({placeholders})
            )
            OR ap.component_id IN (
                SELECT id FROM component_mst 
                WHERE part_number IN ({placeholders})
            )

        ORDER BY ap.id ASC;
    """

    params = search_list + search_list + search_list  

    with connection.cursor() as cursor:
        cursor.execute(query, params)
        rows = cursor.fetchall()
        columns = [col[0] for col in cursor.description]

    return [dict(zip(columns, row)) for row in rows]




# def get_all_assembly_process():
#     query = """
#         SELECT  
#             ap.id,
#             ap.vehicle_id,
#             vm.name AS vehicle_name,
#             ap.assembly_type AS assembly_type_id,
#             at.name AS assembly_type,
#             ap.assembly_id,
#             CASE 
#                 WHEN ap.assembly_type = 1 THEN mam.main_assembly
#                 WHEN ap.assembly_type = 2 THEN sam.name
#                 ELSE NULL
#             END AS assembly_name,

#             ap.station_id,
#             CASE
#                 WHEN ap.assembly_type = 1 THEN sm.station_name
#                 WHEN ap.assembly_type = 2 THEN sas.name
#                 ELSE NULL
#             END AS station_name,

#             ap.status,
#             ap.component_id,
#             cm.name AS component_name,
#             ap.torque_spec,
#             ap.tool_id,
#             tm.name AS tool_name,

#             ap.start_time,
#             ap.end_time,
#             CASE 
#                 WHEN ap.end_time IS NOT NULL THEN
#                     (TRUNC(EXTRACT(EPOCH FROM (ap.end_time - ap.start_time)) / 86400) 
#                     || 'd ' ||
#                     TO_CHAR(justify_hours(justify_days(ap.end_time - ap.start_time)), 'HH24"h" MI"m" SS"s"'))
#                 ELSE NULL
#             END AS time_taken,

#             TO_CHAR(ap.created_at, 'DD-MM-YYYY') AS date

#         FROM public.assembly_process ap

#         LEFT JOIN vehicle_mst vm 
#             ON ap.vehicle_id = vm.id

#         LEFT JOIN component_mst cm
#             ON ap.component_id = cm.id

#         LEFT JOIN tool_mst tm
#             ON ap.tool_id = tm.id

#         LEFT JOIN main_assembly_mst mam
#             ON ap.assembly_type = 1 AND ap.assembly_id = mam.id

#         LEFT JOIN station_mst sm
#             ON ap.assembly_type = 1 AND ap.station_id = sm.id

#         -- SUB assembly & station
#         LEFT JOIN sub_assembly_mst sam
#             ON ap.assembly_type = 2 AND ap.assembly_id = sam.id

#         LEFT JOIN sub_assembly_station sas
#             ON ap.assembly_type = 2 AND ap.station_id = sas.id

#         LEFT JOIN assembly_type at 
#             ON ap.assembly_type=at.id

#         ORDER BY ap.id ASC;
#         """

#     with connection.cursor() as cursor:
#         cursor.execute(query)
#         rows = cursor.fetchall()
#         columns = [col[0] for col in cursor.description]

#     return [dict(zip(columns, row)) for row in rows]





def get_report_filter_data(
        status, assembly, station, vehicle,
        assembly_type, component, tool,
        from_date=None, to_date=None
):
    query = """
        SELECT  
            ap.id,
            ap.vehicle_id,
            vm.name AS vehicle_name,

            ap.assembly_type AS assembly_type_id,
            at.name AS assembly_type,

            ap.assembly_id,
            CASE 
                WHEN ap.assembly_type = 1 THEN mam.main_assembly
                WHEN ap.assembly_type = 2 THEN sam.name
                ELSE NULL
            END AS assembly_name,

            ap.station_id,
            CASE
                WHEN ap.assembly_type = 1 THEN sm.station_name
                WHEN ap.assembly_type = 2 THEN sas.name
                ELSE NULL
            END AS station_name,

            ap.status,

            ap.component_id,
            cm.name AS component_name,

            ap.torque_spec,

            ap.tool_id,
            tm.name AS tool_name,

            ap.start_time,
            ap.end_time,

            CASE 
                WHEN ap.end_time IS NOT NULL THEN
                    (TRUNC(EXTRACT(EPOCH FROM (ap.end_time - ap.start_time)) / 86400) 
                    || 'd ' ||
                    TO_CHAR(justify_hours(justify_days(ap.end_time - ap.start_time)), 
                    'HH24"h" MI"m" SS"s"'))
                ELSE NULL
            END AS time_taken,

            TO_CHAR(ap.created_at, 'DD-MM-YYYY') AS date

        FROM public.assembly_process ap

        LEFT JOIN vehicle_mst vm 
            ON ap.vehicle_id = vm.id

        LEFT JOIN component_mst cm
            ON ap.component_id = cm.id

        LEFT JOIN tool_mst tm
            ON ap.tool_id = tm.id

        LEFT JOIN assembly_type at 
            ON ap.assembly_type = at.id

        -- MAIN assembly
        LEFT JOIN main_assembly_mst mam
            ON ap.assembly_type = 1 AND ap.assembly_id = mam.id

        LEFT JOIN station_mst sm
            ON ap.assembly_type = 1 AND ap.station_id = sm.id

        -- SUB assembly
        LEFT JOIN sub_assembly_mst sam
            ON ap.assembly_type = 2 AND ap.assembly_id = sam.id

        LEFT JOIN sub_assembly_station sas
            ON ap.assembly_type = 2 AND ap.station_id = sas.id

        WHERE 1=1
    """

    params = []

    # ------------------------
    # Status Filter
    # ------------------------
    if status:
        query += f" AND ap.status IN ({','.join(['%s'] * len(status))})"
        params.extend(status)

    # ------------------------
    # Assembly Filter
    # ------------------------
    if assembly:
        query += f" AND ap.assembly_id IN ({','.join(['%s'] * len(assembly))})"
        params.extend(assembly)

    # ------------------------
    # Station Filter
    # ------------------------
    if station:
        query += f" AND ap.station_id IN ({','.join(['%s'] * len(station))})"
        params.extend(station)

    # ------------------------
    # Vehicle Filter
    # ------------------------
    if vehicle:
        query += f" AND ap.vehicle_id IN ({','.join(['%s'] * len(vehicle))})"
        params.extend(vehicle)

    # ------------------------
    # Assembly Type Filter  (FIXED)
    # ------------------------
    if assembly_type:
        query += f" AND ap.assembly_type IN ({','.join(['%s'] * len(assembly_type))})"
        params.extend(assembly_type)

    # ------------------------
    # Component Filter
    # ------------------------
    if component:
        query += f" AND ap.component_id IN ({','.join(['%s'] * len(component))})"
        params.extend(component)

    # ------------------------
    # Tool Filter
    # ------------------------
    if tool:
        query += f" AND ap.tool_id IN ({','.join(['%s'] * len(tool))})"
        params.extend(tool)

    # ------------------------
    # Date Filters
    # ------------------------
    if from_date and to_date:
        query += " AND DATE(ap.created_at) BETWEEN %s AND %s"
        params.extend([from_date, to_date])
    elif from_date:
        query += " AND DATE(ap.created_at) >= %s"
        params.append(from_date)
    elif to_date:
        query += " AND DATE(ap.created_at) <= %s"
        params.append(to_date)

    query += " ORDER BY ap.id DESC;"

    with connection.cursor() as cursor:
        cursor.execute(query, params)
        rows = cursor.fetchall()
        columns = [col[0] for col in cursor.description]

    return [dict(zip(columns, row)) for row in rows]
