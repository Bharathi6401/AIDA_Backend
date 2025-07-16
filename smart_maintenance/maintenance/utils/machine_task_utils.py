from django.db import connection
from django.utils import timezone
from django.utils.timezone import now
from datetime import datetime
import pytz
from smart_maintenance.tasks import send_task_assignment_email
from django.core.mail import send_mail
from django.conf import settings



def get_machine_task(machine_id):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT 
            asset_master_id AS machine_id,
            mm.model_id,
            mm.machine_name,
            mt.service_name,
            assigned_to,
            description,
            um.username,
            tb.status,
            tb.task_id,
            date,
            assigned_at
            FROM task_board tb
            INNER JOIN model_master mm on tb.asset_master_id = mm.id
            INNER JOIN users_mst um on tb.assigned_to = um.id
            INNER JOIN maintanence_type_mst mt on tb.maintanence_type = mt.service_id
            WHERE asset_master_id = %s
            """,
            [machine_id]
        )
        columns = [col[0] for col in cursor.description]
        tasks = [
            dict(zip(columns, row))
            for row in cursor.fetchall()
        ]
    return tasks
