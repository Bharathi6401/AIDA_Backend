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
                        "shift": shift,
                        "userId": None,
                        "username": None
                    })
            machine["child"].sort(key=lambda x: x["shift"])
            final_result.append(machine)

        return JsonResponse(final_result, safe=False)


class MachineShiftInsertView(APIView):
    def post(self, request):
        data = request.data
        try:
            with transaction.atomic():
                for item in data:
                    machine_id = item.get("id")
                    child_entries = item.get("child", [])

                    for child in child_entries:
                        shift_number = child.get("shift")
                        user_id = child.get("username")  # expecting ID in "username" field

                        if not (machine_id and shift_number and user_id):
                            continue

                        shift_id = get_shift_id_by_name(f"Shift {shift_number}")
                        if not shift_id:
                            continue

                        existing_id = get_existing_assignment(machine_id, shift_id)
                        if existing_id:
                            update_shift_assignment(existing_id, user_id)
                        else:
                            insert_shift_assignment(machine_id, shift_id, user_id)

            return JsonResponse({"message": "Data inserted/updated successfully."}, status=200)
        except Exception as e:
            return JsonResponse({"error": str(e)}, status=400)
