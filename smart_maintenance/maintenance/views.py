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


# class UserCreateView(APIView):
#     def post(self, request):
#         try:
#             data = json.loads(request.body.decode("utf-8"))
#         except json.JSONDecodeError:
#             logger.error("Invalid JSON format in request body", exc_info=True)
#             return JsonResponse({"error": "Invalid JSON format"}, status=400)

#         # Get current user from headers
#         user_id = request.META.get("HTTP_X_USER_ID")
#         username = request.META.get("HTTP_X_USERNAME")

#         if not user_id or not username:
#             logger.warning("Missing authentication headers: HTTP_X_USER_ID or HTTP_X_USERNAME")
#             return JsonResponse({"error": "Missing required authentication headers."}, status=401)

#         logger.info(f"User {user_id} ({username}) is performing user upsert")

#         line = data.get("line")
#         plant = data.get("plant")

#         if not line or not plant:
#             logger.warning(f"Missing 'line' or 'plant' in request payload by user {user_id}")
#             return JsonResponse(
#                 {"error": "Both line and plant must be provided."},
#                 status=400
#             )

#         try:
#             with connection.cursor() as cursor:
#                 cursor.execute("""
#                     SELECT 1 FROM line_mst
#                     WHERE line_id = %s AND plant = %s
#                 """, [line, plant])
#                 if not cursor.fetchone():
#                     logger.info(f"Validation failed: Line {line} does not belong to Plant {plant}")
#                     return JsonResponse(
#                         {"error": "Selected line does not belong to the selected plant."},
#                         status=400
#                     )

#             target_user_id = data.get("id")

#             response, status_code = upsert_user(data, user_id=target_user_id, current_user={"id": user_id, "username": username})
#             return JsonResponse(response, status=status_code)

#         except Exception as e:
#             return JsonResponse({"error": str(e)}, status=500)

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
            line = extract_ids(filters.get("Line"))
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
                us.state_name AS state_name,
                us.state_id AS state_id,
                u.address, 
                ue.employment_type AS employment_type,
                u.email, 
                u.contact,
                u.dob, 
                ARRAY_AGG(DISTINCT li.line_name) AS line_name,
                ARRAY_AGG(DISTINCT li.line_id) AS line_ids,
                u.employee_id,
                ARRAY_AGG(DISTINCT pm.plant_name) AS plant_name,
                ARRAY_AGG(DISTINCT pm.plant_id) AS plant_ids,
                dm.department_id AS department,
                dm.department_name AS department_name,
                u.blood_group AS blood_group_id

            FROM 
                users_mst u
            INNER JOIN user_type ut ON u.usertype = ut.id
            INNER JOIN designation_mst ud ON u.designation = ud.designation_id
            INNER JOIN state_mst us ON u.state = us.state_id
            INNER JOIN employment_mst ue ON u.employment_type = ue.employment_id
            LEFT JOIN users_plants upl ON u.id = upl.user_id
            LEFT JOIN plant_mst pm ON upl.plant_id = pm.plant_id
            LEFT JOIN users_lines uli ON u.id = uli.user_id
            LEFT JOIN line_mst li ON uli.line_id = li.line_id
            INNER JOIN department_mst dm ON u.department = dm.department_id
            WHERE 1=1
            """

            params = []

            if plant:
                query += f" AND upl.plant_id IN ({','.join(['%s'] * len(plant))})"
                params.extend(plant)

            if line:
                query += f" AND uli.line_id IN ({','.join(['%s'] * len(line))})"
                params.extend(line)

            if usertype:
                query += f" AND u.usertype IN ({','.join(['%s'] * len(usertype))})"
                params.extend(usertype)

            if isactive:
                query += f" AND u.isactive IN ({','.join(['%s'] * len(isactive))})"
                params.extend(isactive)

            if department:
                query += f" AND u.department IN ({','.join(['%s'] * len(department))})"
                params.extend(department)

            if username:
                query += f" AND u.id IN ({','.join(['%s'] * len(username))})"
                params.extend(username)

            query += """
        GROUP BY 
            u.id, u.username, u.gender, u.isactive, ut.user_type, ut.id, 
            ud.designation_name, ud.designation_id, us.state_name, us.state_id,
            u.address, ue.employment_type, u.email, u.contact, 
            u.employee_id, dm.department_id, dm.department_name, u.blood_group,u.dob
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
            regular_maintenance_machines = TaskBoard.objects.filter(
                Q(maintanence_type__service_name__iexact="regular maintenance"),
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

                weekly_breakdowns = TaskBoard.objects.filter(
                    maintanence_type__service_name__iexact="breakdown",
                    date__range=[week_start, week_end],
                    is_active=True,
                ).count()

                weekly_regular_maintenance = TaskBoard.objects.filter(
                    maintanence_type__service_name__iexact="regular maintenance",
                    date__range=[week_start, week_end],
                    is_active=True,
                ).count()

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
            top_3_machines_raw = (
                TaskBoard.objects.filter(
                    maintanence_type__service_name__iexact="breakdown",
                    started_at__isnull=False,
                    completed_at__isnull=False,
                )
                .annotate(
                    duration=ExpressionWrapper(
                        F("completed_at") - F("started_at"),
                        output_field=DurationField(),
                    )
                )
                .values("asset_master__model_id", "asset_master__machine_name")
                .annotate(total_breakdown=Sum("duration"))
                .order_by("total_breakdown")[:3]
            )

            top_3_machines = []
            for machine in top_3_machines_raw:
                top_3_machines.append(
                    {
                        "asset_master__model_id": machine["asset_master__model_id"],
                        "asset_master__machine_name": machine[
                            "asset_master__machine_name"
                        ],
                        "total_breakdown": format_duration(machine["total_breakdown"]),
                    }
                )

            year = today.year

            breakdown_mttr_map = get_mttr_map("breakdown", year)
            regular_mttr_map = get_mttr_map("regular maintenance", year)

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

            data = {
                "total_employees": total_users,
                "total_machines": total_machines,
                "total_breakdown_machines": breakdown_machines,
                "total_regular_maintenance_machines": regular_maintenance_machines,
                "weekly_maintenance_report": weekly_data,
                "top_3_machines_least_breakdown_time": top_3_machines,
                "mttr_value": mttr_result,
                "mtbf_value": mtbf_result,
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

        line = data.get("line", [])
        plant = data.get("plant", [])

        if isinstance(line, str):
            try:
                line = json.loads(line)
            except json.JSONDecodeError:
                return JsonResponse(
                    {"error": "Invalid format for 'line'. Expected a JSON array."},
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

        if not isinstance(line, list) or not isinstance(plant, list):
            return JsonResponse(
                {"error": "Both 'line' and 'plant' must be provided as lists."},
                status=400,
            )
        try:
            with connection.cursor() as cursor:
                for line_id in line:
                    valid = False
                    for plant_id in plant:
                        cursor.execute(
                            """
                            SELECT 1 FROM line_mst
                            WHERE line_id = %s AND plant = %s
                        """,
                            [line_id, plant_id],
                        )
                        if cursor.fetchone():
                            valid = True
                            break
                    if not valid:
                        logger.info(
                            f"Validation failed: Line {line_id} does not belong to any selected plant {plant}"
                        )
                        return JsonResponse(
                            {
                                "error": f"Line {line_id} does not belong to the selected plant(s)."
                            },
                            status=400,
                        )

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


class PlantLineLocation(APIView):
    def post(self, request):
        data = json.loads(request.body)
        plants = data.get("plants")

        if not plants or not isinstance(plants, list) or len(plants) == 0:
            return JsonResponse(
                {"error": "A list of plant IDs is required"}, status=400
            )

        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT 
                    p.plant_id,
                    p.plant_name,
                    l.line_id,
                    l.line_name,
                    p.state,
                    s.state_name,
                    s.country_id
                FROM 
                    public.plant_mst p
                JOIN 
                    public.line_mst l ON l.plant = p.plant_id
                JOIN 
                    public.state_mst s ON s.state_id = p.state
                WHERE 
                    p.plant_id = ANY(%s) AND l.is_active = true AND s.is_active = true
                """,
                [plants],
            )

            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()

        if not rows:
            return JsonResponse(
                {"message": "No data found for the provided plant IDs"}, status=404
            )

        result = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(result, safe=False)


class BloodGroupApi(APIView):
    def get(self, request):
        try:
            blood_group_objs = BloodGroup.objects.all()
            serialize = BloodGroupSerializer(blood_group_objs, many=True)
            return JsonResponse({"data": serialize.data}, status=200)

        except Exception as e:
            logger.error(f"Error in BloodGroup API: {str(e)}", exc_info=True)
            return JsonResponse({"error": str(e)}, status=500)
