from django.http import JsonResponse
from rest_framework.views import APIView
from django.db import connection

class MachineListView(APIView):
    """Get all machines for dropdown"""
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute("SELECT id, machine_name FROM model_master")
            rows = cursor.fetchall()

        machines = [{"id": row[0], "machine_name": row[1]} for row in rows]
        return JsonResponse({"machines": machines}, safe=False)


class MaintenanceProcedureView(APIView):

    def post(self, request):
        machine_id = request.data.get("machine_id")
        procedure_id = request.data.get("procedure_id")
        is_active = request.data.get("is_active") 

        if not machine_id:
            return JsonResponse({"error": "machine_id is required"}, status=400)

        if is_active is not None and procedure_id:
            if str(is_active).lower() in ["true", "1"]:
                is_active_value = True
            elif str(is_active).lower() in ["false", "0"]:
                is_active_value = False
            else:
                return JsonResponse({"error": "is_active must be true/false"}, status=400)

            with connection.cursor() as cursor:
                cursor.execute("""
                    UPDATE maintenance_procedures
                    SET is_active = %s
                    WHERE machine_id = %s AND procedure_id = %s
                """, [is_active_value, machine_id, procedure_id])


        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT 
                    mp.procedure_id,
                    mp.description,
                    mp.schedule_category,
                    mp.created_at,
                    mm.id as machine_id,
                    mm.model_id,
                    mm.machine_name,
                    mp.is_active
                FROM maintenance_procedures mp
                JOIN model_master mm ON mp.machine_id = mm.id
                WHERE mp.machine_id = %s
            """, [machine_id])
            rows = cursor.fetchall()

        if not rows:
            return JsonResponse({"message": "No data found"}, status=404)

        procedures = [
            {
                "procedure_id": row[0],
                "description": row[1],
                "schedule_category": row[2],
                "created_at": row[3],
                "machine": {
                    "id": row[4],
                    "model_id": row[5],
                    "machine_name": row[6]
                },
                "is_active": row[7],
            }
            for row in rows
        ]
        return JsonResponse({"procedures": procedures}, safe=False)
