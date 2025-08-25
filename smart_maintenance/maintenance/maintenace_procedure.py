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
    """Get maintenance procedures by machine_id from POST body"""

    def post(self, request):
        machine_id = request.data.get("machine_id")

        if not machine_id:
            return JsonResponse({"error": "machine_id is required"}, status=400)

        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT 
                    mp.procedure_id,
                    mp.description,
                    mp.schedule_category,
                    mp.created_at,
                    mm.id as machine_id,
                    mm.model_id,
                    mm.machine_name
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
                }
            }
            for row in rows
        ]
        return JsonResponse({"procedures": procedures}, safe=False)