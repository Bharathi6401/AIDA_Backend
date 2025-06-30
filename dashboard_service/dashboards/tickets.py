from rest_framework.views import APIView
from rest_framework.response import Response
from django.db import connection
from datetime import datetime
from django.utils import timezone
from django.core.mail import send_mail
from django.conf import settings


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
                return Response({"error": "Asset not found"}, status=400)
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
                return Response(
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
                return Response(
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
                return Response({"error": "Task creation failed"}, status=500)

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

        # HTML message
        html_message = f"""
<html>
<head>
    <style>
        body {{
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background-color: #f9f9f9;
            margin: 0;
            padding: 20px;
        }}
        .container {{
            max-width: 700px;
            margin: auto;
            background-color: #ffffff;
            border-radius: 8px;
            box-shadow: 0 0 15px rgba(0,0,0,0.1);
            padding: 30px;
        }}
        h2 {{
            color: #2c3e50;
            border-bottom: 2px solid #3498db;
            padding-bottom: 10px;
        }}
        .greeting {{
            font-size: 16px;
            margin-bottom: 20px;
        }}
        .info-table {{
            width: 100%;
            border-collapse: collapse;
            margin-top: 20px;
        }}
        .info-table th, .info-table td {{
            text-align: left;
            padding: 12px;
            border: 1px solid #ddd;
        }}
        .info-table th {{
            background-color: #3498db;
            color: white;
        }}
        .info-table tr:nth-child(even) {{
            background-color: #f2f2f2;
        }}
        .footer {{
            margin-top: 30px;
            font-size: 14px;
            color: #555;
        }}
    </style>
</head>
<body>
    <div class="container">
        <h2>New Maintenance Task Assigned</h2>
        <p class="greeting">Hello <strong>{task_dict['assigned_to']}</strong>,</p>
        <p>A new <strong>maintenance task</strong> has been assigned to you. Please review the details below:</p>

        <table class="info-table">
            <tr>
                <th>Field</th>
                <th>Value</th>
            </tr>
            <tr>
                <td>Task ID</td>
                <td>{task_dict['task_id']}</td>
            </tr>
            <tr>
                <td>Machine</td>
                <td>{task_dict['machine_name']}</td>
            </tr>
            <tr>
                <td>Assigned At</td>
                <td>{task_dict['assigned_at']}</td>
            </tr>
            <tr>
                <td>Date</td>
                <td>{task_dict['date']}</td>
            </tr>
            <tr>
                <td>Maintenance Type</td>
                <td>{task_dict['maintanence_type']}</td>
            </tr>
            <tr>
                <td>Description</td>
                <td>{task_dict['description'] or 'No description provided'}</td>
            </tr>
            <tr>
                <td>Status</td>
                <td>{'Pending' if task_dict['status'] == 0 else 'In Progress' if task_dict['status'] == 1 else 'Completed'}</td>
            </tr>
        </table>

        <p class="footer">
            Regards,<br>
            <strong>Maintenance Team</strong><br>
            <em>This is an automated email. Please do not reply to this message.</em>
        </p>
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
            return Response(
                {
                    "error": "Ticket created, but failed to send email",
                    "details": str(e),
                },
                status=500,
            )

        return Response({"success": True, "task": task_dict})
