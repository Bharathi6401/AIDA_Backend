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


logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.DEBUG)


class UserListView(APIView):
    def get(self, request):
        try:
            users = fetch_all_users()
            return JsonResponse(users, safe=False, status=200)
        except Exception as e:
            logger.error(f"Error in UserListView API: {str(e)}", exc_info=True)
            return JsonResponse({"error": str(e)}, status=500)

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
            return JsonResponse(result, safe=False, status=200)

        except Exception as e:
            logger.error(f"Error in FilterUserView API: {str(e)}", exc_info=True)
            return JsonResponse({"error": str(e)}, status=500)



class MaintenanceDashboard(APIView):
    def get(self, request):
        try:
            total_users = UsersMst.objects.filter(isactive=True).count()
            total_machines = ModelMaster.objects.all().count()
            breakdown_machines = TaskBoard.objects.filter(
                Q(maintanence_type__service_name__iexact="breakdown"), is_active=True
            ).count()

            Pending_Count = TaskBoard.objects.filter(Q(status = 0)).count()

            regular_maintenance_machines = TaskBoard.objects.filter(
                Q(maintanence_type__service_name__iexact="Preventive  Maintenance"),
                is_active=True,
            ).count()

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

                    print(week_end,'week_end-------')

                weekly_breakdowns = TaskBoard.objects.filter(
                    maintanence_type__service_name__iexact="breakdown",
                    date__range=[week_start, week_end],
                    is_active=True,
                ).count()
                print(weekly_breakdowns,'weekly_breakdowns')

                weekly_regular_maintenance = TaskBoard.objects.filter(
                    maintanence_type__service_name__iexact="Preventive  Maintenance",
                    date__range=[week_start, week_end],
                    is_active=True,
                ).count()

                print(weekly_regular_maintenance,'weekly_regular_maintenance')

                weekly_data.append(
                    {
                        "week_number": week_number,
                        "week_start": week_start,
                        "week_end": week_end,
                        "breakdown_machines": weekly_breakdowns,
                        "regular_maintenance_machines": weekly_regular_maintenance,
                    }
                )

                print(weekly_data,'weekly_data')
                week_number += 1
                week_start = week_end + timedelta(days=1)

            # # top 3 machines
            # top_3_machines_raw = (
            #     TaskBoard.objects.filter(
            #         maintanence_type__service_name__iexact="breakdown",
            #         started_at__isnull=False,
            #         completed_at__isnull=False,
            #     )
            #     .annotate(
            #         duration=ExpressionWrapper(
            #             F("completed_at") - F("started_at"),
            #             output_field=DurationField(),
            #         )
            #     )
            #     .values("asset_master__model_id", "asset_master__machine_name")
            #     .annotate(total_breakdown=Sum("duration"))
            #     .order_by("-total_breakdown")[:3]
            # )

            # top_3_machines = []
            # for machine in top_3_machines_raw:
            #     top_3_machines.append(
            #         {
            #             "asset_master__model_id": machine["asset_master__model_id"],
            #             "asset_master__machine_name": machine[
            #                 "asset_master__machine_name"
            #             ],
            #             "total_breakdown": format_duration(machine["total_breakdown"]),
            #         }
            #     )
            
                        # --- TOP 3 MACHINES USING RAW SQL ---
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT 
                        mm.id AS machine_id,
                        mm.model_id,
                        mm.machine_name,
                        SUM(tb.completed_at - tb.started_at) AS total_breakdown_time
                    FROM task_board tb
                    JOIN model_master mm ON tb.asset_master_id = mm.id
                    WHERE tb.completed_at IS NOT NULL
                    GROUP BY mm.id, mm.model_id, mm.machine_name
                    ORDER BY total_breakdown_time DESC
                    LIMIT 3;
                """)
                rows = cursor.fetchall()
                top_3_machines = []
                for row in rows:
                    machine_id, model_id, machine_name, total_breakdown_time = row
                    top_3_machines.append({
                        "asset_master_id": machine_id,
                        "asset_master__model_id": model_id,
                        "asset_master__machine_name": machine_name,
                        "total_breakdown": format_duration(total_breakdown_time),
                    })

            year = today.year

            breakdown_mttr_map = get_mttr_map("breakdown", year)
            regular_mttr_map = get_mttr_map("preventive  maintenance", year)

            mttr_result = []
            for m in range(1, 13):
                month_name = datetime.date(year, m, 1).strftime("%B %Y")
                mttr_result.append(
                    {
                        "month": month_name,
                        "breakdown_mttr": breakdown_mttr_map.get(m, "00:00:00"),
                        "regular_maintenance_mttr": regular_mttr_map.get(m, "00:00:00"),
                    }
                )

            mtbf_map = get_mtbf_map(year)

            mtbf_result = []
            for m in range(1, 13):
                month_name = datetime.date(year, m, 1).strftime("%B %Y")
                mtbf_result.append(
                    {"month": month_name, "breakdown_mtbf": mtbf_map.get(m, "00:00:00")}
                )
              #top fault 
            query = """
                SELECT
                    fm.fault_id,
                    fm.fault_name,
                    COUNT(tb.task_id) AS fault_count
                FROM task_board tb
                JOIN fault_mst fm ON tb.description = fm.fault_name
                WHERE tb.description IS NOT NULL
                  AND fm.is_active = TRUE
                GROUP BY fm.fault_id, fm.fault_name
                ORDER BY fault_count DESC
                LIMIT 10;
            """

            with connection.cursor() as cursor:
                cursor.execute(query)
                rows = cursor.fetchall()
                # rows = [(fault_id, fault_name, fault_count), ...]
                top_faults = []
                for row in rows:
                    fault_id, fault_name, fault_count = row
                    top_faults.append({
                        "fault_id": fault_id,
                        "fault_name": fault_name,
                        "fault_count": fault_count
                    })
                # top 3 aging tickets
                
                    with connection.cursor() as cursor:
                        cursor.execute("""
                            SELECT 
                                task_id, 
                                description, 
                                status, 
                                assigned_at, 
                                priority,
                                EXTRACT(EPOCH FROM (NOW() - assigned_at)) / 86400 AS aging_days
                            FROM task_board
                            WHERE status = 0
                            ORDER BY assigned_at ASC
                            LIMIT 3
                        """)
                        rows = cursor.fetchall()

                        # get column names
                        columns = [col[0] for col in cursor.description]

                    # convert to list of dicts
                    aging_tickets = []
                    for row in rows:
                        record = dict(zip(columns, row))
                        # round aging_days to 2 decimal places
                        record["aging_days"] = round(record["aging_days"], 2) if record["aging_days"] is not None else 0
                        aging_tickets.append(record)

            data = {
                "total_employees": total_users,
                "total_machines": total_machines,
                "Pending_Count": Pending_Count,
                "total_breakdown_machines": breakdown_machines,
                "total_regular_maintenance_machines": regular_maintenance_machines,
                "weekly_maintenance_report": weekly_data,
                "top_3_machines_least_breakdown_time": top_3_machines,
                "mttr_value": mttr_result,
                "mtbf_value": mtbf_result,
                "top_faults": top_faults,
                "aging_tickets": aging_tickets
            }

            return JsonResponse(data, status=200)

        except Exception as e:
            logger.error(f"Error in MaintenanceDashboard API: {str(e)}", exc_info=True)
            return JsonResponse({"error": str(e)}, status=500)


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

        return JsonResponse(
            {"message": "50 dummy breakdown tasks created successfully."}, status=201
        )

    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)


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

        except json.JSONDecodeError:
            logger.error("Invalid JSON format in request body", exc_info=True)
            return JsonResponse({"error": "Invalid JSON format"}, status=400)

        user_id = request.META.get("HTTP_X_USER_ID")
        username = request.META.get("HTTP_X_USERNAME")

        if not user_id or not username:
            logger.warning(
                "Missing authentication headers: HTTP_X_USER_ID or HTTP_X_USERNAME"
            )
            return JsonResponse(
                {"error": "Missing required authentication headers."}, status=401
            )

        logger.info(f"User {user_id} ({username}) is performing user upsert")

        plant = data.get("plant", [])
        area=data.get("area",[])
        if isinstance(area, str):
            try:
                area = json.loads(area)
            except json.JSONDecodeError:
                return JsonResponse(
                    {"error": "Invalid format for 'area'. Expected a JSON array."},
                    status=400,
                )



        if isinstance(plant, str):
            try:
                plant = json.loads(plant)
            except json.JSONDecodeError:
                return JsonResponse(
                    {"error": "Invalid format for 'plant'. Expected a JSON array."},
                    status=400,
                )

        if not isinstance(area, list) or not isinstance(plant, list):
            return JsonResponse(
                {"error": "Both 'area' and 'plant' must be provided as lists."},
                status=400,
            )
        try:


            target_user_id = data.get("id")

            response, status_code = upsert_user(
                data,
                user_id=target_user_id,
                current_user={"id": user_id, "username": username},
                files=files,
                save_file=self.save_file,
            )

            return JsonResponse(response, status=status_code)

        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)


class OtherDocumentView(APIView):
    def post(self, request):
        user_id = request.data.get("user_id")
        file_type = "other_documents"

        if not user_id:
            return JsonResponse({"error": "Missing user_id"}, status=400)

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
            return JsonResponse({"error": "Other document not found"}, status=404)

        file_name, file_path, db_type = row
        absolute_path = os.path.join(settings.MEDIA_ROOT, file_path)

        if not os.path.isfile(absolute_path):
            logger.warning(f"File not found on server: {absolute_path}")
            return JsonResponse({"error": "File not found on server"}, status=404)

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
            return JsonResponse(
                {"error": "An error occurred while serving the file"}, status=500
            )

class MedDocView(APIView):
    def post(self, request):
        user_id = request.data.get("user_id")
        if not user_id:
            return JsonResponse({"error": "Missing user_id"}, status=400)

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
            return JsonResponse({"error": "Medical certificate not found"}, status=404)

        file_name, file_path, db_type = row
        absolute_path = os.path.join(settings.MEDIA_ROOT, file_path)
        if not os.path.isfile(absolute_path):
            logger.warning(f"File not found on server: {absolute_path}")
            return JsonResponse({"error": "File not found on server"}, status=404)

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
            return JsonResponse(
                {"error": "An error occurred while serving the file"}, status=500
            )

class BloodGroupApi(APIView):
    def get(self, request):
        try:
            blood_group_objs = BloodGroup.objects.all()
            serialize = BloodGroupSerializer(blood_group_objs, many=True)
            return JsonResponse({"data": serialize.data}, status=200)

        except Exception as e:
            logger.error(f"Error in BloodGroup API: {str(e)}", exc_info=True)
            return JsonResponse({"error": str(e)}, status=500)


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
#             return JsonResponse({"error": str(e)}, status=500)