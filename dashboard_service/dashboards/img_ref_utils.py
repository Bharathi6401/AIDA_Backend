# img_ref_utils.py

from django.utils import timezone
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


def insert_image_reference(img_id, description, isactive, key):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO image_reference (
                img_id, description, isactive,created_at, key
            ) VALUES (%s, %s, %s, %s,%s)
            """,
            [img_id, description, isactive, timezone.now(),key],
        )
