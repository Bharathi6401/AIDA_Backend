from django.http import JsonResponse
from rest_framework.views import APIView
from django.db import connection, transaction
from collections import defaultdict
import logging
from rest_framework.parsers import JSONParser


logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.DEBUG)


class MachineUserShiftView(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute("SELECT shift_name FROM shift_mst ORDER BY id")
            shift_names = [row[0] for row in cursor.fetchall()]

            cursor.execute(
                """
                SELECT 
                    mm.id AS id,
                    mm.model_id AS machineid,
                    mm.machine_name AS machine,
                    sm.id AS shiftid,
                    sm.shift_name AS shift,
                    um.id AS userid,
                    um.username
                FROM model_master mm
                LEFT JOIN asset_shift_incharge asa ON asa.asset_master_id = mm.id
                LEFT JOIN shift_mst sm ON asa.shift_id = sm.id
                LEFT JOIN users_mst um ON asa.user_master_id = um.id AND um.usertype = 2
                """
            )

            rows = cursor.fetchall()
            columns = [col[ 0] for col in cursor.description]

        machines = {}
        # shift_names = ["Shift 1", "Shift 2", "Shift 3"]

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
                if shift not in existing_shifts:
                    machine["child"].append(
                        {"shift": shift, "userId": None, "username": None}
                    )

            machine["child"].sort(key=lambda x: x["shift"])
            final_result.append(machine)

        return JsonResponse(final_result, safe=False)



class MachineShiftInsertView(APIView):

    def post(self, request):
        data = request.data

        try:
            with connection.cursor() as cursor:
                with transaction.atomic():
                    for item in data:
                        machine_id = item.get("id")
                        child_entries = item.get("child", [])

                        for child in child_entries:
                            shift_number = child.get("shift")
                            user_id = child.get("username")  

                            if not (machine_id and shift_number and user_id):
                                continue  

                            cursor.execute(
                                "SELECT id FROM shift_mst WHERE shift_name = %s", [f"Shift {shift_number}"]
                            )
                            shift_result = cursor.fetchone()
                            if not shift_result:
                                continue  
                            shift_id = shift_result[0]

                            cursor.execute(
                                """
                                SELECT id FROM asset_shift_incharge 
                                WHERE asset_master_id = %s AND shift_id = %s
                                """,
                                [machine_id, shift_id]
                            )
                            existing = cursor.fetchone()

                            if existing:
                                # Update
                                cursor.execute(
                                    """
                                    UPDATE asset_shift_incharge 
                                    SET user_master_id = %s 
                                    WHERE id = %s
                                    """,
                                    [user_id, existing[0]]
                                )
                            else:
                                # Insert
                                cursor.execute(
                                    """
                                    INSERT INTO asset_shift_incharge (asset_master_id, shift_id, user_master_id)
                                    VALUES (%s, %s, %s)
                                    """,
                                    [machine_id, shift_id, user_id]
                                )

            return JsonResponse({"message": "Data inserted/updated successfully."}, status=200)

        except Exception as e:
            return JsonResponse({"error": str(e)}, status=400)