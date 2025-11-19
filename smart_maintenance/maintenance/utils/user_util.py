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
    cursor.execute(
        """
        SELECT COUNT(employee_id) 
        FROM users_mst
        WHERE employee_id IS NOT NULL
    """
    )
    count = cursor.fetchone()[0] or 0
    new_number = count + 1
    return f"E{new_number:04d}"


def fetch_all_users():
    with connection.cursor() as cursor:
        cursor.execute(
            """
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
        """
        )
        result = dictfetchall(cursor)

        # Convert comma-separated strings to lists
        for user in result:
            user["plant_name"] = (
                user["plant_name"].split(",")
                if user["plant_name"]
                else ["Not Assigned"]
            )
            user["plant_ids"] = (
                [int(x) for x in user["plant_ids"].split(",")]
                if user["plant_ids"]
                else []
            )
            user["line_name"] = (
                user["line_name"].split(",") if user["line_name"] else ["Not Assigned"]
            )
            user["line_ids"] = (
                [int(x) for x in user["line_ids"].split(",")]
                if user["line_ids"]
                else []
            )
            user["area_name"] = (
                user["area_name"].split(",") if user["area_name"] else ["Not Assigned"]
            )
            user["area_ids"] = (
                [int(x) for x in user["area_ids"].split(",")]
                if user["area_ids"]
                else []
            )
            user["department_name"] = (
                user["department_name"].split(",")
                if user["department_name"]
                else ["Not Assigned"]
            )
            user["department_ids"] = (
                [int(x) for x in user["department_ids"].split(",")]
                if user["department_ids"]
                else []
            )

        return result


def upsert_user(data, user_id=None, current_user=None, files=None, save_file=None):
    plain_password = "User@123"
    password = hash_password(plain_password)
    plant_ids = data.get("plant", [])
    area_ids = data.get("area", [])
    department_ids = data.get("department", [])
    creator_id = current_user.get("id")
    creator_name = current_user.get("username", "System")
    
    # Get creator's user type for logging
    creator_user_type = "User"
    with connection.cursor() as cursor:
        cursor.execute("SELECT usertype FROM users_mst WHERE id = %s", [creator_id])
        creator_type_result = cursor.fetchone()
        if creator_type_result:
            if creator_type_result[0] == 1:
                creator_user_type = "Super Admin"
            elif creator_type_result[0] == 2:
                creator_user_type = "Technician"
            elif creator_type_result[0] == 3:
                creator_user_type = "Operator"
            # Add more user types as needed

    try:
        plant_ids = (
            json.loads(data.get("plant", "[]"))
            if isinstance(data.get("plant"), str)
            else data.get("plant", [])
        )
        area_ids = (
            json.loads(data.get("area", "[]"))
            if isinstance(data.get("area"), str)
            else data.get("area", [])
        )
        department_ids = (
            json.loads(data.get("department", "[]"))
            if isinstance(data.get("department"), str)
            else data.get("department", [])
        )

    except json.JSONDecodeError:
        return {
            "error": "Invalid plant or area format. Must be list or valid JSON string like '[1,2]'."
        }, 400

    if not data.get("email"):
        return {"error": "Email ID required."}, 400

    with connection.cursor() as cursor:

        if "employee_id" in data:
            cursor.execute("SELECT employee_id FROM users_mst WHERE id = %s", [user_id])
            current_emp_id = cursor.fetchone()[0]
            if data["employee_id"] != current_emp_id:
                return {"error": "Employee ID cannot be changed once assigned."}, 400

        if user_id:
            # Get old user data and employee ID for logging
            cursor.execute("SELECT username, email, isactive, employee_id FROM users_mst WHERE id = %s", [user_id])
            old_data = cursor.fetchone()
            
            cursor.execute(
                """
                UPDATE users_mst SET
                    username=%s, gender=%s, isactive=%s, usertype=%s, designation=%s,
                    address=%s, employment_type=%s,
                    email=%s, contact=%s, password=%s,dob=%s, blood_group=%s
                WHERE id = %s
            """,
                [
                    data["username"],
                    data["gender"],
                    data["isactive"],
                    data["usertype"],
                    data["designation"],
                    data["address"],
                    data["employment_type"],
                    data["email"],
                    data["contact"],
                    password,
                    data["dob"],
                    data["blood_group"],
                    user_id,
                ],
            )

            cursor.execute("DELETE FROM users_plants WHERE user_id = %s", [user_id])
            cursor.execute("DELETE FROM user_area WHERE user_id = %s", [user_id])
            cursor.execute("DELETE FROM user_department WHERE user_id = %s", [user_id])

            for pid in plant_ids:
                cursor.execute(
                    """
                    INSERT INTO users_plants (user_id, plant_id) 
                    VALUES (%s, %s) ON CONFLICT DO NOTHING
                """,
                    [user_id, pid],
                )

            for aid in area_ids:
                cursor.execute(
                    """INSERT INTO user_area(user_id,area_id)
                               VALUES (%s, %s) ON CONFLICT DO NOTHING""",
                    [user_id, aid],
                )

            for dept_id in department_ids:
                cursor.execute(
                    """
                    INSERT INTO user_department (user_id, dept_id) 
                    VALUES (%s, %s)ON CONFLICT DO NOTHING""",
                    [user_id, dept_id],
                )

            # Log user update with improved messages
            if old_data:
                old_username, old_email, old_status, old_employee_id = old_data
                changes = []
                
                if old_username != data["username"]:
                    changes.append(f"username from '{old_username}' to '{data['username']}'")
                if old_email != data["email"]:
                    changes.append(f"email from '{old_email}' to '{data['email']}'")
                if old_status != data["isactive"]:
                    status = "active" if data["isactive"] else "inactive"
                    changes.append(f"status {status}")
                
                # Get plant names for logging
                if plant_ids:
                    cursor.execute(
                        "SELECT plant_name FROM plant_mst WHERE plant_id IN %s",
                        [tuple(plant_ids)]
                    )
                    plant_names = [row[0] for row in cursor.fetchall()]
                    if plant_names:
                        changes.append(f"assigned to plants: {', '.join(plant_names)}")
                
                # Get area names for logging
                if area_ids:
                    cursor.execute(
                        "SELECT area_name FROM area_mst WHERE area_id IN %s",
                        [tuple(area_ids)]
                    )
                    area_names = [row[0] for row in cursor.fetchall()]
                    if area_names:
                        changes.append(f"assigned to areas: {', '.join(area_names)}")
                
                # Get department names for logging
                if department_ids:
                    cursor.execute(
                        "SELECT department_name FROM department_mst WHERE department_id IN %s",
                        [tuple(department_ids)]
                    )
                    dept_names = [row[0] for row in cursor.fetchall()]
                    if dept_names:
                        changes.append(f"assigned to departments: {', '.join(dept_names)}")
                
                if changes:
                    log_msg = f"{creator_name}({creator_user_type}) updated user '{old_username}' (EMP: {old_employee_id}): " + "; ".join(changes)
                else:
                    log_msg = f"{creator_name}({creator_user_type}) updated user '{old_username}' (EMP: {old_employee_id}) (no field changes)"
                    
                cursor.execute(
                    """INSERT INTO user_activity_log (user_id, activity, updated_at) VALUES (%s, %s, %s)""",
                    [creator_id, log_msg, datetime.now()]
                )

            if files:
                for file_key, file in files.items():
                    file_metadata = save_file(file, user_id, file_key)
                    if file_metadata:
                        cursor.execute(
                            """
                            UPDATE user_document_mst SET isactive = FALSE
                            WHERE user_id = %s AND name = %s
                        """,
                            [user_id, file_key],
                        )
                        cursor.execute(
                            """
                            INSERT INTO user_document_mst 
                            (user_id, name, file_name, file_path, file_size, file_type, uploaded_at, isactive)
                            VALUES (%s, %s, %s, %s, %s, %s, %s, TRUE)
                        """,
                            [
                                user_id,
                                file_key,
                                file_metadata["filename"],
                                file_metadata["filepath"],
                                file_metadata["file_size"],
                                file_metadata["filetype"],
                                datetime.now(),
                            ],
                        )
                        # Log document upload with improved messages
                        doc_type = "medical certificate" if file_key == "medical_certificate" else "document"
                        log_msg = f"{creator_name}({creator_user_type}) uploaded {doc_type} for user '{data['username']}' (EMP: {old_employee_id})"
                        cursor.execute(
                            """INSERT INTO user_activity_log (user_id, activity, updated_at) VALUES (%s, %s, %s)""",
                            [creator_id, log_msg, datetime.now()]
                        )
            return {"message": "User updated successfully"}, 200

        else:
            # User creation logic
            employee_id = generate_employee_id(cursor)

            if user_id:
                cursor.execute(
                    """
                    SELECT id FROM users_mst
                    WHERE email = %s AND id != %s
                """,
                    [data["email"], user_id],
                )
            else:
                cursor.execute(
                    """
                    SELECT id FROM users_mst
                    WHERE email = %s
                """,
                    [data["email"]],
                )

            if cursor.fetchone():
                return {"error": "Email already exists."}, 400

            cursor.execute(
                """
                INSERT INTO users_mst (
                    username, gender, isactive, usertype, designation, address,
                    employment_type, email, contact,
                    employee_id, password, dob, blood_group, created_by
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id
            """,
                [
                    data["username"],
                    data["gender"],
                    data["isactive"],
                    data["usertype"],
                    data["designation"],
                    data["address"],
                    data["employment_type"],
                    data["email"],
                    data["contact"],
                    employee_id,
                    password,
                    data["dob"],
                    data["blood_group"],
                    creator_id,
                ],
            )
            new_user_id = cursor.fetchone()[0]

            # Get names for logging assignments
            plant_names = []
            if plant_ids:
                cursor.execute(
                    "SELECT plant_name FROM plant_mst WHERE plant_id IN %s",
                    [tuple(plant_ids)]
                )
                plant_names = [row[0] for row in cursor.fetchall()]

            area_names = []
            if area_ids:
                cursor.execute(
                    "SELECT area_name FROM area_mst WHERE area_id IN %s",
                    [tuple(area_ids)]
                )
                area_names = [row[0] for row in cursor.fetchall()]

            dept_names = []
            if department_ids:
                cursor.execute(
                    "SELECT department_name FROM department_mst WHERE department_id IN %s",
                    [tuple(department_ids)]
                )
                dept_names = [row[0] for row in cursor.fetchall()]

            # Build creation log message with names
            assignment_parts = []
            if plant_names:
                assignment_parts.append(f"plants: {', '.join(plant_names)}")
            if area_names:
                assignment_parts.append(f"areas: {', '.join(area_names)}")
            if dept_names:
                assignment_parts.append(f"departments: {', '.join(dept_names)}")
            
            assignment_text = f" with {'; '.join(assignment_parts)}" if assignment_parts else ""
            
            # Log user creation with improved message
            status = "active" if data["isactive"] else "inactive"
            log_msg = f"{creator_name}({creator_user_type}) created new {status} user '{data['username']}' (EMP: {employee_id}){assignment_text}"
            cursor.execute(
                """INSERT INTO user_activity_log (user_id, activity, updated_at) VALUES (%s, %s, %s)""",
                [creator_id, log_msg, datetime.now()]
            )

            for pid in plant_ids:
                cursor.execute(
                    """
                    INSERT INTO users_plants (user_id, plant_id) 
                    VALUES (%s, %s)
                """,
                    [new_user_id, pid],
                )

            for aid in area_ids:
                cursor.execute(
                    """INSERT INTO user_area(user_id,area_id)
                    VALUES (%s, %s) """,
                    [new_user_id, aid],
                )

            for dept_id in department_ids:
                cursor.execute(
                    """
                    INSERT INTO user_department (user_id, dept_id) 
                    VALUES (%s, %s)
                """,
                    [new_user_id, dept_id],
                )

            cursor.execute(
                """
            INSERT INTO user_url_access (user_id, url_id, read, edit)
            VALUES (%s, 10, TRUE, TRUE)
            ON CONFLICT (user_id, url_id) DO NOTHING
        """,
                [new_user_id],
            )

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
                    fail_silently=False,
                )
                # Log email sent
                log_msg = f"{creator_name}({creator_user_type}) sent welcome email to new user '{data['username']}' (EMP: {employee_id})"
                cursor.execute(
                    """INSERT INTO user_activity_log (user_id, activity, updated_at) VALUES (%s, %s, %s)""",
                    [creator_id, log_msg, datetime.now()]
                )
            except Exception as e:
                logger.error(f"Failed to send email to user: {e}")

            if files:
                for file_key, file in files.items():
                    file_metadata = save_file(file, new_user_id, file_key)
                    if file_metadata:
                        cursor.execute(
                            """
                            INSERT INTO user_document_mst 
                            (user_id, name, file_name, file_path, file_size, file_type, uploaded_at, isactive)
                            VALUES (%s, %s, %s, %s, %s, %s, %s, TRUE)
                        """,
                            [
                                new_user_id,
                                file_key,
                                file_metadata["filename"],
                                file_metadata["filepath"],
                                file_metadata["file_size"],
                                file_metadata["filetype"],
                                datetime.now(),
                            ],
                        )
                        # Log document upload with improved messages
                        doc_type = "medical certificate" if file_key == "medical_certificate" else "document"
                        log_msg = f"{creator_name}({creator_user_type}) uploaded {doc_type} for user '{data['username']}' (EMP: {employee_id})"
                        cursor.execute(
                            """INSERT INTO user_activity_log (user_id, activity, updated_at) VALUES (%s, %s, %s)""",
                            [creator_id, log_msg, datetime.now()]
                        )
            return {"message": "User inserted successfully"}, 201
        
        
    a