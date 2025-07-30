from rest_framework.views import APIView
from django.http import JsonResponse
from django.db import transaction
from maintenance.utils.asset_shift_utils import *
import logging
import jwt
from django.conf import settings

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.DEBUG)


# class MachineUserShiftView(APIView):
#     def get(self, request):
#         shift_names = get_shift_names()
#         logger.info(shift_names)
#         rows, columns = get_machine_user_shift_data()

#         machines = {}

#         for row in rows:
#             record = dict(zip(columns, row))
#             machine_id = record["id"]

#             if machine_id not in machines:
#                 machines[machine_id] = {
#                     "id": record["id"],
#                     "model_id": record["model_id"],
#                     "machine_name": record["machine_name"],
#                     "child": [],
#                 }

#             if record["shift"]:
#                 machines[machine_id]["child"].append(
#                     {
#                         "shiftId": record["shiftid"],
#                         "shift": record["shift"],
#                         "userId": record["userid"],
#                         "username": record["username"],
#                     }
#                 )

#         final_result = []
#         for machine in machines.values():
#             existing_shifts = {c["shift"] for c in machine["child"]}
#             for shift in shift_names:
#                 if shift["shift_name"] not in existing_shifts:
#                     machine["child"].append(
#                         {
#                             "shiftId": shift["id"],
#                             "shift": shift["shift_name"],
#                             "userId": None,
#                             "username": None,
#                         }
#                     )
#             machine["child"].sort(key=lambda x: x["shiftId"])
#             final_result.append(machine)

#         return JsonResponse(final_result, safe=False)


import jwt
from django.conf import settings
from django.http import JsonResponse
from rest_framework.views import APIView
from django.db import connection
import logging

logger = logging.getLogger(__name__)


class MachineUserShiftView(APIView):
    def get(self, request):
        try:

            auth_header = request.META.get("HTTP_AUTHORIZATION", "")
            if not auth_header.startswith("Bearer "):
                return JsonResponse({"status": "error", "message": "Missing or invalid token"}, status=401)

            token = auth_header.split(" ")[1]
            try:
                payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
            except jwt.ExpiredSignatureError:
                return JsonResponse({"status": "error", "message": "Token expired"}, status=401)
            except jwt.InvalidTokenError:
                return JsonResponse({"status": "error", "message": "Invalid token"}, status=401)

            user_id = payload.get("user_id")
            usertype = payload.get("usertype")
            line_ids = payload.get("line_id")

            if not user_id or usertype is None:
                return JsonResponse({"status": "error", "message": "Invalid token payload"}, status=401)


            if isinstance(line_ids, int):
                line_ids = [line_ids]
            elif not isinstance(line_ids, list):
                line_ids = []

            shift_names = get_shift_names()


            rows, columns = get_machine_user_shift_data_filtered(line_ids, usertype)


            machines = {}
            for row in rows:
                record = dict(zip(columns, row))
                machine_id = record["id"]

                if machine_id not in machines:
                    machines[machine_id] = {
                        "id": record["id"],
                        "model_id": record["model_id"],
                        "machine_name": record["machine_name"],
                        "child": [],
                    }

                if record["shift"]:
                    machines[machine_id]["child"].append(
                        {
                            "shiftId": record["shiftid"],
                            "shift": record["shift"],
                            "userId": record["userid"],
                            "username": record["username"],
                        }
                    )
            final_result = []
            for machine in machines.values():
                existing_shifts = {c["shift"] for c in machine["child"]}
                for shift in shift_names:
                    if shift["shift_name"] not in existing_shifts:
                        machine["child"].append(
                            {
                                "shiftId": shift["id"],
                                "shift": shift["shift_name"],
                                "userId": None,
                                "username": None,
                            }
                        )
                machine["child"].sort(key=lambda x: x["shiftId"])
                final_result.append(machine)

            return JsonResponse(final_result, safe=False)

        except Exception as e:
            logger.error(f"Error in MachineUserShiftView: {str(e)}")
            return JsonResponse({"status": "error", "message": str(e)}, status=500)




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
                        return JsonResponse(
                            {"error": f"Invalid machine_id: {machine_id}"}, status=400
                        )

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

            return JsonResponse(
                {"message": "Data inserted/updated successfully."}, status=200
            )

        except Exception as e:
            return JsonResponse({"error": str(e)}, status=400)
