from django.db import connection



def get_user_activity_logs():
   
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT ul.id, ul.user_id,um.username, ul.activity, ul.updated_at
            FROM user_activity_log ul 
            INNER JOIN users_mst um ON ul.user_id=um.id
            ORDER BY updated_at DESC
            """
        )
        columns = [col[0] for col in cursor.description]
        user_data = [
            dict(zip(columns, row))
            for row in cursor.fetchall()
        ]
    return user_data