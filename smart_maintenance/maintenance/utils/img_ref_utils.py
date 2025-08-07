from django.utils import timezone
from django.utils.timezone import now
from django.db import connection
import json


def insert_image_filemanager(image_info, reference_id):
    print(reference_id, "reference_id")
    with connection.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO img_filemanager (
                image_name, image_file_path, uploaded_at, filetype, isactive, created_at, file_size,reference_id
            ) VALUES (%s, %s, %s, %s, %s, %s, %s,%s)
            """,
            [
                image_info["image_name"],
                image_info["file_path"],
                image_info["uploaded_at"],
                image_info["file_type"],
                True,
                timezone.now(),
                image_info["file_size"],
                reference_id,
            ],
        )
        # return cursor.fetchone()[0]


def insert_image_reference(description, isactive, key, machine_id, dept_id):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO image_reference (
             description, isactive,created_at, key,machine_id,dept_id
            ) VALUES (%s, %s, %s, %s,%s,%s)
            RETURNING id
            """,
            [description, isactive, timezone.now(), key, machine_id, dept_id],
        )
        reference_id = cursor.fetchone()[0]
        print("Inserted reference_id:", reference_id)
        return reference_id


# def deactivate_old_records_with_img(reference_id):
#     with connection.cursor() as cursor:
#         cursor.execute("SELECT img_id FROM image_reference WHERE id = %s", [reference_id])
#         result = cursor.fetchone()
#         if result:
#             old_img_id = result[0]
#             # Deactivate image_reference and img_filemanager
#             cursor.execute("UPDATE image_reference SET isactive = FALSE WHERE id = %s", [reference_id])
#             cursor.execute("UPDATE img_filemanager SET isactive = FALSE WHERE id = %s", [old_img_id])


def update_image_and_reference(
    image_info, description, isactive, key, machine_id, dept_id, reference_id
):
    with connection.cursor() as cursor:
        # Step 1: Deactivate old records
        cursor.execute(
            "SELECT id FROM img_filemanager WHERE reference_id = %s AND isactive = TRUE",
            [reference_id],
        )
        result = cursor.fetchone()
        if result:
            # old_img_id = result[0]
            cursor.execute(
                "UPDATE image_reference SET isactive = FALSE WHERE id = %s",
                [reference_id],
            )
            cursor.execute(
                "UPDATE img_filemanager SET isactive = FALSE WHERE reference_id = %s",
                [reference_id],
            )

        # Step 2: Insert new image_reference (without img_id)
        cursor.execute(
            """
            INSERT INTO image_reference (
                description, isactive, created_at, key, machine_id, dept_id
            ) VALUES (%s, %s, %s, %s, %s, %s)
            RETURNING id
            """,
            [
                description,
                isactive,
                timezone.now(),
                key,
                machine_id,
                dept_id,
            ],
        )
        new_reference_id = cursor.fetchone()[0]

        # Step 3: Insert new img_filemanager record with the new reference_id
        cursor.execute(
            """
            INSERT INTO img_filemanager (
                image_name, image_file_path, uploaded_at, filetype, isactive, created_at, file_size, reference_id
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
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
                new_reference_id,
            ],
        )
        new_img_id = cursor.fetchone()[0]

        print("New image_reference ID:", new_reference_id)
        print("New img_filemanager ID:", new_img_id)
        return new_reference_id, new_img_id


# def update_image_reference(reference_id, img_id, description, isactive, key, machine_id, dept_id):
#     with connection.cursor() as cursor:
#         cursor.execute(
#             """
#             UPDATE image_reference
#             SET img_id = %s,
#                 description = %s,
#                 isactive = %s,
#                 created_at = %s,
#                 key = %s,
#                 machine_id = %s,
#                 dept_id = %s
#             WHERE id = %s
#             """,
#             [
#                 img_id,
#                 description,
#                 isactive,
#                 timezone.now(),
#                 key,
#                 machine_id,
#                 dept_id,
#                 reference_id,
#             ]
#         )


# def deactivate_old_records(image_reference_id):
#     with connection.cursor() as cursor:
#         # 1. Deactivate image_reference record(s)
#         cursor.execute(
#             """
#             UPDATE image_reference
#             SET isactive = FALSE
#             WHERE id = %s
#             """,
#             [image_reference_id]
#         )

#         # 2. Get related img_id(s)
#         cursor.execute(
#             """
#             SELECT img_id FROM image_reference WHERE id = %s
#             """,
#             [image_reference_id]
#         )
#         results = cursor.fetchall()

#         # 3. Deactivate each img_filemanager record
#         for row in results:
#             img_id = row[0]
#             if img_id:
#                 cursor.execute(
#                     """
#                     UPDATE img_filemanager
#                     SET isactive = FALSE
#                     WHERE id = %s
#                     """,
#                     [img_id]
#                 )


def get_all_image_references():
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT 
                ir.id,
                ir.description,
                ir.key,
                jsonb_agg(
                    jsonb_build_object(
                        'id', fm.id,
                        'image_name', fm.image_name,
                        'image_file_path', fm.image_file_path,
                        'uploaded_at', fm.uploaded_at,
                        'filetype', fm.filetype,
                        'file_size', fm.file_size
                    )
                ) AS child
            FROM public.image_reference ir
            LEFT JOIN public.img_filemanager fm 
                ON fm.reference_id = ir.id
            GROUP BY ir.id, ir.description, ir.key
            ORDER BY ir.id
            """
        )
        columns = [col[0] for col in cursor.description]
        rows = cursor.fetchall()

    results = []
    for row in rows:
        row_dict = dict(zip(columns, row))
        if isinstance(row_dict["child"], str):
            row_dict["child"] = json.loads(row_dict["child"])
        results.append(row_dict)

    return results


def group_image_references(flat_data):
    grouped_data = {}

    for item in flat_data:
        machine_id = item["machine_id"]
        key_val = item["key"]
        key_id = item["ref_id"]

        if machine_id not in grouped_data:
            grouped_data[machine_id] = {
                "machine_id": item["machine_id"],
                "model_id": item["model_id"],
                "machine_name": item["machine_name"],
                "dept_id": item["dept_id"],
                "dept_name": item["dept_name"],
                "keys": {},
            }

        if key_val not in grouped_data[machine_id]["keys"]:
            grouped_data[machine_id]["keys"][key_val] = {
                "id": key_id,
                "key": key_val,
                "description": item["description"],
                "files": [],
            }

        grouped_data[machine_id]["keys"][key_val]["files"].append(
            {"id": item["img_id"], "image_name": item["image_name"]}
        )

    for machine in grouped_data.values():
        machine["keys"] = list(machine["keys"].values())

    return list(grouped_data.values())


def log_user_actitvity(user_id, activity):
    with connection.cursor() as cursor:
        cursor.execute(
            """ INSERT INTO user_activity_log(user_id,activity,updated_at) VALUES (%s,%s,%s)""",
            [user_id, activity, now()],
        )
