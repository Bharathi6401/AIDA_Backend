from django.db import connection
from django.contrib.auth.hashers import make_password
from django.utils import timezone
from django.core.mail import send_mail
from django.conf import settings
from datetime import datetime
import uuid
import re
import json
from django.http import JsonResponse

import logging

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.DEBUG)

def dictfetchall(cursor):
    columns = [col[0] for col in cursor.description]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]


def hash_password(password: str) -> str:
    return make_password(password)




# def generate_employee_id(cursor):
#     cursor.execute("SELECT employee_id FROM users_mst WHERE employee_id IS NOT NULL")
#     rows = cursor.fetchall()

#     max_number = 0
#     for row in rows:
#         emp_id = row[0]
#         match = re.match(r"E(\d+)", emp_id)
#         if match:
#             num = int(match.group(1))
#             max_number = max(max_number, num)

#     new_number = max_number + 1
#     return f"E{new_number:04d}" 

def generate_employee_id(cursor):
    cursor.execute("""
        SELECT COUNT(employee_id) 
        FROM users_mst
        WHERE employee_id IS NOT NULL
    """)
    count = cursor.fetchone()[0] or 0
    new_number = count + 1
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
                ut.id AS userTypeId,
                ud.designation_name AS designation,
                ud.designation_id AS designationId, 
                u.address, 
                ue.employment_type AS employment_type,
                u.email, 
                u.contact, 
                u.employee_id,
                bg.blood_group_name AS blood_group,
                bg.id AS blood_group_id,
                dob,

                -- Aggregate plant and line names and ids
                COALESCE(STRING_AGG(DISTINCT up.plant_name, ','), '') AS plant_name,
                COALESCE(STRING_AGG(DISTINCT up.plant_id::text, ','), '') AS plant_ids,
                COALESCE(STRING_AGG(DISTINCT li.line_name, ','), '') AS line_name,
                COALESCE(STRING_AGG(DISTINCT li.line_id::text, ','), '') AS line_ids,
                COALESCE(STRING_AGG(DISTINCT am.area_name, ','), '') AS area_name,
                COALESCE(STRING_AGG(DISTINCT am.area_id::text, ','), '') AS area_ids,
                COALESCE(STRING_AGG(DISTINCT dm.department_name, ','), '') AS department_name,
                COALESCE(STRING_AGG(DISTINCT dm.department_id::text, ','), '') AS department_ids

            FROM 
                users_mst u
            LEFT JOIN user_type ut ON u.usertype = ut.id
            LEFT JOIN designation_mst ud ON u.designation = ud.designation_id
            LEFT JOIN employment_mst ue ON u.employment_type = ue.employment_id
            LEFT JOIN blood_group bg ON u.blood_group = bg.id
                       
            LEFT JOIN user_department udm ON u.id =udm.user_id
            LEFT JOIN department_mst dm ON udm.dept_id=dm.department_id


            LEFT JOIN users_plants up_map ON u.id = up_map.user_id
            LEFT JOIN plant_mst up ON up_map.plant_id = up.plant_id

            LEFT JOIN users_lines ul_map ON u.id = ul_map.user_id
            LEFT JOIN line_mst li ON ul_map.line_id = li.line_id
            
            LEFT JOIN user_area ua ON u.id=ua.user_id
            LEFT JOIN area_mst am ON ua.area_id=am.area_id

            GROUP BY 
                u.id, ut.user_type, ut.id, ud.designation_name, ud.designation_id,
                ue.employment_type,bg.blood_group_name, bg.id

            ORDER BY u.updated_at DESC
        """)
        result = dictfetchall(cursor)

        # Convert comma-separated strings to lists
        for user in result:
            user["plant_name"] = user["plant_name"].split(",") if user["plant_name"] else ["Not Assigned"]
            user["plant_ids"] = [int(x) for x in user["plant_ids"].split(",")] if user["plant_ids"] else []
            user["line_name"] = user["line_name"].split(",") if user["line_name"] else ["Not Assigned"]
            user["line_ids"] = [int(x) for x in user["line_ids"].split(",")] if user["line_ids"] else []
            user["area_name"] = user["area_name"].split(",") if user["area_name"] else ["Not Assigned"]
            user["area_ids"] = [int(x) for x in user["area_ids"].split(",")] if user["area_ids"] else []
            user["department_name"] = user["department_name"].split(",") if user["department_name"] else ["Not Assigned"]
            user["department_ids"] = [int(x) for x in user["department_ids"].split(",")] if user["department_ids"] else []

        return result


# def upsert_user(data, user_id=None, current_user=None, files=None, save_file=None):
#     password = hash_password("User@123")

#     with connection.cursor() as cursor:

#         cursor.execute("""
#             SELECT id FROM users_mst
#             WHERE email = %s AND (%s IS NULL OR id != %s)
#         """, [data["email"], user_id, user_id])
#         if cursor.fetchone():
#             return {"error": "Email already exists."}, 400

#         cursor.execute("""
#             SELECT id FROM users_mst
#             WHERE employee_id = %s AND (%s IS NULL OR id != %s)
#         """, [data["employee_id"], user_id, user_id])
#         if cursor.fetchone():
#             return {"error": "Employee ID already exists."}, 400
        
#         if user_id:
#             cursor.execute("""
#                 UPDATE users_mst SET
#                     username = %s,
#                     gender = %s,
#                     isactive = %s,
#                     usertype = %s,
#                     designation = %s,
#                     state = %s,
#                     address = %s,
#                     employment_type = %s,
#                     plant_location = %s,
#                     email = %s,
#                     contact = %s,
#                     line = %s,
#                     plant = %s,
#                     password = %s,
#                     department = %s,
#                     dob = %s,
#                     blood_group = %s
#                 WHERE id = %s
#             """, [
#                 data["username"], data["gender"], data["isactive"],
#                 data["usertype"], data["designation"], data["state"],
#                 data["address"], data["employment_type"], data["plant_location"],
#                 data["email"], data["contact"], data["line"],
#                 data["plant"], password,
#                 data["department"], data["dob"], data["blood_group"], user_id
#             ])


#             if files:
#                 for file_key, file in files.items():
#                     file_metadata = save_file(file, user_id, file_key)
#                     if file_metadata:
#                         cursor.execute("""
#                             UPDATE public.user_document_mst
#                             SET isactive = FALSE
#                             WHERE user_id = %s AND name = %s
#                         """, [user_id, file_key])

#                         # Insert new document
#                         cursor.execute("""
#                             INSERT INTO public.user_document_mst 
#                             (user_id, name, file_name, file_path, file_size, file_type, uploaded_at, isactive)
#                             VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
#                         """, [
#                             user_id,
#                             file_key,
#                             file_metadata["filename"],
#                             file_metadata["filepath"],
#                             file_metadata["file_size"],
#                             file_metadata["filetype"],
#                             datetime.now(),
#                             True
#                         ])

#             return {"message": "User updated successfully"}, 200

#         else:
#             employee_id = generate_employee_id(cursor)  

#             cursor.execute("""
#                 INSERT INTO users_mst (
#                     username, gender, isactive, usertype, designation, state, address,
#                     employment_type, plant_location, email, contact, line,
#                     employee_id, plant, password, department, dob, blood_group
#                 ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
#                 RETURNING id
#             """, [
#                 data["username"], data["gender"], data["isactive"],
#                 data["usertype"], data["designation"], data["state"],
#                 data["address"], data["employment_type"], data["plant_location"],
#                 data["email"], data["contact"], data["line"],
#                 employee_id, data["plant"], password,
#                 data["department"], data["dob"], data["blood_group"]
#             ])
#             new_user_id = cursor.fetchone()[0]

#             cursor.execute("""
#                 INSERT INTO user_url_access (user_id, url_id, read, edit)
#                 SELECT %s, id,
#                 CASE WHEN id = 10 THEN TRUE ELSE FALSE END AS read,
#                 CASE WHEN id = 10 THEN TRUE ELSE FALSE END AS edit
#                 FROM base_url_master
#             """, [new_user_id])

#             try:
#                 send_mail(
#                     subject="Your acoount details",
#                     message=f"""Hi {data['username']},
#                           Your account has been created successfully! Here are your user details:
#                         Username: {data['username']}
#                         Email: {data['email']}
#                         Password: {password}
#                         Employee ID: {employee_id} 
#                         Please login and change your password.

#                          Thank you.
#                            """, 
#                     from_email=settings.DEFAULT_FROM_EMAIL,
#                     recipient_list=[data["email"]],
#                     fail_silently=False
#                 )
#             except Exception as e:
#                 logger.error(f"Failed to send email to user: {e}")

#             if files:
#                 for file_key, file in files.items():
#                     file_metadata = save_file(file, new_user_id, file_key)
#                     if file_metadata:
#                         # Mark old documents of this type inactive
#                         cursor.execute("""
#                             UPDATE public.user_document_mst
#                             SET isactive = FALSE
#                             WHERE user_id = %s AND name = %s
#                         """, [new_user_id, file_key])

#                         # Insert new document
#                         cursor.execute("""
#                             INSERT INTO public.user_document_mst 
#                             (user_id, name, file_name, file_path, file_size, file_type, uploaded_at, isactive)
#                             VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
#                         """, [
#                             new_user_id,
#                             file_key,
#                             file_metadata["filename"],
#                             file_metadata["filepath"],
#                             file_metadata["file_size"],
#                             file_metadata["filetype"],
#                             datetime.now(),
#                             True
#                         ])

#             return {"message": "User inserted successfully"}, 201



# def upsert_user(data, user_id=None, current_user=None, files=None, save_file=None):
#     password = hash_password("User@123")
#     plant_ids = data.get("plant", [])
#     line_ids = data.get("line", [])


#     try:
#         plant_ids = json.loads(data.get("plant", "[]")) if isinstance(data.get("plant"), str) else data.get("plant", [])
#         line_ids = json.loads(data.get("line", "[]")) if isinstance(data.get("line"), str) else data.get("line", [])
#     except json.JSONDecodeError:
#         return {"error": "Invalid plant or line format. Must be list or valid JSON string like '[1,2]'."}, 400


#     if not isinstance(plant_ids, list) or not isinstance(line_ids, list):
#         return {"error": "Plant and line must be lists."}, 400
    
#     if not data.get("email"):
#         return {"error": "Email and Employee ID are required."}, 400

#     with connection.cursor() as cursor:

#         cursor.execute("""
#             SELECT id FROM users_mst
#             WHERE email = %s AND (%s IS NULL OR id != %s)
#         """, [data["email"], user_id, user_id])
#         if cursor.fetchone():
#             return {"error": "Email already exists."}, 400

#         cursor.execute("""
#             SELECT id FROM users_mst
#             WHERE employee_id = %s AND (%s IS NULL OR id != %s)
#         """, [data["employee_id"], user_id, user_id])
#         if cursor.fetchone():
#             return {"error": "Employee ID already exists."}, 400
        
#         if user_id:  
#             print(1111)
#             cursor.execute("""
#                 UPDATE users_mst SET
#                     username=%s, gender=%s, isactive=%s, usertype=%s, designation=%s,
#                     state=%s, address=%s, employment_type=%s, plant_location=%s,
#                     email=%s, contact=%s, password=%s, department=%s, dob=%s, blood_group=%s
#                 WHERE id = %s
#             """, [
#                 data["username"], data["gender"], data["isactive"],
#                 data["usertype"], data["designation"], data["state"],
#                 data["address"], data["employment_type"], data["plant_location"],
#                 data["email"], data["contact"], password,
#                 data["department"], data["dob"], data["blood_group"], user_id
#             ])

#             cursor.execute("DELETE FROM users_plants WHERE user_id = %s", [user_id])
#             cursor.execute("DELETE FROM users_lines WHERE user_id = %s", [user_id])

#             for pid in plant_ids:
#                 cursor.execute("""
#                     INSERT INTO users_plants (user_id, plant_id) 
#                     VALUES (%s, %s) ON CONFLICT DO NOTHING
#                 """, [user_id, pid])

#             for lid in line_ids:
#                 cursor.execute("""
#                     INSERT INTO users_lines (user_id, line_id) 
#                     VALUES (%s, %s) ON CONFLICT DO NOTHING
#                 """, [user_id, lid])

#             if files:
#                 for file_key, file in files.items():
#                     file_metadata = save_file(file, user_id, file_key)
#                     if file_metadata:
#                         cursor.execute("""
#                             UPDATE user_document_mst SET isactive = FALSE
#                             WHERE user_id = %s AND name = %s
#                         """, [user_id, file_key])
#                         cursor.execute("""
#                             INSERT INTO user_document_mst 
#                             (user_id, name, file_name, file_path, file_size, file_type, uploaded_at, isactive)
#                             VALUES (%s, %s, %s, %s, %s, %s, %s, TRUE)
#                         """, [
#                             user_id, file_key, file_metadata["filename"],
#                             file_metadata["filepath"], file_metadata["file_size"],
#                             file_metadata["filetype"], datetime.now()
#                         ])
#             return {"message": "User updated successfully"}, 200

#         else:  
#             employee_id = generate_employee_id(cursor)
#             cursor.execute("""
#                 INSERT INTO users_mst (
#                     username, gender, isactive, usertype, designation, state, address,
#                     employment_type, plant_location, email, contact,
#                     employee_id, password, department, dob, blood_group
#                 ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
#                 RETURNING id
#             """, [
#                 data["username"], data["gender"], data["isactive"],
#                 data["usertype"], data["designation"], data["state"],
#                 data["address"], data["employment_type"], data["plant_location"],
#                 data["email"], data["contact"], employee_id, password,
#                 data["department"], data["dob"], data["blood_group"]
#             ])
#             new_user_id = cursor.fetchone()[0]

#             for pid in plant_ids:
#                 cursor.execute("""
#                     INSERT INTO users_plants (user_id, plant_id) 
#                     VALUES (%s, %s)
#                 """, [new_user_id, pid])

#             for lid in line_ids:
#                 cursor.execute("""
#                     INSERT INTO users_lines (user_id, line_id) 
#                     VALUES (%s, %s)
#                 """, [new_user_id, lid])

#             cursor.execute("""
#                 INSERT INTO user_url_access (user_id, url_id, read, edit)
#                 SELECT %s, id, (id=10), (id=10) FROM base_url_master
#             """, [new_user_id])

#             try:
#                 send_mail(
#                     subject="Your account details",
#                     message=f"""Hi {data['username']},
#                         Your account has been created successfully!

#                         Username: {data['username']}
#                         Email: {data['email']}
#                         Password: {password}
#                         Employee ID: {employee_id}

#                         Please log in and change your password.""",
#                     from_email=settings.DEFAULT_FROM_EMAIL,
#                     recipient_list=[data["email"]],
#                     fail_silently=False
#                 )
#             except Exception as e:
#                 logger.error(f"Failed to send email to user: {e}")

#             if files:
#                 for file_key, file in files.items():
#                     file_metadata = save_file(file, new_user_id, file_key)
#                     if file_metadata:
#                         cursor.execute("""
#                             INSERT INTO user_document_mst 
#                             (user_id, name, file_name, file_path, file_size, file_type, uploaded_at, isactive)
#                             VALUES (%s, %s, %s, %s, %s, %s, %s, TRUE)
#                         """, [
#                             new_user_id, file_key, file_metadata["filename"],
#                             file_metadata["filepath"], file_metadata["file_size"],
#                             file_metadata["filetype"], datetime.now()
#                         ])
#             return {"message": "User inserted successfully"}, 201


def upsert_user(data, user_id=None, current_user=None, files=None, save_file=None):
    plain_password = "User@123"        
    password = hash_password(plain_password)
    plant_ids = data.get("plant", [])
    area_ids=data.get("area",[])
    department_ids = data.get("department", [])
    creator_id = current_user.get("id")

    try:
        plant_ids = json.loads(data.get("plant", "[]")) if isinstance(data.get("plant"), str) else data.get("plant", [])
        area_ids=json.loads(data.get("area", "[]")) if isinstance(data.get("area"), str) else data.get("area", [])
        department_ids=json.loads(data.get("department", "[]")) if isinstance(data.get("department"), str) else data.get("department", [])

    except json.JSONDecodeError:
        return {"error": "Invalid plant or area format. Must be list or valid JSON string like '[1,2]'."}, 400

    
    if not data.get("email"):
        return {"error": "Email ID required."}, 400

    with connection.cursor() as cursor:

        if user_id:
            cursor.execute("""
                SELECT id FROM users_mst
                WHERE email = %s AND id != %s
            """, [data["email"], user_id])
        else:
            cursor.execute("""
                SELECT id FROM users_mst
                WHERE email = %s
            """, [data["email"]])

        if cursor.fetchone():
            return {"error": "Email already exists."}, 400
        
        if "employee_id" in data:
         cursor.execute("SELECT employee_id FROM users_mst WHERE id = %s", [user_id])
         current_emp_id = cursor.fetchone()[0]
         if data["employee_id"] != current_emp_id:
          return {"error": "Employee ID cannot be changed once assigned."}, 400



        if user_id:
            cursor.execute("""
                UPDATE users_mst SET
                    username=%s, gender=%s, isactive=%s, usertype=%s, designation=%s,
                    address=%s, employment_type=%s,
                    email=%s, contact=%s, password=%s,dob=%s, blood_group=%s
                WHERE id = %s
            """, [
                data["username"], data["gender"], data["isactive"],
                data["usertype"], data["designation"],
                data["address"], data["employment_type"], 
                data["email"], data["contact"], password,
                data["dob"], data["blood_group"], user_id
            ])

            cursor.execute("DELETE FROM users_plants WHERE user_id = %s", [user_id])
            cursor.execute("DELETE FROM user_area WHERE user_id = %s", [user_id])
            cursor.execute("DELETE FROM user_department WHERE user_id = %s", [user_id])


            for pid in plant_ids:
                cursor.execute("""
                    INSERT INTO users_plants (user_id, plant_id) 
                    VALUES (%s, %s) ON CONFLICT DO NOTHING
                """, [user_id, pid])

            
            for aid in area_ids:
                cursor.execute("""INSERT INTO user_area(user_id,area_id)
                               VALUES (%s, %s) ON CONFLICT DO NOTHING""",[user_id,aid])
                
            for dept_id in department_ids:
                cursor.execute("""
                    INSERT INTO user_department (user_id, dept_id) 
                    VALUES (%s, %s)ON CONFLICT DO NOTHING""",[user_id,dept_id])


            if files:
                for file_key, file in files.items():
                    file_metadata = save_file(file, user_id, file_key)
                    if file_metadata:
                        cursor.execute("""
                            UPDATE user_document_mst SET isactive = FALSE
                            WHERE user_id = %s AND name = %s
                        """, [user_id, file_key])
                        cursor.execute("""
                            INSERT INTO user_document_mst 
                            (user_id, name, file_name, file_path, file_size, file_type, uploaded_at, isactive)
                            VALUES (%s, %s, %s, %s, %s, %s, %s, TRUE)
                        """, [
                            user_id, file_key, file_metadata["filename"],
                            file_metadata["filepath"], file_metadata["file_size"],
                            file_metadata["filetype"], datetime.now()
                        ])
            return {"message": "User updated successfully"}, 200

        else:
            
            employee_id = generate_employee_id(cursor)
            if employee_id:
                cursor.execute("""
                    SELECT employee_id FROM users_mst WHERE id=%s
                """,[data["employment_type"]])
                duplicate = cursor.fetchone()

                if duplicate:
                    return  JsonResponse({
                            "status": "error",
                            "message":f"'Employee Id already exist"
                        },status=409)


            cursor.execute("""
                INSERT INTO users_mst (
                    username, gender, isactive, usertype, designation, address,
                    employment_type, email, contact,
                    employee_id, password, dob, blood_group, created_by
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id
            """, [
                data["username"], data["gender"], data["isactive"],
                data["usertype"], data["designation"], data["address"],
                data["employment_type"], data["email"], data["contact"],
                employee_id, password, data["dob"], data["blood_group"], creator_id
            ])
            new_user_id = cursor.fetchone()[0]

            for pid in plant_ids:
                cursor.execute("""
                    INSERT INTO users_plants (user_id, plant_id) 
                    VALUES (%s, %s)
                """, [new_user_id, pid])


            for aid in area_ids:
                cursor.execute("""INSERT INTO user_area(user_id,area_id)
                    VALUES (%s, %s) """,[new_user_id,aid])
                
            for dept_id in department_ids:
                cursor.execute("""
                    INSERT INTO user_department (user_id, dept_id) 
                    VALUES (%s, %s)
                """, [new_user_id, dept_id])

            

            cursor.execute("""
                INSERT INTO user_url_access (user_id, url_id, read, edit)
                SELECT %s, id, (id=10), (id=10) FROM base_url_master
            """, [new_user_id])

            try:
                send_mail(
                    subject="Your account details",
                    message=f"""Hi {data['username']},
                        Your account has been created successfully!

                        Username: {data['username']}
                        Email: {data['email']}
                        Password: {plain_password}
                        Employee ID: {employee_id}

                        Please log in and change your password.""",
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[data["email"]],
                    fail_silently=False
                )
            except Exception as e:
                logger.error(f"Failed to send email to user: {e}")

            if files:
                for file_key, file in files.items():
                    file_metadata = save_file(file, new_user_id, file_key)
                    if file_metadata:
                        cursor.execute("""
                            INSERT INTO user_document_mst 
                            (user_id, name, file_name, file_path, file_size, file_type, uploaded_at, isactive)
                            VALUES (%s, %s, %s, %s, %s, %s, %s, TRUE)
                        """, [
                            new_user_id, file_key, file_metadata["filename"],
                            file_metadata["filepath"], file_metadata["file_size"],
                            file_metadata["filetype"], datetime.now()
                        ])
            return {"message": "User inserted successfully"}, 201




























# from datetime import datetime
# import uuid

# def upsert_user(data, user_id=None, current_user=None, files=None, save_file=None):
#     # Hash password if provided, else use a default password or require it from `data`
#     password = hash_password(data.get("password", "default_password"))

#     with connection.cursor() as cursor:
#         # Check for duplicate email (if updating or inserting)
#         cursor.execute("""SELECT id FROM users_mst WHERE email = %s AND (%s IS NULL OR id != %s)""", [data["email"], user_id, user_id])
#         if cursor.fetchone():
#             return {"error": "Email already exists."}, 400

#         # Check for duplicate employee ID (if updating or inserting)
#         cursor.execute("""SELECT id FROM users_mst WHERE employee_id = %s AND (%s IS NULL OR id != %s)""", [data["employee_id"], user_id, user_id])
#         if cursor.fetchone():
#             return {"error": "Employee ID already exists."}, 400
        
#         # Start a transaction
#         try:
#             if user_id:
#                 # Update existing user
#                 cursor.execute("""
#                     UPDATE users_mst SET
#                         username = %s,
#                         gender = %s,
#                         isactive = %s,
#                         usertype = %s,
#                         designation = %s,
#                         state = %s,
#                         address = %s,
#                         employment_type = %s,
#                         plant_location = %s,
#                         email = %s,
#                         contact = %s,
#                         line = %s,
#                         plant = %s,
#                         password = %s,
#                         department = %s,
#                         dob = %s,
#                         blood_group = %s
#                     WHERE id = %s
#                 """, [
#                     data["username"], data["gender"], data["isactive"], data["usertype"], data["designation"],
#                     data["state"], data["address"], data["employment_type"], data["plant_location"], data["email"],
#                     data["contact"], data["line"], data["plant"], password, data["department"], data["dob"],
#                     data["blood_group"], user_id
#                 ])
#                 message = "User updated successfully"
#             else:
#                 # Insert new user (generate employee ID)
#                 employee_id = generate_employee_id(cursor)
#                 cursor.execute("""
#                     INSERT INTO users_mst (
#                         username, gender, isactive, usertype, designation, state, address,
#                         employment_type, plant_location, email, contact, line,
#                         employee_id, plant, password, department, dob, blood_group
#                     ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
#                     RETURNING id
#                 """, [
#                     data["username"], data["gender"], data["isactive"], data["usertype"], data["designation"],
#                     data["state"], data["address"], data["employment_type"], data["plant_location"], data["email"],
#                     data["contact"], data["line"], employee_id, data["plant"], password, data["department"],
#                     data["dob"], data["blood_group"]
#                 ])
#                 new_user_id = cursor.fetchone()[0]
#                 message = "User inserted successfully"


#             if files:
#                 for file_key, file in files.items():
#                     file_metadata = save_file(file, new_user_id if not user_id else user_id, file_key)
#                     if file_metadata:
#                         cursor.execute("""
#                             INSERT INTO public.user_document_mst (user_id, name, file_name, file_path, file_size, file_type, uploaded_at, isactive)
#                             VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
#                         """, [
#                             new_user_id if not user_id else user_id,
#                             file_key,  # Using the file key (field name) as the name
#                             file_metadata["filename"],
#                             file_metadata["filepath"],
#                             file_metadata["file_size"],
#                             file_metadata["filetype"],
#                             datetime.now(),
#                             True
#                         ])

#             connection.commit()
#             return {"message": message}, 200 if user_id else 201

#         except Exception as e:
#             connection.rollback()  # Rollback in case of any error
#             logger.error(f"Error in upsert_user: {e}", exc_info=True)
#             return {"error": "An error occurred while processing the request."}, 500
