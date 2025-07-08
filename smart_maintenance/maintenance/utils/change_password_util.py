from django.db import connection
from django.contrib.auth.hashers import check_password, make_password
from django.utils.timezone import now



def get_user_password(user_id):
    with connection.cursor() as cursor:
        cursor.execute("SELECT password FROM users_mst WHERE id = %s", [user_id])
        return cursor.fetchone()


def update_user_password(user_id, new_password):
    hashed = make_password(new_password)
    with connection.cursor() as cursor:
        cursor.execute(
            "UPDATE users_mst SET password = %s WHERE id = %s",
            [hashed, user_id]
        )


def verify_current_password(raw_password, hashed_password):
    return check_password(raw_password, hashed_password)

def log_user_activity(user_id, activity):
    with connection.cursor() as cursor:
        cursor.execute("""
            INSERT INTO user_activity_log (user_id, activity, updated_at)
            VALUES (%s, %s, %s)
        """, [user_id, activity, now()])
