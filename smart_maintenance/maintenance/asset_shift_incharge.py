from rest_framework.views import APIView
from django.http import JsonResponse
from django.db import transaction
from maintenance.utils.asset_shift_utils import *
import logging
from django.conf import settings
from smart_maintenance.response import *

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.DEBUG)


class MachineUserShiftView(APIView):
    def get(self, request):
        try:
            # -----------------------------------------
            # Validate headers
            # -----------------------------------------
            usertype = request.META.get("HTTP_X_USERTYPE")
            user_id = request.META.get("HTTP_X_USER_ID")

            if not usertype or not user_id:
                return JsonResponse({
                    "status": "error",
                    "message": "Missing X-USERTYPE or X-USERID header"
                }, status=401)

            try:
                usertype = int(usertype)
                user_id = int(user_id)
            except ValueError:
                return JsonResponse({
                    "status": "error",
                    "message": "Invalid X-USERTYPE or X-USERID header"
                }, status=400)


            rows, columns = get_machine_user_shift_data_filtered(user_id, usertype)

            machines = {}

            for row in rows:
                record = dict(zip(columns, row))
                machine_id = record["id"]

                if machine_id not in machines:
                    machines[machine_id] = {
                        "id": record["id"],
                        "model_id": record["model_id"],
                        "plant_id": record["plantid"],
                        "plant_name": record["plantname"],
                        "machine_name": record["machine_name"],
                        "child": []
                    }

                if record["shift"]:
                    machines[machine_id]["child"].append({
                        "shiftId": record["shiftid"],
                        "shift": record["shift"],
                        "userId": record["userid"],
                        "username": record["username"]
                    })

            final_result = []

            for machine in machines.values():

                plant_id = machine["plant_id"]

                # Fetch only this plant's shifts
                shift_names = get_shift_names(plant_id)

                # Get existing assigned shifts
                existing_shifts = {c["shift"] for c in machine["child"]}

                # Add missing shifts for that plant
                for shift in shift_names:
                    if shift["shift_name"] not in existing_shifts:
                        machine["child"].append({
                            "shiftId": shift["id"],
                            "shift": shift["shift_name"],
                            "userId": None,
                            "username": None
                        })

                # Sort shifts
                machine["child"].sort(key=lambda x: x["shiftId"])

                final_result.append(machine)

            return ApiResponse.success("true", "type_2", final_result)

        except Exception as e:
            logger.error(f"MachineUserShiftView Error: {str(e)}")
            return ApiResponse.exception_error("False", str(e))


class MachineShiftInsertView(APIView):
    def post(self, request):
        data = request.data
        current_user_id = request.META.get("HTTP_X_USER_ID")
        current_username = request.META.get("HTTP_X_USERNAME", "Unknown")

        try:
            with transaction.atomic():
                for item in data:
                    machine_id = item.get("machine_id")
                    child_entries = item.get("child", [])

                    if not is_valid_machine_id(machine_id):
                        return ApiResponse.validation_error(
                            "False", "Invalid machine_id: {machine_id}"
                        )
                        # return JsonResponse(
                        #     {"error": f"Invalid machine_id: {machine_id}"}, status=400
                        # )

                    for child in child_entries:
                        shift_number = child.get("shift")
                        shift_id = child.get("shiftId")
                        user_id = child.get("username")

                        if not (machine_id and shift_number and user_id):
                            continue

                        existing_id = get_existing_assignment(machine_id, shift_id)
                        if existing_id:
                            update_shift_assignment(existing_id, user_id)
                            action = "updated"
                        else:
                            insert_shift_assignment(machine_id, shift_id, user_id)
                            action = "assigned"

                        message = f"{current_username} {action} user ID {user_id} to shift {shift_number} on machine ID {machine_id}"
                        log_user_activity(current_user_id, message)

            data = {"message": "Data inserted/updated successfully."}
            return ApiResponse.success("True", "type_2", data)
           

        except Exception as e:
            return ApiResponse.exception_error('false',str(e))


class AssetShiftInchargeFilter(APIView):
    def post(self, request):
        try:
            filters = request.data

            def extract_ids(value):
                if isinstance(value, list):
                    return [int(v["id"]) for v in value if isinstance(v, dict) and v.get("id") is not None]
                elif isinstance(value, dict) and value.get("id") is not None:
                    return [int(value["id"])]
                return []

            plant = extract_ids(filters.get("Plant"))
            line = extract_ids(filters.get("Line"))
            area = extract_ids(filters.get("Area"))
            machine = extract_ids(filters.get("Machine"))
            status = extract_ids(filters.get("Status"))
            department = extract_ids(filters.get("Department"))

            # ----------------------------------------------------
            # BUILD QUERY
            # ----------------------------------------------------
            query = """
                SELECT DISTINCT ON (mm.id, asi.id)
                    mm.id AS id,
                    mm.model_id,
                    mm.machine_name,
                    mm.model_plant AS plant_id,
                    up.plant_name,

                    asi.shift_id AS shiftid,
                    sm.shift_name AS shift,

                    um.id AS userid,
                    um.username

                FROM model_master mm
                LEFT JOIN asset_shift_incharge asi ON asi.asset_master_id = mm.id
                LEFT JOIN shift_mst sm ON asi.shift_id = sm.id AND sm.plant = mm.model_plant
                LEFT JOIN plant_mst up ON mm.model_plant = up.plant_id      
                LEFT JOIN users_mst um ON asi.user_master_id = um.id
                WHERE 1 = 1
            """

            params = []

            if plant:
                query += f" AND mm.model_plant IN ({','.join(['%s'] * len(plant))})"
                params.extend(plant)

            if line:
                query += f" AND mm.model_line IN ({','.join(['%s'] * len(line))})"
                params.extend(line)

            if area:
                query += f" AND mm.area_id IN ({','.join(['%s'] * len(area))})"
                params.extend(area)

            if machine:
                query += f" AND mm.id IN ({','.join(['%s'] * len(machine))})"
                params.extend(machine)

            if status:
                query += f" AND mm.status IN ({','.join(['%s'] * len(status))})"
                params.extend(status)

            if department:
                query += f" AND mm.department IN ({','.join(['%s'] * len(department))})"
                params.extend(department)

            query += " ORDER BY mm.id, asi.id DESC NULLS LAST"

            # ----------------------------------------------------
            # RUN QUERY
            # ----------------------------------------------------
            with connection.cursor() as cursor:
                cursor.execute(query, params)
                rows = cursor.fetchall()
                columns = [col[0] for col in cursor.description]

            # Convert rows → dict
            records = [dict(zip(columns, r)) for r in rows]

            machines = {}

            # ----------------------------------------------------
            # GROUP MACHINE-WISE ASSIGNMENTS
            # ----------------------------------------------------
            for rec in records:
                mid = rec["id"]

                if mid not in machines:
                    machines[mid] = {
                        "id": rec["id"],
                        "model_id": rec["model_id"],
                        "plant_id": rec["plant_id"],
                        "plant_name": rec["plant_name"],
                        "machine_name": rec["machine_name"],
                        "child": []
                    }

                if rec["shift"]:
                    machines[mid]["child"].append({
                        "shiftId": rec["shiftid"],
                        "shift": rec["shift"],
                        "userId": rec["userid"],
                        "username": rec["username"]
                    })

            # ----------------------------------------------------
            # ADD MISSING SHIFTS (PLANT-BASED)
            # ----------------------------------------------------
            final_output = []

            for machine in machines.values():

                plant_id = machine["plant_id"]

                # Get only the shifts for this plant
                shift_list = get_shift_names(plant_id)

                # Already assigned shifts
                assigned_shift_ids = {c["shiftId"] for c in machine["child"]}

                # Add unassigned shifts
                for shift in shift_list:
                    if shift["id"] not in assigned_shift_ids:
                        machine["child"].append({
                            "shiftId": shift["id"],
                            "shift": shift["shift_name"],
                            "userId": None,
                            "username": None
                        })

                # Sort shifts
                machine["child"].sort(key=lambda x: x["shiftId"])

                final_output.append(machine)

            return ApiResponse.success("true", "type_2", final_output)

        except Exception as e:
            return ApiResponse.exception_error("False", str(e))
