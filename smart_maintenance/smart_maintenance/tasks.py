from celery import shared_task
from django.core.mail import send_mail
from django.conf import settings
from django.db import connection
import logging

logger = logging.getLogger(__name__)

from celery import shared_task
from django.core.mail import send_mail
from django.conf import settings
from django.db import connection
import logging

logger = logging.getLogger(__name__)

@shared_task
def send_task_assignment_email(user_id, task_id):
    try:
        with connection.cursor() as cursor:
            # Get email and username of the user
            cursor.execute("SELECT email, username FROM users_mst WHERE id = %s", [user_id])
            result = cursor.fetchone()
            if not result:
                logger.warning(f"⚠️ No user found for user_id: {user_id}")
                return
            recipient_email, username = result

            # Get maintenance_type, description, and asset_master_id
            cursor.execute("""
                SELECT maintanence_type, description, asset_master_id
                FROM task_board
                WHERE task_id = %s
            """, [task_id])
            task_info = cursor.fetchone()
            if not task_info:
                logger.warning(f"⚠️ No task found for task_id: {task_id}")
                return

            maintenance_type, description, asset_master_id = task_info

            # Get machine_name and model_id from model_master
            cursor.execute("""
                SELECT machine_name, model_id
                FROM model_master
                WHERE id = %s
            """, [asset_master_id])
            model_info = cursor.fetchone()
            if model_info:
                machine_name, model_id = model_info
            else:
                machine_name, model_id = "Unknown", "Unknown"

            # Determine the subject and message
            if maintenance_type == 1:
                subject = "🚨 Breakdown Task Assigned"
                task_type_text = "Breakdown task"
            elif maintenance_type == 2:
                subject = "🛠 Regular Maintenance Task Assigned"
                task_type_text = "Regular Maintenance task"
            else:
                subject = "🔔 Task Assigned"
                task_type_text = "General task"

            message = f"""
Hello {username},

You have been assigned a {task_type_text}.

📝 Task Description:
{description}

🧾 Machine Details:
• Machine Name: {machine_name}
• Model ID: {model_id}

Please attend to it as soon as possible.

Regards,
Smart Maintenance System
"""

            send_mail(
                subject=subject,
                message=message.strip(),
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[recipient_email],
                fail_silently=False,
            )
            logger.info(f"✅ Email sent to {recipient_email}")

    except Exception as e:
        logger.error(f"❌ Error sending email: {str(e)}")


@shared_task
def send_task_followup_email(task_id, username, manager_email):
    from maintenance.utils.tickets_utils import get_task_status

    try:
        row = get_task_status(task_id)
        if not row:
            return

        status = row[0]
        if status == 0:
            subject = f"Task {task_id} NOT started by {username}"
            message = f"Reminder: {username} has not started the assigned task {task_id} after 1 minute."
            send_mail(subject, message, settings.DEFAULT_FROM_EMAIL, [manager_email])
    except Exception as e:
        print("Error in send_task_followup_email:", str(e))
