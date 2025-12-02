from django.db import connection

def component_filter_data(status,vehicle_type,vehicle,plant,main_assembly):
    query="""
        SELECT 
            vc.component_id,
            cm.name, 
            vc.vehicle_id, 
            vm.name AS vehicle_name,
            vm.vehicle_type,
            vt.name AS vehicle_type_name,
            cm.torque,
            cm.part_number,
            cm.is_active,
            vc.main_assembly,
            mat.main_assembly AS main_assembly_name,
            mat.plant,
            pm.plant_name
        FROM vehicle_components vc
        LEFT JOIN component_mst cm ON vc.component_id=cm.id
        LEFT JOIN vehicle_mst vm ON vc.vehicle_id=vm.id
        LEFT JOIN vehicle_type vt ON vm.vehicle_type=vt.id
        LEFT JOIN main_assembly_mst mat ON vc.main_assembly=mat.id
        LEFT JOIN plant_mst pm ON mat.plant=pm.plant_id
        WHERE 1=1"""
    params=[]

    if status:
        if len(status) == 1:
            query += " AND cm.is_active=%s"
            params.append(status[0])
        else:
            placeholders = ','.join(['%s'] * len(status))
            query += f" AND cm.is_active IN ({placeholders})"
            params.extend(status)

    if vehicle_type:
        placeholders = ','.join(['%s'] * len(vehicle_type))
        query += f" AND vm.vehicle_type IN ({placeholders})"
        params.extend(vehicle_type)

    if vehicle:
        if len(vehicle) == 1:
            query += " AND vc.vehicle_id=%s"
            params.append(vehicle[0])
        else:
            placeholders = ','.join(['%s'] * len(vehicle))
            query += f" AND vc.vehicle_id IN ({placeholders})"
            params.extend(vehicle)

    if plant:
        if len(plant) == 1:
            query += " AND mat.plant=%s"
            params.append(plant[0])
        else:
            placeholders = ','.join(['%s'] * len(plant))
            query += f" AND mat.plant IN ({placeholders})"
            params.extend(plant)

    if main_assembly:
        if len(main_assembly) == 1:
            query += " AND vc.main_assembly=%s"
            params.append(main_assembly[0])
        else:
            placeholders = ','.join(['%s'] * len(main_assembly))
            query += f" AND vc.main_assembly IN ({placeholders})"
            params.extend(main_assembly)
    
    query += " ORDER BY vc.id ASC;"

    with connection.cursor() as cursor:
        cursor.execute(query, params)
        rows = cursor.fetchall()
        columns = [col[0] for col in cursor.description]

    return [dict(zip(columns, row)) for row in rows]
    



