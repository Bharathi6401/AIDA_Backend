from celery import shared_task
from django.core.mail import send_mail
from django.conf import settings
from django.db import connection
import logging

logger = logging.getLogger(__name__)

@shared_task
def send_task_assignment_email(assigned_to_id, task_description):
    logger.info(f"📧 Preparing email to user ID {assigned_to_id}")
    with connection.cursor() as cursor:
        cursor.execute("SELECT email FROM users_mst WHERE id = %s", [assigned_to_id])
        row = cursor.fetchone()

    if row:
        user_email = row[0]
        subject = "New Task Assigned"
        message = f"You have been assigned a new task.\n\nDescription: {task_description}"

        send_mail(subject, message, settings.DEFAULT_FROM_EMAIL, [user_email], fail_silently=False)
        logger.info(f"✅ Email sent to {user_email} for task: {task_description}")
    else:
        logger.warning(f"⚠️ No user found with ID {assigned_to_id}")

@shared_task
def process_pending_task_emails():
    logger.info("🚀 Starting process_pending_task_emails")

    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT task_id, assigned_to, description
            FROM task_board
            WHERE assigned_to IS NOT NULL 
              AND assigned_at IS NOT NULL 
              AND assigned_at <= NOW() 
              AND status = 1
        """)
        rows = cursor.fetchall()
    logger.info(f"📋 Found {len(rows)} pending tasks")

    for task_id, assigned_to_id, description in rows:
        send_task_assignment_email.delay(assigned_to_id, description)

        with connection.cursor() as cursor:
            cursor.execute(
                "UPDATE task_board SET status = 2 WHERE task_id = %s", [task_id]
            )
        logger.info(f"✅ Marked task {task_id} as status 2")






# from celery import shared_task
# from django.core.mail import send_mail
# from django.conf import settings
# from django.db import connection

# @shared_task
# def send_task_assignment_email(assigned_to_id, task_description):
#     with connection.cursor() as cursor:
#         cursor.execute(
#             "SELECT email FROM users_mst WHERE id = %s", [assigned_to_id]
#         )
#         row = cursor.fetchone()

#     if row:
#         user_email = row[0]
#         subject = "New Task Assigned"
#         message = f"You have been assigned a new task.\n\nDescription: {task_description}"
#         send_mail(
#             subject,
#             message,
#             settings.DEFAULT_FROM_EMAIL,
#             [user_email],
#             fail_silently=False,
#         )

