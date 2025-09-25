from celery import shared_task
from django.core.mail import send_mail
from django.conf import settings
from django.db import connection
import logging
import requests
import os

logger = logging.getLogger(__name__)

from celery import shared_task
from django.core.mail import send_mail
from django.conf import settings
from django.db import connection
import logging
from maintenance.utils.tickets_utils import *
from django.core.mail import EmailMultiAlternatives

logger = logging.getLogger(__name__)

@shared_task
def send_task_assignment_email(user_id, task_id):
    try:
        with connection.cursor() as cursor:
            # Get user info
            cursor.execute("SELECT email, username FROM users_mst WHERE id = %s", [user_id])
            result = cursor.fetchone()
            if not result:
                logger.warning(f"⚠️ No user found for user_id: {user_id}")
                return
            recipient_email, username = result

            # Get task info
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

            # Get machine info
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

            # Email type
            if maintenance_type == 1:
                subject = "🚨 Breakdown Task Assigned"
                task_type = "Breakdown Maintenance"
            elif maintenance_type == 2:
                subject = "🛠 Regular Maintenance Task Assigned"
                task_type = "Regular Maintenance"
            else:
                subject = "🔔 Task Assigned"
                task_type = "General Task"

            # Plain fallback message
            message = f"""
Hi {username},

You have been assigned a {task_type}.

Task Description:
{description}

Machine Details:
• Machine Name: {machine_name}
• Model ID: {model_id}

Please attend to it as soon as possible.

Smart Maintenance System
"""

            # HTML styled message
            html_template = f"""
<html>
  <body style="font-family:Arial,sans-serif; padding: 20px;">
    <table width="100%" style="max-width: 600px; margin: auto; border: 1px solid #e0e0e0; padding: 20px; border-radius: 8px;">
      <tr>
        <td style="text-align: center;">
          <h2 style="color: #4db33d;">Smart Maintenance System</h2>
          <p style="color: #888;">Task Notification</p>
        </td>
      </tr>
      <tr>
        <td>
          <p>Hi {username},</p>
          <p>
            You have been assigned a <strong>{task_type}</strong>.
          </p>
          <p><strong>🧾 Task Details:</strong></p>
          <ul>
            <li><strong>Task ID:</strong> {task_id}</li>
            <li><strong>Description:</strong> {description}</li>
            <li><strong>Machine Name:</strong> {machine_name}</li>
            <li><strong>Model ID:</strong> {model_id}</li>
          </ul>
          <p>
            Please attend to this task promptly.
          </p>
          <div style="text-align: center; margin: 30px 0;">
            <a href="https://yourdomain.com/task/{task_id}/start"
               style="background-color: #28a745; color: white; padding: 12px 20px; text-decoration: none; border-radius: 5px;">
              View Task
            </a>
          </div>
          <p style="color: #888;">This is an automated message from Smart Maintenance System.</p>
        </td>
      </tr>
    </table>
  </body>
</html>
"""


            # Send the email
            email = EmailMultiAlternatives(
                subject=subject,
                body=html_template,  # Use HTML as fallback too (just for testing)
                from_email=settings.DEFAULT_FROM_EMAIL,
                to=[recipient_email]
            )
            email.attach_alternative(html_template, "text/html")
            email.content_subtype = "html"  # Optional: sets main content as HTML
            email.send()

            logger.info(f"✅ Email sent to {recipient_email}")

    except Exception as e:
        logger.error(f"❌ Error sending email: {str(e)}")


@shared_task
def send_task_followup_email(task_id, username, manager_email):

    try:
        row = get_task_status(task_id)
        if not row:
            return

        status = row[0]
        if status == 0:
            subject = f"Task {task_id} NOT started by {username}"
            message = f"Reminder: {username} has not started the assigned task {task_id} after 1 minute."
            send_mail(subject, message, settings.DEFAULT_FROM_EMAIL, [manager_email])

            user_row = get_user_email_from_task(task_id)  
            if user_row:
                user_email = user_row[0]
                user_subject = f"⏳ Reminder: You haven't started Task {task_id}"
                user_message = f"Hello {username},\n\nYou were assigned Task {task_id}, but it hasn't been started yet. Please take action immediately.\n\nRegards,\nSmart Maintenance System"
                send_mail(user_subject, user_message, settings.DEFAULT_FROM_EMAIL, [user_email])

    except Exception as e:
        print("Error in send_task_followup_email:", str(e))


@shared_task(bind=True, name="smart_maintenance.trigger_extraction")
def trigger_extraction(self):
   
    base_url = os.getenv("AI_EXTRACTOR_BASE_URL")
    if not base_url:
        # Prefer internal service name inside compose
        base_url = os.getenv("AI_EXTRACTOR_URL", "http://ai-extractor:8000")
    # FastAPI extractor exposes /v1/file_manager (no /api prefix)
    file_manager_url = f"{base_url}/v1/file_manager"
    try:
        # Long-running endpoint: allow up to 5 hours read timeout (connect 5s, read 18000s)
        resp = requests.get(file_manager_url, timeout=(5, 18000))
        resp.raise_for_status()
        logger.info(f"/api/v1/file_manager response: {resp.json().get('message', 'ok')}")
        return True
    except Exception as e:
        logger.error(f"Failed to call /api/v1/file_manager: {e}")
        raise













# from celery import shared_task
# from django.core.mail import send_mail
# from django.conf import settings
# from django.db import connection
# import logging
# import requests
# import os

# logger = logging.getLogger(__name__)

# from celery import shared_task
# from django.core.mail import send_mail
# from django.conf import settings
# from django.db import connection
# import logging
# from maintenance.utils.tickets_utils import *
# from django.core.mail import EmailMultiAlternatives

# logger = logging.getLogger(__name__)

# @shared_task
# def send_task_assignment_email(user_id, task_id):
#     try:
#         with connection.cursor() as cursor:
#             # Get user info
#             cursor.execute("SELECT email, username FROM users_mst WHERE id = %s", [user_id])
#             result = cursor.fetchone()
#             if not result:
#                 logger.warning(f"⚠️ No user found for user_id: {user_id}")
#                 return
#             recipient_email, username = result

#             # Get task info
#             cursor.execute("""
#                 SELECT maintanence_type, description, asset_master_id
#                 FROM task_board
#                 WHERE task_id = %s
#             """, [task_id])
#             task_info = cursor.fetchone()
#             if not task_info:
#                 logger.warning(f"⚠️ No task found for task_id: {task_id}")
#                 return

#             maintenance_type, description, asset_master_id = task_info

#             # Get machine info
#             cursor.execute("""
#                 SELECT machine_name, model_id
#                 FROM model_master
#                 WHERE id = %s
#             """, [asset_master_id])
#             model_info = cursor.fetchone()
#             if model_info:
#                 machine_name, model_id = model_info
#             else:
#                 machine_name, model_id = "Unknown", "Unknown"

#             # Email type
#             if maintenance_type == 1:
#                 subject = "🚨 Breakdown Task Assigned"
#                 task_type = "Breakdown Maintenance"
#             elif maintenance_type == 2:
#                 subject = "🛠 Regular Maintenance Task Assigned"
#                 task_type = "Regular Maintenance"
#             else:
#                 subject = "🔔 Task Assigned"
#                 task_type = "General Task"

#             # Plain fallback message
#             message = f"""
# Hi {username},

# You have been assigned a {task_type}.

# Task Description:
# {description}

# Machine Details:
# • Machine Name: {machine_name}
# • Model ID: {model_id}

# Please attend to it as soon as possible.

# Smart Maintenance System
# """

#             # HTML styled message
#             html_template = f"""
# <html>
#   <body style="font-family:Arial,sans-serif; padding: 20px;">
#     <table width="100%" style="max-width: 600px; margin: auto; border: 1px solid #e0e0e0; padding: 20px; border-radius: 8px;">
#       <tr>
#         <td style="text-align: center;">
#           <h2 style="color: #4db33d;">Smart Maintenance System</h2>
#           <p style="color: #888;">Task Notification</p>
#         </td>
#       </tr>
#       <tr>
#         <td>
#           <p>Hi {username},</p>
#           <p>
#             You have been assigned a <strong>{task_type}</strong>.
#           </p>
#           <p><strong>🧾 Task Details:</strong></p>
#           <ul>
#             <li><strong>Task ID:</strong> {task_id}</li>
#             <li><strong>Description:</strong> {description}</li>
#             <li><strong>Machine Name:</strong> {machine_name}</li>
#             <li><strong>Model ID:</strong> {model_id}</li>
#           </ul>
#           <p>
#             Please attend to this task promptly.
#           </p>
#           <div style="text-align: center; margin: 30px 0;">
#             <a href="https://yourdomain.com/task/{task_id}/start"
#                style="background-color: #28a745; color: white; padding: 12px 20px; text-decoration: none; border-radius: 5px;">
#               View Task
#             </a>
#           </div>
#           <p style="color: #888;">This is an automated message from Smart Maintenance System.</p>
#         </td>
#       </tr>
#     </table>
#   </body>
# </html>
# """


#             # Send the email
#             email = EmailMultiAlternatives(
#                 subject=subject,
#                 body=html_template,  # Use HTML as fallback too (just for testing)
#                 from_email=settings.DEFAULT_FROM_EMAIL,
#                 to=[recipient_email]
#             )
#             email.attach_alternative(html_template, "text/html")
#             email.content_subtype = "html"  # Optional: sets main content as HTML
#             email.send()

#             logger.info(f"✅ Email sent to {recipient_email}")

#     except Exception as e:
#         logger.error(f"❌ Error sending email: {str(e)}")


# @shared_task
# def send_task_followup_email(task_id, username, manager_email):

#     try:
#         row = get_task_status(task_id)
#         if not row:
#             return

#         status = row[0]
#         if status == 0:
#             subject = f"Task {task_id} NOT started by {username}"
#             message = f"Reminder: {username} has not started the assigned task {task_id} after 1 minute."
#             send_mail(subject, message, settings.DEFAULT_FROM_EMAIL, [manager_email])

#             user_row = get_user_email_from_task(task_id)  
#             if user_row:
#                 user_email = user_row[0]
#                 user_subject = f"⏳ Reminder: You haven't started Task {task_id}"
#                 user_message = f"Hello {username},\n\nYou were assigned Task {task_id}, but it hasn't been started yet. Please take action immediately.\n\nRegards,\nSmart Maintenance System"
#                 send_mail(user_subject, user_message, settings.DEFAULT_FROM_EMAIL, [user_email])

#     except Exception as e:
#         print("Error in send_task_followup_email:", str(e))


# @shared_task(bind=True, name="smart_maintenance.trigger_extraction")
# def trigger_extraction(self):
#     """Call ONLY the FastAPI GET endpoint /api/v1/file_manager.

#     Uses internal DNS when in docker compose, or falls back to localhost in dev.
#     """
#     base_url = os.getenv("AI_EXTRACTOR_BASE_URL")
#     if not base_url:
#         # Prefer internal service name inside compose
#         base_url = os.getenv("AI_EXTRACTOR_INTERNAL_URL", "http://ai-extractor:8005")
#     file_manager_url = f"{base_url}/api/v1/file_manager"
#     try:
#         # Long-running endpoint: allow up to 5 hours read timeout (connect 5s, read 18000s)
#         resp = requests.get(file_manager_url, timeout=(5, 18000))
#         resp.raise_for_status()
#         logger.info(f"/api/v1/file_manager response: {resp.json().get('message', 'ok')}")
#         return True
#     except Exception as e:
#         logger.error(f"Failed to call /api/v1/file_manager: {e}")
#         raise

