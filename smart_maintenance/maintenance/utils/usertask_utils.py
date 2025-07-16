from django.db import connection
from django.utils import timezone
from django.utils.timezone import now
from datetime import datetime
import pytz
from smart_maintenance.tasks import send_task_assignment_email
from django.core.mail import send_mail
from django.conf import settings

local_tz = pytz.timezone("Asia/Kolkata")


def get_all_user_tasks():
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT 
                tb.task_id,
                mm.id AS asset_master_id,
                u.username AS assigned_to,
                u.id as assigned_to_id,
                assigned_at,
                description,
                tb.is_active,
                is_scheduled,
                mt.service_name AS maintanence_type,
                mm.machine_name,
                date,
                tb.status
            FROM task_board tb
            INNER JOIN maintanence_type_mst mt ON tb.maintanence_type=mt.service_id
            INNER JOIN users_mst u ON tb.assigned_to=u.id
            INNER JOIN model_master mm ON tb.asset_master_id=mm.id
            WHERE tb.is_active = true
            ORDER BY u.updated_at DESC
            """
        )
        columns = [col[0] for col in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]


def get_user_task_descriptions():
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                tb.task_id,
                u.id as assigned_to_id, 
                u.username AS assigned_to,
                description
            FROM task_board tb
            INNER JOIN users_mst u ON tb.assigned_to = u.id
            WHERE is_active = true
            """
        )
        columns = [col[0] for col in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]


def modify_user_task_schedule(data, username="System", user_id=None):
    is_scheduled = data.get("is_scheduled")
    assigned_to = data.get("assigned_to")
    description = data.get("description")
    task_id = data.get("taskid")
    scheduleDate = data.get("date")

    if is_scheduled:
        schedule_dt = datetime.strptime(scheduleDate, "%Y-%m-%dT%H:%M:%S.%fZ")
        schedule_dt = schedule_dt.replace(tzinfo=pytz.UTC).astimezone(local_tz)
    else:
        schedule_dt = timezone.localtime(timezone.now(), timezone=local_tz)

    schedulevalue = schedule_dt.strftime("%d-%m-%Y %H:%M:%S")

    with connection.cursor() as cursor:
        cursor.execute("SELECT username, email FROM users_mst WHERE id = %s", [assigned_to])
        row = cursor.fetchone()
        assigned_to_name = row[0] if row else f"user_id:{assigned_to}"
        assigned_email = row[1] if row else None

        cursor.execute("""
            UPDATE task_board
            SET assigned_to = %s,
                assigned_at = %s,
                description = %s,
                is_scheduled = %s
            WHERE task_id = %s
        """, [assigned_to, schedulevalue, description, is_scheduled, task_id])

        if user_id:
            log_msg = f"{username} updated task ID {task_id}, assigned to '{assigned_to_name}', scheduled at {schedulevalue}"
            cursor.execute("""
                INSERT INTO user_activity_log (user_id, activity, updated_at)
                VALUES (%s, %s, %s)
            """, [user_id, log_msg, timezone.now()])

        if assigned_to and task_id:
            send_task_assignment_email.apply_async(
                args=[assigned_to, task_id],
                countdown=10
            )

        try:
            manager_email = "rathnamajay3@gmail.com" 
            manager_subject = f"Task {task_id} Rescheduled"
            manager_message = (
                f"Task ID {task_id} has been updated.\n\n"
                f"Assigned to: {assigned_to_name} (User ID: {assigned_to})\n"
                f"Scheduled at: {schedulevalue}\n"
                f"Description: {description}"
            )
            send_mail(manager_subject, manager_message, settings.DEFAULT_FROM_EMAIL, [manager_email])
        except Exception as e:
            print("⚠️ Failed to send manager email:", str(e))

    return {"message": "Scheduled task updated and emails sent"}


def get_user_tasks_by_assignee(assignee_id):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT 
                task_id,
                asset_master_id,
                assigned_at,
                description,
                is_active,
                is_scheduled,
                maintanence_type,
                date,
                status
            FROM task_board
            WHERE assigned_to = %s
            """,
            [assignee_id],
        )
        columns = [col[0] for col in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]
    
    
def get_tasks_by_user(user_id):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT 
                tb.task_id,
                mm.id AS asset_master_id,
                u.username AS assigned_to,
                u.id AS assigned_to_id,
                assigned_at,
                description,
                tb.is_active,
                is_scheduled,
                mt.service_name AS maintanence_type,
                mm.machine_name,
                date,
                tb.status
            FROM task_board tb
            INNER JOIN maintanence_type_mst mt ON tb.maintanence_type = mt.service_id
            INNER JOIN users_mst u ON tb.assigned_to = u.id
            INNER JOIN model_master mm ON tb.asset_master_id = mm.id
            WHERE tb.assigned_to = %s 
              AND tb.is_active = true 
              AND mt.service_name = 'Breakdown'
            ORDER BY tb.assigned_at DESC
            """,
            [user_id]
        )
        columns = [col[0] for col in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]
    
    