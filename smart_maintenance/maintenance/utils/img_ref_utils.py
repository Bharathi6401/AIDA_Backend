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


def update_image_and_reference(image_infos, description, reference_id):
    with connection.cursor() as cursor:
        # Step 1: Deactivate old records
        cursor.execute(
            "SELECT id FROM img_filemanager WHERE reference_id = %s AND isactive = TRUE",
            [reference_id],
        )
        result = cursor.fetchone()
        if result:
            cursor.execute(
                "UPDATE img_filemanager SET isactive = FALSE WHERE reference_id = %s",
                [reference_id],
            )
            print("Deactivated old img_filemanager records")

        # Step 2: Update existing image_reference (do NOT insert)
        cursor.execute(
            "UPDATE image_reference SET description = %s WHERE id = %s",
            [description, reference_id],
        )

        # Step 3: Insert new img_filemanager rows linked to the same reference_id
        new_img_ids = []  # <-- fix here
        for image_info in image_infos:
            cursor.execute(
                """
                INSERT INTO img_filemanager (
                    image_name, image_file_path, uploaded_at, filetype,
                    isactive, created_at, file_size, reference_id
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
                    reference_id,
                ],
            )
            new_img_id = cursor.fetchone()[0]
            new_img_ids.append(new_img_id)

        print("Updated image_reference ID:", reference_id)
        print("New img_filemanager IDs:", new_img_ids)
        return reference_id, new_img_ids


# def get_all_image_references():
#     with connection.cursor() as cursor:
#         cursor.execute(
#             """
#             SELECT 
#                 mm.id,
#                 mm.model_id,
#                 mm.machine_name,
#                 pm.plant_name,
#                 lm.line_name,
#                 lm.line_id,
#                 pm.plant_id,
#                 COALESCE(
#                     jsonb_agg(
#                         DISTINCT jsonb_build_object(
#                             'id', ir.id,
#                             'description', ir.description,
#                             'key', ir.key,
#                             'created_at', ir.created_at,
#                             'files', (
#                                 SELECT jsonb_agg(
#                                     jsonb_build_object(
#                                         'id', fm.id,
#                                         'image_name', fm.image_name,
#                                         'image_file_path', fm.image_file_path,
#                                         'uploaded_at', fm.uploaded_at,
#                                         'filetype', fm.filetype,
#                                         'file_size', fm.file_size
#                                     )
#                                 )
#                                 FROM public.img_filemanager fm
#                                 WHERE fm.reference_id = ir.id AND fm.isactive = TRUE
#                             )
#                         )
#                     ) FILTER (WHERE ir.id IS NOT NULL),
#                     '[]'
#                 ) AS image_references
#             FROM public.model_master mm
#             INNER JOIN public.plant_mst pm ON pm.plant_id = mm.model_plant
#             INNER JOIN public.line_mst lm ON lm.line_id = mm.model_line
#             LEFT JOIN public.image_reference ir ON ir.machine_id = mm.id
#             GROUP BY 
#                 mm.id, mm.model_id, mm.machine_name,
#                 pm.plant_name, lm.line_name, lm.line_id, pm.plant_id, ir.created_at
#             ORDER BY ir.created_at DESC
#             """
#         )
#         columns = [col[0] for col in cursor.description]
#         rows = cursor.fetchall()

#     results = []
#     for row in rows:
#         row_dict = dict(zip(columns, row))

#         if isinstance(row_dict.get("image_references"), str):
#             try:
#                 row_dict["image_references"] = json.loads(row_dict["image_references"])
#             except json.JSONDecodeError:
#                 row_dict["image_references"] = []

#         results.append(row_dict)

#     return results


# def get_all_image_references():
#     with connection.cursor() as cursor:
#         cursor.execute(
#             """
#                         SELECT 
#                 mm.id,
#                 mm.model_id,
#                 mm.machine_name,
#                 pm.plant_name,
#                 lm.line_name,
#                 lm.line_id,
#                 pm.plant_id,
#                 COALESCE(
#                     jsonb_agg(
#                         jsonb_build_object(
#                             'id', ir.id,
#                             'description', ir.description,
#                             'key', ir.key,
#                             'created_at', ir.created_at,
#                             'files', (
#                                 SELECT jsonb_agg(
#                                     jsonb_build_object(
#                                         'id', fm.id,
#                                         'image_name', fm.image_name,
#                                         'image_file_path', fm.image_file_path,
#                                         'uploaded_at', fm.uploaded_at,
#                                         'filetype', fm.filetype,
#                                         'file_size', fm.file_size
#                                     )
#                                 )
#                                 FROM public.img_filemanager fm
#                                 WHERE fm.reference_id = ir.id AND fm.isactive = TRUE
#                             )
#                         )
#                         ORDER BY ir.created_at DESC  -- Now this will work without DISTINCT
#                     ) FILTER (WHERE ir.id IS NOT NULL),
#                     '[]'
#                 ) AS image_references
#             FROM public.model_master mm
#             INNER JOIN public.plant_mst pm ON pm.plant_id = mm.model_plant
#             INNER JOIN public.line_mst lm ON lm.line_id = mm.model_line
#             LEFT JOIN public.image_reference ir ON ir.machine_id = mm.id
#             GROUP BY 
#                 mm.id, mm.model_id, mm.machine_name,
#                 pm.plant_name, lm.line_name, lm.line_id, pm.plant_id
#             ORDER BY MAX(ir.created_at) DESC NULLS LAST
#             """
#         )
#         columns = [col[0] for col in cursor.description]
#         rows = cursor.fetchall()

#     results = []
#     for row in rows:
#         row_dict = dict(zip(columns, row))

#         if isinstance(row_dict.get("image_references"), str):
#             try:
#                 row_dict["image_references"] = json.loads(row_dict["image_references"])
#             except json.JSONDecodeError:
#                 row_dict["image_references"] = []

#         results.append(row_dict)

#     return results

def get_all_image_references():
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT 
                mm.id,
                mm.model_id,
                mm.machine_name,
                pm.plant_name,
                lm.line_name,
                lm.line_id,
                pm.plant_id,
                COALESCE(
                    jsonb_agg(
                        DISTINCT jsonb_build_object(
                            'id', ir.id,
                            'description', ir.description,
                            'key', ir.key,
                            'created_at', ir.created_at,
                            'files', (
                                SELECT jsonb_agg(
                                    jsonb_build_object(
                                        'id', fm.id,
                                        'image_name', fm.image_name,
                                        'image_file_path', fm.image_file_path,
                                        'uploaded_at', fm.uploaded_at,
                                        'filetype', fm.filetype,
                                        'file_size', fm.file_size
                                    )
                                )
                                FROM public.img_filemanager fm
                                WHERE fm.reference_id = ir.id AND fm.isactive = TRUE
                            )
                        )
                    ) FILTER (WHERE ir.id IS NOT NULL),
                    '[]'
                ) AS image_references
            FROM public.model_master mm
            INNER JOIN public.plant_mst pm ON pm.plant_id = mm.model_plant
            INNER JOIN public.line_mst lm ON lm.line_id = mm.model_line
            LEFT JOIN public.image_reference ir ON ir.machine_id = mm.id
            GROUP BY 
                mm.id, mm.model_id, mm.machine_name,
                pm.plant_name, lm.line_name, lm.line_id, pm.plant_id
            ORDER BY MAX(ir.created_at) DESC NULLS LAST, mm.id DESC
            """
        )
        columns = [col[0] for col in cursor.description]
        rows = cursor.fetchall()

    results = []
    for row in rows:
        row_dict = dict(zip(columns, row))

        if row_dict.get("image_references"):
            try:
                # Ensure it's a list
                if isinstance(row_dict["image_references"], str):
                    image_refs = json.loads(row_dict["image_references"])
                else:
                    image_refs = row_dict["image_references"]

                image_refs.sort(
                    key=lambda x: (
                        x.get('created_at') if x.get('created_at') is not None 
                        else '0001-01-01T00:00:00+00:00'
                    ), 
                    reverse=True
                )
                row_dict["image_references"] = image_refs
            except (json.JSONDecodeError, KeyError, AttributeError, TypeError) as e:
                print(f"Error sorting image references: {e}")
                row_dict["image_references"] = []

        results.append(row_dict)

    return results

def get_machineWise_img_ref(machine_id):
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
                ) AS files
            FROM public.image_reference ir
            LEFT JOIN public.img_filemanager fm 
                ON fm.reference_id = ir.id
            WHERE ir.machine_id = %s AND fm.isactive = TRUE
            GROUP BY ir.id, ir.description, ir.key
            ORDER BY ir.id 
            """,
            [machine_id],
        )
        columns = [col[0] for col in cursor.description]
        rows = cursor.fetchall()

    results = []
    for row in rows:
        row_dict = dict(zip(columns, row))

        if isinstance(row_dict.get("files"), str):
            try:
                row_dict["files"] = json.loads(row_dict["files"])
            except json.JSONDecodeError:
                row_dict["files"] = []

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
