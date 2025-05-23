
from django.db import connection
from django.contrib.auth.hashers import make_password

# def check_user_exists(cursor, username, email):
#     with connection.cursor() as cursor:
#         cursor.execute(
#         """
#         SELECT 1 FROM insert_user 
#         WHERE username = %s OR email = %s
#         """,
#         [username, email],
#        )
#     return cursor.fetchone() is not None


# def register_new_user(cursor, data):
#     required_fields = ["username", "email", "password", "fullname"]
#     for field in required_fields:
#         if field not in data:
#             raise ValueError(f"Missing required field: {field}")

#     fullname_parts = data["fullname"].split()
#     firstname = fullname_parts[0]
#     lastname = " ".join(fullname_parts[1:]) if len(fullname_parts) > 1 else ""

#     cursor.execute(
#         """
#         INSERT INTO insert_user (
#             username, firstname, lastname, gender,
#             email, userRole, password, location
#         ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
#         RETURNING id
#         """,
#         [
#             data["username"],
#             firstname,
#             lastname,
#             data.get("gender", ""),
#             data["email"],
#             data.get("role", ""),
#             hash_password(data["password"]),
#             data.get("location", ""),
#         ],
#     )
#     user_id = cursor.fetchone()[0]

#     return user_id




def hash_default_password():
    return make_password("user@123")

def insert_user(cursor, username, fullname, email, role, gender):
    hashed_password = hash_default_password()
    cursor.execute(
        """
        INSERT INTO insert_user (username, fullname, email, password, role, gender)
        VALUES (%s, %s, %s, %s, %s, %s)
        """,
        [username, fullname, email, hashed_password, role, gender]
    )

