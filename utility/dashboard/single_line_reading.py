from django.http import JsonResponse
from django.db import connection
from rest_framework.views import APIView
from utility.response import *

# class EnergyTreeAPIView(APIView):
#     def get(self, request, plant_id):
#         with connection.cursor() as cursor:
#             cursor.execute("""
#                 SELECT n.id, n.name, nt.name AS type, n.parent_id,n.plant_id,
#                        r.reading, r.timestamp
#                 FROM nodes n
#                 JOIN node_type_mst nt ON n.node_type_id = nt.id
#                 LEFT JOIN LATERAL (
#                     SELECT reading, timestamp
#                     FROM readings
#                     WHERE readings.node_id = n.id
#                     ORDER BY timestamp DESC
#                     LIMIT 1
#                 ) r ON TRUE
#                 WHERE n.plant_id = %s
#                 ORDER BY n.id;
#             """, [plant_id])
#             columns = [col[0] for col in cursor.description]
#             rows = [dict(zip(columns, row)) for row in cursor.fetchall()]

#         # Build hierarchy
#         nodes_dict = {row["id"]: row for row in rows}
#         for node in nodes_dict.values():
#             node["children"] = []

#         roots = []
#         for node in nodes_dict.values():
#             if node["parent_id"]:
#                 nodes_dict[node["parent_id"]]["children"].append(node)
#             else:
#                 roots.append(node)

#         return JsonResponse(roots, safe=False)


# Plant Full Reading View ::
class PlantFullReadingView(APIView):
    def post(self, request):
        try:
            plant_id = request.data.get("plant_id")
            if not plant_id:
                return ApiResponse.validation_error('False', 'plant_id is required')

            query = """
                SELECT 
                    p.plant_id,
                    a.area_id,
                    l.line_id,
                    m.id AS machine_id,
                    d.id AS device_id,
                    COALESCE(SUM(ar.value),0) AS device_reading
                FROM plant_mst p
                LEFT JOIN area_mst a ON a.plant = p.plant_id
                LEFT JOIN line_mst l ON l.area_id = a.area_id
                LEFT JOIN model_master m ON m.model_line = l.line_id
                LEFT JOIN device_mst d ON d.asset_id = m.id
                LEFT JOIN asset_reading ar ON ar.parameter_id = d.id
                WHERE p.plant_id = %s
                GROUP BY p.plant_id, a.area_id, l.line_id, m.id, d.id
            """

            with connection.cursor() as cursor:
                cursor.execute(query, [plant_id])
                rows = cursor.fetchall()

            
            plant_total = 0
            area_map = {}

            for plant, area, line, machine, device, dev_read in rows:
                if area is None: 
                    continue
                plant_total += dev_read

                if area not in area_map:
                    area_map[area] = {"area_id": area, "area_reading": 0, "lines": {}}
                if line not in area_map[area]["lines"]:
                    area_map[area]["lines"][line] = {"line_id": line, "line_reading": 0, "machines": {}}
                if machine not in area_map[area]["lines"][line]["machines"]:
                    area_map[area]["lines"][line]["machines"][machine] = {"machine_id": machine, "machine_reading": 0, "devices": []}

                # add readings
                area_map[area]["area_reading"] += dev_read
                area_map[area]["lines"][line]["line_reading"] += dev_read
                area_map[area]["lines"][line]["machines"][machine]["machine_reading"] += dev_read

                area_map[area]["lines"][line]["machines"][machine]["devices"].append({
                    "device_id": device,
                    "device_reading": dev_read
                })

            response = {
                "plant_id": plant_id,
                "plant_reading": plant_total,
                "areas": []
            }

            for area in area_map.values():
                area["lines"] = list(area["lines"].values())
                for line in area["lines"]:
                    line["machines"] = list(line["machines"].values())
                response["areas"].append(area)
                
            return ApiResponse.success('true','type_2',response)
           
        except Exception as e:
            return ApiResponse.exception_error('false',str(e))