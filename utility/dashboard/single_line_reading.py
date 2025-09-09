from django.http import JsonResponse
from django.db import connection
from rest_framework.views import APIView

class EnergyTreeAPIView(APIView):
    def get(self, request, plant_id):
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT n.id, n.name, nt.name AS type, n.parent_id,n.plant_id,
                       r.reading, r.timestamp
                FROM nodes n
                JOIN node_type_mst nt ON n.node_type_id = nt.id
                LEFT JOIN LATERAL (
                    SELECT reading, timestamp
                    FROM readings
                    WHERE readings.node_id = n.id
                    ORDER BY timestamp DESC
                    LIMIT 1
                ) r ON TRUE
                WHERE n.plant_id = %s
                ORDER BY n.id;
            """, [plant_id])
            columns = [col[0] for col in cursor.description]
            rows = [dict(zip(columns, row)) for row in cursor.fetchall()]

        # Build hierarchy
        nodes_dict = {row["id"]: row for row in rows}
        for node in nodes_dict.values():
            node["children"] = []

        roots = []
        for node in nodes_dict.values():
            if node["parent_id"]:
                nodes_dict[node["parent_id"]]["children"].append(node)
            else:
                roots.append(node)

        return JsonResponse(roots, safe=False)
