from django.db import connection

def get_user_task_summary():
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT 
            tb.task_id,
            tb.asset_master_id,
            mm.machine_name,
            tb.assigned_to,
            um.username,
            ts.issue,
            ts.action_taken,
            ts.pending_action,
            ts.updated_at
            FROM task_board tb
            INNER JOIN task_summary_mst ts on tb.task_id = ts.task_id
            INNER JOIN users_mst um on tb.assigned_to = um.id
            INNER JOIN model_master mm on tb.asset_master_id = mm.id
            ORDER BY updated_at DESC
            """
              
        )
        columns = [col[0] for col in cursor.description]
        user_task_data = [
            dict(zip(columns, row))
            for row in cursor.fetchall()
        ]
        print(user_task_data)
    return user_task_data