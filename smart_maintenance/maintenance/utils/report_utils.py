from django.db import connection
from datetime import datetime


def get_report_filter_data(status, reason, plants,areas, lines, users, machines, from_date=None, to_date=None):
    query = """
        SELECT 
            tb.status,
            tb.task_id,
            mm.id as machine_pk,
            mm.model_id as model_number,
            mm.machine_name, 
            mm.department,
            tb.date as date_of_service,
            tb.description,
            tb.assigned_at,
            tb.completed_at,
            tb.approved_at,
            (TRUNC(EXTRACT(EPOCH FROM (tb.completed_at - tb.started_at)) / 86400) || 'd ' ||
             TO_CHAR(justify_hours(justify_days(tb.completed_at - tb.started_at)), 'HH24"h" MI"m"')
            ) AS time_taken,
            mt.service_name as reason,
            mm.model_plant,
            mm.area_id,
            am.area_name,
            mm.model_line,
            pm.plant_name,
            lm.line_name,
            us.id as user_id,
            us.username as assigned_to,
            COALESCE(
                json_agg(
                    json_build_object(
                        'note', tn.note
                    )
                ) FILTER (WHERE tn.id IS NOT NULL), '[]'
            ) AS notes
        FROM task_board tb 
        LEFT JOIN maintanence_type_mst mt ON tb.maintanence_type = mt.service_id
        LEFT JOIN model_master mm ON tb.asset_master_id = mm.id
        LEFT JOIN plant_mst pm ON mm.model_plant = pm.plant_id
        LEFT JOIN line_mst lm ON mm.model_line = lm.line_id
        LEFT JOIN users_mst us ON tb.assigned_to = us.id
        LEFT JOIN area_mst am ON mm.area_id = am.area_id
        LEFT JOIN task_notes tn ON tb.task_id = tn.task_id
        WHERE tb.is_active = TRUE
        AND department=1
    """
        
    params = []

    if status:
        if len(status) == 1:
            query += " AND tb.status = %s"
            params.append(status[0])
        else:
            placeholders = ','.join(['%s'] * len(status))
            query += f" AND tb.status IN ({placeholders})"
            params.extend(status)

    if reason:
        if len(reason) == 1:
            query += " AND tb.maintanence_type = %s"
            params.append(reason[0])
        else:
            placeholders = ','.join(['%s'] * len(reason))
            query += f" AND tb.maintanence_type IN ({placeholders})"
            params.extend(reason)

    if plants:
        if len(plants) == 1:
            query += " AND mm.model_plant = %s"
            params.append(plants[0])
        else:
            placeholders = ','.join(['%s'] * len(plants))
            query += f" AND mm.model_plant IN ({placeholders})"
            params.extend(plants)
    if areas:
        if len(areas)==1:
            query+=" AND mm.area_id=%s"
            params.append(areas[0])
        else:
            placeholders=','.join(['%s']*len(areas))
            query+=f" AND mm.area_id IN ({placeholders})"
            params.extend(areas)

    if lines:
        if len(lines) == 1:
            query += " AND mm.model_line = %s"
            params.append(lines[0])
        else:
            placeholders = ','.join(['%s'] * len(lines))
            query += f" AND mm.model_line IN ({placeholders})"
            params.extend(lines)

    if users:
        if len(users) == 1:
            query += " AND tb.assigned_to = %s"
            params.append(users[0])
        else:
            placeholders = ','.join(['%s'] * len(users))
            query += f" AND tb.assigned_to IN ({placeholders})"
            params.extend(users)
            
    if machines:
        if len(machines) == 1:
            query += " AND tb.asset_master_id = %s"
            params.append(machines[0])
        else:
            placeholders = ','.join(['%s'] * len(machines))
            query += f" AND tb.asset_master_id IN ({placeholders})"
            params.extend(machines)
            
    if from_date and to_date:
        query += " AND tb.date BETWEEN %s AND %s"
        params.extend([from_date, to_date])

    query += """
        GROUP BY 
            tb.status, tb.task_id, mm.id, mm.model_id, mm.machine_name, mm.department,
            tb.date, tb.description, tb.assigned_at, tb.completed_at, tb.approved_at, tb.started_at,
            mt.service_name, mm.model_plant, mm.area_id, am.area_name, mm.model_line, 
            pm.plant_name, lm.line_name, us.id, us.username
        ORDER BY tb.date DESC
    """
    with connection.cursor() as cursor:
        cursor.execute(query, params)
        columns = [col[0] for col in cursor.description]
        user_data = [
            dict(zip(columns, row))
            for row in cursor.fetchall()
        ]

    return user_data