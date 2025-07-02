from rest_framework.views import APIView
from django.http import JsonResponse
from django.db import connection
from datetime import datetime
from django.utils import timezone
from django.core.mail import send_mail
from django.conf import settings
from django.http import JsonResponse


class StartTaskAPIView(APIView):
    def post(self, request):
        task_id = request.data.get("task_id")

        if not task_id:
            return JsonResponse({"error": "Task ID is missing"}, status=400)

        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    "UPDATE task_board SET status = 1 WHERE task_id = %s", [task_id]
                )
            return JsonResponse({"message": f"Task {task_id} started successfully"})
        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)


class RaiseTicketView(APIView):
    def post(self, request):
        data = request.data
        plant_id = data.get("plant_id")
        line_id = data.get("line_id")
        machine_id = data.get("machine_id")

        now = timezone.localtime()
        current_time = now.time()
        current_date = now.date()
        assigned_at = timezone.now().isoformat()

        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT id FROM model_master 
                WHERE id = %s
            """,
                [machine_id],
            )
            row = cursor.fetchone()
            if not row:
                return JsonResponse({"error": "Asset not found"}, status=400)
            asset_master_id = row[0]

            cursor.execute(
                """
                SELECT id, start_time, end_time FROM shift_mst
                WHERE (
                    (start_time < end_time AND %s BETWEEN start_time AND end_time)
                    OR
                    (start_time > end_time AND (%s >= start_time OR %s <= end_time))
                )
            """,
                [current_time, current_time, current_time],
            )
            shift = cursor.fetchone()
            if not shift:
                return JsonResponse(
                    {
                        "error": "No active shift found",
                        "current_time": str(current_time),
                    },
                    status=400,
                )
            shift_id = shift[0]

            cursor.execute(
                """
                SELECT user_master_id FROM asset_shift_incharge 
                WHERE shift_id = %s AND asset_master_id = %s
            """,
                [shift_id, asset_master_id],
            )
            user = cursor.fetchone()
            if not user:
                return JsonResponse(
                    {
                        "error": "No shift in-charge assigned for this asset",
                        "shift_id": shift_id,
                    },
                    status=400,
                )
            assigned_to = user[0]

            cursor.execute(
                """
                INSERT INTO task_board 
                (asset_master_id, assigned_to, assigned_at, description, is_active, is_scheduled, date, status, maintanence_type)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING task_id
            """,
                [
                    asset_master_id,
                    assigned_to,
                    assigned_at,
                    None,
                    True,
                    False,
                    current_date,
                    0,
                    1,
                ],
            )
            task_id = cursor.fetchone()[0]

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
                    mm.machine_name,
                    tb.date,
                    tb.status
                FROM task_board tb
                INNER JOIN maintanence_type_mst mt ON tb.maintanence_type = mt.service_id
                INNER JOIN users_mst u ON tb.assigned_to = u.id
                INNER JOIN model_master mm ON tb.asset_master_id = mm.id
                WHERE tb.task_id = %s
            """,
                [task_id],
            )

            task_data = cursor.fetchone()
            if not task_data:
                return JsonResponse({"error": "Task creation failed"}, status=500)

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
                "machine_name",
                "date",
                "status",
            ]

            task_dict = dict(zip(columns, task_data))

        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT email FROM users_mst WHERE id = %s",
                [task_dict["assigned_to_id"]],
            )
            email_row = cursor.fetchone()

            if email_row:
                assigned_email = email_row[0]

        subject = "New Maintenance Task Assigned"

        # Plain text fallback
        message = f"""
        Hello {task_dict['assigned_to']},

        A new maintenance task has been assigned to you.

        Machine: {task_dict['machine_name']}
        Task ID: {task_dict['task_id']}
        Assigned At: {task_dict['assigned_at']}
        Description: {task_dict['description'] or 'No description provided'}
        Date: {task_dict['date']}
        Maintenance Type: {task_dict['maintanence_type']}
        """

        html_message = f"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Maintenance Task Assigned</title>
    <style>
        body {{
            margin: 0;
            padding: 0;
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: #f2f6fc;
            color: #333;
        }}
        .email-container {{
            max-width: 700px;
            margin: 30px auto;
            background-color: #ffffff;
            border-radius: 12px;
            overflow: hidden;
            box-shadow: 0 10px 25px rgba(0, 0, 0, 0.1);
        }}
        .header {{
            background: linear-gradient(to right, #4facfe, #00f2fe);
            padding: 25px 30px;
            text-align: center;
            color: #fff;
        }}
        .header img {{
            height: 60px;
            margin-bottom: 15px;
        }}
        .header h1 {{
            margin: 0;
            font-size: 24px;
        }}
        .content {{
            padding: 30px;
        }}
        .greeting {{
            font-size: 18px;
            margin-bottom: 20px;
        }}
        .info-grid {{
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 20px;
        }}
        .info-item {{
            background-color: #f9fbff;
            border: 1px solid #e1e8f0;
            border-radius: 10px;
            padding: 15px 20px;
            box-shadow: inset 0 1px 3px rgba(0,0,0,0.03);
        }}
        .info-item span {{
            display: block;
            font-size: 12px;
            color: #888;
            margin-bottom: 6px;
        }}
        .info-item strong {{
            font-size: 16px;
            color: #333;
        }}
        .full-width {{
            grid-column: span 2;
        }}
        .actions {{
            margin-top: 30px;
            text-align: center;
        }}
        .button {{
            display: inline-block;
            padding: 12px 25px;
            margin: 10px;
            font-size: 16px;
            border-radius: 6px;
            text-decoration: none;
            color: #fff;
            font-weight: bold;
        }}
        .start-btn {{
            background-color: #27ae60;
        }}
        .complete-btn {{
            background-color: #2980b9;
        }}
        .footer {{
            background-color: #f0f3f7;
            padding: 20px;
            text-align: center;
            font-size: 13px;
            color: #666;
        }}
        @media only screen and (max-width: 600px) {{
            .info-grid {{
                grid-template-columns: 1fr;
            }}
            .full-width {{
                grid-column: span 1;
            }}
        }}
    </style>
</head>
<body>
    <div class="email-container">
        <div class="header">
            <img src="https://via.placeholder.com/150x50?text=LOGO" alt="Company Logo">
            <h1>New Maintenance Task Assigned</h1>
        </div>
        <div class="content">
            <p class="greeting">Hello <strong>{task_dict['assigned_to']}</strong>,</p>
            <p>A maintenance task has been assigned to you. Below are the task details:</p>

            <div class="info-grid">
                <div class="info-item">
                    <span>Task ID</span>
                    <strong>{task_dict['task_id']}</strong>
                </div>
                <div class="info-item">
                    <span>Machine</span>
                    <strong>{task_dict['machine_name']}</strong>
                </div>
                <div class="info-item">
                    <span>Assigned At</span>
                    <strong>{task_dict['assigned_at']}</strong>
                </div>
                <div class="info-item">
                    <span>Maintenance Date</span>
                    <strong>{task_dict['date']}</strong>
                </div>
                <div class="info-item">
                    <span>Maintenance Type</span>
                    <strong>{task_dict['maintanence_type']}</strong>
                </div>
                <div class="info-item">
                    <span>Status</span>
                    <strong>{'Pending' if task_dict['status'] == 0 else 'In Progress' if task_dict['status'] == 1 else 'Completed'}</strong>
                </div>
                <div class="info-item full-width">
                    <span>Description</span>
                    <strong>{task_dict['description'] or 'No description provided'}</strong>
                </div>
            </div>

            <div class="actions">
                <a style="color: #fff;" href="https://yourdomain.com/task/{task_dict['task_id']}/start" class="button start-btn">Start Task</a>
                <a style="color: #fff;" href="https://yourdomain.com/task/{task_dict['task_id']}/complete" class="button complete-btn">Complete Task</a>
            </div>
        </div>
        <div class="footer">
            This is an automated message. Please do not reply.<br>
            © 2025 Maintenance Team
        </div>
    </div>
</body>
</html>
"""


        try:
            send_mail(
                subject=subject,
                message=message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[assigned_email],
                fail_silently=False,
                html_message=html_message,
            )
        except Exception as e:
            print("Email sending failed:", e)
            return JsonResponse(
                {
                    "error": "Ticket created, but failed to send email",
                    "details": str(e),
                },
                status=500,
            )

        return JsonResponse({"success": True, "task": task_dict})






class StartTaskAPIView(APIView):
    def post(self, request):
        task_id = request.data.get("task_id")
        if not task_id:
            return JsonResponse({"error": "Task ID is missing"}, status=400)
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT status FROM task_board WHERE task_id = %s", [task_id])
                row = cursor.fetchone()
                if not row:
                    return JsonResponse({"error": "Task not found"}, status=404)
                current_status = row[0]
                if current_status == 1:
                    return JsonResponse({"message": "Task is already in progress"}, status=200)
                elif current_status == 2:
                    return JsonResponse({"message": "Task is already completed"}, status=200)
                cursor.execute(
                    "UPDATE task_board SET status = 1 WHERE task_id = %s", [task_id]
                )
            return JsonResponse({"message": f"Task {task_id} started successfully"}, status=200)
        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)



