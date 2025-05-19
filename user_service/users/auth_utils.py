import bcrypt
from django.db import connection
from django.contrib.auth.hashers import make_password, check_password
import os
from django.conf import settings
from datetime import datetime
from django.core.files.storage import default_storage
from django.core.files.base import ContentFile


def dictfetchone(cursor):
    row = cursor.fetchone()
    if row is None:
        return None
    columns = [col[0] for col in cursor.description]
    return dict(zip(columns, row))


def dictfetchall(cursor):
    columns = [col[0] for col in cursor.description]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]


def hash_password(password: str) -> str:
    return make_password(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return check_password(plain_password, hashed_password)


def get_user_by_id(user_id):
    with connection.cursor() as cursor:
        cursor.execute("SELECT id FROM users_mst WHERE id = %s", [user_id])
        return cursor.fetchone()


def get_password_by_id(user_id):
    with connection.cursor() as cursor:
        cursor.execute("SELECT password FROM users_mst WHERE id = %s", [user_id])
        return cursor.fetchone()


def get_user_by_credentials(username, password):

    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT id, password FROM users_mst WHERE username = %s",
            [username],
        )
        user = cursor.fetchone()
        if user:
            user_id, hashed_password = user
            if verify_password(password, hashed_password):
                return user_id, hashed_password
    return None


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


def find_location_by_id(id):
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT * FROM location_mst WHERE id = %s",
            [id],
        )
        result = cursor.fetchone()
        if result:
            return result
    return None


def get_location_list():
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT * FROM location_mst",
        )
        result = dictfetchall(cursor)
        if result:
            return result
    return None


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


def find_URL_by_user(user_id):
    with connection.cursor() as cursor:
        cursor.execute("SELECT * FROM users_mst WHERE id = %s", [user_id])
        userData = dictfetchone(cursor)

        if not userData:
            return None

        cursor.execute(
            """
            SELECT UL.id, UL.screenurl, UL.screenname
            FROM urlmaster AS UL
            INNER JOIN user_url_mapping AS UUM ON UL.id = UUM.url_id
            WHERE UUM.userType = %s
            ORDER BY UL.id ASC
            """,
            [userData["usertype"]],
        )
        userURL = dictfetchall(cursor)

        cursor.execute(
            """
            SELECT BL.id, BL.base_url, BL.url_name
            FROM base_url_master AS BL
            INNER JOIN user_base_url_mapping AS UBUM ON BL.id = UBUM.url_id
            WHERE UBUM.userType = %s
            ORDER BY BL.id ASC
            """,
            [userData["usertype"]],
        )
        baseURL = dictfetchall(cursor)

        if userURL and baseURL:
            return userData, userURL, baseURL
        else:
            return None


def check_user_exists(cursor, username, email):
    cursor.execute(
        """
        SELECT 1 FROM users_mst 
        WHERE username = %s OR email = %s
        """,
        [username, email],
    )
    return cursor.fetchone() is not None


def insert_new_user(cursor, data):
    fullname_parts = data["fullname"].split()
    print(hash_password(data["password"]), flush=True)
    firstname = fullname_parts[0]
    lastname = " ".join(fullname_parts[1:]) if len(fullname_parts) > 1 else ""

    cursor.execute(
        """
        INSERT INTO users_mst (
            username, firstname, lastname, gender,
            email, userRole, password, location
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING id
        """,
        [
            data["username"],
            firstname,
            lastname,
            data.get("gender", ""),
            data["email"],
            data.get("role", ""),
            hash_password(data["password"]),
            data.get("location", ""),
        ],
    )
    user_id = cursor.fetchone()[0]

    # username = data.get("username", "guest")
    # today = datetime.today().strftime("%d%m%Y")

    # folder_path = os.path.join(settings.MEDIA_ROOT, "documents", today, username)
    # os.makedirs(folder_path, exist_ok=True)

    # for key in ["profile", "certificate", "register", "document"]:
    #     uploaded_file = files.get(key)
    #     if uploaded_file:
    #         extension = os.path.splitext(uploaded_file.name)[1]
    #         new_file_name = f"{key}{extension}"
    #         relative_url = f"documents/{today}/{username}/{new_file_name}"
    #         absolute_path = os.path.join(folder_path, new_file_name)

    #         try:
    #             with open(absolute_path, "wb+") as destination:
    #                 for chunk in uploaded_file.chunks():
    #                     destination.write(chunk)

    #             cursor.execute(
    #                 """
    #                 INSERT INTO public.file_manager(
    #                     user_id, file_name, file_path, file_size, file_type
    #                 ) VALUES (%s, %s, %s, %s, %s);
    #                 """,
    #                 [
    #                     user_id,
    #                     new_file_name,
    #                     relative_url,
    #                     uploaded_file.size,
    #                     extension or "application/octet-stream",
    #                 ],
    #             )

    #             print(f"Uploaded successfully: {relative_url}", flush=True)

    #         except Exception as e:
    #             print(f"Failed to upload {key}: {e}", flush=True)

    return user_id
