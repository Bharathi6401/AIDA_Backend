from django.db import connection
from datetime import datetime


def get_user_details(user_id):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT
                u.id, 
                u.username, 
                u.gender, 
                gm.gender,
                u.isactive, 
                u.usertype, 
                ut.user_type,
                u.designation, 
                dm.designation_name,
                u.state, 
                sm.state_name,
                u.address, 
                u.employment_type, 
                em.employment_type,
                u.email,
                u.contact, 
                ARRAY_AGG(DISTINCT lm.line_id) AS lines,
                ARRAY_AGG(DISTINCT lm.line_name) AS line_names,
                u.employee_id, 
                ARRAY_AGG(DISTINCT pm.plant_id) AS plants,
                ARRAY_AGG(DISTINCT pm.plant_name) AS plant_names,
                ARRAY_AGG(DISTINCT am.area_id) AS Areas,
                ARRAY_AGG(DISTINCT am.area_name) AS area_names,
                u.department,
                dmt.department_name
            FROM users_mst u
            INNER JOIN gender_mst gm ON u.gender = gm.gender_id
            INNER JOIN user_type ut ON u.usertype = ut.id
            INNER JOIN designation_mst dm ON u.designation = dm.designation_id
            INNER JOIN state_mst sm ON u.state = sm.state_id
            INNER JOIN employment_mst em ON u.employment_type = em.employment_id
            LEFT JOIN users_lines ul ON u.id = ul.user_id
            LEFT JOIN line_mst lm ON ul.line_id = lm.line_id
            LEFT JOIN users_plants up ON u.id = up.user_id
            LEFT JOIN plant_mst pm ON up.plant_id = pm.plant_id
            INNER JOIN user_area ua ON u.id =ua.user_id
            INNER JOIN area_mst am ON ua.area_id =am.area_id
            INNER JOIN department_mst dmt ON u.department = dmt.department_id
            WHERE u.id = %s
            GROUP BY 
                u.id, gm.gender, ut.user_type, dm.designation_name, sm.state_name, 
                em.employment_type, dmt.department_name
        """, [user_id])
        return cursor.fetchone()


# def get_user_details(user_id):
#     with connection.cursor() as cursor:
#         cursor.execute(
#             """
#             SELECT
#                 u.id, 
#                 u.username, 
#                 u.gender, 
#                 gm.gender,
#                 u.isactive, 
#                 u.usertype, 
#                 ut.user_type,
#                 u.designation, 
#                 dm.designation_name,
#                 u.state, 
#                 sm.state_name,
#                 u.address, 
#                 u.employment_type, 
#                 em.employment_type,
#                 u.email,
#                 u.contact, 
#                 lm.line_id, 
#                 lm.line_name,
#                 u.employee_id, 
#                 pm.plant_id, 
#                 pm.plant_name,
#                 u.department,
#                 dmt.department_name
#             FROM users_mst u
#             INNER JOIN gender_mst gm ON u.gender = gm.gender_id
#             INNER JOIN user_type ut ON u.usertype = ut.id
#             INNER JOIN designation_mst dm ON u.designation = dm.designation_id
#             INNER JOIN state_mst sm ON u.state = sm.state_id
#             INNER JOIN employment_mst em ON u.employment_type = em.employment_id
#             LEFT JOIN users_lines ul ON u.id = ul.user_id
#             LEFT JOIN line_mst lm ON ul.line_id = lm.line_id
#             LEFT JOIN users_plants up ON u.id = up.user_id
#             LEFT JOIN plant_mst pm ON up.plant_id = pm.plant_id
#             INNER JOIN department_mst dmt ON u.department = dmt.department_id
#             WHERE u.id = %s
#             """,
#             [user_id],
#         )
#         return cursor.fetchone()


# def update_user_details(user_data):
#     with connection.cursor() as cursor:
#         cursor.execute(
#             """
#             UPDATE users_mst
#             SET username = %s,
#                 gender = %s,
#                 designation = %s,
#                 state = %s,
#                 address = %s,
#                 employment_type = %s,
#                 email = %s,
#                 contact = %s,
#                 line = %s,
#                 employee_id = %s,
#                 plant = %s,
#                 department = %s
#             WHERE id = %s
#             """,
#             [
#                 user_data["username"],
#                 user_data["gender"],
#                 user_data["designation"],
#                 user_data["state"],
#                 user_data["address"],
#                 user_data["employment_type"],
#                 user_data["email"],
#                 user_data["contact"],
#                 user_data["line"],
#                 user_data["employee_id"],
#                 user_data["plant"],
#                 user_data["department"],
#                 user_data["id"],
#             ],
#         )


def get_existing_user_data(user_id):
    with connection.cursor() as cursor:
        cursor.execute("SELECT *FROM users_mst WHERE id=%s",[user_id])
        row=cursor.fetchone()
        if not row:
            return None
        columns=[col[0]for col in cursor.description]
        return dict(zip(columns,row))
  


def log_user_activity(user_id, activity,):
    try:
        with connection.cursor() as cursor:
            cursor.execute("""
                INSERT INTO user_activity_log (user_id, activity, updated_at)
                VALUES (%s, %s, %s)
            """, [user_id, activity, datetime.now()])
    except Exception as e:
        print("LOGGING ERROR:", e)



# def update_user_details(user_data):
#     with connection.cursor() as cursor:
#         cursor.execute(
#             """
#             UPDATE users_mst
#             SET username = %s,
#                 gender = %s,
#                 designation = %s,
#                 state = %s,
#                 address = %s,
#                 employment_type = %s,
#                 email = %s,
#                 contact = %s,
#                 department = %s
#             WHERE id = %s
#             """,
#             [
#                 user_data["username"],
#                 user_data["gender"],
#                 user_data["designation"],
#                 user_data["state"],
#                 user_data["address"],
#                 user_data["employment_type"],
#                 user_data["email"],
#                 user_data["contact"],
#                 user_data["department"],
#                 user_data["id"],
#             ],
#         )


# def update_user_plants(user_id, plants):
#     with connection.cursor() as cursor:
#         cursor.execute("DELETE FROM users_plants WHERE user_id = %s", [user_id])
#         for plant_id in plants:
#             cursor.execute(
#                 "INSERT INTO users_plants (user_id, plant_id) VALUES (%s, %s)",
#                 [user_id, plant_id]
#             )

# def update_user_lines(user_id, lines):
#     with connection.cursor() as cursor:
#         cursor.execute("DELETE FROM users_lines WHERE user_id = %s", [user_id])
#         for line_id in lines:
#             cursor.execute(
#                 "INSERT INTO users_lines (user_id, line_id) VALUES (%s, %s)",
#                 [user_id, line_id]
            # )

def update_user_details(user_data):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            UPDATE users_mst
            SET username = %s,
                gender = %s,
                designation = %s,
                state = %s,
                address = %s,
                employment_type = %s,
                email = %s,
                contact = %s,
                department = %s
            WHERE id = %s
            """,
            [
                user_data["username"],
                user_data["gender"],
                user_data["designation"],
                user_data["state"],
                user_data["address"],
                user_data["employment_type"],
                user_data["email"],
                user_data["contact"],
                user_data["department"],
                user_data["id"],
            ],
        )

def update_user_plants(user_id, plants):
    with connection.cursor() as cursor:
        cursor.execute("DELETE FROM users_plants WHERE user_id = %s", [user_id])
        if plants:  
            for plant_id in plants:
                cursor.execute(
                    "INSERT INTO users_plants (user_id, plant_id) VALUES (%s, %s)",
                    [user_id, plant_id]
                )

def update_user_lines(user_id, lines):
    with connection.cursor() as cursor:
        cursor.execute("DELETE FROM users_lines WHERE user_id = %s", [user_id])
        if lines:  
            for line_id in lines:
                cursor.execute(
                    "INSERT INTO users_lines (user_id, line_id) VALUES (%s, %s)",
                    [user_id, line_id]
                )
