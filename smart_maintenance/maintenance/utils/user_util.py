from django.db import connection
from django.contrib.auth.hashers import make_password
from django.utils import timezone

def dictfetchall(cursor):
    columns = [col[0] for col in cursor.description]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]


def hash_password(password: str) -> str:
    return make_password(password)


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
        """)
        return dictfetchall(cursor)


def upsert_user(data, user_id=None, current_user=None):
    password = hash_password("User@123")
    now = timezone.now() 

    with connection.cursor() as cursor:
        if user_id:
            cursor.execute("SELECT * FROM users_mst WHERE id = %s", [user_id])
            current_data = cursor.fetchone()
            columns = [col[0] for col in cursor.description]
            current_data_dict = dict(zip(columns, current_data))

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
                    employee_id = %s,
                    plant = %s,
                    password = %s,
                    department = %s
                WHERE id = %s
            """, [
                data["username"], data["gender"], data["isactive"],
                data["usertype"], data["designation"], data["state"],
                data["address"], data["employment_type"], data["plant_location"],
                data["email"], data["contact"], data["line"],
                data["employee_id"], data["plant"], password,
                data["department"], user_id
            ])

            changes = []
            for field, new_val in data.items():
                old_val = current_data_dict.get(field)
                if str(old_val) != str(new_val):
                    changes.append(f'{field} from "{old_val}" to "{new_val}"')

            changes_description = "; ".join(changes) if changes else "No changes detected"

            creator_name = getattr(current_user, "username", "System")
            activity = f"User {data['username']} updated by {creator_name}: {changes_description}"

            cursor.execute("""
                INSERT INTO user_activity_log (user_id, activity, updated_at)
                VALUES (%s, %s, %s)
            """, [user_id, activity, now])

            return {"message": "User updated successfully"}, 200


        else:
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
                data["employee_id"], data["plant"], password,
                data["department"]
            ])
            new_user_id = cursor.fetchone()[0]

            

            cursor.execute("""
                INSERT INTO user_url_access(user_id, url_id, read, edit)
                SELECT %s, ub.url_id, TRUE, TRUE
                FROM user_base_url_mapping ub
                WHERE ub.usertype = %s
            """, [new_user_id, data["usertype"]])

            creator_name = getattr(current_user, "username", "System")

            
            activity = f"User {data['username']} created by {creator_name}"
            cursor.execute("""
                INSERT INTO user_activity_log (user_id, activity, updated_at)
                VALUES (%s, %s, %s)
            """, [new_user_id, activity, now])

            return {"message": "User inserted successfully"}, 201