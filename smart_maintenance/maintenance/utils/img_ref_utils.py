
from django.utils import timezone
from django.utils.timezone import now
from django.db import connection



def insert_image_filemanager(image_info):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO img_filemanager (
                image_name, image_file_path, uploaded_at, filetype, isactive, created_at, file_size
            ) VALUES (%s, %s, %s, %s, %s, %s, %s)
            RETURNING id
            """,
            [
                image_info["image_name"],
                image_info["file_path"],
                image_info["uploaded_at"],
                image_info["file_type"],
                True,
                timezone.now(),
                image_info["file_size"],
            ],
        )
        return cursor.fetchone()[0]


def insert_image_reference(img_id, description, isactive, key,machine_id,dept_id):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO image_reference (
                img_id, description, isactive,created_at, key,machine_id,dept_id
            ) VALUES (%s, %s, %s, %s,%s,%s,%s)
            """,
            [img_id, description, isactive, timezone.now(),key,machine_id,dept_id],
        )




def get_all_image_references():
    from django.db import connection

    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT 
                mm.id AS machine_id,
                mm.model_id,
                mm.machine_name,
                dm.department_id AS dept_id,
                dm.department_name AS dept_name,
                ir.id AS ref_id,
                ir.img_id,
                fm.image_name,
                ir.description,
                ir.key
            FROM image_reference ir
            INNER JOIN img_filemanager fm ON ir.img_id = fm.id
            INNER JOIN model_master mm ON ir.machine_id = mm.id
            INNER JOIN department_mst dm ON ir.dept_id = dm.department_id
            ORDER BY mm.model_id, dm.department_id, ir.id
        """)
        columns = [col[0] for col in cursor.description]
        rows = cursor.fetchall()

    return [dict(zip(columns, row)) for row in rows]


def group_image_references(flat_data):
    grouped_data = {}
    for item in flat_data:
        key = (item['machine_id'], item['dept_id'])

        if key not in grouped_data:
            grouped_data[key] = {
                "machine_id": item["machine_id"],
                "model_id": item["model_id"],
                "machine_name": item["machine_name"],
                "dept_id": item["dept_id"],
                "dept_name": item["dept_name"],
                "files": []
            }

        grouped_data[key]["files"].append({
            "id": item["ref_id"],
            "img_id": item["img_id"],
            "image_name": item["image_name"],
            "description": item["description"],
            "key": item["key"]
        })

    return list(grouped_data.values())

def log_user_actitvity(user_id,activity):
    with connection.cursor() as cursor:
        cursor.execute(""" INSERT INTO user_activity_log(user_id,activity,updated_at) VALUES (%s,%s,%s)""",[user_id,activity,now()])