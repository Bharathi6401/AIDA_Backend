from django.db import connection


def get_user_tasks_by_assignee(user_id):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT *
            FROM task_board
            WHERE assigned_to = %s
            """,
            [user_id],
        )
        columns = [col[0] for col in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]
    
