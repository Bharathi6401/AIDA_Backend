from django.db import connection



def get_machine_task():
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT 
            asset_master_id AS machine_id,
            mm.model_id,
            mm.machine_name,
            mt.service_name,
            assigned_to,
            description,
            um.username,
            tb.status,
            tb.task_id,
            date,
            assigned_at
            FROM task_board tb
            INNER JOIN model_master mm on tb.asset_master_id = mm.id
            INNER JOIN users_mst um on tb.assigned_to = um.id
            INNER JOIN maintanence_type_mst mt on tb.maintanence_type = mt.service_id
            """,
            
        )
        columns = [col[0] for col in cursor.description]
        tasks = [
            dict(zip(columns, row))
            for row in cursor.fetchall()
        ]
    return tasks

def get_total_machine_count():
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT COUNT(*)
            FROM task_board tb
            WHERE tb.is_active = true
            """
        )
        row = cursor.fetchone()
        return {
            "total_machine_count": row[0] or 0
        }

def get_tasks_by_machine_id(machine_id):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT 
                tb.*,
                mm.machine_name,
                um.username,
                mt.service_name,
                mm.model_id
            FROM task_board tb
            INNER JOIN model_master mm ON tb.asset_master_id = mm.id
            INNER JOIN users_mst um ON tb.assigned_to = um.id
            INNER JOIN maintanence_type_mst mt ON tb.maintanence_type = mt.service_id
            WHERE tb.asset_master_id = %s
            AND tb.is_active = true
            ORDER BY tb.assigned_at DESC
            """,
            [machine_id],
        )
        columns = [col[0] for col in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]