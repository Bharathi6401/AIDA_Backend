from django.db import connection
from datetime import datetime
from django.contrib.auth.hashers import check_password, make_password



def get_user_details(user_id):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT
                u.id, 
                u.username, 
                u.gender, 
                gm.gender AS gender_name,
                u.isactive, 
                u.usertype, 
                ut.user_type AS usertype_name,
                u.designation, 
                dsg.designation_name, 
                u.address, 
                u.employment_type, 
                em.employment_type AS employment_type_name,
                u.email,
                u.contact, 
                u.dob,
                ARRAY_AGG(DISTINCT lm.line_id) AS lines,
                ARRAY_AGG(DISTINCT lm.line_name) AS line_names,
                u.employee_id, 
                ARRAY_AGG(DISTINCT pm.plant_id) AS plants,
                ARRAY_AGG(DISTINCT pm.plant_name) AS plant_names,
                ARRAY_AGG(DISTINCT am.area_id) AS areas,
                ARRAY_AGG(DISTINCT am.area_name) AS area_names,
                ARRAY_AGG(DISTINCT ud.dept_id) AS department,
                ARRAY_AGG(DISTINCT dept.department_name) AS department_name
            FROM users_mst u
            INNER JOIN gender_mst gm ON u.gender = gm.gender_id
            INNER JOIN user_type ut ON u.usertype = ut.id
            INNER JOIN designation_mst dsg ON u.designation = dsg.designation_id
            INNER JOIN employment_mst em ON u.employment_type = em.employment_id
            LEFT JOIN users_lines ul ON u.id = ul.user_id
            LEFT JOIN line_mst lm ON ul.line_id = lm.line_id
            LEFT JOIN users_plants up ON u.id = up.user_id
            LEFT JOIN plant_mst pm ON up.plant_id = pm.plant_id
            LEFT JOIN user_area ua ON u.id = ua.user_id
            LEFT JOIN area_mst am ON ua.area_id = am.area_id
            LEFT JOIN user_department ud ON u.id = ud.user_id
            LEFT JOIN department_mst dept ON ud.dept_id = dept.department_id
            WHERE u.id = %s
            GROUP BY 
                u.id, gm.gender, ut.user_type, dsg.designation_name, 
                em.employment_type
        """, [user_id])
        row = cursor.fetchone()
        if not row:
            return None

        # Automatically get column names
        columns = [col[0] for col in cursor.description]
        return dict(zip(columns, row))


def update_user_details(user_data):
    with connection.cursor() as cursor:
        cursor.execute("""
            UPDATE users_mst
            SET username = %s,
                gender   = %s,
                address  = %s,
                contact  = %s,
                email    = %s,
                dob      = %s
            WHERE id = %s
        """, [
            user_data["username"],
            user_data["gender"],
            user_data["address"],
            user_data["contact"],
            user_data["email"],
            user_data["dob"],
            user_data["id"],
        ])


def get_existing_user_data(user_id):
    with connection.cursor() as cursor:
        cursor.execute("SELECT * FROM users_mst WHERE id=%s", [user_id])
        row = cursor.fetchone()
        if not row:
            return None
        columns = [col[0] for col in cursor.description]
        return dict(zip(columns, row))


def log_user_activity(user_id, activity):
    try:
        with connection.cursor() as cursor:
            cursor.execute("""
                INSERT INTO user_activity_log (user_id, activity, updated_at)
                VALUES (%s, %s, %s)
            """, [user_id, activity, datetime.now()])
    except Exception as e:
        print("LOGGING ERROR:", e)

def get_user_password(user_id):
    with connection.cursor() as cursor:
        cursor.execute("SELECT password FROM users_mst WHERE id = %s", [user_id])
        return cursor.fetchone()

def update_user_password(user_id, new_password):
    hashed = make_password(new_password)  # securely hash
    with connection.cursor() as cursor:
        cursor.execute(
            "UPDATE users_mst SET password = %s WHERE id = %s",
            [hashed, user_id]
        )

def verify_current_password(raw_password, hashed_password):
    return check_password(raw_password, hashed_password)