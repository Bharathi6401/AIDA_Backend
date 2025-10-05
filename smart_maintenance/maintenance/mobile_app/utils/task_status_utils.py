from django.db import connection
from django.utils import timezone
from django.utils.timezone import now

def get_task_status(task_id):
    with connection.cursor() as cursor:
        cursor.execute("SELECT status FROM task_board WHERE task_id = %s", [task_id])
        return cursor.fetchone()

def update_task_complete(task_id):
    with connection.cursor() as cursor:
        cursor.execute("""  
                UPDATE task_board 
                SET status = %s, approved_at=%s
                WHERE task_id = %s
            """, [2, now(), task_id])


























# def update_task_status(task_id, new_status):
#     with connection.cursor() as cursor:
#         if new_status == 1:
#             cursor.execute("""
#                 UPDATE task_board 
#                 SET status = %s, started_at = %s 
#                 WHERE task_id = %s
#             """, [new_status, now(), task_id])
#         elif new_status == 2:
#             cursor.execute("""
#                 UPDATE task_board 
#                 SET status = %s, approved_at = %s 
#                 WHERE task_id = %s
#             """, [new_status, now(), task_id])
#         elif new_status == 3:
#             cursor.execute("""
#                 UPDATE task_board 
#                 SET status = %s, completed_at = %s 
#                 WHERE task_id = %s
#             """, [new_status, now(), task_id])
#         elif new_status == 4:
#             cursor.execute("""
#                 UPDATE task_board 
#                 SET status = %s, approved_at = %s 
#                 WHERE task_id = %s
#             """, [new_status, now(), task_id])
#         else:
#             cursor.execute("""
#                 UPDATE task_board 
#                 SET status = %s 
#                 WHERE task_id = %s
#             """, [new_status, task_id])
