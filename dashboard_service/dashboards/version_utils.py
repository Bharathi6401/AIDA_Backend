from django.db import connection


def get_machine_pdf_versions():
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                mm.id,
                mm.machine_name,
                mm.model_id,
                mm.model_plant,
                mm.model_line,
                mm.status,
                COALESCE(
                    json_agg(
                        json_build_object(
                            'id', fm.id,
                            'file_name', fm.file_name,                                    
                            'uploaded_at', fm.uploaded_at,
                            'version', fm.version
                        )
                        ORDER BY fm.version ASC
                    ) FILTER (WHERE fm.id IS NOT NULL),
                    '[]'
                ) AS pdf_files
            FROM model_master mm
            LEFT JOIN file_manager fm ON fm.asset_id = mm.id
            GROUP BY mm.id, mm.machine_name, mm.model_id, mm.model_plant, mm.model_line, mm.status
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
                "plant": row[3],
                "line": row[4],
                "status": row[5],
                "pdf_files": row[6],
            }
        )
    return result
