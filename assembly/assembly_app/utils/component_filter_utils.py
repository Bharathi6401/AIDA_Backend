from django.db import connection

def component_filter_data(status,vehicle_type,vehicle,assembly_type):
    query="""
        SELECT vc.component_id,
                cm.name, 
                vc.vehicle_id, 
                vm.name AS vehicle_name,
                vm.vehicle_type,
                vt.name AS vehicle_type_name,
                vc.assembly_type,
                at.name AS assembly_type_name,
                cm.torque,
                cm.part_number,
                cm.is_active
            FROM vehicle_components vc
            INNER JOIN component_mst cm ON vc.component_id=cm.id
            INNER JOIN vehicle_mst vm ON vc.vehicle_id=vm.id
            INNER JOIN assembly_type at ON vc.assembly_type=at.id
            INNER JOIN vehicle_type vt ON vm.vehicle_type=vt.id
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

    if assembly_type:
        if len(assembly_type) == 1:
            query += " AND vc.assembly_type=%s"
            params.append(assembly_type[0])
        else:
            placeholders = ','.join(['%s'] * len(assembly_type))
            query += f" AND vc.assembly_type IN ({placeholders})"
            params.extend(assembly_type)

    # if component:
    #     if len(component) == 1:
    #         query += " AND vc.component_id=%s"
    #         params.append(component[0])
    #     else:
    #         placeholders = ','.join(['%s'] * len(component))
    #         query += f" AND vc.component_id IN ({placeholders})"
    #         params.extend(component)
    
    query += " ORDER BY vc.id ASC;"

    with connection.cursor() as cursor:
        cursor.execute(query, params)
        rows = cursor.fetchall()
        columns = [col[0] for col in cursor.description]

    return [dict(zip(columns, row)) for row in rows]
    



