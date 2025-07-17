from django.db import connection



def get_user_activity_logs():
   
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT *
            FROM user_activity_log
            ORDER BY updated_at DESC
            """
        )
        columns = [col[0] for col in cursor.description]
        user_data = [
            dict(zip(columns, row))
            for row in cursor.fetchall()
        ]
    return user_data