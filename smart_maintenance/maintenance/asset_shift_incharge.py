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

            # -----------------------------------------
            # Fetch machine + shift + user data
            # -----------------------------------------
            rows, columns = get_machine_user_shift_data_filtered(user_id, usertype)

            machines = {}

            # -----------------------------------------
            # Build machine structure from SQL rows
            # -----------------------------------------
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

            # -----------------------------------------
            # Final building with plant-wise shifts
            # -----------------------------------------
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
                # if isinstance(value, list):
                #     return [
                #         str(v["id"]) for v in value if isinstance(v, dict) and "id" in v
                #     ]
                # elif isinstance(value, dict) and "id" in value:
                #     return [str(value["id"])]
                if isinstance(value, list):
                    return [
                        int(v["id"]) for v in value
                        if isinstance(v, dict) and "id" in v and v["id"] is not None
                    ]
                elif isinstance(value, dict) and "id" in value and value["id"] is not None:
                    return [int(value["id"])]
                return []

            plant = extract_ids(filters.get("Plant"))
            line = extract_ids(filters.get("Line"))
            area = extract_ids(filters.get("Area"))
            machine = extract_ids(filters.get("Machine"))
            status = extract_ids(filters.get("Status"))
            department = extract_ids(filters.get("Department"))

            query = """
                SELECT DISTINCT ON (mm.id) 
                    asi.id as shift_incharge_id,
                    asi.shift_id,
                    asi.user_master_id,
                    um.username,
                    mm.id as machine_id,
                    mm.model_id,
                    mm.machine_name,
                    mm.department,
                    dm.department_name,
                    mm.status,
                    mm.model_plant,
                    mm.model_line,
                    mm.oem,
                    mm.oem_contact,
                    up.plant_name,
                    li.line_name,
                    mm.area_id,
                    am.area_name

                FROM model_master mm
                LEFT JOIN asset_shift_incharge asi ON asi.asset_master_id = mm.id
                LEFT JOIN plant_mst up ON mm.model_plant = up.plant_id
                LEFT JOIN line_mst li ON mm.model_line = li.line_id
                LEFT JOIN area_mst am ON mm.area_id = am.area_id
                LEFT JOIN department_mst dm ON mm.department = dm.department_id
                LEFT JOIN users_mst um ON asi.user_master_id=um.id
                WHERE 1=1
            """

            # FROM asset_shift_incharge asi
            # JOIN model_master mm ON asi.asset_master_id = mm.id
            # LEFT JOIN plant_mst up ON mm.model_plant = up.plant_id
            # LEFT JOIN line_mst li ON mm.model_line = li.line_id
            # LEFT JOIN area_mst am ON mm.area_id = am.area_id
            # LEFT JOIN department_mst dm ON mm.department = dm.department_id
            # WHERE 1=1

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

            # query += " ORDER BY mm.updated_at DESC"
            query += " ORDER BY mm.id, asi.id DESC NULLS LAST"

            with connection.cursor() as cursor:
                cursor.execute(query, params)
                columns = [col[0] for col in cursor.description]
                rows = cursor.fetchall()

            result = [dict(zip(columns, row)) for row in rows]
            return ApiResponse.success('true','type_2',result)
          
        except Exception as e:
           return ApiResponse.exception_error('False', str(e))

# class AssetShiftInchargeFilter(APIView):
#     def post(self, request):
#         try:
#             filters = request.data

#             def extract_ids(value):
#                 if isinstance(value, list):
#                     return [str(v.get("id")) for v in value if isinstance(v, dict) and v.get("id") is not None]
#                 elif isinstance(value, dict) and value.get("id") is not None:
#                     return [str(value["id"])]
#                 return []

#             plant = extract_ids(filters.get("Plant", []))
#             line = extract_ids(filters.get("Line", []))
#             area = extract_ids(filters.get("Area", []))
#             machine = extract_ids(filters.get("Machine", []))
#             status = extract_ids(filters.get("Status", []))
#             department = extract_ids(filters.get("Department", []))

#             query = """
#                 SELECT
#                     asi.id as shift_incharge_id,
#                     asi.shift_id,
#                     asi.user_master_id,
#                     mm.id as machine_id,
#                     mm.model_id,
#                     mm.machine_na as machine_name,  -- Corrected column name
#                     mm.department as department,       -- Corrected column name
#                     dm.department_name,
#                     mm.status,
#                     -- Add other columns you need from model_master
#                     up.plant_name,
#                     li.line_name,
#                     mm.area_id,
#                     am.area_name
#                 FROM asset_shift_incharge asi
#                 JOIN model_master mm ON asi.asset_master_id = mm.id  -- This seems correct
#                 LEFT JOIN plant_mst up ON mm.model_plant = up.plant_id
#                 LEFT JOIN line_mst li ON mm.model_line = li.line_id
#                 LEFT JOIN area_mst am ON mm.area_id = am.area_id
#                 LEFT JOIN department_mst dm ON mm.departn = dm.department_id  -- Corrected
#                 WHERE 1=1
#             """

#             params = []
#             conditions = []

#             if plant:
#                 placeholders = ','.join(['%s'] * len(plant))
#                 conditions.append(f"mm.model_plant IN ({placeholders})")
#                 params.extend(plant)

#             if line:
#                 placeholders = ','.join(['%s'] * len(line))
#                 conditions.append(f"mm.model_line IN ({placeholders})")
#                 params.extend(line)

#             if area:
#                 placeholders = ','.join(['%s'] * len(area))
#                 conditions.append(f"mm.area_id IN ({placeholders})")
#                 params.extend(area)

#             if machine:
#                 placeholders = ','.join(['%s'] * len(machine))
#                 conditions.append(f"mm.id IN ({placeholders})")
#                 params.extend(machine)

#             if status:
#                 placeholders = ','.join(['%s'] * len(status))
#                 conditions.append(f"mm.status IN ({placeholders})")
#                 params.extend(status)

#             if department:
#                 placeholders = ','.join(['%s'] * len(department))
#                 conditions.append(f"mm.departn IN ({placeholders})")
#                 params.extend(department)

#             if conditions:
#                 query += " AND " + " AND ".join(conditions)

#             query += " ORDER BY mm.updated_at DESC"

#             # Debug: Print the query and parameters
#             print("Final Query:", query)
#             print("Parameters:", params)

#             with connection.cursor() as cursor:
#                 cursor.execute(query, params)
#                 columns = [col[0] for col in cursor.description]
#                 rows = cursor.fetchall()

#             result = [dict(zip(columns, row)) for row in rows]
#             return JsonResponse(result, safe=False, status=200)

#         except Exception as e:
#             print("Error:", str(e))  # Add logging
#             return JsonResponse({"error": str(e)}, status=500)
