from rest_framework.views import APIView
from django.http import JsonResponse
from maintenance.utils.user_util import *
import json
import logging
import mimetypes
from django.db.models import Sum, F, ExpressionWrapper, DurationField, Avg
import os
from django.http import FileResponse
from maintenance.utils.maintenance_dashboard_utils import *
from .models import *
from .serializers import *
from datetime import timedelta, date
from django.utils import timezone
import calendar
from django.db.models import Q
from django.db.models.functions import TruncMonth
import datetime
import random
from datetime import timedelta
from django.utils.timezone import now
from rest_framework.parsers import MultiPartParser, FormParser
from smart_maintenance.response  import *

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.DEBUG)


class UserListView(APIView):
    def get(self, request):
        try:
            users = fetch_all_users()
            return ApiResponse.success('True','type_2',users)
        except Exception as e:
            logger.error(f"Error in UserListView API: {str(e)}", exc_info=True)
            return ApiResponse.exception_error('false', str(e))


class FilterUserView(APIView):
    def post(self, request):
        try:
            filters = request.data

            def extract_ids(value):
                if isinstance(value, list):
                    return [
                        v["id"] if isinstance(v, dict) and "id" in v else v
                        for v in value
                    ]
                elif isinstance(value, dict) and "id" in value:
                    return [value["id"]]
                elif value is not None:
                    return [value]
                return []

            plant = extract_ids(filters.get("Plant"))
            area = extract_ids(filters.get("Area"))
            usertype = extract_ids(filters.get("Type"))
            isactive = extract_ids(filters.get("Status"))
            department = extract_ids(filters.get("Department"))
            username = extract_ids(filters.get("User"))

            query = """
            SELECT 
                u.id, 
                u.username, 
                u.gender, 
                u.isactive, 
                ut.user_type AS usertype,
                ut.id AS userTypeId,
                ud.designation_name AS designation,
                ud.designation_id AS designationId,
                u.address, 
                ue.employment_type AS employment_type,
                u.email, 
                u.contact,
                u.dob, 
                ARRAY_AGG(DISTINCT am.area_name) AS area_name,
                ARRAY_AGG(DISTINCT am.area_id) AS area_ids,
                u.employee_id,
                ARRAY_AGG(DISTINCT pm.plant_name) AS plant_name,
                ARRAY_AGG(DISTINCT pm.plant_id) AS plant_ids,
                ARRAY_AGG(DISTINCT dm.department_name) AS department_name,
                ARRAY_AGG(DISTINCT dm.department_id) AS department,
                u.blood_group AS blood_group_id

            FROM 
                users_mst u
            LEFT JOIN user_type ut ON u.usertype = ut.id
            LEFT JOIN designation_mst ud ON u.designation = ud.designation_id
            LEFT JOIN employment_mst ue ON u.employment_type = ue.employment_id
            LEFT JOIN users_plants upl ON u.id = upl.user_id
            LEFT JOIN plant_mst pm ON upl.plant_id = pm.plant_id
            LEFT JOIN user_area ua ON u.id = ua.user_id
            LEFT JOIN area_mst am ON ua.area_id = am.area_id
            LEFT JOIN user_department usd ON u.id =usd.user_id
            LEFT JOIN department_mst dm ON usd.dept_id=dm.department_id
            WHERE 1=1
            """

            params = []

            if plant:
                query += f" AND upl.plant_id IN ({','.join(['%s'] * len(plant))})"
                params.extend(plant)

            if area:
                query += f" AND ua.area_id IN ({','.join(['%s'] * len(area))})"
                params.extend(area)

            if usertype:
                query += f" AND u.usertype IN ({','.join(['%s'] * len(usertype))})"
                params.extend(usertype)

            if isactive:
                query += f" AND u.isactive IN ({','.join(['%s'] * len(isactive))})"
                params.extend(isactive)

            if department:
                query += f" AND usd.dept_id IN ({','.join(['%s'] * len(department))})"
                params.extend(department)

            if username:
                query += f" AND u.id IN ({','.join(['%s'] * len(username))})"
                params.extend(username)

            query += """
        GROUP BY 
            u.id, u.username, u.gender, u.isactive, ut.user_type, ut.id, 
            ud.designation_name, ud.designation_id,
            u.address, ue.employment_type, u.email, u.contact, 
            u.employee_id,u.blood_group,u.dob
        ORDER BY u.updated_at DESC
"""

            with connection.cursor() as cursor:
                cursor.execute(query, params)
                columns = [col[0] for col in cursor.description]
                rows = cursor.fetchall()

            result = [dict(zip(columns, row)) for row in rows]
            return ApiResponse.success('True','type_2', result)

        except Exception as e:
            return ApiResponse.exception_error('false', str(e))

class MaintenanceDashboard(APIView):
    def post(self, request):
        try:
            # get plant_id from request body
            plant_id = request.data.get("plant_id")

            if not plant_id:
                return ApiResponse.validation_error('False','plant_id is required.')
                
            # total users (no plant filter)
            with connection.cursor() as cursor:
                cursor.execute("SELECT COUNT(*) FROM users_mst WHERE isactive = TRUE;")
                total_users = cursor.fetchone()[0]

                # total machines
                cursor.execute(
                    "SELECT COUNT(*) FROM model_master WHERE model_plant = %s;",
                    [plant_id],
                )
                total_machines = cursor.fetchone()[0]

                # breakdown machines
                cursor.execute(
                    """
                    SELECT COUNT(*)
                    FROM task_board tb
                    JOIN model_master mm ON tb.asset_master_id = mm.id
                    WHERE tb.maintanence_type = 1
                    AND tb.is_active = TRUE
                    AND mm.model_plant = %s 
                    AND tb.status != 3
                """,
                    [plant_id],
                )
                breakdown_machines = cursor.fetchone()[0]

                # pending
                cursor.execute(
                    """
                    SELECT COUNT(*)
                    FROM task_board tb
                    JOIN model_master mm ON tb.asset_master_id = mm.id
                    AND tb.status IN (0, 1, 2)
                    AND mm.model_plant = %s;
                """,
                    [plant_id],
                )
                pending_count = cursor.fetchone()[0]

                def seconds_to_hours(seconds):
                    return round(seconds / 3600, 2)  # 2 decimal places

                
                cursor.execute("""
                    SELECT mttr, mtbf 
                    FROM mttr_mtbf_limits 
                    WHERE plant= %s
                    ORDER BY created_at DESC 
                    LIMIT 1 
                """,[plant_id])
                targets = cursor.fetchone()
                
                if targets:
                    mttr_target = targets[0] 
                    mtbf_target = targets[1] 
                else:
                    mttr_target = 0
                    mtbf_target = 0

                # MTBF
                # ---- MTBF (Correct, Year Filter, Same-asset consecutive failures) ----
                cursor.execute("""
                    WITH ordered_failures AS (
                        SELECT
                            tb.asset_master_id,
                            tb.assigned_at AS failure_time,
                            LEAD(tb.assigned_at) OVER (
                                PARTITION BY tb.asset_master_id
                                ORDER BY tb.assigned_at
                            ) AS next_failure_time
                        FROM task_board tb
                        JOIN model_master mm ON tb.asset_master_id = mm.id
                        WHERE mm.model_plant = %s
                        AND tb.maintanence_type = 1
                        AND tb.assigned_at IS NOT NULL
                        AND EXTRACT(YEAR FROM tb.assigned_at) = EXTRACT(YEAR FROM CURRENT_DATE)
                    ),
                    uptime_intervals AS (
                        SELECT 
                            EXTRACT(EPOCH FROM (next_failure_time - failure_time)) AS uptime_seconds
                        FROM ordered_failures
                        WHERE next_failure_time IS NOT NULL
                    )
                    SELECT 
                        CASE 
                            WHEN COUNT(*) > 0 THEN AVG(uptime_seconds)
                            ELSE 0
                        END AS mtbf_seconds
                    FROM uptime_intervals;
                """, [plant_id])

                row = cursor.fetchone()
                mtbf_seconds = row[0] or 0
                mtbf_value = seconds_to_hours(mtbf_seconds)




                # MTTR
                # ---- MTTR (Correct, Year + Completed Status) ----
                cursor.execute("""
                    SELECT
                        SUM(EXTRACT(EPOCH FROM (tb.completed_at - tb.assigned_at))) AS total_downtime_seconds,
                        COUNT(*) AS failure_count,
                        CASE 
                            WHEN COUNT(*) > 0 THEN 
                                SUM(EXTRACT(EPOCH FROM (tb.completed_at - tb.assigned_at))) / COUNT(*)
                            ELSE 0
                        END AS mttr_seconds
                    FROM task_board tb
                    JOIN model_master mm ON tb.asset_master_id = mm.id
                    WHERE mm.model_plant = %s
                    AND tb.maintanence_type = 1        -- Breakdown only
                    AND tb.status = 3                  -- Completed ticket
                    AND tb.assigned_at IS NOT NULL
                    AND tb.completed_at IS NOT NULL
                    AND tb.completed_at > tb.assigned_at
                    AND EXTRACT(YEAR FROM tb.assigned_at) = EXTRACT(YEAR FROM CURRENT_DATE);
                """, [plant_id])

                row = cursor.fetchone()
                mttr_seconds = row[2] or 0
                mttr_value = seconds_to_hours(mttr_seconds)



                # regular maintenance
                cursor.execute(
                    """
                    SELECT COUNT(*)
                    FROM task_board tb
                    JOIN model_master mm ON tb.asset_master_id = mm.id
                    WHERE tb.maintanence_type = 2
                    AND tb.is_active = TRUE
                    AND mm.model_plant = %s
                    AND tb.status !=3
                """,
                    [plant_id],
                )
                regular_maintenance_machines = cursor.fetchone()[0]

                cursor.execute("""
                    SELECT COUNT(*) AS rm_missed_this_month
                    FROM task_board tb
                    JOIN model_master mm ON tb.asset_master_id = mm.id
                    WHERE mm.model_plant = %s
                    AND tb.status = 0
                    AND tb.assigned_at::date < CURRENT_DATE
                    AND DATE_TRUNC('month', tb.assigned_at) = DATE_TRUNC('month', CURRENT_DATE);
                """, [plant_id])
                rm_missed_this_month = cursor.fetchone()[0]


                today = timezone.now().date()
                current_month_start = today.replace(day=1)
                last_day = calendar.monthrange(today.year, today.month)[1]
                current_month_end = today.replace(day=last_day)

                # weekly data
                weekly_data = []
                week_start = current_month_start
                week_number = 1

                while week_start <= current_month_end:
                    week_end = week_start + timedelta(days=6)
                    if week_end > current_month_end:
                        week_end = current_month_end

                    with connection.cursor() as cursor:
                        # weekly breakdown
                        cursor.execute(
                            """
                            SELECT COUNT(*)
                            FROM task_board tb
                            JOIN model_master mm ON tb.asset_master_id = mm.id
                            WHERE tb.maintanence_type = 1
                            AND tb.is_active = TRUE
                            AND tb.date BETWEEN %s AND %s
                            AND mm.model_plant = %s;
                        """,
                            [week_start, week_end, plant_id],
                        )
                        weekly_breakdowns = cursor.fetchone()[0]

                        # weekly preventive maintenance
                        cursor.execute(
                            """
                            SELECT COUNT(*)
                            FROM task_board tb
                            JOIN model_master mm ON tb.asset_master_id = mm.id
                            WHERE tb.maintanence_type = 2
                            AND tb.is_active = TRUE
                            AND tb.date BETWEEN %s AND %s
                            AND mm.model_plant = %s;
                        """,
                            [week_start, week_end, plant_id],
                        )
                        weekly_regular_maintenance = cursor.fetchone()[0]

                    weekly_data.append(
                        {
                            "week_number": week_number,
                            "week_start": week_start,
                            "week_end": week_end,
                            "breakdown_machines": weekly_breakdowns,
                            "regular_maintenance_machines": weekly_regular_maintenance,
                        }
                    )

                    week_number += 1
                    week_start = week_end + timedelta(days=1)

            # top 3 machines
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT 
                        mm.id AS machine_id,
                        mm.model_id,
                        mm.machine_name,
                        SUM(tb.completed_at - tb.started_at) AS total_breakdown_time
                    FROM task_board tb
                    JOIN model_master mm ON tb.asset_master_id = mm.id
                    WHERE tb.completed_at IS NOT NULL
                    AND mm.model_plant = %s
                    GROUP BY mm.id, mm.model_id, mm.machine_name
                    ORDER BY total_breakdown_time DESC
                    LIMIT 3;
                """,
                    [plant_id],
                )
                rows = cursor.fetchall()
                top_3_machines = [
                    {
                        "asset_master_id": r[0],
                        "asset_master__model_id": r[1],
                        "asset_master__machine_name": r[2],
                        "total_breakdown": format_duration(r[3]),
                    }
                    for r in rows
                ]

                year = today.year
                breakdown_mttr_map = get_mttr_map("Breakdown", year,plant_id)
                regular_mttr_map = get_mttr_map("Preventive Maintenance", year,plant_id)
                mttr_result = [
                    {
                        "month": datetime.date(year, m, 1).strftime("%B %Y"),
                        "breakdown_mttr": breakdown_mttr_map.get(m, "00:00:00"),
                        "regular_maintenance_mttr": regular_mttr_map.get(m, "00:00:00"),
                    }
                    for m in range(1, 13)
                ]

                mtbf_map = get_mtbf_map(year,plant_id)
                mtbf_result = [
                    {
                        "month": datetime.date(year, m, 1).strftime("%B %Y"),
                        "breakdown_mtbf": mtbf_map.get(m, "00:00:00"),
                    }
                    for m in range(1, 13)
                ]

                # top faults
                query = """
                    SELECT
                        fm.fault_id,
                        fm.fault_name,
                        COUNT(tb.task_id) AS fault_count
                    FROM task_board tb
                    JOIN fault_mst fm ON tb.description = fm.fault_name
                    JOIN model_master mm ON tb.asset_master_id = mm.id
                    WHERE tb.description IS NOT NULL
                    AND fm.is_active = TRUE
                    AND mm.model_plant = %s
                    GROUP BY fm.fault_id, fm.fault_name
                    ORDER BY fault_count DESC
                    LIMIT 10;
                """
           
            with connection.cursor() as cursor:
                cursor.execute(query, [plant_id])
                top_faults = [
                    {"fault_id": r[0], "fault_name": r[1], "fault_count": r[2]}
                    for r in cursor.fetchall()
                ]

                # aging tickets
                last_7_days_start = today - timedelta(days=6)
                two_to_three_weeks_start = today - timedelta(days=21)
                two_to_three_weeks_end = today - timedelta(days=7)
                with connection.cursor() as cursor:
                    cursor.execute(
                        """
                        SELECT tb.assigned_at
                        FROM task_board tb
                        JOIN model_master mm ON tb.asset_master_id = mm.id
                        WHERE tb.status = 0
                        AND mm.model_plant = %s;
                    """,
                        [plant_id],
                    )
                    ticket_dates = [r[0].date() for r in cursor.fetchall()]

                aging_ticket_counts = {
                    "less_than_a_week": 0,
                    "two_to_three_weeks": 0,
                    "more_than_three_weeks": 0,
                    "total_pending": len(ticket_dates),
                }
                for d in ticket_dates:
                    if d >= last_7_days_start:
                        aging_ticket_counts["less_than_a_week"] += 1
                    elif two_to_three_weeks_start <= d < two_to_three_weeks_end:
                        aging_ticket_counts["two_to_three_weeks"] += 1
                    elif d < two_to_three_weeks_start:
                        aging_ticket_counts["more_than_three_weeks"] += 1

            data = {
                "total_employees": total_users,
                "total_machines": total_machines,
                "pending_count": pending_count,
                "mtbf_target": mtbf_target,  # Updated: from backend
                "mtbf_actual": mtbf_value,
                "mttr_target": mttr_target,  # Updated: from backend
                "mttr_actual": mttr_value,
                "total_breakdown_machines": breakdown_machines,
                "total_regular_maintenance_machines": regular_maintenance_machines,
                "rm_missed_this_month": rm_missed_this_month,
                "weekly_maintenance_report": weekly_data,
                "top_3_machines_least_breakdown_time": top_3_machines,
                "mttr_value": mttr_result,
                "mtbf_value": mtbf_result,
                "top_faults": top_faults,
                "aging_ticket_counts": aging_ticket_counts,
            }

            return ApiResponse.success('True','type_2',data)

        except Exception as e:
            logger.error(f"Error in MaintenanceDashboard API: {str(e)}", exc_info=True)
            return ApiResponse.exception_error('false', str(e))





def create_dummy_breakdown_tasks(request):
    try:
        asset_ids = [171, 162, 172, 174, 177]
        user_ids = [83, 93, 92, 90]
        maint_type = MaintanenceTypeMst.objects.get(service_id=1)

        created_by = UsersMst.objects.get(id=83)

        for _ in range(50):
            asset = ModelMaster.objects.get(id=random.choice(asset_ids))
            user = UsersMst.objects.get(id=random.choice(user_ids))
            status = random.choice([0, 1, 2])

            task = TaskBoard(
                asset_master=asset,
                assigned_to=user,
                maintanence_type=maint_type,
                status=status,
                is_active=True,
                is_scheduled=False,
                created_by=created_by,
                date=now().date(),
                description="Dummy breakdown task",
                created_at=now(),
                updated_at=now(),
            )

            if status in [1, 2]:
                task.started_at = now() - timedelta(hours=random.randint(1, 8))

            if status == 2:
                task.completed_at = task.started_at + timedelta(
                    hours=random.randint(1, 4)
                )

            task.save()
        response_data = {'message':'50 dummy breakdown tasks created successfully.'}
        return ApiResponse.created('True','type_2',response_data)
    
    except Exception as e:
        return ApiResponse.exception_error('false', str(e))


class UserCreateView(APIView):
    parser_classes = [MultiPartParser, FormParser]

    def save_file(self, file, user_id, name):

        if not file:
            return None

        unique_filename = f"{uuid.uuid4().hex}_{file.name}"

        if name == "medical_certificate":
            folder_name = "medical_certificate"
        else:
            folder_name = "other_documents"

        date_folder = timezone.now().strftime("%d%m%Y")
        upload_dir = os.path.join(
            settings.MEDIA_ROOT, date_folder, str(user_id), folder_name
        )
        os.makedirs(upload_dir, exist_ok=True)

        file_path = os.path.join(upload_dir, unique_filename)

        with open(file_path, "wb+") as destination:
            for chunk in file.chunks():
                destination.write(chunk)

        return {
            "filename": unique_filename,
            "filetype": file.content_type,
            "filepath": f"{date_folder}/{str(user_id)}/{folder_name}/{unique_filename}",
            "file_size": file.size,
        }

    def post(self, request):
        try:
            data = request.data
            files = request.FILES

            print(data,'data------1')

        except json.JSONDecodeError:
            return ApiResponse.validation_error('False', 'Invalid JSON format')
        
        user_id = request.META.get("HTTP_X_USER_ID")
        username = request.META.get("HTTP_X_USERNAME")

        if not user_id or not username:
            logger.warning(
                "Missing authentication headers: HTTP_X_USER_ID or HTTP_X_USERNAME"
            )
            
            return ApiResponse.authentication_error('False', 'Missing required authentication headers.')
                 
        logger.info(f"User {user_id} ({username}) is performing user upsert")

        plant = data.get("plant", [])
        area = data.get("area", [])
        if isinstance(area, str):
            try:
                area = json.loads(area)
            except json.JSONDecodeError:
                return ApiResponse.validation_error('False', "Invalid format for 'area'. Expected a JSON array.")
             

        if isinstance(plant, str):
            try:
                plant = json.loads(plant)
            except json.JSONDecodeError:
                return ApiResponse.validation_error('False', "Invalid format for 'plant'. Expected a JSON array.")
                

        if not isinstance(area, list) or not isinstance(plant, list):
            return ApiResponse.validation_error('False', "Both 'area' and 'plant' must be provided as lists.")
        
        try:

            target_user_id = data.get("id")

            response, status_code = upsert_user(
                data,
                user_id=target_user_id,
                current_user={"id": user_id, "username": username},
                files=files,
                save_file=self.save_file,
            )

            return ApiResponse.success('True','type_2',response)
        except Exception as e:
            return ApiResponse.exception_error('false', str(e))


class OtherDocumentView(APIView):
    def post(self, request):
        user_id = request.data.get("user_id")
        file_type = "other_documents"

        if not user_id:
            return ApiResponse.validation_error('False', 'Missing user_id')
                  
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT file_name, file_path, file_type
                FROM user_document_mst 
                WHERE user_id = %s AND name = %s AND isactive = TRUE
                LIMIT 1
            """,
                [user_id, file_type],
            )
            row = cursor.fetchone()

        if not row:
            return ApiResponse.not_found_error('False', 'Other document not found')
           

        file_name, file_path, db_type = row
        absolute_path = os.path.join(settings.MEDIA_ROOT, file_path)

        if not os.path.isfile(absolute_path):
            logger.warning(f"File not found on server: {absolute_path}")
            return ApiResponse.not_found_error('False', 'File not found on server')
            

        mime_type = db_type if "/" in db_type else mimetypes.guess_type(file_name)[0]
        if not mime_type:
            mime_type = "application/octet-stream"

        try:
            response = FileResponse(
                open(absolute_path, "rb"),
                as_attachment=True,
                filename=file_name,
                content_type=mime_type,
            )
            response["X-File-Type"] = db_type
            return response

        except Exception as e:
            logger.error(f"Error serving the file: {e}", exc_info=True)
            return ApiResponse.exception_error('false',str(e))
            # return JsonResponse(
            #     {"error": "An error occurred while serving the file"}, status=500
            # )


class MedDocView(APIView):
    def post(self, request):
        user_id = request.data.get("user_id")
        if not user_id:
            return ApiResponse.validation_error('False', "Missing user_id")
            # return JsonResponse({"error": "Missing user_id"}, status=400)

        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT file_name, file_path, file_type
                FROM user_document_mst 
                WHERE user_id = %s 
                  AND name = %s 
                  AND isactive = TRUE
                LIMIT 1
            """,
                [user_id, "medical_certificate"],
            )
            row = cursor.fetchone()

        if not row:
            return ApiResponse.not_found_error('False', "Medical certificate not found")
            # return JsonResponse({"error": "Medical certificate not found"}, status=404)

        file_name, file_path, db_type = row
        absolute_path = os.path.join(settings.MEDIA_ROOT, file_path)
        if not os.path.isfile(absolute_path):
            logger.warning(f"File not found on server: {absolute_path}")
            return ApiResponse.not_found_error('False', "File not found on server")
            # return JsonResponse({"error": "File not found on server"}, status=404)

        mime_type = db_type if "/" in db_type else mimetypes.guess_type(file_name)[0]
        if not mime_type:
            mime_type = "application/octet-stream"

        try:
            resp = FileResponse(
                open(absolute_path, "rb"),
                as_attachment=True,
                filename=file_name,
                content_type=mime_type,
            )
            resp["X-File-Type"] = db_type
            return resp

        except Exception as e:
            logger.error(f"Error serving the file: {e}", exc_info=True)
            return ApiResponse.exception_error('false',str(e))
            # return JsonResponse(
            #     {"error": "An error occurred while serving the file"}, status=500
            # )


class BloodGroupApi(APIView):
    def get(self, request):
        try:
            blood_group_objs = BloodGroup.objects.all()
            serialize = BloodGroupSerializer(blood_group_objs, many=True)
            # return JsonResponse({"data": serialize.data}, status=200)
            return ApiResponse.success('True','type_2',serialize.data)

        except Exception as e:
            logger.error(f"Error in BloodGroup API: {str(e)}", exc_info=True)
            return ApiResponse.exception_error('false', str(e))



# class MaintenanceDashboard(APIView):
#     def post(self, request):
#         try:
#             # get plant_id from request body
#             plant_id = request.data.get("plant_id")

#             if not plant_id:
#                 return ApiResponse.validation_error('False','plant_id is required.')
                
#             # total users (no plant filter)
#             with connection.cursor() as cursor:
#                 cursor.execute("SELECT COUNT(*) FROM users_mst WHERE isactive = TRUE;")
#                 total_users = cursor.fetchone()[0]

#                 # total machines
#                 cursor.execute(
#                     "SELECT COUNT(*) FROM model_master WHERE model_plant = %s;",
#                     [plant_id],
#                 )
#                 total_machines = cursor.fetchone()[0]

#                 # breakdown machines
#                 cursor.execute(
#                     """
#                     SELECT COUNT(*)
#                     FROM task_board tb
#                     JOIN model_master mm ON tb.asset_master_id = mm.id
#                     WHERE tb.maintanence_type = 1
#                     AND tb.is_active = TRUE
#                     AND mm.model_plant = %s
#                     AND tb.status != 3
#                 """,
#                     [plant_id],
#                 )
#                 breakdown_machines = cursor.fetchone()[0]

#                 # pending
#                 cursor.execute(
#                     """
#                     SELECT COUNT(*)
#                     FROM task_board tb
#                     JOIN model_master mm ON tb.asset_master_id = mm.id
#                     AND tb.status IN (0, 1, 2)
#                     AND mm.model_plant = %s;
#                 """,
#                     [plant_id],
#                 )
#                 pending_count = cursor.fetchone()[0]

#                 def seconds_to_hours(seconds):
#                     return round(seconds / 3600, 2) 
                
#                 cursor.execute("""
#                     SELECT mttr, mtbf 
#                     FROM mttr_mtbf_limits 
#                     ORDER BY created_at DESC 
#                     LIMIT 1
#                 """)
#                 targets = cursor.fetchone()
                
#                 if targets:
#                     mttr_target = targets[0]  
#                     mtbf_target = targets[1]  
#                 else:
#                     mttr_target = 0
#                     mtbf_target = 0

#                 # MTBF
#                 cursor.execute("""
#                     WITH failures AS (
#                         SELECT 
#                             tb.asset_master_id,
#                             tb.assigned_at,
#                             LEAD(tb.assigned_at) OVER (PARTITION BY tb.asset_master_id ORDER BY tb.assigned_at) AS next_assigned
#                         FROM task_board tb
#                         JOIN model_master mm ON tb.asset_master_id = mm.id
#                         WHERE mm.model_plant = %s
#                     )
#                     SELECT AVG(EXTRACT(EPOCH FROM (next_assigned - assigned_at))) AS mtbf_hours
#                     FROM failures
#                     WHERE next_assigned IS NOT NULL;
#                 """, [plant_id])
#                 mtbf_seconds = cursor.fetchone()[0]

#                 mtbf_value = seconds_to_hours(float(mtbf_seconds)) if mtbf_seconds else 0
#                 # mtbf_value = str(timedelta(seconds=float(mtbf_seconds))) if mtbf_seconds else "00:00:00"


#                 # MTTR
#                 cursor.execute("""
#                     SELECT AVG(EXTRACT(EPOCH FROM (tb.completed_at - tb.assigned_at))) AS mttr_hours
#                     FROM task_board tb
#                     JOIN model_master mm ON tb.asset_master_id = mm.id
#                     WHERE mm.model_plant = %s
#                     AND tb.completed_at IS NOT NULL
#                     AND tb.started_at IS NOT NULL
#                     AND tb.completed_at > tb.assigned_at;
#                 """, [plant_id])
#                 mttr_seconds = cursor.fetchone()[0]
#                 mttr_value = seconds_to_hours(float(mttr_seconds)) if mttr_seconds else 0
#                 # mttr_value = str(timedelta(seconds=float(mttr_seconds))) if mttr_seconds else "00:00:00"


#                 # regular maintenance
#                 cursor.execute(
#                     """
#                     SELECT COUNT(*)
#                     FROM task_board tb
#                     JOIN model_master mm ON tb.asset_master_id = mm.id
#                     WHERE tb.maintanence_type = 2
#                     AND tb.is_active = TRUE
#                     AND mm.model_plant = %s
#                     AND tb.status !=3
#                 """,
#                     [plant_id],
#                 )
#                 regular_maintenance_machines = cursor.fetchone()[0]

#                 cursor.execute("""
#                     SELECT COUNT(*) AS rm_missed_this_month
#                     FROM task_board tb
#                     JOIN model_master mm ON tb.asset_master_id = mm.id
#                     WHERE mm.model_plant = %s
#                     AND tb.status = 0
#                     AND tb.assigned_at::date < CURRENT_DATE
#                     AND DATE_TRUNC('month', tb.assigned_at) = DATE_TRUNC('month', CURRENT_DATE);
#                 """, [plant_id])
#                 rm_missed_this_month = cursor.fetchone()[0]


#             today = timezone.now().date()
#             current_month_start = today.replace(day=1)
#             last_day = calendar.monthrange(today.year, today.month)[1]
#             current_month_end = today.replace(day=last_day)

#             # weekly data
#             weekly_data = []
#             week_start = current_month_start
#             week_number = 1

#             while week_start <= current_month_end:
#                 week_end = week_start + timedelta(days=6)
#                 if week_end > current_month_end:
#                     week_end = current_month_end

#                 with connection.cursor() as cursor:
#                     # weekly breakdown
#                     cursor.execute(
#                         """
#                         SELECT COUNT(*)
#                         FROM task_board tb
#                         JOIN model_master mm ON tb.asset_master_id = mm.id
#                         WHERE tb.maintanence_type = 1
#                         AND tb.is_active = TRUE
#                         AND tb.date BETWEEN %s AND %s
#                         AND mm.model_plant = %s;
#                     """,
#                         [week_start, week_end, plant_id],
#                     )
#                     weekly_breakdowns = cursor.fetchone()[0]

#                     # weekly preventive maintenance
#                     cursor.execute(
#                         """
#                         SELECT COUNT(*)
#                         FROM task_board tb
#                         JOIN model_master mm ON tb.asset_master_id = mm.id
#                         WHERE tb.maintanence_type = 2
#                         AND tb.is_active = TRUE
#                         AND tb.date BETWEEN %s AND %s
#                         AND mm.model_plant = %s;
#                     """,
#                         [week_start, week_end, plant_id],
#                     )
#                     weekly_regular_maintenance = cursor.fetchone()[0]

#                 weekly_data.append(
#                     {
#                         "week_number": week_number,
#                         "week_start": week_start,
#                         "week_end": week_end,
#                         "breakdown_machines": weekly_breakdowns,
#                         "regular_maintenance_machines": weekly_regular_maintenance,
#                     }
#                 )

#                 week_number += 1
#                 week_start = week_end + timedelta(days=1)

#             # top 3 machines
#             with connection.cursor() as cursor:
#                 cursor.execute(
#                     """
#                     SELECT 
#                         mm.id AS machine_id,
#                         mm.model_id,
#                         mm.machine_name,
#                         SUM(tb.completed_at - tb.started_at) AS total_breakdown_time
#                     FROM task_board tb
#                     JOIN model_master mm ON tb.asset_master_id = mm.id
#                     WHERE tb.completed_at IS NOT NULL
#                     AND mm.model_plant = %s
#                     GROUP BY mm.id, mm.model_id, mm.machine_name
#                     ORDER BY total_breakdown_time DESC
#                     LIMIT 3;
#                 """,
#                     [plant_id],
#                 )
#                 rows = cursor.fetchall()
#                 top_3_machines = [
#                     {
#                         "asset_master_id": r[0],
#                         "asset_master__model_id": r[1],
#                         "asset_master__machine_name": r[2],
#                         "total_breakdown": format_duration(r[3]),
#                     }
#                     for r in rows
#                 ]

#             year = today.year
#             breakdown_mttr_map = get_mttr_map("breakdown", year)
#             regular_mttr_map = get_mttr_map("preventive  maintenance", year)
#             mttr_result = [
#                 {
#                     "month": datetime.date(year, m, 1).strftime("%B %Y"),
#                     "breakdown_mttr": breakdown_mttr_map.get(m, "00:00:00"),
#                     "regular_maintenance_mttr": regular_mttr_map.get(m, "00:00:00"),
#                 }
#                 for m in range(1, 13)
#             ]

#             mtbf_map = get_mtbf_map(year)
#             mtbf_result = [
#                 {
#                     "month": datetime.date(year, m, 1).strftime("%B %Y"),
#                     "breakdown_mtbf": mtbf_map.get(m, "00:00:00"),
#                 }
#                 for m in range(1, 13)
#             ]

#             # top faults
#             query = """
#                 SELECT
#                     fm.fault_id,
#                     fm.fault_name,
#                     COUNT(tb.task_id) AS fault_count
#                 FROM task_board tb
#                 JOIN fault_mst fm ON tb.description = fm.fault_name
#                 JOIN model_master mm ON tb.asset_master_id = mm.id
#                 WHERE tb.description IS NOT NULL
#                 AND fm.is_active = TRUE
#                 AND mm.model_plant = %s
#                 GROUP BY fm.fault_id, fm.fault_name
#                 ORDER BY fault_count DESC
#                 LIMIT 10;
#             """
#             with connection.cursor() as cursor:
#                 cursor.execute(query, [plant_id])
#                 top_faults = [
#                     {"fault_id": r[0], "fault_name": r[1], "fault_count": r[2]}
#                     for r in cursor.fetchall()
#                 ]

#             # aging tickets
#             last_7_days_start = today - timedelta(days=6)
#             two_to_three_weeks_start = today - timedelta(days=21)
#             two_to_three_weeks_end = today - timedelta(days=7)
#             with connection.cursor() as cursor:
#                 cursor.execute(
#                     """
#                     SELECT tb.assigned_at
#                     FROM task_board tb
#                     JOIN model_master mm ON tb.asset_master_id = mm.id
#                     WHERE tb.status = 0
#                     AND mm.model_plant = %s;
#                 """,
#                     [plant_id],
#                 )
#                 ticket_dates = [r[0].date() for r in cursor.fetchall()]

#             aging_ticket_counts = {
#                 "less_than_a_week": 0,
#                 "two_to_three_weeks": 0,
#                 "more_than_three_weeks": 0,
#                 "total_pending": len(ticket_dates),
#             }
#             for d in ticket_dates:
#                 if d >= last_7_days_start:
#                     aging_ticket_counts["less_than_a_week"] += 1
#                 elif two_to_three_weeks_start <= d < two_to_three_weeks_end:
#                     aging_ticket_counts["two_to_three_weeks"] += 1
#                 elif d < two_to_three_weeks_start:
#                     aging_ticket_counts["more_than_three_weeks"] += 1

#             data = {
#                 "total_employees": total_users,
#                 "total_machines": total_machines,
#                 "pending_count": pending_count,
#                 "mtbf_target": 100,
#                 "mtbf_actual": mtbf_value,
#                 "mttr_target": 100,
#                 "mttr_actual": mttr_value,
#                 "total_breakdown_machines": breakdown_machines,
#                 "total_regular_maintenance_machines": regular_maintenance_machines,
#                 "rm_missed_this_month":rm_missed_this_month,
#                 "weekly_maintenance_report": weekly_data,
#                 "top_3_machines_least_breakdown_time": top_3_machines,
#                 "mttr_value": mttr_result,
#                 "mtbf_value": mtbf_result,
#                 "top_faults": top_faults,
#                 "aging_ticket_counts": aging_ticket_counts,
#             }

#             return ApiResponse.success('True','type_2',data)

#         except Exception as e:
#             logger.error(f"Error in MaintenanceDashboard API: {str(e)}", exc_info=True)
#             return ApiResponse.exception_error('false', str(e))



# class TopFaultsDashboard(APIView):
#     """
#     API endpoint to return top 10 most raised faults for dashboard chart.
#     """
#     def get(self, request):
#         try:
#             query = """
#                 SELECT
#                     fm.fault_id,
#                     fm.fault_name,
#                     COUNT(tb.task_id) AS fault_count
#                 FROM task_board tb
#                 JOIN fault_mst fm ON tb.description = fm.fault_name
#                 WHERE tb.description IS NOT NULL
#                   AND fm.is_active = TRUE
#                 GROUP BY fm.fault_id, fm.fault_name
#                 ORDER BY fault_count DESC
#                 LIMIT 10;
#             """

#             with connection.cursor() as cursor:
#                 cursor.execute(query)
#                 rows = cursor.fetchall()
#                 # rows = [(fault_id, fault_name, fault_count), ...]
#                 top_faults = []
#                 for row in rows:
#                     fault_id, fault_name, fault_count = row
#                     top_faults.append({
#                         "fault_id": fault_id,
#                         "fault_name": fault_name,
#                         "fault_count": fault_count
#                     })

#             return JsonResponse({"top_10_faults": top_faults}, status=200)

#         except Exception as e:
#             return ApiResponse.exception_error('false', str(e))
