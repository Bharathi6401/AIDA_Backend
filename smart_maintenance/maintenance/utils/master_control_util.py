from django.db import connection
from django.utils import timezone
from django.utils.timezone import now


def upsert_department(department_id, department_name, is_active, created_by):
    updated_at = timezone.now()
    with connection.cursor() as cursor:
        if department_id:
            cursor.execute("SELECT 1 FROM department_mst WHERE department_id=%s", [department_id])
            if cursor.fetchone():
                cursor.execute("""
                    UPDATE department_mst
                    SET department_name=%s, is_active=%s, updated_at=%s
                    WHERE department_id=%s
                """, [department_name, is_active, updated_at, department_id])
                return "updated"
            else:
                return "not_found"
        else:
            created_at = timezone.now()
            cursor.execute("""
                INSERT INTO department_mst (department_name, is_active, created_at, created_by, updated_at)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING department_id
            """, [department_name, is_active, created_at, created_by, updated_at])
            return "inserted"


def upsert_designation(designation_id, designation_name, user_type_id, is_active, created_by):
    updated_at = timezone.now()
    with connection.cursor() as cursor:
        if designation_id:
            cursor.execute("SELECT 1 FROM designation_mst WHERE designation_id=%s", [designation_id])
            if cursor.fetchone():
                cursor.execute("""
                    UPDATE designation_mst
                    SET designation_name=%s, is_active=%s, user_type_id=%s, updated_at=%s
                    WHERE designation_id=%s
                """, [designation_name, is_active, user_type_id, updated_at, designation_id])
                return "updated"
            else:
                return "not_found"
        else:
            created_at = timezone.now()
            cursor.execute("""
                INSERT INTO designation_mst (designation_name, is_active, user_type_id, created_by, created_at, updated_at)
                VALUES (%s, %s, %s, %s, %s, %s)
                RETURNING designation_id
            """, [designation_name, is_active, user_type_id, created_by, created_at, updated_at])
            return "inserted"


def upsert_employment(employment_id, employment_type, is_active, created_by):
    updated_at = timezone.now()
    with connection.cursor() as cursor:
        if employment_id:
            cursor.execute("SELECT 1 FROM employment_mst WHERE employment_id=%s", [employment_id])
            if cursor.fetchone():
                cursor.execute("""
                    UPDATE employment_mst
                    SET employment_type=%s, is_active=%s, updated_at=%s
                    WHERE employment_id=%s
                """, [employment_type, is_active, updated_at, employment_id])
                return "updated"
            else:
                return "not_found"
        else:
            created_at = timezone.now()
            cursor.execute("""
                INSERT INTO employment_mst (employment_type, is_active, created_at, created_by, updated_at)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING employment_id
            """, [employment_type, is_active, created_at, created_by, updated_at])
            return "inserted"


def user_activity_log(user_id,activity):
    with connection.cursor() as cursor:
        cursor.execute("""INSERT INTO user_activity_log(user_id,activity,updated_at)VALUES(%s,%s,%s)""",[user_id,activity,now()])
