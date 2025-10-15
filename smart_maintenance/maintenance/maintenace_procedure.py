from django.http import JsonResponse
from rest_framework.views import APIView
from django.db import connection
from dateutil.relativedelta import relativedelta
from datetime import datetime, date, timedelta
from django.utils import timezone
from smart_maintenance.response import *

class ToggleProcedureStatusView(APIView):
    """Toggle procedure is_active status"""

    def post(self, request):
        procedure_id = request.data.get("procedure_id")
        is_active = request.data.get("is_active")

        if procedure_id is None or is_active is None:
            return JsonResponse(
                {"error": "procedure_id and is_active are required"}, status=400
            )

        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE maintenance_procedures
                    SET is_active = %s, updated_at = %s
                    WHERE procedure_id = %s
                    RETURNING procedure_id, is_active;
                    """,
                    [is_active, timezone.now(), procedure_id],
                )
                row = cursor.fetchone()

            if not row:
                return JsonResponse({"error": "Procedure not found"}, status=404)

            return JsonResponse(
                {
                    "message": "Status updated successfully",
                    "procedure_id": row[0],
                    "is_active": row[1],
                },
                status=200,
            )

        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)


class MachineListView(APIView):
    """Get all machines for dropdown"""

    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT mm.id, mm.model_id, mm.machine_name
                FROM model_master mm
                INNER JOIN asset_category ac ON mm.asset_category_id = ac.id
                WHERE ac.id = 1
                           
                           """
            )
            rows = cursor.fetchall()

        machines = [
            {"id": row[0], "model_id": row[1], "machine_name": row[2]} for row in rows
        ]
        return JsonResponse({"machines": machines}, safe=False)


class AdjustScheduleView(APIView):
    def post(self, request):
        procedure_id = request.data.get("procedure_id")
        adjustment = request.data.get("adjustment")  # "+5" / "-5" / "reset"

        if not procedure_id or adjustment not in ["+5", "-5", "reset"]:
            return JsonResponse(
                {
                    "error": "procedure_id and adjustment (+5, -5, or reset) are required"
                },
                status=400,
            )

        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT last_schedule, next_schedule, schedule_category
                FROM maintenance_procedures
                WHERE procedure_id = %s
                """,
                [procedure_id],
            )
            row = cursor.fetchone()

        if not row:
            return JsonResponse({"error": "Procedure not found"}, status=404)

        last_schedule, next_schedule, schedule_category = row

        if not last_schedule or not schedule_category:
            return JsonResponse(
                {"error": "Missing schedule or category data"}, status=400
            )

        # Base schedule calculation
        last_schedule_date = last_schedule
        if schedule_category == "Daily":
            base_next_schedule = last_schedule_date + timedelta(days=1)
        elif schedule_category == "Weekly":
            base_next_schedule = last_schedule_date + timedelta(weeks=1)
        elif schedule_category == "Monthly":
            base_next_schedule = last_schedule_date + relativedelta(months=1)
        elif schedule_category == "Quarterly":
            base_next_schedule = last_schedule_date + relativedelta(months=3)
        elif schedule_category == "Yearly":
            base_next_schedule = last_schedule_date + relativedelta(years=1)
        else:
            base_next_schedule = last_schedule_date

        current_adjustment = (
            (next_schedule - base_next_schedule).days if next_schedule else 0
        )

        if adjustment == "reset":
            new_next_schedule = base_next_schedule
            new_adjustment = 0
            message = "Schedule reset successfully"
        else:
            adjust_days = 5 if adjustment == "+5" else -5

            if current_adjustment == adjust_days:
                new_next_schedule = base_next_schedule
                new_adjustment = 0
                message = f"{adjustment} adjustment removed"
            elif current_adjustment != 0:
                new_next_schedule = base_next_schedule + timedelta(days=adjust_days)
                new_adjustment = adjust_days
                message = f"Adjustment changed to {adjustment}"
            else:
                new_next_schedule = base_next_schedule + timedelta(days=adjust_days)
                new_adjustment = adjust_days
                message = f"Adjusted by {adjustment}"

        # ✅ Update both next_schedule and updated_at
        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE maintenance_procedures 
                SET next_schedule = %s, updated_at = NOW()
                WHERE procedure_id = %s
                """,
                [new_next_schedule, procedure_id],
            )

        return JsonResponse(
            {
                "procedure_id": procedure_id,
                "new_next_schedule": new_next_schedule.strftime("%Y-%m-%d"),
                "current_adjustment": new_adjustment,
                "message": message,
            }
        )


class UpdateScheduleView(APIView):
    def post(self, request):
        procedure_id = request.data.get("procedure_id")
        last_schedule_str = request.data.get("last_schedule")

        if not procedure_id or not last_schedule_str:
            return JsonResponse(
                {"error": "procedure_id and last_schedule are required"}, status=400
            )

        try:
            last_schedule = datetime.strptime(last_schedule_str, "%Y-%m-%d")
        except ValueError:
            return JsonResponse(
                {"error": "last_schedule must be in YYYY-MM-DD format"}, status=400
            )

        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT schedule_category FROM maintenance_procedures WHERE procedure_id = %s",
                [procedure_id],
            )
            result = cursor.fetchone()

        if not result:
            return JsonResponse({"error": "Procedure not found"}, status=404)

        schedule_category = result[0]
        if not schedule_category:
            return JsonResponse(
                {"error": "Schedule category not defined for this procedure"},
                status=400,
            )

        # Calculate next_schedule
        if schedule_category == "Daily":
            next_schedule = last_schedule + timedelta(days=1)
        elif schedule_category == "Weekly":
            next_schedule = last_schedule + timedelta(weeks=1)
        elif schedule_category == "Monthly":
            next_schedule = last_schedule + relativedelta(months=1)
        elif schedule_category == "Quarterly":
            next_schedule = last_schedule + relativedelta(months=3)
        elif schedule_category == "Yearly":
            next_schedule = last_schedule + relativedelta(years=1)
        else:
            return JsonResponse(
                {"error": f"Unsupported schedule category: {schedule_category}"},
                status=400,
            )

        # ✅ Update last_schedule, next_schedule, and updated_at
        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE maintenance_procedures
                SET last_schedule = %s,
                    next_schedule = %s,
                    updated_at = NOW()
                WHERE procedure_id = %s
                """,
                [last_schedule.date(), next_schedule.date(), procedure_id],
            )

        return JsonResponse(
            {
                "procedure_id": procedure_id,
                "last_schedule": last_schedule.strftime("%Y-%m-%d"),
                "next_schedule": next_schedule.strftime("%Y-%m-%d"),
                "message": "Schedule updated successfully",
            }
        )


class MaintenanceProcedureView(APIView):
    def post(self, request):
        machine_id = request.data.get("machine_id")
        procedure_id = request.data.get("procedure_id")
        schedule_category = request.data.get("schedule_category")
        description_search = request.data.get("description")

        if not machine_id:
            return JsonResponse({"error": "machine_id is required"}, status=400)

        query = """
            SELECT 
                mp.procedure_id,
                mp.description,
                mp.schedule_category,
                mp.last_schedule,
                mp.next_schedule,
                mm.id as machine_id,
                mm.model_id,
                mm.machine_name,
                mp.is_active,
                mp.updated_at
            FROM maintenance_procedures mp
            JOIN model_master mm ON mp.machine_id = mm.id
            LEFT JOIN task_board tb ON mp.description = tb.description
            WHERE mp.machine_id = %s
        """
        params = [machine_id]

        if schedule_category:
            query += " AND mp.schedule_category = %s"
            params.append(schedule_category)

        if description_search:
            query += " AND LOWER(mp.description) LIKE %s"
            params.append(f"%{description_search.lower()}%")

        # ✅ Order by updated_at DESC so latest updated is on top
        query += " ORDER BY mp.updated_at DESC NULLS LAST"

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
                last_schedule,
                next_schedule,
                machine_id,
                model_id,
                machine_name,
                is_active,
                updated_at,
            ) = row

            schedule = None
            if last_schedule:
                if schedule_category == "Daily":
                    schedule = last_schedule + timedelta(days=1)
                elif schedule_category == "Weekly":
                    schedule = last_schedule + timedelta(weeks=1)
                elif schedule_category == "Monthly":
                    schedule = last_schedule + relativedelta(months=1)
                elif schedule_category == "Quarterly":
                    schedule = last_schedule + relativedelta(months=3)
                elif schedule_category == "Semi-annual":
                    schedule = last_schedule + relativedelta(months=6)
                elif schedule_category == "Yearly":
                    schedule = last_schedule + relativedelta(years=1)
                elif schedule_category == "Two Years":
                    schedule = last_schedule + relativedelta(years=2)


            action = None
            if schedule and next_schedule:
                if schedule > next_schedule:
                    action = False
                elif schedule < next_schedule:
                    action = True

            procedures.append(
                {
                    "procedure_id": procedure_id,
                    "description": description,
                    "schedule_category": schedule_category,
                    "last_schedule": (
                        timezone.localtime(
                            last_schedule, timezone.get_current_timezone()
                        ).strftime("%Y-%m-%d %H:%M:%S")
                        if last_schedule
                        else None
                    ),
                    "next_schedule": (
                        timezone.localtime(
                            next_schedule, timezone.get_current_timezone()
                        ).strftime("%Y-%m-%d %H:%M:%S")
                        if next_schedule
                        else None
                    ),
                    "updated_at": (
                        timezone.localtime(
                            updated_at, timezone.get_current_timezone()
                        ).strftime("%Y-%m-%d %H:%M:%S")
                        if updated_at
                        else None
                    ),
                    "machine": {
                        "id": machine_id,
                        "model_id": model_id,
                        "machine_name": machine_name,
                    },
                    "is_active": is_active,
                    "updated_at": (
                        timezone.localtime(
                            updated_at, timezone.get_current_timezone()
                        ).strftime("%Y-%m-%d %H:%M:%S")
                        if updated_at
                        else None
                    ),
                    "action": action,
                }
            )

        return JsonResponse({"procedures": procedures}, safe=False)


class ScheduleCategoryListView(APIView):
    """Return hardcoded list of schedule categories for dropdown"""

    def get(self, request):
        categories = [
            'Daily',
            'Weekly',
            'Monthly',
            'Quarterly',
            'Yearly',
            'Semi-annual',
            'Two Years',
        ]

        return JsonResponse({"schedule_categories": categories}, safe=False)


class UpdateScheduleCategoryView(APIView):
    """Update schedule_category for a maintenance procedure"""

    def post(self, request):
        procedure_id = request.data.get("procedure_id")
        schedule_category = request.data.get("schedule_category")

        # Validate input
        if not procedure_id or not schedule_category:
            return JsonResponse(
                {"error": "procedure_id and schedule_category are required"},
                status=400,
            )

        # Allowed categories (as per frontend)
        allowed_categories = [
            "Daily",
            "Weekly",
            "Monthly",
            "Quarterly",
            "Yearly",
            "Semi-annual",
            "Two Years",
        ]

        if schedule_category not in allowed_categories:
            return JsonResponse(
                {
                    "error": f"Invalid schedule_category. Must be one of {', '.join(allowed_categories)}"
                },
                status=400,
            )

        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE maintenance_procedures
                    SET schedule_category = %s, updated_at = %s
                    WHERE procedure_id = %s
                    RETURNING procedure_id, schedule_category;
                    """,
                    [schedule_category, timezone.now(), procedure_id],
                )
                row = cursor.fetchone()

            if not row:
                return JsonResponse({"error": "Procedure not found"}, status=404)

            return JsonResponse(
                {
                    "message": "Schedule category updated successfully",
                    "procedure_id": row[0],
                    "schedule_category": row[1],
                },
                status=200,
            )

        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)