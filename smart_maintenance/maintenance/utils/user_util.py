from django.db import connection
from django.contrib.auth.hashers import make_password
from django.utils import timezone

import re

import logging

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.DEBUG)

def dictfetchall(cursor):
    columns = [col[0] for col in cursor.description]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]


def hash_password(password: str) -> str:
    return make_password(password)




def generate_employee_id(cursor):
    cursor.execute("SELECT employee_id FROM users_mst WHERE employee_id IS NOT NULL")
    rows = cursor.fetchall()

    max_number = 0
    for row in rows:
        emp_id = row[0]
        match = re.match(r"E(\d+)", emp_id)
        if match:
            num = int(match.group(1))
            max_number = max(max_number, num)

    new_number = max_number + 1
    return f"E{new_number:04d}" 



def fetch_all_users():
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT 
                u.id, 
                u.username, 
                u.gender, 
                u.isactive, 
                ut.user_type AS usertype,
                ut.id as userTypeId,
                ud.designation_name AS designation,
                ud.designation_id as designationId,
                us.state_name AS state,  
                u.address, 
                ue.employment_type AS employment_type,
                u.plant_location, 
                u.email, 
                u.contact, 
                li.line_name AS line, 
                u.employee_id,
                up.plant_name AS  plant,
                dm.department_id AS department
            FROM 
                users_mst u
            LEFT JOIN user_type ut ON u.usertype = ut.id
            LEFT JOIN designation_mst ud ON u.designation = ud.designation_id
            LEFT JOIN state_mst us ON u.state = us.state_id
            LEFT JOIN employment_mst ue ON u.employment_type = ue.employment_id
            LEFT JOIN plant_mst up ON u.plant = up.plant_id
            LEFT JOIN line_mst li ON u.line = li.line_id
            LEFT JOIN department_mst dm ON u.department = dm.department_id
            ORDER BY u.updated_at DESC
        """)
        return dictfetchall(cursor)


def upsert_user(data, user_id=None, current_user=None):
    password = hash_password("User@123")

    with connection.cursor() as cursor:

        cursor.execute("""
            SELECT id FROM users_mst
            WHERE email = %s AND (%s IS NULL OR id != %s)
        """, [data["email"], user_id, user_id])
        if cursor.fetchone():
            return {"error": "Email already exists."}, 400

        cursor.execute("""
            SELECT id FROM users_mst
            WHERE employee_id = %s AND (%s IS NULL OR id != %s)
        """, [data["employee_id"], user_id, user_id])
        if cursor.fetchone():
            return {"error": "Employee ID already exists."}, 400
        
        if user_id:

            cursor.execute("""
                UPDATE users_mst SET
                    username = %s,
                    gender = %s,
                    isactive = %s,
                    usertype = %s,
                    designation = %s,
                    state = %s,
                    address = %s,
                    employment_type = %s,
                    plant_location = %s,
                    email = %s,
                    contact = %s,
                    line = %s,
                    plant = %s,
                    password = %s,
                    department = %s
                WHERE id = %s
            """, [
                data["username"], data["gender"], data["isactive"],
                data["usertype"], data["designation"], data["state"],
                data["address"], data["employment_type"], data["plant_location"],
                data["email"], data["contact"], data["line"],
                 data["plant"], password,
                data["department"], user_id
            ])

            return {"message": "User updated successfully"}, 200


        else:
            employee_id = generate_employee_id(cursor)  

            cursor.execute("""
                INSERT INTO users_mst (
                    username, gender, isactive, usertype, designation, state, address,
                    employment_type, plant_location, email, contact, line,
                    employee_id, plant, password, department
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id
            """, [
                data["username"], data["gender"], data["isactive"],
                data["usertype"], data["designation"], data["state"],
                data["address"], data["employment_type"], data["plant_location"],
                data["email"], data["contact"], data["line"],
                employee_id, data["plant"], password,
                data["department"]
            ])
            new_user_id = cursor.fetchone()[0]

            
            cursor.execute("""
                    INSERT INTO user_url_access (user_id, url_id, read, edit)
                    SELECT %s, id,
                    CASE WHEN id = 10 THEN TRUE ELSE FALSE END AS read,
                    CASE WHEN id = 10 THEN TRUE ELSE FALSE END AS edit
                    FROM base_url_master
            """, [new_user_id])



            return {"message": "User inserted successfully"}, 201