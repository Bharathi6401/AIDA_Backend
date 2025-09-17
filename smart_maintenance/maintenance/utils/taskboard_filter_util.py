from django.db import connection

# def get_taskboard_filter_data(
#     status,
#     reason_ids,
#     reason_names,
#     plant_ids,
#     plant_names,
#     line_ids,
#     line_names,
#     user_ids,
#     machine_ids,
#     machine_names
# ):
#     query = """
#         SELECT 
#             tb.task_id,
#             tb.status,
#             tb.description,
#             tb.date AS date_of_service,
#             tb.assigned_at,
#             tb.created_at,
#             tb.updated_at,
#             mt.service_name AS reason,
#             mm.id AS machine_pk,
#             mm.model_id AS model_number,
#             mm.machine_name,
#             mm.model_plant,
#             mm.model_line,
#             pm.plant_name,
#             lm.line_name,
#             us.id AS user_id,
#             us.username AS assigned_to 
#         FROM task_board tb
#         LEFT JOIN maintanence_type_mst mt ON tb.maintanence_type = mt.service_id
#         LEFT JOIN model_master mm ON tb.asset_master_id = mm.id
#         LEFT JOIN plant_mst pm ON mm.model_plant = pm.plant_id
#         LEFT JOIN line_mst lm ON mm.model_line = lm.line_id
#         LEFT JOIN users_mst us ON tb.assigned_to = us.id
#         WHERE 1=1
#     """
#     params = []

#     def add_filter(field, values):
#         nonlocal query, params
#         if values:
#             placeholders = ", ".join(["%s"] * len(values))
#             query += f" AND {field} IN ({placeholders})"
#             params.extend(values)

#     def add_filter_or(field_id, values_id, field_name, values_name):
#         nonlocal query, params
#         if values_id and values_name:
#             query += f" AND ({field_id} IN ({', '.join(['%s'] * len(values_id))}) OR {field_name} IN ({', '.join(['%s'] * len(values_name))}))"
#             params.extend(values_id + values_name)
#         elif values_id:
#             query += f" AND {field_id} IN ({', '.join(['%s'] * len(values_id))})"
#             params.extend(values_id)
#         elif values_name:
#             query += f" AND {field_name} IN ({', '.join(['%s'] * len(values_name))})"
#             params.extend(values_name)

#     add_filter("tb.status", status)
#     add_filter("tb.assigned_to", user_ids)
#     add_filter_or("tb.maintanence_type", reason_ids, "mt.service_name", reason_names)
#     add_filter_or("mm.model_plant", plant_ids, "pm.plant_name", plant_names)
#     add_filter_or("mm.model_line", line_ids, "lm.line_name", line_names)
#     add_filter_or("tb.asset_master_id", machine_ids, "mm.machine_name", machine_names)

   
#     if plant_ids or plant_names:
#         if not (line_ids or line_names):
#             placeholders = ','.join(['%s'] * len(plant_ids))
#             query += f" AND mm.model_line IN (SELECT model_line FROM model_master WHERE model_plant IN ({placeholders}))"
#             params.extend(plant_ids)

#         if not machine_ids and not machine_names:
#             placeholders = ','.join(['%s'] * len(plant_ids))
#             query += f" AND mm.id IN (SELECT id FROM model_master WHERE model_plant IN ({placeholders}))"
#             params.extend(plant_ids)

#         if not user_ids:
#             placeholders = ','.join(['%s'] * len(plant_ids))
#             query += f" AND tb.assigned_to IN (SELECT assigned_to FROM task_board tb2 JOIN model_master mm2 ON tb2.asset_master_id = mm2.id WHERE mm2.model_plant IN ({placeholders}))"
#             params.extend(plant_ids)

#     with connection.cursor() as cursor:
#         cursor.execute(query, params)
#         columns = [col[0] for col in cursor.description]
#         return [dict(zip(columns, row)) for row in cursor.fetchall()]
    

# def get_taskboard_filter_data(
#     status,
#     reason_ids,
#     reason_names,
#     plant_ids,
#     plant_names,
#     area_ids,
#     area_names,
#     line_ids,
#     line_names,
#     user_ids,
#     machine_ids,
#     machine_names
# ):
#     query = """
#         SELECT 
#             tb.task_id,
#             tb.status,
#             tb.description,
#             tb.date AS date_of_service,
#             tb.assigned_at,
#             tb.created_at,
#             tb.updated_at,
#             mt.service_name AS reason,
#             mm.id AS machine_pk,
#             mm.model_id AS model_number,
#             mm.machine_name,
#             mm.model_plant,
#             mm.model_line,
#             mm.area_id,
#             pm.plant_name,
#             am.area_name,
#             lm.line_name,
#             us.id AS user_id,
#             us.username AS assigned_to 
#         FROM task_board tb
#         LEFT JOIN maintanence_type_mst mt ON tb.maintanence_type = mt.service_id
#         LEFT JOIN model_master mm ON tb.asset_master_id = mm.id
#         LEFT JOIN plant_mst pm ON mm.model_plant = pm.plant_id
#         LEFT JOIN area_mst am ON mm.area_id = am.area_id
#         LEFT JOIN line_mst lm ON mm.model_line = lm.line_id
#         LEFT JOIN users_mst us ON tb.assigned_to = us.id
#         WHERE 1=1
#     """
#     params = []

#     def add_filter(field, values):
#         nonlocal query, params
#         if values:
#             placeholders = ", ".join(["%s"] * len(values))
#             query += f" AND {field} IN ({placeholders})"
#             params.extend(values)

#     def add_filter_or(field_id, values_id, field_name, values_name):
#         nonlocal query, params
#         if values_id and values_name:
#             query += f" AND ({field_id} IN ({', '.join(['%s'] * len(values_id))}) OR {field_name} IN ({', '.join(['%s'] * len(values_name))}))"
#             params.extend(values_id + values_name)
#         elif values_id:
#             query += f" AND {field_id} IN ({', '.join(['%s'] * len(values_id))})"
#             params.extend(values_id)
#         elif values_name:
#             query += f" AND {field_name} IN ({', '.join(['%s'] * len(values_name))})"
#             params.extend(values_name)

#     # Normal filters
#     add_filter("tb.status", status)
#     add_filter("tb.assigned_to", user_ids)
#     add_filter_or("tb.maintanence_type", reason_ids, "mt.service_name", reason_names)
#     add_filter_or("mm.model_plant", plant_ids, "pm.plant_name", plant_names)
#     add_filter_or("mm.area_id", area_ids, "am.area_name", area_names)  # <-- NEW
#     add_filter_or("mm.model_line", line_ids, "lm.line_name", line_names)
#     add_filter_or("tb.asset_master_id", machine_ids, "mm.machine_name", machine_names)

#     # Cascading filters
#     if plant_ids or plant_names:
#         if not (area_ids or area_names):
#             placeholders = ','.join(['%s'] * len(plant_ids))
#             query += f" AND mm.area_id IN (SELECT area_id FROM area_mst WHERE plant IN ({placeholders}))"
#             params.extend(plant_ids)

#     if area_ids or area_names:
#         if not (line_ids or line_names):
#             placeholders = ','.join(['%s'] * len(area_ids))
#             query += f" AND mm.model_line IN (SELECT line_id FROM line_mst WHERE area_id IN ({placeholders}))"
#             params.extend(area_ids)

#     if line_ids or line_names:
#         if not user_ids:
#             placeholders = ','.join(['%s'] * len(line_ids))
#             query += f" AND tb.assigned_to IN (SELECT user_id FROM users_lines WHERE line_id IN ({placeholders}))"
#             params.extend(line_ids)

#         if not machine_ids and not machine_names:
#             placeholders = ','.join(['%s'] * len(line_ids))
#             query += f" AND mm.id IN (SELECT id FROM model_master WHERE model_line IN ({placeholders}))"
#             params.extend(line_ids)

#     with connection.cursor() as cursor:
#         cursor.execute(query, params)
#         columns = [col[0] for col in cursor.description]
#         return [dict(zip(columns, row)) for row in cursor.fetchall()]






def get_taskboard_filter_data(
    status,
    reason_ids, reason_names,
    plant_ids, plant_names,
    area_ids, area_names,
    line_ids, line_names,
    user_ids,
    machine_ids, machine_names
):
    query = """
        SELECT 
            tb.task_id,
            tb.status,
            tb.description,
            tb.date AS date_of_service,
            tb.assigned_at,
            tb.created_at,
            tb.updated_at,
            mt.service_name AS reason,
            mm.id AS machine_pk,
            mm.model_id AS model_number,
            mm.machine_name,
            mm.model_plant,
            mm.model_line,
            mm.area_id,
            pm.plant_name,
            am.area_name,
            lm.line_name,
            us.id AS user_id,
            us.username AS assigned_to
        FROM task_board tb
        LEFT JOIN maintanence_type_mst mt ON tb.maintanence_type = mt.service_id
        LEFT JOIN model_master mm ON tb.asset_master_id = mm.id
        LEFT JOIN plant_mst pm ON mm.model_plant = pm.plant_id
        LEFT JOIN area_mst am ON mm.area_id = am.area_id
        LEFT JOIN line_mst lm ON mm.model_line = lm.line_id
        LEFT JOIN users_mst us ON tb.assigned_to = us.id
        WHERE 1=1
    """
    params = []

    # Helper: normal IN filter
    def add_filter(field, values):
        nonlocal query, params
        if values:
            placeholders = ", ".join(["%s"] * len(values))
            query += f" AND {field} IN ({placeholders})"
            params.extend(values)

    # Helper: (id OR name) filter
    def add_filter_or(field_id, values_id, field_name, values_name):
        nonlocal query, params
        if values_id and values_name:
            query += f" AND ({field_id} IN ({', '.join(['%s'] * len(values_id))}) OR {field_name} IN ({', '.join(['%s'] * len(values_name))}))"
            params.extend(values_id + values_name)
        elif values_id:
            query += f" AND {field_id} IN ({', '.join(['%s'] * len(values_id))})"
            params.extend(values_id)
        elif values_name:
            query += f" AND {field_name} IN ({', '.join(['%s'] * len(values_name))})"
            params.extend(values_name)

    # Apply filters
    add_filter("tb.status", status)
    add_filter("tb.assigned_to", user_ids)
    add_filter_or("tb.maintanence_type", reason_ids, "mt.service_name", reason_names)
    add_filter_or("mm.model_plant", plant_ids, "pm.plant_name", plant_names)
    add_filter_or("mm.area_id", area_ids, "am.area_name", area_names)
    add_filter_or("mm.model_line", line_ids, "lm.line_name", line_names)
    add_filter_or("tb.asset_master_id", machine_ids, "mm.machine_name", machine_names)

    # Cascading logic (optional narrowing if only parent chosen)
    if plant_ids or plant_names:
        if not (area_ids or area_names):
            placeholders = ','.join(['%s'] * len(plant_ids))
            query += f" AND mm.area_id IN (SELECT area_id FROM area_mst WHERE plant IN ({placeholders}))"
            params.extend(plant_ids)

    if area_ids or area_names:
        if not (line_ids or line_names):
            placeholders = ','.join(['%s'] * len(area_ids))
            query += f" AND mm.model_line IN (SELECT line_id FROM line_mst WHERE area_id IN ({placeholders}))"
            params.extend(area_ids)

    if line_ids or line_names:
        if not user_ids:
            placeholders = ','.join(['%s'] * len(line_ids))
            query += f" AND tb.assigned_to IN (SELECT user_id FROM users_lines WHERE line_id IN ({placeholders}))"
            params.extend(line_ids)
        if not machine_ids and not machine_names:
            placeholders = ','.join(['%s'] * len(line_ids))
            query += f" AND mm.id IN (SELECT id FROM model_master WHERE model_line IN ({placeholders}))"
            params.extend(line_ids)

    with connection.cursor() as cursor:
        cursor.execute(query, params)
        columns = [col[0] for col in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]
