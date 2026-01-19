import bcrypt
from django.db import connection
from django.contrib.auth.hashers import make_password, check_password
import os
from django.conf import settings
from datetime import datetime
from django.core.files.storage import default_storage
from django.core.files.base import ContentFile
import logging
from django.core.mail import send_mail
from django.conf import settings

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.DEBUG)


# generate employee id
def generate_employee_id(cursor):
    cursor.execute(
        "SELECT MAX(employee_id) FROM users_mst WHERE employee_id IS NOT NULL"
    )
    max_id = cursor.fetchone()[0]

    if max_id:
        # Extract numeric part after 'E' and increment
        num = int(max_id[1:]) + 1
    else:
        num = 1

    return f"E{num:04d}"


# dict fetch utils
def dictfetchone(cursor):
    row = cursor.fetchone()
    if row is None:
        return None
    columns = [col[0] for col in cursor.description]
    return dict(zip(columns, row))


# dict fetch all utils
def dictfetchall(cursor):
    columns = [col[0] for col in cursor.description]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]


# password hashing and verification
def hash_password(password: str) -> str:
    return make_password(password)


# verify password
def verify_password(plain_password: str, hashed_password: str) -> bool:
    return check_password(plain_password, hashed_password)


# user related db operations
def get_user_by_id(user_id):
    with connection.cursor() as cursor:
        cursor.execute("SELECT id FROM users_mst WHERE id = %s", [user_id])
        return cursor.fetchone()


# get password by user id
def get_password_by_id(user_id):
    with connection.cursor() as cursor:
        cursor.execute("SELECT password FROM users_mst WHERE id = %s", [user_id])
        return cursor.fetchone()


# user authentication
def get_user_by_credentials(email_or_id, password):
    with connection.cursor() as cursor:

        if "@" in email_or_id:
            cursor.execute(
                """
                SELECT id, password, isactive, usertype, username
                FROM users_mst
                WHERE email = %s
            """,
                [email_or_id],
            )
        else:
            cursor.execute(
                """
                SELECT id, password, isactive, usertype, username
                FROM users_mst
                WHERE employee_id = %s
            """,
                [email_or_id],
            )

        user = cursor.fetchone()
        if user:
            user_id, hashed_password, isactive, usertype, username = user
            if verify_password(password, hashed_password):
                return user_id, hashed_password, isactive, usertype, username
    return None


# backup refresh token
def get_backup_refreshToken(user_id, refresh):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO refresh_tokens (user_id, token)
            VALUES (%s, %s)
            RETURNING id
            """,
            [user_id, refresh],
        )
        result = cursor.fetchone()
        return result is not None


# find refresh token
def find_by_token(refresh_token):
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT id, user_id FROM refresh_tokens WHERE token = %s",
            [refresh_token],
        )
        result = cursor.fetchone()
        if result:
            return result
    return None


# location related db operations
def find_location_by_id(id):
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT * FROM state_mst WHERE id = %s",
            [id],
        )
        result = cursor.fetchone()
        if result:
            return result
    return None


# get location list
def get_location_list():
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT * FROM state_mst",
        )
        result = dictfetchall(cursor)
        if result:
            return result
    return None


# delete refresh token
def delete_by_refreshToken(id):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            DELETE FROM refresh_tokens
            WHERE id = %s
            """,
            [id],
        )
        return cursor.rowcount > 0


# find user details along with URL and module access
def find_URL_by_user(user_id):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT 
                u.id,
                u.employee_id,
                u.username,
                u.gender,
                u.isactive,
                u.email,
                u.address,
                u.contact,
                u.designation,
                u.dob,
                u.blood_group,
                u.usertype,
                u.employment_type,
                MAX(gm.gender) AS gender_name,
                MAX(ut.user_type) AS user_type_name,
                MAX(dm.designation_name) AS designation_name,
                MAX(em.employment_type) AS employment_type_name,
                MAX(bg.blood_group_name) AS blood_group_name,
                COALESCE(array_agg(DISTINCT ul.line_id) FILTER (WHERE ul.line_id IS NOT NULL), '{}') AS line_ids,
                COALESCE(array_agg(DISTINCT TRIM(lm.line_name)) FILTER (WHERE lm.line_name IS NOT NULL), '{}') AS line_names,
                COALESCE(array_agg(DISTINCT up.plant_id) FILTER (WHERE up.plant_id IS NOT NULL), '{}') AS plant_ids,
                COALESCE(array_agg(DISTINCT pm.plant_name) FILTER (WHERE pm.plant_name IS NOT NULL), '{}') AS plant_names,
                COALESCE(array_agg(DISTINCT ud.dept_id) FILTER (WHERE ud.dept_id IS NOT NULL), '{}') AS department_ids
            FROM users_mst u
            LEFT JOIN gender_mst gm ON u.gender = gm.gender_id
            LEFT JOIN user_type ut ON u.usertype = ut.id
            LEFT JOIN designation_mst dm ON u.designation = dm.designation_id
            LEFT JOIN employment_mst em ON u.employment_type = em.employment_id
            LEFT JOIN blood_group bg ON u.blood_group = bg.id
            LEFT JOIN users_lines ul ON u.id = ul.user_id
            LEFT JOIN line_mst lm ON ul.line_id = lm.line_id
            LEFT JOIN users_plants up ON u.id = up.user_id
            LEFT JOIN plant_mst pm ON up.plant_id = pm.plant_id
            LEFT JOIN user_area ua ON u.id = ua.user_id
            LEFT JOIN area_mst am ON ua.id = am.area_id
            LEFT JOIN user_department ud ON u.id = ud.user_id
            WHERE u.id = %s
            GROUP BY u.id
        """,
            [user_id],
        )

        userData = dictfetchone(cursor)
        if not userData:
            return None

        for key in ["line_ids", "plant_ids", "line_names", "plant_names"]:
            arr = userData.get(key)
            if arr is None:
                userData[key] = None
                continue

            if isinstance(arr, str) and arr.startswith("{"):
                arr = arr.strip("{}").split(",") if arr.strip("{}") else []
                if key.endswith("_ids"):
                    arr = [int(v) for v in arr if v]

            if isinstance(arr, list):
                if len(arr) == 0:
                    userData[key] = None
                elif len(arr) == 1:
                    userData[key] = arr[0]
                else:
                    userData[key] = arr

        cursor.execute(
            """
            SELECT BL.id, BL.base_url, BL.url_name
            FROM base_url_master AS BL
            INNER JOIN user_url_access AS UUA ON BL.id = UUA.url_id
            WHERE UUA.user_id = %s AND UUA.read = true
            ORDER BY BL.id ASC
        """,
            [user_id],
        )
        baseURL = dictfetchall(cursor)

        moduleList = get_modules_with_urls(user_id, userData.get("usertype"))

        if baseURL:
            return userData, baseURL, moduleList
        else:
            return None


# get modules with urls
# def get_modules_with_urls(user_id, usertype):
#     with connection.cursor() as cursor:
#         cursor.execute(
#             """
#             SELECT json_agg(
#                 json_build_object(
#                     'module_id', m.id,
#                     'module_name', m.module_name,
#                     'is_active', m.is_active,
#                     'children', COALESCE(u.children, '[]'::json)
#                 )
#             ) AS result
#             FROM module_master m
#             LEFT JOIN LATERAL (
#                 SELECT json_agg(
#                     json_build_object(
#                         'id', b.id,
#                         'base_url', b.base_url,
#                         'url_name', b.url_name,
#                         'is_active', b.is_active,
#                         'read', ua.read,
#                         'edit', ua.edit,
#                         'join', b.header
#                     )
#                 ) AS children
#                 FROM base_url_master b
#                 LEFT JOIN user_url_access ua
#                 ON ua.url_id = b.id AND ua.user_id = %s
#                 WHERE b.module_id = m.id
#                 AND b.base_url != '/account-setting'
#                 AND (%s = 1 OR (ua.read = true))
#                 AND (
#                         %s != 5
#                      OR b.base_url IN ('/account-setting', '/operator_panel')
#                   )
#                 ) u ON true
#                 WHERE m.is_active = true
#                 AND (%s = 1
#                 OR m.module_name != 'Settings')
#                 AND (
#                     %s != 5
#                  OR m.module_name IN ('Settings', 'Assembly')
#               )
#             """,
#             [user_id, usertype, usertype, usertype,usertype],
#         )
#         row = cursor.fetchone()
#     return row[0]


def get_modules_with_urls(user_id, usertype):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT json_agg(
                json_build_object(
                    'module_id', m.id,
                    'module_name', m.module_name,
                    'is_active', m.is_active,
                    'children', COALESCE(u.children, '[]'::json)
                )
            ) AS result
            FROM module_master m
            LEFT JOIN LATERAL (
                SELECT json_agg(
                    json_build_object(
                        'id', b.id,
                        'base_url', b.base_url,
                        'url_name', b.url_name,
                        'is_active', b.is_active,
                        'read', ua.read,
                        'edit', ua.edit,
                        'join', b.header
                    )
                ) AS children
                FROM base_url_master b
                LEFT JOIN user_url_access ua 
                    ON ua.url_id = b.id AND ua.user_id = %s
                WHERE b.module_id = m.id
                  AND b.is_active = true AND b.id NOT IN (10,45)
                  

                  AND (
                        %s = 1
                     OR (%s = 2 AND b.base_url IN ('/account-setting'))
                     OR (%s = 5 AND b.base_url IN ('/account-setting', '/operator_panel'))
                     OR (%s NOT IN (1,2) AND ua.read = true)
                  )
            ) u ON true

            WHERE m.is_active = true

              AND (
                    %s = 1
                 OR (%s = 2 AND m.module_name IN ('Smart Maintenance'))
                 OR (%s = 5 AND m.module_name IN ('Assembly'))
                 OR (%s NOT IN (1,2,5))
              )
            """,
            [
                user_id,
                usertype,
                usertype,
                usertype,
                usertype,
                usertype,
                usertype,
                usertype,
                usertype,
            ],
        )
        row = cursor.fetchone()
    return row[0]


# check if user exists by email or employee id
def check_user_exists(cursor, email, employee_id):
    cursor.execute(
        """
        SELECT username, email, employee_id FROM users_mst 
        WHERE email = %s OR employee_id = %s
    """,
        [email, employee_id],
    )

    return cursor.fetchone()


# insert new user
def insert_new_user(cursor, data):
    raw_password = data.get(
        "password", "User@123"
    )  # Get password from request or use default
    hashedPassword = hash_password(raw_password)
    logger.info(hashedPassword)
    employee_id = generate_employee_id(cursor)

    # Only insert columns that exist in users_mst table
    cursor.execute(
        """
        INSERT INTO users_mst (
            username, gender, email, usertype, password,
            designation, address, employee_id, employment_type, 
            contact, dob, blood_group, isactive, created_at, updated_at
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING id
        """,
        [
            data.get("username"),
            data.get("gender"),
            data.get("email"),
            data.get("usertype"),
            hashedPassword,
            data.get("designation"),
            data.get("address"),
            employee_id,
            data.get("employment_type"),
            data.get("contact"),
            data.get("dob"),
            data.get("blood_group"),
            data.get("isactive", True),  # Default to True if not provided
            datetime.now(),
            datetime.now(),
        ],
    )

    user_id = cursor.fetchone()[0]

    try:
        send_mail(
            subject="Your acoount details",
            message=f"""Hi {data['username']},
                          Your account has been created successfully! Here are your user details:
                        Username: {data['username']}
                        Email: {data['email']}
                        Password: {raw_password}
                        Employee ID: {employee_id} 
                        Please login and change your password.

                         Thank you.
                           """,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[data["email"]],
            fail_silently=False,
        )
    except Exception as e:
        logger.error(f"Failed to send email to user: {e}")
    return user_id


# def insert_new_user(cursor, data):
#     raw_password = "User@123"
#     hashedPassword = hash_password("User@123")
#     departId = 1
#     logger.info(hashedPassword)
#     employee_id = generate_employee_id(cursor)

#     cursor.execute(
#         """
#     INSERT INTO users_mst (
#         username, gender, email, usertype, password,
#         designation, state, address, employee_id,
#         employment_type, plant, plant_location, contact, line, department
#     ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
#     RETURNING id
#     """,
#         [
#             data.get("username"),
#             data.get("gender"),
#             data.get("email"),
#             data.get("usertype"),
#             hashedPassword,
#             data.get("designation"),
#             data.get("state"),
#             data.get("address"),
#             employee_id,
#             data.get("employment_type"),
#             data.get("plant"),
#             data.get("plant_location"),
#             data.get("contact"),
#             data.get("line"),
#             departId,
#         ],
#     )

#     user_id = cursor.fetchone()[0]
