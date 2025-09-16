from django.db import connection
import os
from django.conf import settings

def get_machine_pdf_versions():
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                mm.id,
                mm.machine_name,
                mm.model_id,
                mm.model_plant,
                pm.plant_name,
                lm.line_name,
                mm.model_line,
                mm.status,
                mm.area_id,
                am.area_name,
                COALESCE(
                    json_agg(
                        json_build_object(
                            'id', fm.id,
                            'file_name', fm.file_name,                                    
                            'uploaded_at', fm.uploaded_at,
                            'version', fm.version
                        )
                        ORDER BY fm.uploaded_at DESC
                    ) FILTER (WHERE fm.id IS NOT NULL),
                    '[]'
                ) AS pdf_files
            FROM model_master mm
            LEFT JOIN file_manager fm ON fm.asset_id = mm.id
            LEFT JOIN plant_mst pm ON mm.model_plant = pm.plant_id
            LEFT JOIN line_mst lm ON mm.model_line = lm.line_id
            LEFT JOIN area_mst am ON mm.area_id = am.area_id
            GROUP BY mm.id, mm.machine_name, mm.model_id, mm.model_plant, pm.plant_name, mm.model_line, lm.line_name, mm.status,mm.area_id, am.area_name
            ORDER BY mm.machine_name
        """
        )
        rows = cursor.fetchall()

    result = []
    for row in rows:
        result.append(
            {
            "id": row[0],
            "machine_name": row[1],
            "model_id": row[2],
            "plant_id": row[3],
            "plant_name": row[4],
            "line_name": row[5],
            "line_id": row[6],
            "status": row[7],
            "area_id":row[8],
            "area_name":row[9],
            "pdf_files": row[10],
        }
        )
    return result


def get_pdf_file_by_id(pdf_id):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT file_path, file_name, file_type
            FROM file_manager
            WHERE id = %s
            """,
            [pdf_id],
        )
        row = cursor.fetchone()

    if not row:
        return None

    file_path, file_name, file_type = row
    full_path = os.path.join(settings.MEDIA_ROOT, file_path)

    return {
        "file_path": full_path,
        "file_name": file_name,
        "file_type": file_type or "application/octet-stream"
    }