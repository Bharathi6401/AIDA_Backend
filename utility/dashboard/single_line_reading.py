from django.http import JsonResponse
from django.db import connection
from rest_framework.views import APIView

from django.http import JsonResponse
from rest_framework.views import APIView
from django.db import connection

class EnergyTreeAPIView(APIView):
    def post(self, request):
        data = request.data
        plant_id = data.get("plant_id")
        line_id = data.get("line_id") 

        if not plant_id:
            return JsonResponse({"error": "plant_id is required"}, status=400)

        query = """
            SELECT n.id, n.name, nt.name AS type, n.parent_id, n.line_id, n.plant_id,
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
        """
        params = [plant_id]

        if line_id:
            query += " AND n.line_id = %s"
            params.append(line_id)

        query += " ORDER BY n.id"

        with connection.cursor() as cursor:
            cursor.execute(query, params)
            columns = [col[0] for col in cursor.description]
            rows = [dict(zip(columns, row)) for row in cursor.fetchall()]

  
        nodes_dict = {row["id"]: row for row in rows}
        for node in nodes_dict.values():
            node["children"] = []

        roots = []
        for node in nodes_dict.values():
            if node["parent_id"] and node["parent_id"] in nodes_dict:
                nodes_dict[node["parent_id"]]["children"].append(node)
            else:
                roots.append(node)

        return JsonResponse(roots, safe=False)
