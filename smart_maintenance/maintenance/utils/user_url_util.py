from django.db import connection
from django.utils.timezone import now


def upsert_user_url_access(user_id, access_list):
    input_access_map = {item["url_id"]: item for item in access_list}

    with connection.cursor() as cursor:
        for url_id, access in input_access_map.items():
            read = access.get("read", False)
            edit = access.get("edit", False)

            cursor.execute(
                "SELECT id FROM user_url_access WHERE user_id = %s AND url_id = %s",
                [user_id, url_id],
            )
            exists = cursor.fetchone()

            if exists:
                cursor.execute(
                    """
                    UPDATE user_url_access
                    SET read = %s, edit = %s
                    WHERE user_id = %s AND url_id = %s
                    """,
                    [read, edit, user_id, url_id],
                )
            else:
                cursor.execute(
                    """
                    INSERT INTO user_url_access (user_id, url_id, read, edit)
                    VALUES (%s, %s, %s, %s)
                    """,
                    [user_id, url_id, read, edit],
                )


def fetch_user_url_access(user_id):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT bum.id, bum.base_url, bum.url_name,
                COALESCE(uua.read, false) AS read,
                COALESCE(uua.edit, false) AS edit
            FROM base_url_master bum
            LEFT JOIN user_url_access uua 
                ON uua.url_id = bum.id AND uua.user_id = %s
            """,
            [user_id],
        )
        return cursor.fetchall()




def user_log_activity(user_id, activity):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO user_activity_log (user_id, activity, updated_at)
            VALUES (%s, %s, %s)
            """,
            [user_id, activity, now()]
        )

def get_username_by_id(user_id):
    with connection.cursor() as cursor:
        cursor.execute("SELECT username FROM users_mst WHERE id = %s", [user_id])
        result = cursor.fetchone()
        return result[0] if result else "Unknown User"

def get_user_type_info(user_id):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT ut.id, ut.user_type
            FROM users_mst u
            JOIN user_type ut ON u.usertype = ut.id
            WHERE u.id = %s
        """, [user_id])
        row = cursor.fetchone()
        if row:
            return row[0], row[1]
        return None, None
