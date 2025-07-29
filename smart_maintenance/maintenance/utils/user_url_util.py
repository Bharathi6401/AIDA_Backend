from collections import defaultdict
from django.http import JsonResponse
from rest_framework.views import APIView
from django.db import connection
from django.utils.timezone import now



def fetch_user_url_access(user_id, user_type_name):
    with connection.cursor() as cursor:
        query = """
            SELECT 
                m.id AS module_id,
                m.module_name,
                bum.id AS url_id,
                bum.base_url,
                bum.url_name,
                COALESCE(uua.read, false) AS read,
                COALESCE(uua.edit, false) AS edit
            FROM base_url_master bum
            JOIN module_master m ON m.id = bum.module_id
            LEFT JOIN user_url_access uua 
                ON uua.url_id = bum.id AND uua.user_id = %s
            WHERE m.is_active = true
        """

 
        if user_type_name.lower() != "admin":
            query += " AND m.id != 3" 

        query += " ORDER BY m.id, bum.id"

        cursor.execute(query, [user_id])
        return cursor.fetchall()


def group_access_by_module(rows):
    modules_map = defaultdict(lambda: {"module_id": None, "module_name": None, "urls": []})

    for module_id, module_name, url_id, base_url, url_name, read, edit in rows:
        if modules_map[module_id]["module_id"] is None:
            modules_map[module_id]["module_id"] = module_id
            modules_map[module_id]["module_name"] = module_name

        modules_map[module_id]["urls"].append({
            "url_id": url_id,
            "base_url": base_url,
            "url_name": url_name,
            "read": read,
            "edit": edit
        })

    return list(modules_map.values())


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
                    SET read = %s, edit = %s, updated_at = %s
                    WHERE user_id = %s AND url_id = %s
                    """,
                    [read, edit, now(), user_id, url_id],
                )
            else:
                cursor.execute(
                    """
                    INSERT INTO user_url_access (user_id, url_id, read, edit, created_at, updated_at)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    [user_id, url_id, read, edit, now(), now()],
                )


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


# from django.db import connection
# from django.utils.timezone import now


# def upsert_user_url_access(user_id, access_list):
#     input_access_map = {item["url_id"]: item for item in access_list}

#     with connection.cursor() as cursor:
#         for url_id, access in input_access_map.items():
#             read = access.get("read", False)
#             edit = access.get("edit", False)

#             cursor.execute(
#                 "SELECT id FROM user_url_access WHERE user_id = %s AND url_id = %s",
#                 [user_id, url_id],
#             )
#             exists = cursor.fetchone()

#             if exists:
#                 cursor.execute(
#                     """
#                     UPDATE user_url_access
#                     SET read = %s, edit = %s
#                     WHERE user_id = %s AND url_id = %s
#                     """,
#                     [read, edit, user_id, url_id],
#                 )
#             else:
#                 cursor.execute(
#                     """
#                     INSERT INTO user_url_access (user_id, url_id, read, edit)
#                     VALUES (%s, %s, %s, %s)
#                     """,
#                     [user_id, url_id, read, edit],
#                 )


# def fetch_user_url_access(user_id):
#     with connection.cursor() as cursor:
#         cursor.execute(
#             """
#             SELECT bum.id, bum.base_url, bum.url_name,
#                 COALESCE(uua.read, false) AS read,
#                 COALESCE(uua.edit, false) AS edit
#             FROM base_url_master bum
#             LEFT JOIN user_url_access uua 
#                 ON uua.url_id = bum.id AND uua.user_id = %s
#             """,
#             [user_id],
#         )
#         return cursor.fetchall()




# def user_log_activity(user_id, activity):
#     with connection.cursor() as cursor:
#         cursor.execute(
#             """
#             INSERT INTO user_activity_log (user_id, activity, updated_at)
#             VALUES (%s, %s, %s)
#             """,
#             [user_id, activity, now()]
#         )

# def get_username_by_id(user_id):
#     with connection.cursor() as cursor:
#         cursor.execute("SELECT username FROM users_mst WHERE id = %s", [user_id])
#         result = cursor.fetchone()
#         return result[0] if result else "Unknown User"

# def get_user_type_info(user_id):
#     with connection.cursor() as cursor:
#         cursor.execute("""
#             SELECT ut.id, ut.user_type
#             FROM users_mst u
#             JOIN user_type ut ON u.usertype = ut.id
#             WHERE u.id = %s
#         """, [user_id])
#         row = cursor.fetchone()
#         if row:
#             return row[0], row[1]
#         return None, None
