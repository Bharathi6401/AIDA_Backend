from rest_framework.views import APIView
from django.http import JsonResponse
from django.utils import timezone
from django.core.mail import send_mail
from django.conf import settings
from maintenance.utils.tickets_utils import *
from django.http import JsonResponse, FileResponse, Http404
import logging
from rest_framework.parsers import MultiPartParser, FormParser
from django.core.files.storage import default_storage
from django.conf import settings
import os
from smart_maintenance.tasks import send_task_followup_email
from smart_maintenance.response import *


class RaiseTicketView(APIView):
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        data = request.data

        plant_id = data.get("plant_id")
        area_id = data.get("area_id")
        line_id = data.get("line_id")
        machine_id = data.get("machine_id")
        maintenance_type = data.get("maintenance_type")
        fault_id = data.get("fault_id")
        fault_description = data.get("fault_description")
        uploaded_images = request.FILES.getlist("image")
        priority = request.data.get("priority")

        user_id = request.META.get("HTTP_X_USER_ID")
        username = request.META.get("HTTP_X_USERNAME", "unknown")

        created_by = int(user_id) if user_id else None

        if not all([plant_id, area_id, line_id, machine_id, maintenance_type]):
            return ApiResponse.validation_error("False", "Missing required fields")
        if not fault_id and not fault_description:
            return ApiResponse.validation_error(
                "False", "Fault must be selected or described"
            )
        now = timezone.localtime()
        current_time = now.time()
        current_date = now.date()

        asset = get_asset_master_id(machine_id)
        if not asset:
            return ApiResponse.validation_error("False", "Asset not foundd")
        asset_master_id = asset[0]

        shift = get_active_shift(current_time)
        if not shift:
            return ApiResponse.validation_error("False", "No active shift found")

        shift_id = shift[0]

        user = get_shift_incharge(shift_id, asset_master_id)
        assigned_to = 0
        if not user:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT u.id 
                    FROM public.users_mst u
                    INNER JOIN public.user_department ud ON ud.user_id = u.id
                    WHERE ud.dept_id = 1 AND u.usertype = 4
                    LIMIT 1
                    """
                )
                adminId = cursor.fetchone()
                if not adminId:
                    return ApiResponse.validation_error(
                        "False", "No incharge or admin user found for assignment"
                    )

                assigned_to = adminId[0] if adminId else None

        else:
            assigned_to = user[0]

        fault_text = fault_description
        if not fault_text and fault_id:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT fault_name FROM fault_description WHERE fault_id = %s",
                    [fault_id],
                )
                result = cursor.fetchone()
                fault_text = result[0] if result else "Unknown Fault"

        try:
            maintenance_type = int(maintenance_type)
        except (TypeError, ValueError):
            # return JsonResponse({"error": "Invalid maintenance type ID"}, status=400)
            return ApiResponse.validation_error("False", "Invalid maintenance type ID")
        if maintenance_type == 1:
            priority = "High"
        else:
            priority = request.data.get("priority", "Low")

        task_id = insert_task(
            asset_master_id=asset_master_id,
            assigned_to=assigned_to,
            description=fault_text,
            current_date=current_date,
            created_by=created_by,
            maintenance_type=maintenance_type,
            priority=priority,
        )

        image_ids = []
        if uploaded_images:
            for img in uploaded_images:
                try:
                    folder_name = "task_images"
                    date_folder = now.strftime("%d%m%Y")
                    upload_dir = os.path.join(
                        settings.MEDIA_ROOT, folder_name, date_folder
                    )
                    os.makedirs(upload_dir, exist_ok=True)

                    filename = img.name
                    filepath = os.path.join(upload_dir, filename)

                    with open(filepath, "wb+") as dest:
                        for chunk in img.chunks():
                            dest.write(chunk)

                    rel_path = os.path.relpath(filepath, settings.MEDIA_ROOT)

                    with connection.cursor() as cursor:
                        cursor.execute(
                            """
                            INSERT INTO public.task_img_file 
                            (task_id,image_name, image_file_path, uploaded_at, filetype, file_size, isactive, created_at, machine_id)
                            VALUES (%s,%s, %s, %s, %s, %s, %s, %s, %s)
                            RETURNING id;
                        """,
                            (
                                task_id,
                                filename,
                                rel_path,
                                now,
                                img.content_type,
                                img.size,
                                True,
                                now,
                                asset_master_id,
                            ),
                        )
                except Exception as e:
                    return ApiResponse.exception_error('false',str(e))

        task_data = get_task_details(task_id)
        if not task_data:
            return ApiResponse.not_found_error("False", "Task creation failed")

        columns = [
            "task_id",
            "asset_master_id",
            "assigned_to",
            "assigned_to_id",
            "assigned_at",
            "description",
            "is_active",
            "is_scheduled",
            "maintanence_type",
            "maintanence_id",
            "machine_name",
            "date",
            "status",
            "priority",
        ]

        task_dict = dict(zip(columns, task_data))

        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT machine_name FROM model_master WHERE id=%s", [machine_id]
            )
            result = cursor.fetchone()
            machine_name = result[0] if result else f"ID:{machine_id}"

        log_msg = f"{username} raised a ticket for machine {machine_name}"
        user_log_activity(user_id, log_msg)

        # --- ✅ Send Email ---
        email_status = "not_sent"
        assigned_user_id = task_dict.get("assigned_to_id")
        if assigned_user_id:
            email_row = get_user_email(assigned_user_id)
            if email_row and email_row[0]:
                assigned_email = email_row[0]
                try:
                    subject = "New Maintenance Task Assigned"
                    message = (
                        f"Task ID: {task_dict['task_id']} has been assigned to you."
                    )
                    html_message = f"""
                        <html><body>
                        <h2>New Task Assigned</h2>
                        <p><b>Machine:</b> {machine_name}</p>
                        <p><b>Task ID:</b> {task_dict['task_id']}</p>
                        <p><b>Description:</b> {task_dict['description']}</p>
                        <p><a href='https://yourdomain.com/task/{task_dict['task_id']}/start'>Start Task</a></p>
                        </body></html>
                    """

                    # Send to assigned user
                    send_mail(
                        subject,
                        message,
                        settings.DEFAULT_FROM_EMAIL,
                        [assigned_email],
                        html_message=html_message,
                    )

                    # Notify manager
                    manager_email = getattr(
                        settings, "MANAGER_EMAIL", "jeevae3112@gmail.com"
                    )
                    send_mail(
                        f"Task {task_dict['task_id']} Assigned",
                        f"A new task has been assigned to {task_dict['assigned_to']} (ID {assigned_user_id}).",
                        settings.DEFAULT_FROM_EMAIL,
                        [manager_email],
                    )

                    # Schedule follow-up
                    send_task_followup_email.apply_async(
                        args=[task_dict["task_id"], assigned_user_id, manager_email],
                        countdown=60,
                    )

                    email_status = "sent"

                except Exception as e:
                    print("Email sending failed:", str(e))
                    email_status = f"failed: {str(e)}"
            else:
                print("⚠️ Assigned user has no email.")
        else:
            print("⚠️ No user assigned, skipping email.")

        response_data = {
            "success": True,
            "message": "Ticket Raised successfully",
            "email_status": email_status,
            "task_id": task_dict["task_id"],
        }
        return ApiResponse.success("True", "type_2", response_data)


class StartTaskAPIView(APIView):
    def post(self, request):
        task_id = request.data.get("task_id")
        if not task_id:
            return ApiResponse.validation_error("False", "Task ID is missing")

        row = get_task_status(task_id)
        if not row:
            return ApiResponse.not_found_error("False", "Task not found")

        current_status = row[0]

        if current_status == 1:
            data = {"message": "Task is already in progress"}
            return ApiResponse.success("True", "type_2", data)
        elif current_status == 2:
            data = {"message": "Task is yet to be approved"}
            return ApiResponse.success("True", "type_2", data)

        elif current_status == 3:
            data = {"message": "Task completed already"}
            return ApiResponse.success("True", "type_2", data)

        elif current_status == 4:
            update_task_status(task_id, 1)
            data = {"message": "Rejected task {task_id} restarted successfully"}
            return ApiResponse.success("True", "type_2", data)

        update_task_status(task_id, 1)
        response_data = {"message": f"Task {task_id} started successfully"}
        return ApiResponse.success('true','type_2',response_data)


class ReassignRejectedTask(APIView):
    def post(self, request):
        task_id = request.data.get("task_id")
        if not task_id:
           return ApiResponse.validation_error("False", "Task ID is missing")

        row = get_task_status(task_id)
        if not row:
           return ApiResponse.not_found_error("False", "Task not found")

        current_status = row[0]

        if current_status == 4:
            update_task(task_id, 0)
        else:
            response_data = {"error": "Current task is not rejected"}
            return ApiResponse.success('true','type_2',response_data)

        response_data = {"message": "Rejected task has been reassigned successfully"}
        return ApiResponse.success('true','type_2',response_data)


class TaskImageView(APIView):
    def post(self, request):
        try:
            task_id = request.data.get("task_id")

            if not task_id:
                return ApiResponse.validation_error("False", "Missing task ID")

            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT image_file_path, image_name, filetype 
                    FROM task_img_file
                    WHERE task_id = %s AND isactive = TRUE
                    """,
                    [task_id],
                )
                rows = cursor.fetchall()

            if not rows:
                # return JsonResponse({"error": "No files found in database"}, status=404)
                return ApiResponse.not_found_error("False", "No files found in database")
            images = []
            for file_path, file_name, file_type in rows:
                full_path = os.path.join(settings.MEDIA_ROOT, file_path)

                if os.path.exists(full_path):
                    images.append(
                        {
                            "file_name": file_name,
                            "file_type": file_type,
                            "file_url": request.build_absolute_uri(
                                f"/media/{file_path}"
                            ),
                        }
                    )
            response_data = {"images": images}
            return ApiResponse.success('true','type_2',response_data)

        except Exception as e:
            logger.exception("Error retrieving image(s)")
            return ApiResponse.exception_error('false',str(e))

logger = logging.getLogger(__name__)
