from rest_framework.views import APIView
from rest_framework.response import Response
from django.db import connection
from datetime import datetime
from django.utils import timezone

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
            cursor.execute("""
                SELECT id FROM model_master 
                WHERE id = %s
            """, [machine_id])
            row = cursor.fetchone()
            if not row:
                return Response({"error": "Asset not found"}, status=400)
            asset_master_id = row[0]

            cursor.execute("""
                SELECT id, start_time, end_time FROM shift_mst
                WHERE (
                    (start_time < end_time AND %s BETWEEN start_time AND end_time)
                    OR
                    (start_time > end_time AND (%s >= start_time OR %s <= end_time))
                )
            """, [current_time, current_time, current_time])
            shift = cursor.fetchone()
            if not shift:
                return Response({"error": "No active shift found", "current_time": str(current_time)}, status=400)
            shift_id = shift[0]

            cursor.execute("""
                SELECT user_master_id FROM asset_shift_incharge 
                WHERE shift_id = %s AND asset_master_id = %s
            """, [shift_id, asset_master_id])
            user = cursor.fetchone()
            if not user:
                return Response({"error": "No shift in-charge assigned for this asset", "shift_id": shift_id}, status=400)
            assigned_to = user[0]

            cursor.execute("""
                INSERT INTO task_board 
                (asset_master_id, assigned_to, assigned_at, description, is_active, is_scheduled, date, status, maintanence_type)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING task_id
            """, [
                asset_master_id,
                assigned_to,
                assigned_at,
                None,
                True,
                False,
                current_date,
                0,
                1
            ])
            task_id = cursor.fetchone()[0]

            cursor.execute("""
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
            """, [task_id])

            task_data = cursor.fetchone()
            if not task_data:
                return Response({"error": "Task creation failed"}, status=500)

            columns = [
                "task_id", "asset_master_id", "assigned_to", "assigned_to_id", "assigned_at",
                "description", "is_active", "is_scheduled", "maintanence_type",
                "machine_name", "date", "status"
            ]

            task_dict = dict(zip(columns, task_data))

        return Response({"success": True, "task": task_dict})
