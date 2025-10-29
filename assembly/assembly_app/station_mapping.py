from django.http import JsonResponse
from django.db import connection
from rest_framework.views import APIView

class StationMappingAPIView(APIView):
    def get(self, request):
        # Step 1: Get all active assemblies
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT id, sub_assembly_name
                FROM sub_assembly_mst
                WHERE is_active = true
                ORDER BY id
            """)
            assemblies = cursor.fetchall()

        data = []

        for assembly in assemblies:
            assembly_id, assembly_name = assembly

            # Step 2: Get stations under this assembly
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT id, station_name
                    FROM station_mst
                    WHERE sub_assembly_id = %s AND is_active = true
                    ORDER BY id
                """, [assembly_id])
                stations = cursor.fetchall()

            station_list = []

            for station in stations:
                station_id, station_name = station

                # Step 3: Get vehicles in this station (and their mapping)
                with connection.cursor() as cursor:
                    cursor.execute("""
                        SELECT sm.id, sm.vehicle_id, sm.time, v.name AS vehicle_name
                        FROM station_mapping sm
                        JOIN vehicle_mst v ON v.id = sm.vehicle_id
                        WHERE sm.station_id = %s
                        ORDER BY sm.id
                    """, [station_id])
                    station_mappings = cursor.fetchall()

                vehicle_list = []

                for mapping in station_mappings:
                    mapping_id, vehicle_id, time, vehicle_name = mapping

                    # Step 4: Get components for each vehicle mapping
                    with connection.cursor() as cursor:
                        cursor.execute("""
                            SELECT c.id, c.name, smc.count
                            FROM station_mapping_component smc
                            JOIN component_mst c ON c.id = smc.component
                            WHERE smc.station_mapping_id = %s
                        """, [mapping_id])
                        components = cursor.fetchall()

                    component_list = [
                        {
                            "component_id": c_id,
                            "component_name": c_name,
                            "quantity": count
                        }
                        for c_id, c_name, count in components
                    ]

                    # Add vehicle details
                    vehicle_list.append({
                        "vehicle_id": vehicle_id,
                        "vehicle_name": vehicle_name,
                        "minutes": time,
                        "components": component_list
                    })

                # Add station
                station_list.append({
                    "station_id": station_id,
                    "station_name": station_name,
                    "no_of_vehicles": len(vehicle_list),
                    "vehicles": vehicle_list
                })

            # Calculate totals
            total_vehicles = sum(s["no_of_vehicles"] for s in station_list)

            # Add assembly
            data.append({
                "assembly_id": assembly_id,
                "assembly_name": assembly_name,
                "no_of_stations": len(station_list),
                "no_of_station_vehicles": total_vehicles,
                "stations": station_list
            })

        return JsonResponse(data, safe=False)
