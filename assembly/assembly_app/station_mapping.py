from django.http import JsonResponse
from django.db import connection,transaction
from rest_framework.views import APIView
from datetime import datetime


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
    
    
    
class StationMappingUpdateAPIView(APIView):
    def post(self, request):
        data = request.data
        station_id = data.get("station_id")
        vehicles = data.get("vehicles", [])
        now = datetime.now()

        if not station_id or not vehicles:
            return JsonResponse({"error": "Missing station_id or vehicles"}, status=400)

        try:
            with transaction.atomic():
                with connection.cursor() as cursor:
                    for vehicle in vehicles:
                        vehicle_id = vehicle["vehicle_id"]
                        minutes = vehicle.get("minutes", 0)
                        components = vehicle.get("components", [])

                        # ✅ Check if station_mapping already exists
                        cursor.execute("""
                            SELECT id FROM public.station_mapping
                            WHERE station_id = %s AND vehicle_id = %s
                        """, [station_id, vehicle_id])
                        result = cursor.fetchone()

                        if result:
                            station_mapping_id = result[0]
                            # Update existing mapping time
                            cursor.execute("""
                                UPDATE public.station_mapping
                                SET time = %s, updated_at = %s
                                WHERE id = %s
                            """, [minutes, now, station_mapping_id])
                        else:
                            # Insert new mapping
                            cursor.execute("""
                                INSERT INTO public.station_mapping (station_id, vehicle_id, time, created_at, updated_at)
                                VALUES (%s, %s, %s, %s, %s)
                                RETURNING id
                            """, [station_id, vehicle_id, minutes, now, now])
                            station_mapping_id = cursor.fetchone()[0]

                        # ✅ Handle Components
                        for comp in components:
                            component_id = comp["component_id"]
                            quantity = comp["quantity"]

                            cursor.execute("""
                                SELECT id FROM public.station_mapping_component
                                WHERE station_mapping_id = %s AND component = %s
                            """, [station_mapping_id, component_id])
                            existing = cursor.fetchone()

                            if existing:
                                # Update count
                                cursor.execute("""
                                    UPDATE public.station_mapping_component
                                    SET count = %s, updated_at = %s
                                    WHERE id = %s
                                """, [quantity, now, existing[0]])
                            else:
                                # Insert new component
                                cursor.execute("""
                                    INSERT INTO public.station_mapping_component
                                    (station_mapping_id, count, component, created_at, updated_at)
                                    VALUES (%s, %s, %s, %s, %s)
                                """, [station_mapping_id, quantity, component_id, now, now])

            return JsonResponse({"message": "Station mapping updated successfully"}, status=200)

        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)
