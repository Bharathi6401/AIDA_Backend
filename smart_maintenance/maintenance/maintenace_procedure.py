from django.http import JsonResponse
from rest_framework.views import APIView
from django.db import connection
from dateutil.relativedelta import relativedelta
from datetime import datetime, date, timedelta
from django.utils import timezone
from smart_maintenance.response import *

# Utility function for user activity logging
def user_log_activity(user_id, activity):
    with connection.cursor() as cursor:
        cursor.execute(
            """INSERT INTO user_activity_log(user_id, activity, updated_at) VALUES (%s, %s, %s)""", 
            [user_id, activity, timezone.now()]
        )

class ToggleProcedureStatusView(APIView):
    """Toggle procedure is_active status"""

    def post(self, request):
        procedure_id = request.data.get("procedure_id")
        is_active = request.data.get("is_active")
        current_user_id = request.META.get("HTTP_X_USER_ID")
        current_username = request.META.get("HTTP_X_USERNAME", "unknown")

        if procedure_id is None or is_active is None:
            return ApiResponse.validation_error('False', 'procedure_id and is_active are required')

        try:
            with connection.cursor() as cursor:
                # Get procedure details for logging
                cursor.execute(
                    "SELECT description, machine_id FROM maintenance_procedures WHERE procedure_id = %s",
                    [procedure_id]
                )
                procedure_data = cursor.fetchone()
                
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
                return ApiResponse.not_found_error('False', 'Procedure not found')

            # Log the status change
            if procedure_data:
                procedure_desc, machine_id = procedure_data
                status = "activated" if is_active else "deactivated"
                log_msg = f"{current_username} {status} maintenance procedure: '{procedure_desc}'"
                user_log_activity(current_user_id, log_msg)

            response_data = {
                "message": "Status updated successfully",
                "procedure_id": row[0],
                "is_active": row[1],
            }
            return ApiResponse.success("True", "type_2", response_data)

        except Exception as e:
            return ApiResponse.exception_error('false', str(e))

class MachineListView(APIView):
    """Get all Maintenance department machines for dropdown"""

    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT 
                        mm.id, 
                        mm.model_id, 
                        mm.machine_name
                    FROM model_master mm
                    INNER JOIN asset_category ac 
                        ON mm.asset_category_id = ac.id
                    INNER JOIN department_mst dm 
                        ON mm.department = dm.department_id
                    WHERE LOWER(TRIM(dm.department_name)) = 'maintenance'
                    ORDER BY mm.machine_name ASC
                """)
                rows = cursor.fetchall()

            machines = [
                {"id": row[0], "model_id": row[1], "machine_name": row[2]} 
                for row in rows
            ]

            data = {"machines": machines}
            return ApiResponse.success("True", "type_2", data)

        except Exception as e:
            return ApiResponse.exception_error('false', str(e))

class AdjustScheduleView(APIView):
    def post(self, request):
        try:
            procedure_id = request.data.get("procedure_id")
            adjustment = request.data.get("adjustment")  # "+5" / "-5" / "reset"
            current_user_id = request.META.get("HTTP_X_USER_ID")
            current_username = request.META.get("HTTP_X_USERNAME", "unknown")

            if not procedure_id or adjustment not in ["+5", "-5", "reset"]:
                return ApiResponse.validation_error('False', 'procedure_id and adjustment (+5, -5, or reset) are required')

            with connection.cursor() as cursor:
                # Get procedure details for logging
                cursor.execute(
                    "SELECT description FROM maintenance_procedures WHERE procedure_id = %s",
                    [procedure_id]
                )
                procedure_data = cursor.fetchone()
                procedure_desc = procedure_data[0] if procedure_data else "Unknown Procedure"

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
                return ApiResponse.not_found_error('False', 'Procedure not found')

            last_schedule, next_schedule, schedule_category = row

            if not last_schedule or not schedule_category:
                return ApiResponse.validation_error('False', 'Missing schedule or category data')
                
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
                log_action = "reset schedule for"
            else:
                adjust_days = 5 if adjustment == "+5" else -5

                if current_adjustment == adjust_days:
                    new_next_schedule = base_next_schedule
                    new_adjustment = 0
                    message = f"{adjustment} adjustment removed"
                    log_action = f"removed {adjustment} adjustment for"
                elif current_adjustment != 0:
                    new_next_schedule = base_next_schedule + timedelta(days=adjust_days)
                    new_adjustment = adjust_days
                    message = f"Adjustment changed to {adjustment}"
                    log_action = f"changed adjustment to {adjustment} for"
                else:
                    new_next_schedule = base_next_schedule + timedelta(days=adjust_days)
                    new_adjustment = adjust_days
                    message = f"Adjusted by {adjustment}"
                    log_action = f"adjusted schedule by {adjustment} for"

            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE maintenance_procedures 
                    SET next_schedule = %s, updated_at = NOW()
                    WHERE procedure_id = %s
                    """,
                    [new_next_schedule, procedure_id],
                )

            # Log the schedule adjustment
            log_msg = f"{current_username} {log_action} '{procedure_desc}'"
            user_log_activity(current_user_id, log_msg)

            response_data = {
                "procedure_id": procedure_id,
                "new_next_schedule": new_next_schedule.strftime("%Y-%m-%d"),
                "current_adjustment": new_adjustment,
                "message": message,
            }
            return ApiResponse.success('True', 'type_2', response_data)
        
        except Exception as e:
            return ApiResponse.exception_error('false', str(e))

class UpdateScheduleView(APIView):
    def post(self, request):
        try:
            procedure_id = request.data.get("procedure_id")
            last_schedule_str = request.data.get("last_schedule")
            current_user_id = request.META.get("HTTP_X_USER_ID")
            current_username = request.META.get("HTTP_X_USERNAME", "unknown")

            if not procedure_id or not last_schedule_str:
                return ApiResponse.validation_error('False', 'procedure_id and last_schedule are required')

            try:
                last_schedule = datetime.strptime(last_schedule_str, "%Y-%m-%d")
            except ValueError:
                return ApiResponse.validation_error('False', 'last_schedule must be in YYYY-MM-DD format')
            
            with connection.cursor() as cursor:
                # Get procedure details for logging
                cursor.execute(
                    "SELECT description, schedule_category FROM maintenance_procedures WHERE procedure_id = %s",
                    [procedure_id],
                )
                result = cursor.fetchone()

            if not result:
                return ApiResponse.not_found_error('False', 'Procedure not found')

            procedure_desc, schedule_category = result
            if not schedule_category:
                return ApiResponse.validation_error('False', 'Schedule category not defined for this procedure')

            if schedule_category == "Daily":
                next_schedule = last_schedule + timedelta(days=1)
            elif schedule_category == "Weekly":
                next_schedule = last_schedule + timedelta(weeks=1)
            elif schedule_category == "Monthly":
                next_schedule = last_schedule + relativedelta(months=1)
            elif schedule_category == "Quarterly":
                next_schedule = last_schedule + relativedelta(months=3)
            elif schedule_category == "Semi-annual":
                next_schedule = last_schedule + relativedelta(months=6)
            elif schedule_category == "Yearly":
                next_schedule = last_schedule + relativedelta(years=1)
            elif schedule_category == "Two Years":
                next_schedule = last_schedule + relativedelta(years=2)
            else:
                return ApiResponse.validation_error('False', f'Unsupported schedule category: {schedule_category}')

                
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

            # Log the schedule update
            log_msg = f"{current_username} updated schedule for '{procedure_desc}' to {last_schedule_str}"
            user_log_activity(current_user_id, log_msg)

            response_data = {
                "procedure_id": procedure_id,
                "last_schedule": last_schedule.strftime("%Y-%m-%d"),
                "next_schedule": next_schedule.strftime("%Y-%m-%d"),
                "message": "Schedule updated successfully",
            }
            return ApiResponse.success('True', 'type_2', response_data)
            
        except Exception as e:
            return ApiResponse.exception_error('false', str(e))

class MaintenanceProcedureView(APIView):
    def post(self, request):
        try:
            machine_id = request.data.get("machine_id")
            procedure_id = request.data.get("procedure_id")
            schedule_category = request.data.get("schedule_category")
            description_search = request.data.get("description")

            if not machine_id:
                return ApiResponse.validation_error('False', 'machine_id is required')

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

            query += " ORDER BY mp.updated_at DESC NULLS LAST"

            with connection.cursor() as cursor:
                cursor.execute(query, params)
                rows = cursor.fetchall()

            if not rows:
                return ApiResponse.not_found_error('False', 'No data found')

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

                def utc_to_local(utc_dt):
                    if utc_dt is None:
                        return None
                    if timezone.is_naive(utc_dt):
                        # If datetime is naive, assume it's UTC and make it aware
                        utc_dt = timezone.make_aware(utc_dt, timezone.utc)
                    # Convert UTC to local time
                    return timezone.localtime(utc_dt)

                procedures.append(
                    {
                        "procedure_id": procedure_id,
                        "description": description,
                        "schedule_category": schedule_category,
                        "last_schedule": (
                            utc_to_local(last_schedule).strftime("%Y-%m-%d %H:%M:%S")
                            if last_schedule
                            else None
                        ),
                        "next_schedule": (
                            utc_to_local(next_schedule).strftime("%Y-%m-%d %H:%M:%S")
                            if next_schedule
                            else None
                        ),
                        "machine": {
                            "id": machine_id,
                            "model_id": model_id,
                            "machine_name": machine_name,
                        },
                        "is_active": is_active,
                        "updated_at": (
                            utc_to_local(updated_at).strftime("%Y-%m-%d %H:%M:%S")
                            if updated_at
                            else None
                        ),
                        "action": action,
                    }
                )
            
            response_data = {
                "procedures": procedures
            }
            return ApiResponse.success('true', 'type_2', response_data)
        
        except Exception as e:
            return ApiResponse.exception_error('false', str(e))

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
        response_data = {"schedule_categories": categories}
        return ApiResponse.success('true', 'type_2', response_data)

class UpdateScheduleCategoryView(APIView):
    """Update schedule_category for a maintenance procedure"""

    def post(self, request):
        procedure_id = request.data.get("procedure_id")
        schedule_category = request.data.get("schedule_category")
        current_user_id = request.META.get("HTTP_X_USER_ID")
        current_username = request.META.get("HTTP_X_USERNAME", "unknown")

        if not procedure_id or not schedule_category:
            return ApiResponse.validation_error('False', 'procedure_id and schedule_category are required')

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
            return ApiResponse.validation_error('False', f'Invalid schedule_category. Must be one of {", ".join(allowed_categories)}')

        try:
            with connection.cursor() as cursor:
                # Get old category and description for logging
                cursor.execute(
                    "SELECT schedule_category, description FROM maintenance_procedures WHERE procedure_id = %s",
                    [procedure_id]
                )
                old_data = cursor.fetchone()
                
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
                return ApiResponse.not_found_error('False', 'Procedure not found')

            # Log the category change
            if old_data:
                old_category, procedure_desc = old_data
                new_category = row[1]
                log_msg = f"{current_username} changed schedule category for '{procedure_desc}' from '{old_category}' to '{new_category}'"
                user_log_activity(current_user_id, log_msg)

            response_data = {
                "message": "Schedule category updated successfully",
                "procedure_id": row[0],
                "schedule_category": row[1],
            }
            return ApiResponse.success('true', 'type_2', response_data)
            
        except Exception as e:
            return ApiResponse.exception_error('false', str(e))












# from django.http import JsonResponse
# from rest_framework.views import APIView
# from django.db import connection
# from dateutil.relativedelta import relativedelta
# from datetime import datetime, date, timedelta
# from django.utils import timezone
# from smart_maintenance.response import *

# class ToggleProcedureStatusView(APIView):
#     """Toggle procedure is_active status"""

#     def post(self, request):
#         procedure_id = request.data.get("procedure_id")
#         is_active = request.data.get("is_active")

#         if procedure_id is None or is_active is None:
#             return ApiResponse.validation_error('False', 'procedure_id and is_active are required')

#         try:
#             with connection.cursor() as cursor:
#                 cursor.execute(
#                     """
#                     UPDATE maintenance_procedures
#                     SET is_active = %s, updated_at = %s
#                     WHERE procedure_id = %s
#                     RETURNING procedure_id, is_active;
#                     """,
#                     [is_active, timezone.now(), procedure_id],
#                 )
#                 row = cursor.fetchone()

#             if not row:
#                 return ApiResponse.not_found_error('False', 'Procedure not found')

#             response_data = {
#                 "message": "Status updated successfully",
#                 "procedure_id": row[0],
#                 "is_active": row[1],
#             }
#             return ApiResponse.success("True", "type_2", response_data)

#         except Exception as e:
#             return ApiResponse.exception_error('false',str(e))


# # class MachineListView(APIView):
# #     """Get all machines for dropdown"""

# #     def get(self, request):
# #         try:
# #             with connection.cursor() as cursor:
# #                 cursor.execute(
# #                     """
# #                     SELECT mm.id, mm.model_id, mm.machine_name
# #                     FROM model_master mm
# #                     INNER JOIN asset_category ac ON mm.asset_category_id = ac.id
# #                     WHERE ac.id = 1
                            
# #                             """
# #                 )
# #                 rows = cursor.fetchall()

# #             machines = [
# #                 {"id": row[0], "model_id": row[1], "machine_name": row[2]} for row in rows
# #             ]
# #             # return JsonResponse({"machines": machines}, safe=False)
# #             data = {"machines": machines}
# #             return ApiResponse.success("True", "type_2", data)
# #         except Exception as e:
# #             return ApiResponse.exception_error('false',str(e))



# class MachineListView(APIView):
#     """Get all Maintenance department machines for dropdown"""

#     def get(self, request):
#         try:
#             with connection.cursor() as cursor:
#                 cursor.execute("""
#                     SELECT 
#                         mm.id, 
#                         mm.model_id, 
#                         mm.machine_name
#                     FROM model_master mm
#                     INNER JOIN asset_category ac 
#                         ON mm.asset_category_id = ac.id
#                     INNER JOIN department_mst dm 
#                         ON mm.department = dm.department_id
#                     WHERE LOWER(TRIM(dm.department_name)) = 'maintenance'
#                     ORDER BY mm.machine_name ASC
#                 """)
#                 rows = cursor.fetchall()

#             machines = [
#                 {"id": row[0], "model_id": row[1], "machine_name": row[2]} 
#                 for row in rows
#             ]

#             data = {"machines": machines}
#             return ApiResponse.success("True", "type_2", data)

#         except Exception as e:
#             return ApiResponse.exception_error('false', str(e))



# class AdjustScheduleView(APIView):
#     def post(self, request):
#         try:
#             procedure_id = request.data.get("procedure_id")
#             adjustment = request.data.get("adjustment")  # "+5" / "-5" / "reset"

#             if not procedure_id or adjustment not in ["+5", "-5", "reset"]:
#                 return ApiResponse.validation_error('False', 'procedure_id and adjustment (+5, -5, or reset) are required')

#             with connection.cursor() as cursor:
#                 cursor.execute(
#                     """
#                     SELECT last_schedule, next_schedule, schedule_category
#                     FROM maintenance_procedures
#                     WHERE procedure_id = %s
#                     """,
#                     [procedure_id],
#                 )
#                 row = cursor.fetchone()

#             if not row:
#                 return ApiResponse.not_found_error('False', 'Procedure not found')

#             last_schedule, next_schedule, schedule_category = row

#             if not last_schedule or not schedule_category:
#                 return ApiResponse.validation_error('False', 'Missing schedule or category data')
                
#             # Base schedule calculation
#             last_schedule_date = last_schedule
#             if schedule_category == "Daily":
#                 base_next_schedule = last_schedule_date + timedelta(days=1)
#             elif schedule_category == "Weekly":
#                 base_next_schedule = last_schedule_date + timedelta(weeks=1)
#             elif schedule_category == "Monthly":
#                 base_next_schedule = last_schedule_date + relativedelta(months=1)
#             elif schedule_category == "Quarterly":
#                 base_next_schedule = last_schedule_date + relativedelta(months=3)
#             elif schedule_category == "Yearly":
#                 base_next_schedule = last_schedule_date + relativedelta(years=1)
#             else:
#                 base_next_schedule = last_schedule_date

#             current_adjustment = (
#                 (next_schedule - base_next_schedule).days if next_schedule else 0
#             )

#             if adjustment == "reset":
#                 new_next_schedule = base_next_schedule
#                 new_adjustment = 0
#                 message = "Schedule reset successfully"
#             else:
#                 adjust_days = 5 if adjustment == "+5" else -5

#                 if current_adjustment == adjust_days:
#                     new_next_schedule = base_next_schedule
#                     new_adjustment = 0
#                     message = f"{adjustment} adjustment removed"
#                 elif current_adjustment != 0:
#                     new_next_schedule = base_next_schedule + timedelta(days=adjust_days)
#                     new_adjustment = adjust_days
#                     message = f"Adjustment changed to {adjustment}"
#                 else:
#                     new_next_schedule = base_next_schedule + timedelta(days=adjust_days)
#                     new_adjustment = adjust_days
#                     message = f"Adjusted by {adjustment}"

#             # ✅ Update both next_schedule and updated_at
#             with connection.cursor() as cursor:
#                 cursor.execute(
#                     """
#                     UPDATE maintenance_procedures 
#                     SET next_schedule = %s, updated_at = NOW()
#                     WHERE procedure_id = %s
#                     """,
#                     [new_next_schedule, procedure_id],
#                 )

#             response_data = {
#                 "procedure_id": procedure_id,
#                 "new_next_schedule": new_next_schedule.strftime("%Y-%m-%d"),
#                 "current_adjustment": new_adjustment,
#                 "message": message,
#             }
#             return ApiResponse.success('True','type_2',response_data)
        
#         except Exception as e:
#             return ApiResponse.exception_error('false',str(e))

# class UpdateScheduleView(APIView):
#     def post(self, request):
#         try:
#             procedure_id = request.data.get("procedure_id")
#             last_schedule_str = request.data.get("last_schedule")

#             if not procedure_id or not last_schedule_str:
#                 return ApiResponse.validation_error('False', 'procedure_id and last_schedule are required')

#             try:
#                 last_schedule = datetime.strptime(last_schedule_str, "%Y-%m-%d")
#             except ValueError:
#                 return ApiResponse.validation_error('False', 'last_schedule must be in YYYY-MM-DD format')
            
#             with connection.cursor() as cursor:
#                 cursor.execute(
#                     "SELECT schedule_category FROM maintenance_procedures WHERE procedure_id = %s",
#                     [procedure_id],
#                 )
#                 result = cursor.fetchone()

#             if not result:
#                 return ApiResponse.not_found_error('False', 'Procedure not found')

#             schedule_category = result[0]
#             if not schedule_category:
#                 return ApiResponse.validation_error('False', 'Schedule category not defined for this procedure')

#             # Calculate next_schedule
#             if schedule_category == "Daily":
#                 next_schedule = last_schedule + timedelta(days=1)
#             elif schedule_category == "Weekly":
#                 next_schedule = last_schedule + timedelta(weeks=1)
#             elif schedule_category == "Monthly":
#                 next_schedule = last_schedule + relativedelta(months=1)
#             elif schedule_category == "Quarterly":
#                 next_schedule = last_schedule + relativedelta(months=3)
#             elif schedule_category == "Yearly":
#                 next_schedule = last_schedule + relativedelta(years=1)
#             else:
#                 return ApiResponse.validation_error('False', 'Unsupported schedule category: {schedule_category}')
                

#             # ✅ Update last_schedule, next_schedule, and updated_at
#             with connection.cursor() as cursor:
#                 cursor.execute(
#                     """
#                     UPDATE maintenance_procedures
#                     SET last_schedule = %s,
#                         next_schedule = %s,
#                         updated_at = NOW()
#                     WHERE procedure_id = %s
#                     """,
#                     [last_schedule.date(), next_schedule.date(), procedure_id],
#                 )

#             response_data = {
#                 "procedure_id": procedure_id,
#                 "last_schedule": last_schedule.strftime("%Y-%m-%d"),
#                 "next_schedule": next_schedule.strftime("%Y-%m-%d"),
#                 "message": "Schedule updated successfully",
#             }
#             return ApiResponse.success('True','type_2',response_data)
            
#         except Exception as e:
#             return ApiResponse.exception_error('false',str(e))
        


# class MaintenanceProcedureView(APIView):
#     def post(self, request):
#         try:
#             machine_id = request.data.get("machine_id")
#             procedure_id = request.data.get("procedure_id")
#             schedule_category = request.data.get("schedule_category")
#             description_search = request.data.get("description")

#             if not machine_id:
#                 return ApiResponse.validation_error('False', 'machine_id is required')

#             query = """
#                 SELECT 
#                     mp.procedure_id,
#                     mp.description,
#                     mp.schedule_category,
#                     mp.last_schedule,
#                     mp.next_schedule,
#                     mm.id as machine_id,
#                     mm.model_id,
#                     mm.machine_name,
#                     mp.is_active,
#                     mp.updated_at
#                 FROM maintenance_procedures mp
#                 JOIN model_master mm ON mp.machine_id = mm.id
#                 LEFT JOIN task_board tb ON mp.description = tb.description
#                 WHERE mp.machine_id = %s
#             """
#             params = [machine_id]

#             if schedule_category:
#                 query += " AND mp.schedule_category = %s"
#                 params.append(schedule_category)

#             if description_search:
#                 query += " AND LOWER(mp.description) LIKE %s"
#                 params.append(f"%{description_search.lower()}%")

#             # ✅ Order by updated_at DESC so latest updated is on top
#             query += " ORDER BY mp.updated_at DESC NULLS LAST"

#             with connection.cursor() as cursor:
#                 cursor.execute(query, params)
#                 rows = cursor.fetchall()

#             if not rows:
#                 return ApiResponse.not_found_error('False', 'No data found')

#             procedures = []
#             for row in rows:
#                 (
#                     procedure_id,
#                     description,
#                     schedule_category,
#                     last_schedule,
#                     next_schedule,
#                     machine_id,
#                     model_id,
#                     machine_name,
#                     is_active,
#                     updated_at,
#                 ) = row

#                 schedule = None
#                 if last_schedule:
#                     if schedule_category == "Daily":
#                         schedule = last_schedule + timedelta(days=1)
#                     elif schedule_category == "Weekly":
#                         schedule = last_schedule + timedelta(weeks=1)
#                     elif schedule_category == "Monthly":
#                         schedule = last_schedule + relativedelta(months=1)
#                     elif schedule_category == "Quarterly":
#                         schedule = last_schedule + relativedelta(months=3)
#                     elif schedule_category == "Semi-annual":
#                         schedule = last_schedule + relativedelta(months=6)
#                     elif schedule_category == "Yearly":
#                         schedule = last_schedule + relativedelta(years=1)
#                     elif schedule_category == "Two Years":
#                         schedule = last_schedule + relativedelta(years=2)


#                 action = None
#                 if schedule and next_schedule:
#                     if schedule > next_schedule:
#                         action = False
#                     elif schedule < next_schedule:
#                         action = True

#                 procedures.append(
#                     {
#                         "procedure_id": procedure_id,
#                         "description": description,
#                         "schedule_category": schedule_category,
#                         "last_schedule": (
#                             timezone.localtime(
#                                 last_schedule, timezone.get_current_timezone()
#                             ).strftime("%Y-%m-%d %H:%M:%S")
#                             if last_schedule
#                             else None
#                         ),
#                         "next_schedule": (
#                             timezone.localtime(
#                                 next_schedule, timezone.get_current_timezone()
#                             ).strftime("%Y-%m-%d %H:%M:%S")
#                             if next_schedule
#                             else None
#                         ),
#                         "updated_at": (
#                             timezone.localtime(
#                                 updated_at, timezone.get_current_timezone()
#                             ).strftime("%Y-%m-%d %H:%M:%S")
#                             if updated_at
#                             else None
#                         ),
#                         "machine": {
#                             "id": machine_id,
#                             "model_id": model_id,
#                             "machine_name": machine_name,
#                         },
#                         "is_active": is_active,
#                         "updated_at": (
#                             timezone.localtime(
#                                 updated_at, timezone.get_current_timezone()
#                             ).strftime("%Y-%m-%d %H:%M:%S")
#                             if updated_at
#                             else None
#                         ),
#                         "action": action,
#                     }
#                 )
#             response_data = {
#                 "procedures": procedures
#             }
#             return ApiResponse.success('true','type_2',response_data)
        
#         except Exception as e:
#                 return ApiResponse.exception_error('false',str(e))


# class ScheduleCategoryListView(APIView):
#     """Return hardcoded list of schedule categories for dropdown"""

#     def get(self, request):
#         categories = [
#             'Daily',
#             'Weekly',
#             'Monthly',
#             'Quarterly',
#             'Yearly',
#             'Semi-annual',
#             'Two Years',
#         ]
#         response_data = {"schedule_categories": categories}
#         return ApiResponse.success('true','type_2',response_data)
        


# class UpdateScheduleCategoryView(APIView):
#     """Update schedule_category for a maintenance procedure"""

#     def post(self, request):
        
#         procedure_id = request.data.get("procedure_id")
#         schedule_category = request.data.get("schedule_category")

#         # Validate input
#         if not procedure_id or not schedule_category:

#             return ApiResponse.validation_error('False', 'procedure_id and schedule_category are required')

#         # Allowed categories (as per frontend)
#         allowed_categories = [
#             "Daily",
#             "Weekly",
#             "Monthly",
#             "Quarterly",
#             "Yearly",
#             "Semi-annual",
#             "Two Years",
#         ]

#         if schedule_category not in allowed_categories:
#             return ApiResponse.validation_error('False', 'Invalid schedule_category. Must be one of {', '.join(allowed_categories)}')

#         try:
#             with connection.cursor() as cursor:
#                 cursor.execute(
#                     """
#                     UPDATE maintenance_procedures
#                     SET schedule_category = %s, updated_at = %s
#                     WHERE procedure_id = %s
#                     RETURNING procedure_id, schedule_category;
#                     """,
#                     [schedule_category, timezone.now(), procedure_id],
#                 )
#                 row = cursor.fetchone()

#             if not row:
#                 return ApiResponse.not_found_error('False', 'Procedure not found')
#             response_data = {
#                 "message": "Schedule category updated successfully",
#                 "procedure_id": row[0],
#                 "schedule_category": row[1],
#             }
#             return ApiResponse.success('true','type_2',response_data)
            
#         except Exception as e:
#             return ApiResponse.exception_error('false',str(e))