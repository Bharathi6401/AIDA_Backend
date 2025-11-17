from django.db import connection

from datetime import date, datetime
from decimal import Decimal

# def get_model_master_data():
#     with connection.cursor() as cursor:
#         cursor.execute("""
#             SELECT 
#                 mm.*, 
#                 li.line_name,
#                 pm.plant_name,
#                 am.area_name,
#                 fm.file_name AS pdf_file_name,
#                 fm.file_path AS pdf_file_path
#             FROM model_master mm
#             LEFT JOIN file_manager fm ON mm.id = fm.asset_id
#             LEFT JOIN line_mst li 
#                 ON mm.model_line=li.line_id 
#             LEFT JOIN area_mst am ON mm.area_id=am.area_id
#             LEFT JOIN plant_mst pm 
#                 ON mm.model_plant = pm.plant_id
#             WHERE fm.isactive = TRUE
#             ORDER BY mm.updated_at DESC
#         """)
#         columns = [col[0] for col in cursor.description]
#         rows = cursor.fetchall()
#     return [dict(zip(columns, row)) for row in rows]


# def get_file_by_asset_id(asset_id):
#     with connection.cursor() as cursor:
#         cursor.execute("""
#             SELECT file_path, file_name, file_type
#             FROM file_manager
#             WHERE asset_id = %s AND isactive = TRUE
#         """, [asset_id])
#         return cursor.fetchone()


# def update_model_master(data, id, logger_user="System", logger_user_id=None):
#     with connection.cursor() as cursor:

#         cursor.execute("SELECT * FROM model_master WHERE id = %s", [id])
#         current_row = cursor.fetchone()
#         columns = [col[0] for col in cursor.description]
#         current_data = dict(zip(columns, current_row))

#         cursor.execute("""
#             UPDATE model_master SET
#                 oem = %s, oem_contact = %s,
#                 amc_start_date = %s, amc_end_date = %s, renewal_date = %s,
#                 oem_visit_date = %s, warranty_renewal_date = %s,
#                 model_plant = %s, model_line = %s,
#                 location = %s, status = %s, department=%s, area_id=%s
#             WHERE id = %s
#         """, [
#             data["oem"],
#             data["oem_contact"],
#             data["amc_start_date"],
#             data["amc_end_date"],
#             data["renewal_date"],
#             data["oem_visit_date"],
#             data["warranty_renewal_date"],
#             data["model_plant"],
#             data["model_line"],
#             data["location"],
#             data["status"],
#             data["department"],
#             data["area_id"],
#             id,
#         ])

#         changes = []
#         for field in data:
#             old = str(current_data.get(field))
#             new = str(data[field])
#             if old != new:
#                 changes.append(f'{field} from "{old}" to "{new}"')

#         activity = (
#             f'Model {data["machine_name"]} updated by {logger_user}: '
#             + ("; ".join(changes) if changes else "No changes detected")
#         )

#         cursor.execute("""
#             INSERT INTO user_activity_log (user_id, activity, updated_at)
#             VALUES (%s, %s, NOW())
#         """, [logger_user_id, activity])


# def insert_model_master(data, logger_user="System", logger_user_id=None):
#     with connection.cursor() as cursor:
#         cursor.execute("""
#             INSERT INTO model_master (
#                 model_id, machine_name, oem, oem_contact,
#                 amc_start_date, amc_end_date, renewal_date,
#                 oem_visit_date, warranty_renewal_date,
#                 model_plant, model_line,
#                 location, status, department,area_id
#             ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
#             RETURNING id
#         """, [
#             data["model_id"],
#             data["machine_name"],
#             data["oem"],
#             data["oem_contact"],
#             data["amc_start_date"],
#             data["amc_end_date"],
#             data["renewal_date"],
#             data["oem_visit_date"],
#             data["warranty_renewal_date"],
#             data["model_plant"],
#             data["model_line"],
#             data["location"],
#             data["status"],
#             data["department"],
#             data["area_id"],
#         ])
#         inserted_id = cursor.fetchone()[0]

        
#         activity = f'Model {data["machine_name"]} created by {logger_user}'
#         cursor.execute("""
#             INSERT INTO user_activity_log (user_id, activity, updated_at)
#             VALUES (%s, %s, NOW())
#         """, [logger_user_id, activity])

#         return inserted_id


# def deactivate_old_files(asset_id):
#     with connection.cursor() as cursor:
#         cursor.execute("UPDATE file_manager SET isactive = FALSE WHERE asset_id = %s", [asset_id])


# def get_max_version_for_asset(asset_id):
#     with connection.cursor() as cursor:
#         cursor.execute("SELECT COALESCE(MAX(version), 0) FROM file_manager WHERE asset_id = %s", [asset_id])
#         return cursor.fetchone()[0]


# def insert_file_record(asset_id, file_info, version):
#     with connection.cursor() as cursor:
#         cursor.execute("""
#             INSERT INTO file_manager (asset_id, file_name, file_type, file_path, file_size, version)
#             VALUES (%s, %s, %s, %s, %s, %s)
#         """, [
#             asset_id,
#             file_info["filename"],
#             file_info["filetype"],
#             file_info["filepath"],
#             file_info["file_size"],
#             version,
#         ])


# def get_model_master_data():
#     with connection.cursor() as cursor:
#         cursor.execute("""
#             SELECT 
#                 mm.*, 
#                 li.line_name,
#                 pm.plant_name,
#                 am.area_name,
#                 ac.name AS asset_category,
#                 fm.file_name AS pdf_file_name,
#                 fm.file_path AS pdf_file_path
#             FROM model_master mm
#             LEFT JOIN file_manager fm ON mm.id = fm.asset_id
#             LEFT JOIN line_mst li 
#                 ON mm.model_line=li.line_id 
#             LEFT JOIN area_mst am ON mm.area_id=am.area_id
#             LEFT JOIN asset_category ac ON mm.asset_category_id =  ac.id
#             LEFT JOIN plant_mst pm 
#                 ON mm.model_plant = pm.plant_id
#             WHERE fm.isactive = TRUE
#             ORDER BY mm.updated_at DESC
#         """)
#         columns = [col[0] for col in cursor.description]
#         rows = cursor.fetchall()
#     return [dict(zip(columns, row)) for row in rows]


def get_department_name(asset_id):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT TRIM(LOWER(dm.department_name))
            FROM model_master mm
            JOIN department_mst dm ON mm.department = dm.department_id
            WHERE mm.id = %s
        """, [asset_id])
        result = cursor.fetchone()
        print(result,'result---2')
        return result[0] if result else None




def get_model_master_data():
    def json_serializer(obj):
        if isinstance(obj, (datetime, date)):
            return obj.isoformat()
        if isinstance(obj, Decimal):
            return float(obj)  
        raise TypeError(f"Object of type {type(obj)} is not JSON serializable")

    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT 
                mm.*, 
                li.line_name,
                pm.plant_name,
                am.area_name,
                ac.name AS asset_category,
                fm.file_name AS pdf_file_name,
                fm.file_path AS pdf_file_path
            FROM model_master mm
            LEFT JOIN file_manager fm 
                ON mm.id = fm.asset_id AND fm.isactive = TRUE
            LEFT JOIN line_mst li 
                ON mm.model_line = li.line_id 
            LEFT JOIN area_mst am 
                ON mm.area_id = am.area_id
            LEFT JOIN asset_category ac 
                ON mm.asset_category_id = ac.id
            LEFT JOIN plant_mst pm 
                ON mm.model_plant = pm.plant_id
            ORDER BY mm.updated_at DESC
        """)
        columns = [col[0] for col in cursor.description]
        rows = cursor.fetchall()
    result = []
    for row in rows:
        row_dict = {}
        for i, col_name in enumerate(columns):
            value = row[i]
            
            if isinstance(value, (datetime, date)):
                row_dict[col_name] = value.isoformat()
            elif isinstance(value, Decimal):
                row_dict[col_name] = float(value) 
            else:
                row_dict[col_name] = value 
        result.append(row_dict)

    return result


def get_file_by_asset_id(asset_id):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT file_path, file_name, file_type
            FROM file_manager
            WHERE asset_id = %s AND isactive = TRUE
        """, [asset_id])
        return cursor.fetchone()


def update_model_master(data, id, logger_user="System", logger_user_id=None):
    with connection.cursor() as cursor:

        cursor.execute("SELECT * FROM model_master WHERE id = %s", [id])
        current_row = cursor.fetchone()
        columns = [col[0] for col in cursor.description]
        current_data = dict(zip(columns, current_row))

        cursor.execute("""
            UPDATE model_master SET
                oem = %s, oem_contact = %s,
                amc_start_date = %s, amc_end_date = %s, renewal_date = %s,
                oem_visit_date = %s, warranty_renewal_date = %s,
                model_plant = %s, model_line = %s,
                status = %s, department=%s, area_id=%s, asset_category_id = %s
            WHERE id = %s
        """, [
            data["oem"],
            data["oem_contact"],
            data["amc_start_date"],
            data["amc_end_date"],
            data["renewal_date"],
            data["oem_visit_date"],
            data["warranty_renewal_date"],
            data["model_plant"],
            data["model_line"],
            data["status"],
            data["department"],
            data["area_id"],
            data["asset_category_id"],
            id,
        ])

        changes = []
        for field in data:
            old = str(current_data.get(field))
            new = str(data[field])
            if old != new:
                changes.append(f'{field} from "{old}" to "{new}"')

        activity = (
            f'Model {data["machine_name"]} updated by {logger_user}: '
            + ("; ".join(changes) if changes else "No changes detected")
        )

        cursor.execute("""
            INSERT INTO user_activity_log (user_id, activity, updated_at)
            VALUES (%s, %s, NOW())
        """, [logger_user_id, activity])


def insert_model_master(data, logger_user="System", logger_user_id=None):
    with connection.cursor() as cursor:
        cursor.execute("""
            INSERT INTO model_master (
                model_id, machine_name, oem, oem_contact,
                amc_start_date, amc_end_date, renewal_date,
                oem_visit_date, warranty_renewal_date,
                model_plant, model_line,
                status, department, area_id,asset_category_id, created_by
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING id
        """, [
            data["model_id"],
            data["machine_name"],
            data["oem"],
            data["oem_contact"],
            data["amc_start_date"],
            data["amc_end_date"],
            data["renewal_date"],
            data["oem_visit_date"],
            data["warranty_renewal_date"],
            data["model_plant"],
            data["model_line"],
            data["status"],
            data["department"],
            data["area_id"],
            data["asset_category_id"],
            logger_user_id,   # <<---- NEW
        ])
        inserted_id = cursor.fetchone()[0]

        activity = f'Model {data["machine_name"]} created by {logger_user}'
        cursor.execute("""
            INSERT INTO user_activity_log (user_id, activity, updated_at)
            VALUES (%s, %s, NOW())
        """, [logger_user_id, activity])

        return inserted_id



def deactivate_old_files(asset_id):
    with connection.cursor() as cursor:
        cursor.execute("UPDATE file_manager SET isactive = FALSE WHERE asset_id = %s", [asset_id])


def get_max_version_for_asset(asset_id):
    with connection.cursor() as cursor:
        cursor.execute("SELECT COALESCE(MAX(version), 0) FROM file_manager WHERE asset_id = %s", [asset_id])
        return cursor.fetchone()[0]



def insert_file_record(asset_id, file_info, version):
    department_name = get_department_name(asset_id)
    print(department_name, 'department_name-------')
    extraction_status = 0 if department_name == "maintenance" else 1

    # Update old version's extraction_status to 1 if it was 0
    with connection.cursor() as cursor:
        # First, update the previous version's extraction_status
        cursor.execute("""
            UPDATE file_manager 
            SET extraction_status = 1 
            WHERE asset_id = %s 
            AND version < %s 
            AND extraction_status = 0
        """, [asset_id, version])
        
        # Then insert the new file record
        cursor.execute("""
            INSERT INTO file_manager (asset_id, file_name, file_type, file_path, file_size, version, extraction_status)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, [
            asset_id,
            file_info["filename"],
            file_info["filetype"],
            file_info["filepath"],
            file_info["file_size"],
            version,
            extraction_status,
        ])

