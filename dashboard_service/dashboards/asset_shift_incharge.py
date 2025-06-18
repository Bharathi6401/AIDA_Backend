from django.http import JsonResponse
from rest_framework.views import APIView
from django.db import connection
from collections import defaultdict
import logging
from rest_framework.parsers import JSONParser


logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.DEBUG)


class MachineUserShiftView(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT 
                    mm.id AS id,
                    mm.model_id AS machineid,
                    mm.machine_name AS machine,
                    JSON_AGG(
                        JSON_BUILD_OBJECT(
                            'shift', sm.shift_name,
                            'userId', um.id,
                            'username', um.username
                        )
                    ) AS child
                FROM asset_shift_incharge asa
                INNER JOIN model_master mm ON asa.asset_master_id = mm.id
                INNER JOIN shift_mst sm ON asa.shift_id = sm.id
                INNER JOIN users_mst um ON asa.user_master_id = um.id
                GROUP BY mm.id, mm.model_id, mm.machine_name
                ORDER BY mm.id;
            """
            )
            rows = cursor.fetchall()
            columns = [col[0] for col in cursor.description]

        result = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(result, safe=False)


class MachineShiftInsertView(APIView):
    def post(self, request, id=None):
        try:
            data = JSONParser().parse(request)
            asset_master_id = data.get("asset_master_id")
            shift_id = data.get("shift_id")
            user_master_id = data.get("user_master_id")

            if not all([asset_master_id, shift_id, user_master_id]):
                return JsonResponse(
                    {"status": "error", "message": "Missing required fields"},
                    status=400,
                )

            with connection.cursor() as cursor:
                if id:
                    cursor.execute(
                        """
                        UPDATE asset_shift_incharge
                        SET asset_master_id = %s,
                            shift_id = %s,
                            user_master_id = %s
                        WHERE id = %s
                    """,
                        [asset_master_id, shift_id, user_master_id, id],
                    )

                    return JsonResponse(
                        {"status": "success", "message": "Record updated successfully"},
                        status=200,
                    )

                else:
                    cursor.execute(
                        """
                        INSERT INTO asset_shift_incharge (asset_master_id, shift_id, user_master_id)
                        VALUES (%s, %s, %s)
                    """,
                        [asset_master_id, shift_id, user_master_id],
                    )

                    return JsonResponse(
                        {
                            "status": "success",
                            "message": "Record inserted successfully",
                        },
                        status=201,
                    )

        except Exception as e:
            logger.error(f"Insertion/Update Error: {str(e)}")
            return JsonResponse({"status": "error", "message": str(e)}, status=500)
