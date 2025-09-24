from django.http import JsonResponse
from rest_framework.views import APIView
from django.db import connection
from datetime import timedelta
from dateutil.relativedelta import relativedelta



class MachineListView(APIView):
    """Get all machines for dropdown"""
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute("SELECT id, machine_name FROM model_master")
            rows = cursor.fetchall()

        machines = [{"id": row[0], "machine_name": row[1]} for row in rows]
        return JsonResponse({"machines": machines}, safe=False)


class MaintenanceProcedureView(APIView):

    def post(self, request):
        machine_id = request.data.get("machine_id")
        procedure_id = request.data.get("procedure_id")
        schedule_category = request.data.get("schedule_category")
        description_search = request.data.get("description")
        is_active = request.data.get("is_active") 

        if not machine_id:
            return JsonResponse({"error": "machine_id is required"}, status=400)

        if is_active is not None and procedure_id:
            if str(is_active).lower() in ["true", "1"]:
                is_active_value = True
            elif str(is_active).lower() in ["false", "0"]:
                is_active_value = False
            else:
                return JsonResponse({"error": "is_active must be true/false"}, status=400)

            with connection.cursor() as cursor:
                cursor.execute("""
                    UPDATE maintenance_procedures
                    SET is_active = %s
                    WHERE machine_id = %s AND procedure_id = %s
                """, [is_active_value, machine_id, procedure_id])

        query = """
            SELECT 
                mp.procedure_id,
                mp.description,
                mp.schedule_category,
                mp.created_at AS procedure_created_at,
                tb.created_at AS task_created_at,
                mm.id as machine_id,
                mm.model_id,
                mm.machine_name,
                mp.is_active
            FROM maintenance_procedures mp
            JOIN model_master mm ON mp.machine_id = mm.id
            LEFT JOIN task_board tb 
                   ON mp.description = tb.description
            WHERE mp.machine_id = %s
        """
        params = [machine_id]

        if schedule_category:
            query += " AND mp.schedule_category = %s"
            params.append(schedule_category)

        if description_search:
            query += "AND LOWER(mp.description) LIKE %s"
            params.append(f"%{description_search.lower()}%")

        with connection.cursor() as cursor:
            cursor.execute(query, params)
            rows = cursor.fetchall()

        if not rows:
            return JsonResponse({"message": "No data found"}, status=404)

        procedures = []
        for row in rows:
            (
                procedure_id,
                description,
                schedule_category,
                procedure_created_at,
                task_created_at,
                machine_id,
                model_id,
                machine_name,
                is_active,
            ) = row

            # ✅ Only use task_board.created_at if available
            base_date = task_created_at
            next_schedule_at = None

            if base_date and schedule_category:
                if schedule_category == "Daily":
                    next_schedule_at = base_date + timedelta(days=1)
                elif schedule_category == "Weekly":
                    next_schedule_at = base_date + timedelta(weeks=1)
                elif schedule_category == "Monthly":
                    next_schedule_at = base_date + relativedelta(months=1)
                elif schedule_category == "Quarterly":
                    next_schedule_at = base_date + relativedelta(months=3)
                elif schedule_category == "Yearly":
                    next_schedule_at = base_date + relativedelta(years=1)

            procedures.append({
                "procedure_id": procedure_id,
                "description": description,
                "schedule_category": schedule_category,
                # ✅ If no task match, show procedure_created_at but no schedule
                "created_at": (base_date if base_date else procedure_created_at).strftime("%Y-%m-%d"),
                "next_schedule_at": next_schedule_at.strftime("%Y-%m-%d") if next_schedule_at else "Not Scheduled",
                "machine": {
                    "id": machine_id,
                    "model_id": model_id,
                    "machine_name": machine_name
                },
                "is_active": is_active,
            })


        return JsonResponse({"procedures": procedures}, safe=False)
    

class ScheduleCategoryListView(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT DISTINCT schedule_category
                FROM maintenance_procedures
                WHERE schedule_category IS NOT NULL
            """)
            rows = cursor.fetchall()

        # Convert list of tuples to list of strings
        categories = [row[0] for row in rows]

        if not categories:
            return JsonResponse({"message": "No schedule categories found"}, status=404)

        return JsonResponse({"schedule_categories": categories}, safe=False)
