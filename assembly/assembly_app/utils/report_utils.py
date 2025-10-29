from django.db import connection

# GET STATION REPORT ::
def get_all_station_reports():
    query = """
        SELECT
            s.id AS station_id,
            s.station_name,
            sa.sub_assembly_name,
            COALESCE(SUM(DISTINCT scm.count), 0) AS total_components,
            COUNT(DISTINCT svtm.vehicle_id) FILTER (WHERE svtm.vehicle_id IS NOT NULL) AS vehicle_count,
            ROUND(AVG(svtm.time)::numeric, 2) AS avg_time_per_vehicle,
            vm.id AS vehicle_id,
            vm.name AS vehicle_name,
            vm.model_id AS model_code,
            vt.name AS vehicle_type_name
        FROM station_mst s
        LEFT JOIN sub_assembly_mst sa
            ON s.sub_assembly_id = sa.id
        LEFT JOIN station_mapping_component scm
            ON scm.station_mapping_id = s.id
        LEFT JOIN station_mapping svtm
            ON svtm.station_id = s.id
        LEFT JOIN vehicle_mst vm
            ON vm.id = svtm.vehicle_id AND vm.is_active = TRUE
        LEFT JOIN vehicle_type vt
            ON vt.id = vm.vehicle_type AND vt.is_active = TRUE
        WHERE s.is_active = TRUE
        GROUP BY
            s.id, s.station_name, sa.sub_assembly_name,
            vm.id, vm.name, vm.model_id, vt.name
        ORDER BY s.id;
    """

    with connection.cursor() as cursor:
        cursor.execute(query)
        cols = [col[0] for col in cursor.description]
        rows = cursor.fetchall()

    data = [dict(zip(cols, row)) for row in rows]

    stations = {}
    for row in data:
        sid = row["station_id"]

        if sid not in stations:
            stations[sid] = {
                "station_id": sid,
                "station_name": row["station_name"],
                "sub_assembly_name": row["sub_assembly_name"],
                "total_components": row["total_components"],
                "vehicle_count": row["vehicle_count"],
                "avg_time_per_vehicle": row["avg_time_per_vehicle"],
                "vehicles": []
            }

        if row["vehicle_id"]:
            stations[sid]["vehicles"].append({
                "vehicle_id": row["vehicle_id"],
                "vehicle_name": row["vehicle_name"],
                "model_code": row["model_code"],
                "vehicle_type_name": row["vehicle_type_name"]
            })

    return list(stations.values())
