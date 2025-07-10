from rest_framework.views import APIView
from django.http import JsonResponse
from django.db import transaction
from maintenance.utils.asset_shift_utils import *


class MachineUserShiftView(APIView):
    def get(self, request):
        shift_names = get_shift_names()
        rows, columns = get_machine_user_shift_data()

        machines = {}

        for row in rows:
            record = dict(zip(columns, row))
            machine_id = record["id"]

            if machine_id not in machines:
                machines[machine_id] = {
                    "id": record["id"],
                    "machineid": record["machineid"],
                    "machine": record["machine"],
                    "child": [],
                }

            if record["shift"]:
                machines[machine_id]["child"].append({
                    "shiftId": record["shiftid"],
                    "shift": record["shift"],
                    "userId": record["userid"],
                    "username": record["username"],
                })

        final_result = []
        for machine in machines.values():
            existing_shifts = {c["shift"] for c in machine["child"]}
            for shift in shift_names:
                if shift not in existing_shifts:
                    machine["child"].append({
                        "shiftID":shift["id"],
                        "shift": shift["name"],
                        "userId": None,
                        "username": None
                    })
            machine["child"].sort(key=lambda x: x["shift"])
            final_result.append(machine)

        return JsonResponse(final_result, safe=False)


 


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
                        return JsonResponse({"error": f"Invalid machine_id: {machine_id}"}, status=400)

                    for child in child_entries:
                        shift_number = child.get("shift")
                        user_id = child.get("username")

                        if not (machine_id and shift_number and user_id):
                            continue

                        shift_id = get_shift_id_by_name(shift_number)
                        if not shift_id:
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

            return JsonResponse({"message": "Data inserted/updated successfully."}, status=200)

        except Exception as e:
            return JsonResponse({"error": str(e)}, status=400)
