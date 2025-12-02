from django.db import connection


def get_vehicle_filter_data(status,vehicle_type,vehicle,model_id,department,plant,main_assembly):
    query="""
          SELECT 
                    v.id,
                    v.name,
                    v.model_id,
                    v.vehicle_type AS vehicle_type_id,
                    vt.name AS vehicle_type_name,
                    v.department AS department_id,
                    d.department_name,
                    v.assembly_id,
                    ma.main_assembly,
                    ma.plant,
                    pm.plant_name,
                    v.is_active As status
                FROM vehicle_mst v
                LEFT JOIN  vehicle_type vt ON vt.id = v.vehicle_type
                LEFT JOIN department_mst d ON d.department_id = v.department
                LEFT JOIN main_assembly_mst ma ON ma.id = v.assembly_id
                LEFT JOIN plant_mst pm ON ma.plant=pm.plant_id
                WHERE 1=1
    """
    params=[]

    if status:
        if len(status) == 1:
            query += " AND v.is_active=%s"
            params.append(status[0])
        else:
            placeholders = ','.join(['%s'] * len(status))
            query += f" AND v.is_active IN ({placeholders})"
            params.extend(status)

    if vehicle_type:
        if len(vehicle_type) == 1:
            query += " AND v.vehicle_type=%s"
            params.append(vehicle_type[0])
        else:
            placeholders = ','.join(['%s'] * len(vehicle_type))
            query += f" AND v.vehicle_type IN ({placeholders})"
            params.extend(vehicle_type)

    if vehicle:
        if len(vehicle) == 1:
            query += " AND v.id=%s"
            params.append(vehicle[0])
        else:
            placeholders = ','.join(['%s'] * len(vehicle))
            query += f" AND v.id IN ({placeholders})"
            params.extend(vehicle)

    if model_id:
        if len(model_id) == 1:
            query += " AND v.model_id=%s"
            params.append(model_id[0])
        else:
            placeholders = ','.join(['%s'] * len(model_id))
            query += f" AND v.model_id IN ({placeholders})"
            params.extend(model_id)
    
    if department:
        if len(department) == 1:
            query += " AND v.department=%s"
            params.append(department[0])
        else:
            placeholders = ','.join(['%s'] * len(department))
            query += f" AND v.department IN ({placeholders})"
            params.extend(department)

    if plant:
            if len(plant) == 1:
                query += " AND ma.plant=%s"
                params.append(plant[0])
            else:
                placeholders = ','.join(['%s'] * len(plant))
                query += f" AND ma.plant IN ({placeholders})"
                params.extend(plant)
    
    if main_assembly:
        if len(main_assembly) == 1:
                query += " AND ma.id=%s"
                params.append(main_assembly[0])
        else:
                placeholders = ','.join(['%s'] * len(main_assembly))
                query += f" AND ma.id IN ({placeholders})"
                params.extend(main_assembly)

    
    query += " ORDER BY v.id ASC;"

    with connection.cursor() as cursor:
        cursor.execute(query, params)
        rows = cursor.fetchall()
        columns = [col[0] for col in cursor.description]

    return [dict(zip(columns, row)) for row in rows]