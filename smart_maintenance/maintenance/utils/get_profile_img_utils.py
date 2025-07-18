from django.db import connection


def get_user_profile_image_getapi(user_id):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT file_path, file_name, file_type 
            FROM user_image_manager 
            WHERE user_id = %s AND isactive = TRUE
            """,
            [user_id],
        )
        return cursor.fetchone()