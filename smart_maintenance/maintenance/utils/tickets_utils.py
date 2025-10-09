from django.db import connection
from django.utils import timezone
from django.utils.timezone import now



def get_asset_master_id(machine_id):
    with connection.cursor() as cursor:
        cursor.execute("SELECT id FROM model_master WHERE id = %s", [machine_id])
        return cursor.fetchone()


def get_active_shift(current_time):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT id FROM shift_mst
            WHERE (
                (start_time < end_time AND %s BETWEEN start_time AND end_time)
                OR  
                (start_time > end_time AND (%s >= start_time OR %s <= end_time))
            )
            """,
            [current_time, current_time, current_time],
        )
        return cursor.fetchone()


def get_shift_incharge(shift_id, asset_master_id):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT user_master_id FROM asset_shift_incharge 
            WHERE shift_id = %s AND asset_master_id = %s
            """,
            [shift_id, asset_master_id],
        )
        return cursor.fetchone()



def insert_task(asset_master_id, assigned_to,description, current_date,created_by, maintenance_type=1,priority=None):
    assigned_at = timezone.now().isoformat()
    with connection.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO task_board 
            (asset_master_id, assigned_to, assigned_at, description, is_active, is_scheduled, date, status, maintanence_type, priority,created_by)
            VALUES (%s, %s, %s,%s, TRUE, FALSE, %s, 0, %s, %s,%s)
            RETURNING task_id
            """,
            [asset_master_id, assigned_to, assigned_at, description, current_date, maintenance_type, priority,created_by],
        )
        row = cursor.fetchone()
        if row:
            return row[0]
        else:
            raise Exception("Failed to insert task or no task_id returned")




def get_task_details(task_id):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT 
                tb.task_id,
                mm.id AS asset_master_id,
                u.username AS assigned_to,
                u.id AS assigned_to_id,
                tb.assigned_at,
                tb.description,
                tb.is_active,
                tb.is_scheduled,
                mt.service_name AS maintanence_type,
                mt.service_id AS maintanence_id,  
                mm.machine_name,
                tb.date,
                tb.status,
                tb.priority
            FROM task_board tb
            INNER JOIN maintanence_type_mst mt ON tb.maintanence_type = mt.service_id
            INNER JOIN users_mst u ON tb.assigned_to = u.id
            INNER JOIN model_master mm ON tb.asset_master_id = mm.id
            WHERE tb.task_id = %s
            """,
            [task_id],
        )
        return cursor.fetchone()




def get_user_email_from_task(task_id):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT u.email
            FROM task_board t
            JOIN users_mst u ON t.assigned_to = u.username
            WHERE t.task_id = %s
        """, [task_id])
        return cursor.fetchone()



def get_user_email(user_id):
    with connection.cursor() as cursor:
        cursor.execute("SELECT email FROM users_mst WHERE id = %s", [user_id])
        return cursor.fetchone()


def get_task_status(task_id):
    with connection.cursor() as cursor:
        cursor.execute("SELECT status FROM task_board WHERE task_id = %s", [task_id])
        return cursor.fetchone()


def update_task_status(task_id, new_status):
    with connection.cursor() as cursor:
        if new_status == 1:
            cursor.execute("""
                UPDATE task_board 
                SET status = %s, started_at = %s 
                WHERE task_id = %s
            """, [new_status, now(), task_id])
        elif new_status == 2:
            cursor.execute("""
                UPDATE task_board 
                SET status = %s, approved_at = %s 
                WHERE task_id = %s
            """, [new_status, now(), task_id])
        elif new_status ==3:
            cursor.execute("""
                UPDATE task_board 
                SET status = %s, completed_at = %s 
                WHERE task_id = %s
            """, [new_status, now(), task_id])
        elif new_status == 4:
            cursor.execute("""
                UPDATE task_board 
                SET status = %s, approved_at = %s 
                WHERE task_id = %s
            """, [new_status, now(), task_id])
        else:
            cursor.execute("""
                UPDATE task_board 
                SET status = %s 
                WHERE task_id = %s
            """, [new_status, task_id])

def update_task(task_id,new_status):
    with connection.cursor() as cursor:
        if new_status==0:
            cursor.execute("""UPDATE task_board
                    SET status=%s, assigned_at=%s WHERE task_id=%s""",[new_status,now(),task_id])



def user_log_activity(user_id,activity):
    with connection.cursor() as cursor:
        cursor.execute("""INSERT INTO user_activity_log(user_id,activity,updated_at)VALUES(%s,%s,%s) """,[user_id,activity,now()])