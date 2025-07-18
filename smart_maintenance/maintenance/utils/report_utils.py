from django.db import connection
from datetime import datetime


def get_report_filter_data(status, reason, plants, lines, users, machines):
    query = """
        SELECT tb.*, mm.machine_name, mm.model_id
        FROM task_board tb 
        LEFT JOIN model_master mm ON tb.asset_master_id = mm.id
        WHERE 1=1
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
        if len(reason) == 1:
            query += " AND mm.model_plant = %s"
            params.append(reason[0])
        else:
            placeholders = ','.join(['%s'] * len(reason))
            query += f" AND mm.model_plant IN ({placeholders})"
            params.extend(reason)
        

    if lines:
        placeholders = ','.join(['%s'] * len(lines))
        query += f" AND line_id IN ({placeholders})"
        params.extend(lines)

    if users:
        placeholders = ','.join(['%s'] * len(users))
        query += f" AND assigned_to IN ({placeholders})"
        params.extend(users)

    if machines:
        placeholders = ','.join(['%s'] * len(machines))
        query += f" AND machine_id IN ({placeholders})"
        params.extend(machines)

    with connection.cursor() as cursor:
        cursor.execute(query, params)
        columns = [col[0] for col in cursor.description]
        user_data = [
            dict(zip(columns, row))
            for row in cursor.fetchall()
        ]

    return user_data