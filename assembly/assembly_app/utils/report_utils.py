from django.db import connection


def get_all_assembly_process(search_list):
    placeholders = ",".join(["%s"] * len(search_list))

    query = f"""
        SELECT  
            ap.id,
            ap.vehicle_id,
            ap.job_card_id,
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


def get_all_assembly_process_all():
    query = """
        SELECT  
            ap.id,
            ap.vehicle_id,
            ap.job_card_id,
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

        ORDER BY ap.id ASC;
    """

    with connection.cursor() as cursor:
        cursor.execute(query)
        rows = cursor.fetchall()
        columns = [col[0] for col in cursor.description]

    return [dict(zip(columns, row)) for row in rows]

# def get_report_filter_data(status, assembly, station, vehicle, from_date=None, to_date=None):
#     query = """
#         SELECT  
#             ap.id,
#             ap.vehicle_id,
#             vm.name AS vehicle_name,
#             ap.assembly_id,
#             asm.assembly_name,
#             ap.station_id,
#             sm.station_name,
#             ap.status,
#             ap.component_id,
#             cm.name AS component_name,
#             ap.torque_spec,
#             ap.tool_id,
#             tm.name,
#             ap.start_time,
#             ap.end_time,
#             CASE 
#                 WHEN ap.end_time IS NOT NULL THEN
#                     (TRUNC(EXTRACT(EPOCH FROM (ap.end_time - ap.start_time)) / 86400) || 'd ' ||
#                     TO_CHAR(justify_hours(justify_days(ap.end_time - ap.start_time)), 'HH24\"h\" MI\"m\" SS\"s\"'))
#                 ELSE NULL
#             END AS time_taken,
#             TO_CHAR(ap.created_at, 'DD-MM-YYYY') AS date
#         FROM public.assembly_process ap
#         INNER JOIN vehicle_mst vm ON ap.vehicle_id = vm.id
#         INNER JOIN assembly_mst asm ON ap.assembly_id = asm.id
#         INNER JOIN station_mst sm ON ap.station_id = sm.id
#         INNER JOIN component_mst cm ON ap.component_id = cm.id
#         INNER JOIN tool_mst tm ON ap.tool_id = tm.id
#         WHERE 1=1
#     """
#     params = []

#     if status:
#         if len(status) == 1:
#             query += " AND ap.status=%s"
#             params.append(status[0])
#         else:
#             placeholders = ','.join(['%s'] * len(status))
#             query += f" AND ap.status IN ({placeholders})"
#             params.extend(status)

#     # if plant:
#     #     if len(plant) == 1:
#     #         query += " AND sm.plant=%s"
#     #         params.append(plant[0])
#     #     else:
#     #         placeholders = ','.join(['%s'] * len(plant))
#     #         query += f" AND sm.plant IN ({placeholders})"
#     #         params.extend(plant)

#     if assembly:
#         if len(assembly) == 1:
#             query += " AND ap.assembly_id=%s"
#             params.append(assembly[0])
#         else:
#             placeholders = ','.join(['%s'] * len(assembly))
#             query += f" AND ap.assembly_id IN ({placeholders})"
#             params.extend(assembly)

#     if station:
#         if len(station) == 1:
#             query += " AND ap.station_id=%s"
#             params.append(station[0])
#         else:
#             placeholders = ','.join(['%s'] * len(station))
#             query += f" AND ap.station_id IN ({placeholders})"
#             params.extend(station)

#     if vehicle:
#         if len(vehicle) == 1:
#             query += " AND ap.vehicle_id=%s"
#             params.append(vehicle[0])
#         else:
#             placeholders = ','.join(['%s'] * len(vehicle))
#             query += f" AND ap.vehicle_id IN ({placeholders})"
#             params.extend(vehicle)

#     if from_date and to_date:
#         query += " AND DATE(ap.created_at) BETWEEN %s AND %s"
#         params.extend([from_date, to_date])
#     elif from_date:
#         query += " AND DATE(ap.created_at) >= %s"
#         params.append(from_date)
#     elif to_date:
#         query += " AND DATE(ap.created_at) <= %s"
#         params.append(to_date)

#     query += " ORDER BY ap.id DESC;"

#     with connection.cursor() as cursor:
#         cursor.execute(query, params)
#         rows = cursor.fetchall()
#         columns = [col[0] for col in cursor.description]

#     return [dict(zip(columns, row)) for row in rows]
