# machine_shift_util.py
from django.db import connection
from django.utils.timezone import now
from django.http import JsonResponse
import logging

logger = logging.getLogger(__name__)


def dictfetchall(cursor):
    columns = [col[0] for col in cursor.description]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]


# def get_shift_names():
#     with connection.cursor() as cursor:
#         cursor.execute("SELECT id,shift_name FROM shift_mst ORDER BY id")
#         return dictfetchall(cursor)


# def get_machine_user_shift_data():
#     with connection.cursor() as cursor:
#         cursor.execute(
#             """
#             SELECT 
#                 mm.id AS id,
#                 mm.model_id,
#                 mm.machine_name,
#                 sm.id AS shiftid,
#                 sm.shift_name AS shift,
#                 um.id AS userid,
#                 um.username
#             FROM model_master mm
#             LEFT JOIN asset_shift_incharge asa ON asa.asset_master_id = mm.id
#             LEFT JOIN shift_mst sm ON asa.shift_id = sm.id
#             LEFT JOIN users_mst um ON asa.user_master_id = um.id AND um.usertype = 2
#         """
#         )
#         rows = cursor.fetchall()
#         columns = [col[0] for col in cursor.description]
#         return rows, columns

def get_shift_names():
    with connection.cursor() as cursor:
        cursor.execute("SELECT id, shift_name FROM shift_mst ORDER BY id")
        return [{"id": row[0], "shift_name": row[1]} for row in cursor.fetchall()]


def get_machine_user_shift_data_filtered(usertype):
    with connection.cursor() as cursor:
        if usertype in (1,4):  
            cursor.execute("""
                SELECT 
                    mm.id AS id,
                    mm.model_id,
                    mm.machine_name,
                    sm.id AS shiftid,
                    pm.plant_id as plantid,  
                    pm.plant_name AS plantname,     
                    sm.shift_name AS shift,
                    um.id AS userid,
                    um.username
                FROM model_master mm
                LEFT JOIN asset_shift_incharge asa ON asa.asset_master_id = mm.id
                LEFT JOIN shift_mst sm ON asa.shift_id = sm.id
                LEFT JOIN plant_mst pm on pm.plant_id = mm.model_plant                     
                LEFT JOIN users_mst um ON asa.user_master_id = um.id AND um.usertype = 2
            """)
        else:
            cursor.execute("""
                        SELECT line_id 
                        FROM users_lines
                        WHERE user_id = %s
                    """, [usertype])
            rows_user = cursor.fetchall()

            line_ids = [r[0] for r in rows_user if r[0] is not None]

            if not line_ids:
                        return [],[]
            

            if len(line_ids) == 1:
                cursor.execute("""
                    SELECT 
                        mm.id AS id,
                        mm.model_id,
                        mm.machine_name,
                        sm.id AS shiftid,
                        pm.plant_id  as plantid, 
                        pm.plant_name AS plantname,
                        sm.shift_name AS shift,
                        um.id AS userid,
                        um.username
                    FROM model_master mm
                    LEFT JOIN asset_shift_incharge asa ON asa.asset_master_id = mm.id
                    LEFT JOIN shift_mst sm ON asa.shift_id = sm.id
                    LEFT JOIN plant_mst pm on pm.plant_id = mm.model_plant                                
                    LEFT JOIN users_mst um ON asa.user_master_id = um.id AND um.usertype = 2
                    WHERE mm.model_line = %s
                """, [line_ids[0]])
            else:
                placeholders = ",".join(["%s"] * len(line_ids))
                query=f"""
                    SELECT 
                        mm.id AS id,
                        mm.model_id,
                        mm.machine_name,
                        sm.id AS shiftid,
                        pm.plant_id as plantid,
                        pm.plant_name AS plantname, 
                        sm.shift_name AS shift,
                        um.id AS userid,
                        um.username
                    FROM model_master mm
                    LEFT JOIN asset_shift_incharge asa ON asa.asset_master_id = mm.id
                    LEFT JOIN shift_mst sm ON asa.shift_id = sm.id
                    LEFT JOIN plant_mst pm on pm.plant_id = mm.model_plant           
                    LEFT JOIN users_mst um ON asa.user_master_id = um.id AND um.usertype = 2
                    WHERE mm.model_line IN ({placeholders})
                """
                cursor.execute(query,line_ids)
        
        rows = cursor.fetchall()
        columns = [col[0] for col in cursor.description] if cursor.description else []
        logger.info(f"Usertype after conversion: {usertype}")
        logger.info(f"Fetched rows: {rows}")
        logger.info(f"Columns: {columns}")
        return rows, columns
        
  
        

def get_shift_id_by_name(id):
    with connection.cursor() as cursor:
        cursor.execute("SELECT id FROM shift_mst WHERE id = %s", [id])
        result = cursor.fetchone()
        return result[0] if result else None


def get_existing_assignment(machine_id, shift_id):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT id FROM asset_shift_incharge 
            WHERE asset_master_id = %s AND shift_id = %s
            """,
            [machine_id, shift_id],
        )
        result = cursor.fetchone()
        return result[0] if result else None


def update_shift_assignment(assignment_id, user_id):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            UPDATE asset_shift_incharge 
            SET user_master_id = %s 
            WHERE id = %s
            """,
            [user_id, assignment_id],
        )


def insert_shift_assignment(machine_id, shift_id, user_id):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO asset_shift_incharge (asset_master_id, shift_id, user_master_id)
            VALUES (%s, %s, %s)
            """,
            [machine_id, shift_id, user_id],
        )


def log_user_activity(user_id, activity):
    try:

        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO user_activity_log (user_id, activity, updated_at)
                VALUES (%s, %s, %s)
            """,
                [user_id, activity, now()],
            )
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=400)


def is_valid_machine_id(machine_id):
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1 FROM model_master WHERE id = %s", [machine_id])
        return cursor.fetchone() is not None
