
from django.db import connection
from django.utils.timezone import now


def get_user_profile_image(user_id):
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


def deactivate_existing_images(user_id):
    with connection.cursor() as cursor:
        cursor.execute(
            "UPDATE user_image_manager SET isactive = FALSE WHERE user_id = %s",
            [user_id],
        )


def insert_user_image(user_id, filename, public_path, size, content_type):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO user_image_manager (user_id, file_name, file_path, file_size, file_type)
            VALUES (%s, %s, %s, %s, %s)
            """,
            [user_id, filename, public_path, size, content_type],
        )


def user_log_activity(user_id,activity):
    with connection.cursor() as cursor:
        cursor.execute("""INSERT INTO user_activity_log(user_id,activity,updated_at)VALUES(%s,%s,%s) """,[user_id,activity,now()])