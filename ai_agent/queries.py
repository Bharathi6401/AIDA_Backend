# queries.py - Enhanced with Asset Reading and Plant Queries

from typing import Optional, List, Dict, Any
from db import fetch_all, fetch_one, column_exists
from config import settings
from datetime import datetime, timedelta


# ============================================================================
# USERS QUERIES (users_mst)
# ============================================================================

def _users_columns() -> List[str]:
    table = settings.users_table if hasattr(settings, 'users_table') else 'users_mst'
    cols = [
        getattr(settings, 'col_id', 'id'),
        getattr(settings, 'col_name', 'username'),
        getattr(settings, 'col_email', 'email'),
        getattr(settings, 'col_is_active', 'isactive'),
        getattr(settings, 'col_role', 'usertype'),
        'gender', 'designation', 'address', 'employment_type', 'password',
        'contact', 'employee_id', getattr(settings, 'col_created_at', 'created_at'), 
        'updated_at', 'dob', 'blood_group'
    ]
    return [c for c in cols if column_exists(table, c)]


def list_all_users() -> List[Dict]:
    table = getattr(settings, 'users_table', 'users_mst')
    cols = _users_columns()
    select_cols = ', '.join(cols) if cols else '*'
    order_col = getattr(settings, 'col_id', 'id')
    return fetch_all(f"SELECT {select_cols} FROM {table} ORDER BY {order_col}")


def list_active_users() -> List[Dict]:
    table = getattr(settings, 'users_table', 'users_mst')
    col_active = getattr(settings, 'col_is_active', 'isactive')
    cols = _users_columns()
    select_cols = ', '.join(cols) if cols else '*'
    order_col = getattr(settings, 'col_id', 'id')
    if not column_exists(table, col_active):
        return []
    return fetch_all(f"SELECT {select_cols} FROM {table} WHERE {col_active} = TRUE ORDER BY {order_col}")


def list_inactive_users() -> List[Dict]:
    table = getattr(settings, 'users_table', 'users_mst')
    col_active = getattr(settings, 'col_is_active', 'isactive')
    cols = _users_columns()
    select_cols = ', '.join(cols) if cols else '*'
    order_col = getattr(settings, 'col_id', 'id')
    if not column_exists(table, col_active):
        return []
    return fetch_all(f"SELECT {select_cols} FROM {table} WHERE {col_active} = FALSE ORDER BY {order_col}")


def get_active_users_count() -> int:
    table = getattr(settings, 'users_table', 'users_mst')
    col_active = getattr(settings, 'col_is_active', 'isactive')
    if not column_exists(table, col_active):
        return 0
    row = fetch_one(f"SELECT COUNT(*) AS c FROM {table} WHERE {col_active} = TRUE")
    return int(row.get('c', 0)) if row else 0


def get_inactive_users_count() -> int:
    table = getattr(settings, 'users_table', 'users_mst')
    col_active = getattr(settings, 'col_is_active', 'isactive')
    if not column_exists(table, col_active):
        return 0
    row = fetch_one(f"SELECT COUNT(*) AS c FROM {table} WHERE {col_active} = FALSE")
    return int(row.get('c', 0)) if row else 0


def get_users_by_role() -> List[Dict]:
    table = getattr(settings, 'users_table', 'users_mst')
    col_role = getattr(settings, 'col_role', 'usertype')
    if not column_exists(table, col_role):
        row = fetch_one(f"SELECT COUNT(*) AS count FROM {table}")
        total = int(row.get('count', 0)) if row else 0
        return [{"role": "unknown", "count": total}] if total > 0 else []
    return fetch_all(
        f"SELECT COALESCE({col_role}::text, 'unknown') AS role, COUNT(*) AS count FROM {table} GROUP BY COALESCE({col_role}::text, 'unknown') ORDER BY role"
    )


def search_users_by_name(term: str) -> List[Dict]:
    table = getattr(settings, 'users_table', 'users_mst')
    col_name = getattr(settings, 'col_name', 'username')
    cols = _users_columns()
    select_cols = ', '.join(cols) if cols else '*'
    if not column_exists(table, col_name):
        return []
    return fetch_all(
        f"SELECT {select_cols} FROM {table} WHERE LOWER({col_name}) LIKE LOWER(%s) ORDER BY {col_name}",
        (f"%{term}%",),
    )


# ============================================================================
# TASK BOARD QUERIES
# ============================================================================

def get_all_reports() -> List[Dict]:
    """Get all task reports with full details"""
    query = """
        SELECT 
            t.task_id, t.asset_master_id AS machine_id,
            am.machine_name, am.model_id AS model_number,
            am.model_line AS line_id, lm.line_name,
            t.date AS date_of_service, t.maintanence_type AS reason_id,
            mt.service_name AS reason, t.status, um.username AS assigned_to,
            t.description, t.assigned_at, t.completed_at, t.approved_at,
            t.started_at, t.priority,
            CASE 
                WHEN t.completed_at IS NOT NULL AND t.started_at IS NOT NULL THEN
                    EXTRACT(EPOCH FROM (t.completed_at - t.started_at))::INTEGER
                ELSE NULL
            END AS time_taken_seconds,
            COALESCE(json_agg(
                json_build_object('note', tn.note, 'created_at', tn.created_at)
            ) FILTER (WHERE tn.id IS NOT NULL), '[]') AS notes
        FROM task_board t
        INNER JOIN model_master am ON am.id = t.asset_master_id
        LEFT JOIN line_mst lm ON am.model_line = lm.line_id
        INNER JOIN maintanence_type_mst mt ON t.maintanence_type = mt.service_id
        INNER JOIN users_mst um ON um.id = t.assigned_to
        LEFT JOIN task_notes tn ON t.task_id = tn.task_id
        WHERE t.is_active = TRUE
        GROUP BY 
            t.task_id, t.asset_master_id, am.machine_name, am.model_id, 
            am.model_line, lm.line_name, t.date, t.maintanence_type, 
            mt.service_name, t.status, um.username, t.description, 
            t.assigned_at, t.completed_at, t.approved_at, t.started_at, t.priority
        ORDER BY t.date DESC
    """
    return fetch_all(query)


def get_tasks_by_status(status: int) -> List[Dict]:
    query = """
        SELECT 
            t.task_id, t.description, t.status, t.priority,
            am.machine_name, um.username AS assigned_to,
            t.date, mt.service_name AS maintenance_type
        FROM task_board t
        INNER JOIN model_master am ON am.id = t.asset_master_id
        INNER JOIN users_mst um ON um.id = t.assigned_to
        INNER JOIN maintanence_type_mst mt ON t.maintanence_type = mt.service_id
        WHERE t.is_active = TRUE AND t.status = %s
        ORDER BY t.date DESC
    """
    return fetch_all(query, (status,))


def get_tasks_by_priority(priority: str) -> List[Dict]:
    query = """
        SELECT 
            t.task_id, t.description, t.status, t.priority,
            am.machine_name, um.username AS assigned_to,
            t.date, mt.service_name AS maintenance_type
        FROM task_board t
        INNER JOIN model_master am ON am.id = t.asset_master_id
        INNER JOIN users_mst um ON um.id = t.assigned_to
        INNER JOIN maintanence_type_mst mt ON t.maintanence_type = mt.service_id
        WHERE t.is_active = TRUE AND LOWER(t.priority) = LOWER(%s)
        ORDER BY t.date DESC
    """
    return fetch_all(query, (priority,))


def get_tasks_by_date_range(from_date: str, to_date: str) -> List[Dict]:
    query = """
        SELECT 
            t.task_id, t.description, t.status, t.priority,
            am.machine_name, um.username AS assigned_to,
            t.date, t.completed_at, mt.service_name AS maintenance_type
        FROM task_board t
        INNER JOIN model_master am ON am.id = t.asset_master_id
        INNER JOIN users_mst um ON um.id = t.assigned_to
        INNER JOIN maintanence_type_mst mt ON t.maintanence_type = mt.service_id
        WHERE t.is_active = TRUE
          AND t.completed_at IS NOT NULL
          AND t.completed_at >= %s::date
          AND t.completed_at < (%s::date + INTERVAL '1 day')
        ORDER BY t.completed_at DESC
    """
    return fetch_all(query, (from_date, to_date))


def get_reports_for_lines(line_ids: List[int]) -> List[Dict]:
    if not line_ids:
        return []
    
    query = """
        SELECT 
            t.task_id, t.asset_master_id AS machine_id,
            am.machine_name, am.model_id AS model_number,
            am.model_line AS line_id, lm.line_name,
            t.date AS date_of_service, t.maintanence_type AS reason,
            t.status, um.username AS assigned_to, t.description,
            t.assigned_at, t.completed_at, t.approved_at,
            COALESCE(json_agg(tn.note) FILTER (WHERE tn.id IS NOT NULL), '[]') AS notes
        FROM task_board t
        INNER JOIN model_master am ON am.id = t.asset_master_id
        LEFT JOIN line_mst lm ON am.model_line = lm.line_id
        INNER JOIN users_mst um ON um.id = t.assigned_to
        LEFT JOIN task_notes tn ON t.task_id = tn.task_id
        WHERE t.is_active = TRUE AND am.model_line = ANY(%s)
        GROUP BY 
            t.task_id, t.asset_master_id, am.machine_name, am.model_id, 
            am.model_line, lm.line_name, t.date, t.maintanence_type, 
            t.status, um.username, t.description, t.assigned_at, 
            t.completed_at, t.approved_at, t.started_at
        ORDER BY t.date DESC
    """
    return fetch_all(query, (line_ids,))


def get_report_filter_data(status=None, reason=None, plants=None, areas=None, 
                          lines=None, users=None, machines=None, 
                          from_date=None, to_date=None) -> List[Dict]:
    query = """
        SELECT 
            tb.status, tb.task_id, mm.id as machine_pk,
            mm.model_id as model_number, mm.machine_name,
            tb.date as date_of_service, tb.description,
            tb.assigned_at, tb.completed_at, tb.approved_at,
            mt.service_name as reason, mm.model_plant, mm.area_id,
            am.area_name, mm.model_line, pm.plant_name, lm.line_name,
            us.id as user_id, us.username as assigned_to,
            COALESCE(
                json_agg(json_build_object('note', tn.note)) 
                FILTER (WHERE tn.id IS NOT NULL), '[]'
            ) AS notes
        FROM task_board tb
        LEFT JOIN maintanence_type_mst mt ON tb.maintanence_type = mt.service_id
        LEFT JOIN model_master mm ON tb.asset_master_id = mm.id
        LEFT JOIN plant_mst pm ON mm.model_plant = pm.plant_id
        LEFT JOIN line_mst lm ON mm.model_line = lm.line_id
        LEFT JOIN users_mst us ON tb.assigned_to = us.id
        LEFT JOIN area_mst am ON mm.area_id = am.area_id
        LEFT JOIN task_notes tn ON tb.task_id = tn.task_id
        WHERE tb.is_active = TRUE
    """
    
    params = []
    
    if status:
        placeholders = ','.join(['%s'] * len(status))
        query += f" AND tb.status IN ({placeholders})"
        params.extend(status)
    
    if reason:
        placeholders = ','.join(['%s'] * len(reason))
        query += f" AND tb.maintanence_type IN ({placeholders})"
        params.extend(reason)
    
    if plants:
        placeholders = ','.join(['%s'] * len(plants))
        query += f" AND mm.model_plant IN ({placeholders})"
        params.extend(plants)
    
    if areas:
        placeholders = ','.join(['%s'] * len(areas))
        query += f" AND mm.area_id IN ({placeholders})"
        params.extend(areas)
    
    if lines:
        placeholders = ','.join(['%s'] * len(lines))
        query += f" AND mm.model_line IN ({placeholders})"
        params.extend(lines)
    
    if users:
        placeholders = ','.join(['%s'] * len(users))
        query += f" AND tb.assigned_to IN ({placeholders})"
        params.extend(users)
    
    if machines:
        placeholders = ','.join(['%s'] * len(machines))
        query += f" AND tb.asset_master_id IN ({placeholders})"
        params.extend(machines)
    
    if from_date and to_date:
        query += " AND tb.date BETWEEN %s AND %s"
        params.extend([from_date, to_date])
    
    query += """
        GROUP BY 
            tb.status, tb.task_id, mm.id, mm.model_id, mm.machine_name,
            tb.date, tb.description, tb.assigned_at, tb.completed_at, 
            tb.approved_at, tb.started_at, mt.service_name, mm.model_plant, 
            mm.area_id, am.area_name, mm.model_line, pm.plant_name, 
            lm.line_name, us.id, us.username
        ORDER BY tb.date DESC
    """
    
    return fetch_all(query, tuple(params))


# ============================================================================
# MODEL MASTER QUERIES
# ============================================================================

def get_all_machines() -> List[Dict]:
    query = """
        SELECT 
            mm.id, mm.model_id, mm.machine_name, mm.oem, mm.oem_contact,
            mm.amc_start_date, mm.amc_end_date, mm.status,
            pm.plant_name, lm.line_name, am.area_name
        FROM model_master mm
        LEFT JOIN plant_mst pm ON mm.model_plant = pm.plant_id
        LEFT JOIN line_mst lm ON mm.model_line = lm.line_id
        LEFT JOIN area_mst am ON mm.area_id = am.area_id
        WHERE mm.status = TRUE
        ORDER BY mm.machine_name
    """
    return fetch_all(query)


def get_machines_by_plant(plant_id: int) -> List[Dict]:
    query = """
        SELECT 
            mm.id, mm.model_id, mm.machine_name, mm.oem,
            pm.plant_name, lm.line_name
        FROM model_master mm
        LEFT JOIN plant_mst pm ON mm.model_plant = pm.plant_id
        LEFT JOIN line_mst lm ON mm.model_line = lm.line_id
        WHERE mm.model_plant = %s AND mm.status = TRUE
        ORDER BY mm.machine_name
    """
    return fetch_all(query, (plant_id,))


def get_machines_by_line(line_id: int) -> List[Dict]:
    query = """
        SELECT 
            mm.id, mm.model_id, mm.machine_name, mm.oem,
            lm.line_name, pm.plant_name
        FROM model_master mm
        LEFT JOIN line_mst lm ON mm.model_line = lm.line_id
        LEFT JOIN plant_mst pm ON mm.model_plant = pm.plant_id
        WHERE mm.model_line = %s AND mm.status = TRUE
        ORDER BY mm.machine_name
    """
    return fetch_all(query, (line_id,))


def search_machines_by_name(term: str) -> List[Dict]:
    query = """
        SELECT 
            mm.id, mm.model_id, mm.machine_name, mm.oem,
            pm.plant_name, lm.line_name
        FROM model_master mm
        LEFT JOIN plant_mst pm ON mm.model_plant = pm.plant_id
        LEFT JOIN line_mst lm ON mm.model_line = lm.line_id
        WHERE LOWER(mm.machine_name) LIKE LOWER(%s) AND mm.status = TRUE
        ORDER BY mm.machine_name
    """
    return fetch_all(query, (f'%{term}%',))


# ============================================================================
# LINE QUERIES
# ============================================================================

def get_all_lines() -> List[Dict]:
    query = """
        SELECT 
            lm.line_id, lm.line_name, 
            um.username AS supervisor_name,
            am.area_name, pm.plant_name
        FROM line_mst lm
        LEFT JOIN users_mst um ON lm.line_supervisor = um.id
        LEFT JOIN area_mst am ON lm.area_id = am.area_id
        LEFT JOIN plant_mst pm ON am.plant = pm.plant_id
        WHERE lm.is_active = TRUE
        ORDER BY lm.line_name
    """
    return fetch_all(query)


def get_lines_by_area(area_id: int) -> List[Dict]:
    query = """
        SELECT 
            lm.line_id, lm.line_name, 
            um.username AS supervisor_name
        FROM line_mst lm
        LEFT JOIN users_mst um ON lm.line_supervisor = um.id
        WHERE lm.area_id = %s AND lm.is_active = TRUE
        ORDER BY lm.line_name
    """
    return fetch_all(query, (area_id,))


# ============================================================================
# PLANT QUERIES (Enhanced)
# ============================================================================

def get_all_plants() -> List[Dict]:
    query = """
        SELECT 
            pm.plant_id, pm.plant_name, pm.address, pm.pincode,
            pm.gst_number, um.username AS manager_name, pm.plant_location
        FROM plant_mst pm
        LEFT JOIN users_mst um ON pm.plant_manager = um.id
        WHERE pm.is_active = TRUE
        ORDER BY pm.plant_name
    """
    return fetch_all(query)


def get_plant_by_id(plant_id: int) -> Dict:
    query = """
        SELECT 
            pm.plant_id, pm.plant_name, pm.address, pm.pincode,
            pm.gst_number, pm.business_registration_number,
            um.username AS manager_name, pm.start_time, pm.end_time,
            pm.plant_location, pm.state
        FROM plant_mst pm
        LEFT JOIN users_mst um ON pm.plant_manager = um.id
        WHERE pm.plant_id = %s AND pm.is_active = TRUE
    """
    return fetch_one(query, (plant_id,))


def get_plants_by_location(location: str) -> List[Dict]:
    """Get plants by location/city"""
    query = """
        SELECT 
            pm.plant_id, pm.plant_name, pm.address, pm.pincode,
            pm.plant_location, um.username AS manager_name
        FROM plant_mst pm
        LEFT JOIN users_mst um ON pm.plant_manager = um.id
        WHERE pm.is_active = TRUE 
          AND LOWER(pm.plant_location) LIKE LOWER(%s)
        ORDER BY pm.plant_name
    """
    return fetch_all(query, (f'%{location}%',))


def get_plants_by_state(state_id: int) -> List[Dict]:
    """Get plants by state"""
    query = """
        SELECT 
            pm.plant_id, pm.plant_name, pm.address, pm.pincode,
            pm.plant_location, um.username AS manager_name
        FROM plant_mst pm
        LEFT JOIN users_mst um ON pm.plant_manager = um.id
        WHERE pm.is_active = TRUE AND pm.state = %s
        ORDER BY pm.plant_name
    """
    return fetch_all(query, (state_id,))


def get_plant_statistics() -> Dict:
    """Get plant statistics"""
    query = """
        SELECT 
            COUNT(*) as total_plants,
            COUNT(*) FILTER (WHERE is_active = TRUE) as active_plants,
            COUNT(*) FILTER (WHERE is_active = FALSE) as inactive_plants,
            COUNT(DISTINCT state) as states_count,
            COUNT(DISTINCT plant_location) as locations_count
        FROM plant_mst
    """
    return fetch_one(query)


def search_plants_by_name(term: str) -> List[Dict]:
    """Search plants by name"""
    query = """
        SELECT 
            pm.plant_id, pm.plant_name, pm.address, pm.pincode,
            pm.plant_location, um.username AS manager_name
        FROM plant_mst pm
        LEFT JOIN users_mst um ON pm.plant_manager = um.id
        WHERE pm.is_active = TRUE 
          AND LOWER(pm.plant_name) LIKE LOWER(%s)
        ORDER BY pm.plant_name
    """
    return fetch_all(query, (f'%{term}%',))


def get_plants_created_recently(days: int = 30) -> List[Dict]:
    """Get plants created in last N days"""
    query = """
        SELECT 
            pm.plant_id, pm.plant_name, pm.address, pm.created_at,
            um.username AS manager_name
        FROM plant_mst pm
        LEFT JOIN users_mst um ON pm.plant_manager = um.id
        WHERE pm.is_active = TRUE 
          AND pm.created_at >= NOW() - INTERVAL '%s days'
        ORDER BY pm.created_at DESC
    """
    return fetch_all(query, (days,))


# ============================================================================
# AREA QUERIES
# ============================================================================

def get_all_areas() -> List[Dict]:
    query = """
        SELECT 
            am.area_id, am.area_name,
            pm.plant_name, um.username AS supervisor_name
        FROM area_mst am
        LEFT JOIN plant_mst pm ON am.plant = pm.plant_id
        LEFT JOIN users_mst um ON am.area_supervisor = um.id
        WHERE am.is_active = TRUE
        ORDER BY am.area_name
    """
    return fetch_all(query)


def get_areas_by_plant(plant_id: int) -> List[Dict]:
    query = """
        SELECT 
            am.area_id, am.area_name,
            um.username AS supervisor_name
        FROM area_mst am
        LEFT JOIN users_mst um ON am.area_supervisor = um.id
        WHERE am.plant = %s AND am.is_active = TRUE
        ORDER BY am.area_name
    """
    return fetch_all(query, (plant_id,))


# ============================================================================
# MAINTENANCE TYPE QUERIES
# ============================================================================

def get_all_maintenance_types() -> List[Dict]:
    query = """
        SELECT service_id, service_name
        FROM maintanence_type_mst
        WHERE is_active = TRUE
        ORDER BY service_name
    """
    return fetch_all(query)


# ============================================================================
# TASK NOTES QUERIES
# ============================================================================

def get_notes_by_task(task_id: int) -> List[Dict]:
    query = """
        SELECT 
            tn.id, tn.note, tn.created_at,
            um.username AS created_by_name
        FROM task_notes tn
        LEFT JOIN users_mst um ON tn.created_by = um.id
        WHERE tn.task_id = %s
        ORDER BY tn.created_at DESC
    """
    return fetch_all(query, (task_id,))


# ============================================================================
# STATISTICS QUERIES
# ============================================================================

def get_task_statistics() -> Dict:
    query = """
        SELECT 
            COUNT(*) as total_tasks,
            COUNT(CASE WHEN status = 0 THEN 1 END) as pending_tasks,
            COUNT(CASE WHEN status = 1 THEN 1 END) as in_progress_tasks,
            COUNT(CASE WHEN status = 2 THEN 1 END) as on_hold_tasks,
            COUNT(CASE WHEN status = 3 THEN 1 END) as completed_tasks,
            COUNT(CASE WHEN priority = 'High' THEN 1 END) as high_priority,
            COUNT(CASE WHEN priority = 'medium' THEN 1 END) as medium_priority,
            COUNT(CASE WHEN priority = 'Low' THEN 1 END) as low_priority
        FROM task_board
        WHERE is_active = TRUE
    """
    return fetch_one(query)


def get_maintenance_type_breakdown() -> List[Dict]:
    query = """
        SELECT 
            mt.service_name,
            COUNT(tb.task_id) as task_count
        FROM maintanence_type_mst mt
        LEFT JOIN task_board tb ON mt.service_id = tb.maintanence_type AND tb.is_active = TRUE
        WHERE mt.is_active = TRUE
        GROUP BY mt.service_id, mt.service_name
        ORDER BY task_count DESC
    """
    return fetch_all(query)


def get_user_task_workload() -> List[Dict]:
    query = """
        SELECT 
            um.username,
            COUNT(tb.task_id) as total_tasks,
            COUNT(CASE WHEN tb.status != 3 THEN 1 END) as active_tasks,
            COUNT(CASE WHEN tb.status = 3 THEN 1 END) as completed_tasks
        FROM users_mst um
        LEFT JOIN task_board tb ON um.id = tb.assigned_to AND tb.is_active = TRUE
        WHERE um.isactive = TRUE
        GROUP BY um.id, um.username
        ORDER BY active_tasks DESC
    """
    return fetch_all(query)


# ============================================================================
# NEW: ASSET READING QUERIES
# ============================================================================

def get_all_asset_readings() -> List[Dict]:
    """Get latest 100 asset readings"""
    query = """
        SELECT 
            id, timestamp, value, raw_value, 
            parameter_id, device_parameter_id, shift_id
        FROM asset_reading
        ORDER BY timestamp DESC
        LIMIT 100
    """
    return fetch_all(query)


def get_asset_readings_by_parameter(parameter_id: int) -> List[Dict]:
    """Get readings for specific parameter"""
    query = """
        SELECT 
            id, timestamp, value, raw_value, 
            parameter_id, device_parameter_id
        FROM asset_reading
        WHERE parameter_id = %s
        ORDER BY timestamp DESC
        LIMIT 100
    """
    return fetch_all(query, (parameter_id,))


def get_asset_readings_by_device_parameter(device_parameter_id: int) -> List[Dict]:
    """Get readings for specific device parameter"""
    query = """
        SELECT 
            id, timestamp, value, raw_value, 
            parameter_id, device_parameter_id
        FROM asset_reading
        WHERE device_parameter_id = %s
        ORDER BY timestamp DESC
        LIMIT 100
    """
    return fetch_all(query, (device_parameter_id,))


def get_asset_readings_by_date_range(from_date: str, to_date: str) -> List[Dict]:
    """Get readings within date range"""
    query = """
        SELECT 
            id, timestamp, value, raw_value, 
            parameter_id, device_parameter_id
        FROM asset_reading
        WHERE timestamp >= %s::timestamp
          AND timestamp < (%s::timestamp + INTERVAL '1 day')
        ORDER BY timestamp DESC
    """
    return fetch_all(query, (from_date, to_date))


def get_asset_reading_statistics() -> Dict:
    """Get overall reading statistics"""
    query = """
        SELECT 
            COUNT(*) as total_readings,
            AVG(value) as avg_value,
            MAX(value) as max_value,
            MIN(value) as min_value,
            COUNT(DISTINCT parameter_id) as parameters_count,
            COUNT(DISTINCT device_parameter_id) as device_parameters_count
        FROM asset_reading
    """
    return fetch_one(query)


def get_asset_reading_anomalies(threshold_percent: float = 20.0) -> List[Dict]:
    """Get readings that are anomalies (threshold% above average)"""
    query = """
        WITH stats AS (
            SELECT AVG(value) AS avg_val FROM asset_reading
        )
        SELECT 
            a.id, a.timestamp, a.value, a.parameter_id,
            (a.value - stats.avg_val) as diff_from_avg
        FROM asset_reading a, stats
        WHERE a.value > stats.avg_val * (1 + %s / 100.0)
        ORDER BY a.timestamp DESC
        LIMIT 100
    """
    return fetch_all(query, (threshold_percent,))


def get_latest_readings_by_parameter() -> List[Dict]:
    """Get latest reading for each parameter"""
    query = """
        SELECT DISTINCT ON (parameter_id)
            parameter_id, value, timestamp, device_parameter_id
        FROM asset_reading
        ORDER BY parameter_id, timestamp DESC
    """
    return fetch_all(query)


def get_asset_reading_aggregates(period: str = 'day') -> List[Dict]:
    """Get aggregated readings by time period (day/hour/month)"""
    if period == 'hour':
        trunc_func = "DATE_TRUNC('hour', timestamp)"
    elif period == 'month':
        trunc_func = "DATE_TRUNC('month', timestamp)"
    else:
        trunc_func = "DATE_TRUNC('day', timestamp)"
    
    query = f"""
        SELECT 
            {trunc_func} AS time_period,
            parameter_id,
            AVG(value) AS avg_value,
            MAX(value) AS max_value,
            MIN(value) AS min_value,
            COUNT(*) AS reading_count
        FROM asset_reading
        GROUP BY time_period, parameter_id
        ORDER BY time_period DESC, parameter_id
        LIMIT 100
    """
    return fetch_all(query)


# ---------------------------------------------------------------------------
# Additional helper queries for sensor/plant reporting
# NOTE: These functions assume `device_parameter_id` on `asset_reading` can be
# associated with `model_master.id` (device/machine) to map readings to a plant
# via `model_master.model_plant -> plant_mst.plant_id`. If your schema differs,
# adjust the JOINs accordingly.
# ---------------------------------------------------------------------------

def get_readings_last_24_hours() -> List[Dict]:
    """Get readings from the last 24 hours"""
    query = """
        SELECT id, timestamp, value, raw_value, parameter_id, device_parameter_id
        FROM asset_reading
        WHERE timestamp >= NOW() - INTERVAL '1 day'
        ORDER BY timestamp DESC
        LIMIT 500
    """
    return fetch_all(query)


def get_asset_count_by_plant() -> List[Dict]:
    """Return number of assets (machines) grouped by plant"""
    query = """
        SELECT pm.plant_id, pm.plant_name, COUNT(mm.id) AS asset_count
        FROM plant_mst pm
        LEFT JOIN model_master mm ON mm.model_plant = pm.plant_id
        WHERE pm.is_active = TRUE
        GROUP BY pm.plant_id, pm.plant_name
        ORDER BY asset_count DESC, pm.plant_name
    """
    return fetch_all(query)


def get_latest_readings_by_plant(limit: int = 100) -> List[Dict]:
    """Get latest readings and include plant name by joining through model_master.

    Assumption: asset_reading.device_parameter_id -> model_master.id
    """
    query = """
        SELECT pm.plant_id, COALESCE(pm.plant_name, 'unknown') AS plant_name,
               ar.id, ar.timestamp, ar.value, ar.parameter_id
        FROM asset_reading ar
        LEFT JOIN device_parameter_mst dpm ON dpm.id = ar.device_parameter_id
        LEFT JOIN device_mst dm ON dm.id = dpm.device_id
        LEFT JOIN model_master mm ON mm.id = dm.asset_id
        LEFT JOIN plant_mst pm ON pm.plant_id = mm.model_plant
        ORDER BY ar.timestamp DESC
        LIMIT %s
    """
    return fetch_all(query, (limit,))


def get_avg_reading_per_plant() -> List[Dict]:
    """Return average reading grouped by plant (assumes mapping via model_master)."""
    query = """
        SELECT pm.plant_id, COALESCE(pm.plant_name, 'unknown') AS plant_name,
               AVG(ar.value) AS avg_value, COUNT(ar.id) AS reading_count
        FROM asset_reading ar
        LEFT JOIN device_parameter_mst dpm ON dpm.id = ar.device_parameter_id
        LEFT JOIN device_mst dm ON dm.id = dpm.device_id
        LEFT JOIN model_master mm ON mm.id = dm.asset_id
        LEFT JOIN plant_mst pm ON pm.plant_id = mm.model_plant
        GROUP BY pm.plant_id, pm.plant_name
        ORDER BY avg_value DESC
    """
    return fetch_all(query)


def get_top_plants_by_energy(limit: int = 5) -> List[Dict]:
    """Return top plants by average energy reading (avg value)"""
    # Calculate energy consumption over the last 24 hours per device_parameter
    # by taking (MAX(value) - MIN(value)) per device parameter (cumulative meters),
    # then summing those deltas per plant. This is more accurate for kWh meters
    # than averaging instantaneous power values.
    query = """
        SELECT pm.plant_id,
               COALESCE(pm.plant_name, 'unknown') AS plant_name,
               COALESCE(SUM(delta), 0) AS energy_kwh
        FROM (
            SELECT dpm.id AS dpm_id,
                   dm.id AS device_id,
                   mm.model_plant,
                   (MAX(ar.value) - MIN(ar.value)) AS delta
            FROM asset_reading ar
            JOIN device_parameter_mst dpm ON dpm.id = ar.device_parameter_id
            JOIN device_mst dm ON dm.id = dpm.device_id
            JOIN model_master mm ON mm.id = dm.asset_id
            LEFT JOIN asset_parameter ap ON ap.id = dpm.parameter_id
            WHERE ar.timestamp >= NOW() - INTERVAL '1 day'
              AND (
                    LOWER(COALESCE(ap.name, '')) LIKE '%%energy%%' OR
                    LOWER(COALESCE(ap.name, '')) LIKE '%%power%%' OR
                    LOWER(COALESCE(ap.unit, '')) IN ('kwh', 'kw') OR
                    LOWER(COALESCE(ap.code, '')) LIKE '%%energy%%' OR
                    LOWER(COALESCE(ap.code, '')) LIKE '%%power%%'
                  )
            GROUP BY dpm.id, dm.id, mm.model_plant
        ) AS per_device
        LEFT JOIN plant_mst pm ON pm.plant_id = per_device.model_plant
        GROUP BY pm.plant_id, pm.plant_name
        ORDER BY energy_kwh DESC
        LIMIT %s
    """
    return fetch_all(query, (limit,))


def get_count_readings_per_parameter() -> List[Dict]:
    """Count of readings grouped by parameter_id"""
    query = """
        SELECT ar.parameter_id,
               COALESCE(ap.name, 'unknown') AS parameter_name,
               COUNT(*) AS count
        FROM asset_reading ar
        LEFT JOIN asset_parameter ap ON ap.id = ar.parameter_id
        GROUP BY ar.parameter_id, ap.name
        ORDER BY count DESC
    """
    return fetch_all(query)


# ---------------------------------------------------------------------------
# Machine -> Device -> Parameter -> Reading helpers
# ---------------------------------------------------------------------------

def get_all_readings_full(limit: int = 10000) -> List[Dict]:
    """Return readings with machine, device and parameter metadata.

    This attempts to join readings to device_parameter_mst -> device_mst -> model_master
    and asset_parameter to provide friendly names. It tolerates readings that
    reference either device_parameter_id or parameter_id.
    """
    query = """
        SELECT
            mm.machine_name AS machine_name,
            dm.name AS device_name,
            COALESCE(ap.name, 'unknown') AS parameter_name,
            COALESCE(ap.unit, '') AS unit,
            ar.timestamp,
            ar.value,
            ar.raw_value,
            ar.id as reading_id
        FROM asset_reading ar
        LEFT JOIN device_parameter_mst dpm ON dpm.id = ar.device_parameter_id
        LEFT JOIN device_mst dm ON dm.id = dpm.device_id
        LEFT JOIN model_master mm ON mm.id = dm.asset_id
        LEFT JOIN asset_parameter ap ON ap.id = COALESCE(ar.parameter_id, dpm.parameter_id)
        ORDER BY mm.machine_name NULLS LAST, dm.name NULLS LAST, ap.name NULLS LAST, ar.timestamp DESC
        LIMIT %s
    """
    return fetch_all(query, (limit,))


def get_readings_between_dates(from_date: str, to_date: str, limit: int = 500) -> List[Dict]:
    """Get readings between two dates (inclusive start, inclusive end-day).

    Dates should be ISO strings like '2025-09-18'. to_date is inclusive up to the day end.
    """
    query = """
        SELECT
            mm.machine_name AS machine_name,
            dm.name AS device_name,
            COALESCE(ap.name, 'unknown') AS parameter_name,
            ar.timestamp,
            ar.value,
            ar.raw_value,
            ar.id as reading_id
        FROM asset_reading ar
        LEFT JOIN device_parameter_mst dpm ON dpm.id = ar.device_parameter_id
        LEFT JOIN device_mst dm ON dm.id = dpm.device_id
        LEFT JOIN model_master mm ON mm.id = dm.asset_id
        LEFT JOIN asset_parameter ap ON ap.id = COALESCE(ar.parameter_id, dpm.parameter_id)
        WHERE ar.timestamp >= %s::timestamp
          AND ar.timestamp < (%s::timestamp + INTERVAL '1 day')
        ORDER BY ar.timestamp ASC
        LIMIT %s
    """
    return fetch_all(query, (from_date, to_date, limit))


def get_high_temperature_readings(threshold: float = 80.0, limit: int = 500) -> List[Dict]:
    """Find readings likely representing temperature above `threshold`.

    We filter parameters that look like temperature (name/unit heuristics) and
    return readings where value > threshold.
    """
    query = """
        SELECT
            mm.machine_name AS machine_name,
            dm.name AS device_name,
            COALESCE(ap.name, 'unknown') AS parameter_name,
            COALESCE(ap.unit, '') AS unit,
            ar.timestamp,
            ar.value,
            ar.raw_value,
            ar.id as reading_id
        FROM asset_reading ar
        LEFT JOIN device_parameter_mst dpm ON dpm.id = ar.device_parameter_id
        LEFT JOIN device_mst dm ON dm.id = dpm.device_id
        LEFT JOIN model_master mm ON mm.id = dm.asset_id
        LEFT JOIN asset_parameter ap ON ap.id = COALESCE(ar.parameter_id, dpm.parameter_id)
        WHERE ar.value > %s
          AND (
                LOWER(COALESCE(ap.name, '')) LIKE '%%temp%%' OR
                LOWER(COALESCE(ap.name, '')) LIKE '%%temperature%%' OR
                LOWER(COALESCE(ap.unit, '')) LIKE '%%c%%' OR
                LOWER(COALESCE(ap.unit, '')) LIKE '%%°c%%'
              )
        ORDER BY ar.timestamp DESC
        LIMIT %s
    """
    return fetch_all(query, (threshold, limit))


def get_readings_count_per_machine(limit: int = 1000) -> List[Dict]:
    """Return total readings count grouped by machine (machine_name)."""
    query = """
        SELECT
            COALESCE(mm.machine_name, 'unknown') AS machine_name,
            COUNT(ar.id) AS total_readings
        FROM model_master mm
        LEFT JOIN device_mst dm ON dm.asset_id = mm.id
        LEFT JOIN device_parameter_mst dpm ON dpm.device_id = dm.id
        LEFT JOIN asset_reading ar ON (ar.device_parameter_id = dpm.id OR ar.parameter_id = dpm.parameter_id)
        GROUP BY mm.machine_name
        ORDER BY total_readings DESC
        LIMIT %s
    """
    return fetch_all(query, (limit,))


def get_most_recent_value_per_parameter_per_device(limit: int = 1000) -> List[Dict]:
    """Return the most recent reading for each device-parameter combination.

    Uses a lateral subquery to fetch the latest reading per device_parameter_mst row.
    """
    query = """
        SELECT
            mm.machine_name AS machine_name,
            dm.name AS device_name,
            COALESCE(ap.name, 'unknown') AS parameter_name,
            COALESCE(ap.unit, '') AS unit,
            latest.value,
            latest.timestamp,
            dpm.id AS device_parameter_id
        FROM device_parameter_mst dpm
        LEFT JOIN device_mst dm ON dm.id = dpm.device_id
        LEFT JOIN model_master mm ON mm.id = dm.asset_id
        LEFT JOIN asset_parameter ap ON ap.id = dpm.parameter_id
        LEFT JOIN LATERAL (
            SELECT ar.value, ar.timestamp
            FROM asset_reading ar
            WHERE (ar.device_parameter_id = dpm.id OR ar.parameter_id = dpm.parameter_id)
            ORDER BY ar.timestamp DESC
            LIMIT 1
        ) latest ON TRUE
        ORDER BY mm.machine_name NULLS LAST, dm.name NULLS LAST, ap.name NULLS LAST
        LIMIT %s
    """
    return fetch_all(query, (limit,))


def get_avg_reading_per_parameter(limit: int = 1000) -> List[Dict]:
    """Return average reading grouped by machine, device and parameter."""
    query = """
        SELECT
            COALESCE(mm.machine_name, 'unknown') AS machine_name,
            COALESCE(dm.name, 'unknown') AS device_name,
            COALESCE(ap.name, 'unknown') AS parameter_name,
            AVG(ar.value) AS avg_value,
            COUNT(ar.id) AS reading_count
        FROM asset_reading ar
        LEFT JOIN device_parameter_mst dpm ON dpm.id = ar.device_parameter_id
        LEFT JOIN device_mst dm ON dm.id = dpm.device_id
        LEFT JOIN model_master mm ON mm.id = dm.asset_id
        LEFT JOIN asset_parameter ap ON ap.id = COALESCE(ar.parameter_id, dpm.parameter_id)
        GROUP BY mm.machine_name, dm.name, ap.name
        ORDER BY avg_value DESC
        LIMIT %s
    """
    return fetch_all(query, (limit,))


def get_all_readings_full_summary(limit: int = 10000) -> Dict[str, Any]:
    """Return count and rows for get_all_readings_full."""
    rows = get_all_readings_full(limit)
    total = len(rows) if isinstance(rows, list) else 0
    return {"count": total, "rows": rows}


def get_readings_between_dates_summary(from_date: str, to_date: str, limit: int = 500) -> Dict[str, Any]:
    """Return count and rows for readings between two dates."""
    rows = get_readings_between_dates(from_date, to_date, limit)
    total = len(rows) if isinstance(rows, list) else 0
    return {"count": total, "rows": rows}


def get_high_temperature_readings_summary(threshold: float = 80.0, limit: int = 500) -> Dict[str, Any]:
    """Return count and rows for high temperature readings."""
    rows = get_high_temperature_readings(threshold, limit)
    total = len(rows) if isinstance(rows, list) else 0
    return {"count": total, "rows": rows}


def get_readings_count_per_machine_summary(limit: int = 1000) -> Dict[str, Any]:
    """Return per-machine counts plus totals."""
    rows = get_readings_count_per_machine(limit)
    count_machines = len(rows) if isinstance(rows, list) else 0
    total_readings = 0
    if isinstance(rows, list):
        for r in rows:
            try:
                total_readings += int(r.get('total_readings', 0))
            except Exception:
                continue
    return {"count": count_machines, "total_readings": total_readings, "rows": rows}


def get_most_recent_value_per_parameter_per_device_summary(limit: int = 1000) -> Dict[str, Any]:
    rows = get_most_recent_value_per_parameter_per_device(limit)
    total = len(rows) if isinstance(rows, list) else 0
    return {"count": total, "rows": rows}


def get_avg_reading_per_parameter_summary(limit: int = 1000) -> Dict[str, Any]:
    rows = get_avg_reading_per_parameter(limit)
    count_rows = len(rows) if isinstance(rows, list) else 0
    total_readings = 0
    if isinstance(rows, list):
        for r in rows:
            try:
                total_readings += int(r.get('reading_count', 0))
            except Exception:
                continue
    return {"count": count_rows, "total_readings": total_readings, "rows": rows}


def get_readings_below_zero() -> List[Dict]:
    """Return readings where value < 0"""
    query = """
        SELECT id, timestamp, value, parameter_id, device_parameter_id
        FROM asset_reading
        WHERE value < 0
        ORDER BY timestamp DESC
        LIMIT 500
    """
    return fetch_all(query)


def get_total_readings_today() -> Dict:
    """Return total readings recorded today"""
    query = """
        SELECT COUNT(*) AS total_today
        FROM asset_reading
        WHERE timestamp >= CURRENT_DATE
          AND timestamp < (CURRENT_DATE + INTERVAL '1 day')
    """
    return fetch_one(query)


def get_parameter_readings_by_plant(parameter_id: int) -> List[Dict]:
    """Get readings for a specific parameter grouped by plant (assumes mapping via model_master)."""
    query = """
        SELECT pm.plant_id, COALESCE(pm.plant_name, 'unknown') AS plant_name,
               ar.id, ar.timestamp, ar.value
        FROM asset_reading ar
        LEFT JOIN device_parameter_mst dpm ON dpm.id = ar.device_parameter_id
        LEFT JOIN device_mst dm ON dm.id = dpm.device_id
        LEFT JOIN model_master mm ON mm.id = dm.asset_id
        LEFT JOIN plant_mst pm ON pm.plant_id = mm.model_plant
        WHERE ar.parameter_id = %s
        ORDER BY ar.timestamp DESC
        LIMIT 500
    """
    return fetch_all(query, (parameter_id,))


def get_readings_by_plant(plant_name: str) -> List[Dict]:
    """Get readings for a plant name (case-insensitive partial match)."""
    query = """
        SELECT pm.plant_id, COALESCE(pm.plant_name, 'unknown') AS plant_name,
               ar.id, ar.timestamp, ar.value, ar.parameter_id
        FROM asset_reading ar
        LEFT JOIN device_parameter_mst dpm ON dpm.id = ar.device_parameter_id
        LEFT JOIN device_mst dm ON dm.id = dpm.device_id
        LEFT JOIN model_master mm ON mm.id = dm.asset_id
        LEFT JOIN plant_mst pm ON pm.plant_id = mm.model_plant
        WHERE LOWER(pm.plant_name) LIKE LOWER(%s)
        ORDER BY ar.timestamp DESC
        LIMIT 1000
    """
    return fetch_all(query, (f'%{plant_name}%',))


def get_all_parameters() -> List[Dict]:
    """List known parameters from the parameter master table (asset_parameter)."""
    query = """
        SELECT ap.id, ap.name, ap.code, ap.unit, ap.is_active, ap.created_at,
               lr.value AS latest_value, lr.timestamp AS latest_timestamp, lr.device_parameter_id AS latest_device_parameter_id
        FROM asset_parameter ap
        LEFT JOIN LATERAL (
            SELECT ar.value, ar.timestamp, ar.device_parameter_id
            FROM asset_reading ar
            WHERE ar.parameter_id = ap.id
            ORDER BY ar.timestamp DESC
            LIMIT 1
        ) lr ON TRUE
        WHERE COALESCE(ap.is_active, TRUE) = TRUE
        ORDER BY ap.name
    """
    return fetch_all(query)


def get_all_parameters_summary(limit: int = 100) -> Dict[str, Any]:
    """Return count and a sample list of parameters with their latest reading (if any)."""
    rows = get_all_parameters()
    total = len(rows) if isinstance(rows, list) else 0
    sample = rows[:limit] if isinstance(rows, list) and limit else rows
    return {"count": total, "rows": sample}


def get_all_devices() -> List[Dict]:
    """List devices from device_mst."""
    query = """
        SELECT d.id, d.name, d.tag,
               ast.display_name AS devices_status,
               d.plant_id, COALESCE(pm.plant_name, '') AS plant_name,
               d.area_id, COALESCE(am.area_name, '') AS area_name,
               d.line_id, COALESCE(lm.line_name, '') AS line_name,
               d.asset_id, COALESCE(mm.machine_name, '') AS asset_machine_name,
               d.created_at
        FROM device_mst d
        LEFT JOIN asset_status ast ON ast.id = d.current_status_id
        LEFT JOIN plant_mst pm ON pm.plant_id = d.plant_id
        LEFT JOIN area_mst am ON am.area_id = d.area_id
        LEFT JOIN line_mst lm ON lm.line_id = d.line_id
        LEFT JOIN model_master mm ON mm.id = d.asset_id
        ORDER BY d.name
    """
    return fetch_all(query)


def get_all_devices_summary(limit: int = 100) -> Dict[str, Any]:
    """Return count and a sample list of devices."""
    rows = get_all_devices()
    total = len(rows) if isinstance(rows, list) else 0
    sample = rows[:limit] if isinstance(rows, list) and limit else rows
    return {"count": total, "rows": sample}


def get_devices_by_status(status_name: str) -> List[Dict]:
    """Return devices filtered by asset_status.name or display_name (case-insensitive)."""
    query = """
        SELECT d.id, d.name, d.tag, d.current_status_id,
               ast.name AS status_name, ast.display_name AS status_display_name, ast.color_code AS status_color,
               d.plant_id, COALESCE(pm.plant_name, '') AS plant_name,
               d.area_id, COALESCE(am.area_name, '') AS area_name,
               d.line_id, COALESCE(lm.line_name, '') AS line_name,
               d.asset_id, COALESCE(mm.machine_name, '') AS asset_machine_name,
               d.created_at
        FROM device_mst d
        LEFT JOIN asset_status ast ON ast.id = d.current_status_id
        LEFT JOIN plant_mst pm ON pm.plant_id = d.plant_id
        LEFT JOIN area_mst am ON am.area_id = d.area_id
        LEFT JOIN line_mst lm ON lm.line_id = d.line_id
        LEFT JOIN model_master mm ON mm.id = d.asset_id
        WHERE LOWER(COALESCE(ast.name, '')) = LOWER(%s)
           OR LOWER(COALESCE(ast.display_name, '')) LIKE LOWER(%s)
        ORDER BY d.name
    """
    return fetch_all(query, (status_name, f"%{status_name}%"))


def get_devices_by_status_summary(status_name: str, limit: int = 100) -> Dict[str, Any]:
    rows = get_devices_by_status(status_name)
    total = len(rows) if isinstance(rows, list) else 0
    sample = rows[:limit] if isinstance(rows, list) and limit else rows
    return {"count": total, "rows": sample}


def get_devices_status_counts() -> List[Dict]:
    """Return counts of devices grouped by status (asset_status)."""
    query = """
        SELECT ast.id AS status_id, ast.name AS status_name, ast.display_name AS status_display_name,
               COALESCE(COUNT(d.id), 0) AS device_count
        FROM asset_status ast
        LEFT JOIN device_mst d ON d.current_status_id = ast.id
        GROUP BY ast.id, ast.name, ast.display_name
        ORDER BY device_count DESC, ast.name
    """
    return fetch_all(query)


def get_device_status(device_identifier: str) -> Dict[str, Any]:
    """Get a single device row along with its status by id or name/tag (case-insensitive match).
    If device_identifier is numeric, match by id; otherwise match by name or tag using ILIKE.
    """
    try:
        device_id = int(device_identifier)
    except Exception:
        device_id = None

    if device_id is not None:
        query = """
            SELECT d.id, d.name, d.tag, d.current_status_id,
                   ast.name AS status_name, ast.display_name AS status_display_name, ast.color_code AS status_color,
                   d.plant_id, COALESCE(pm.plant_name, '') AS plant_name,
                   d.area_id, COALESCE(am.area_name, '') AS area_name,
                   d.line_id, COALESCE(lm.line_name, '') AS line_name,
                   d.asset_id, COALESCE(mm.machine_name, '') AS asset_machine_name,
                   d.created_at
            FROM device_mst d
            LEFT JOIN asset_status ast ON ast.id = d.current_status_id
            LEFT JOIN plant_mst pm ON pm.plant_id = d.plant_id
            LEFT JOIN area_mst am ON am.area_id = d.area_id
            LEFT JOIN line_mst lm ON lm.line_id = d.line_id
            LEFT JOIN model_master mm ON mm.id = d.asset_id
            WHERE d.id = %s
            LIMIT 1
        """
        row = fetch_one(query, (device_id,))
        return row or {}

    # otherwise search by name or tag
    query = """
        SELECT d.id, d.name, d.tag, d.current_status_id,
               ast.name AS status_name, ast.display_name AS status_display_name, ast.color_code AS status_color,
               d.plant_id, COALESCE(pm.plant_name, '') AS plant_name,
               d.area_id, COALESCE(am.area_name, '') AS area_name,
               d.line_id, COALESCE(lm.line_name, '') AS line_name,
               d.asset_id, COALESCE(mm.machine_name, '') AS asset_machine_name,
               d.created_at
        FROM device_mst d
        LEFT JOIN asset_status ast ON ast.id = d.current_status_id
        LEFT JOIN plant_mst pm ON pm.plant_id = d.plant_id
        LEFT JOIN area_mst am ON am.area_id = d.area_id
        LEFT JOIN line_mst lm ON lm.line_id = d.line_id
        LEFT JOIN model_master mm ON mm.id = d.asset_id
        WHERE LOWER(d.name) LIKE LOWER(%s) OR LOWER(d.tag) LIKE LOWER(%s)
        ORDER BY d.id
        LIMIT 1
    """
    row = fetch_one(query, (f"%{device_identifier}%", f"%{device_identifier}%"))
    return row or {}


def get_available_machines_count() -> int:
    """Return count of available machines (model_master.status = TRUE)."""
    query = "SELECT COUNT(*) AS c FROM model_master WHERE COALESCE(status, FALSE) = TRUE"
    row = fetch_one(query)
    return int(row.get('c', 0)) if row else 0


def get_list_available_machines() -> List[Dict]:
    """Alias to get_all_machines (keeps intent explicit)."""
    return get_all_machines()


def get_available_machines_summary(limit: int = 100) -> Dict[str, Any]:
    """Return a combined summary: count of available machines and a sample list (limited)."""
    count = get_available_machines_count()
    # Use the existing get_all_machines but limit results client-side for safety
    rows = get_list_available_machines()
    if isinstance(rows, list) and limit and len(rows) > limit:
        rows = rows[:limit]
    return {"count": count, "rows": rows}


# ============================================================================
# ALERTS QUERIES
# ============================================================================

def get_all_alerts(limit: int = 1000) -> List[Dict]:
    """Return recent alerts ordered by timestamp desc."""
    query = """
        SELECT *
        FROM alerts
        ORDER BY timestamp DESC
        LIMIT %s
    """
    return fetch_all(query, (limit,))


def get_all_alerts_summary(limit: int = 1000) -> Dict[str, Any]:
    rows = get_all_alerts(limit)
    total = len(rows) if isinstance(rows, list) else 0
    return {"count": total, "rows": rows}


def get_latest_alerts(limit: int = 10) -> List[Dict]:
    query = """
        SELECT * FROM alerts
        ORDER BY timestamp DESC
        LIMIT %s
    """
    return fetch_all(query, (limit,))


def get_latest_alerts_summary(limit: int = 10) -> Dict[str, Any]:
    rows = get_latest_alerts(limit)
    return {"count": len(rows) if isinstance(rows, list) else 0, "rows": rows}


def get_alerts_today() -> List[Dict]:
    query = """
        SELECT * FROM alerts
        WHERE timestamp >= CURRENT_DATE
          AND timestamp < (CURRENT_DATE + INTERVAL '1 day')
        ORDER BY timestamp DESC
    """
    return fetch_all(query)


def get_alerts_between_dates(from_date: str, to_date: str) -> List[Dict]:
    query = """
        SELECT * FROM alerts
        WHERE timestamp >= %s::timestamp
          AND timestamp < (%s::timestamp + INTERVAL '1 day')
        ORDER BY timestamp ASC
    """
    return fetch_all(query, (from_date, to_date))


def get_alerts_between_dates_summary(from_date: str, to_date: str) -> Dict[str, Any]:
    rows = get_alerts_between_dates(from_date, to_date)
    return {"count": len(rows) if isinstance(rows, list) else 0, "rows": rows}


def get_alerts_count() -> Dict:
    query = "SELECT COUNT(*) AS total_alerts FROM alerts"
    return fetch_one(query)


def get_alerts_for_shift(shift_id: int) -> List[Dict]:
    query = "SELECT * FROM alerts WHERE shift_id = %s ORDER BY timestamp DESC"
    return fetch_all(query, (shift_id,))


def get_alerts_for_shift_summary(shift_id: int) -> Dict[str, Any]:
    rows = get_alerts_for_shift(shift_id)
    return {"count": len(rows) if isinstance(rows, list) else 0, "rows": rows}


def get_count_alerts_by_shift() -> List[Dict]:
    query = "SELECT shift_id, COUNT(*) AS count FROM alerts GROUP BY shift_id ORDER BY count DESC"
    return fetch_all(query)


def get_avg_actual_per_shift() -> List[Dict]:
    query = "SELECT shift_id, AVG(actual_value) AS avg_actual FROM alerts GROUP BY shift_id ORDER BY shift_id"
    return fetch_all(query)


def get_alerts_from_line(line_id: int) -> List[Dict]:
    query = "SELECT * FROM alerts WHERE line_id = %s ORDER BY timestamp DESC"
    return fetch_all(query, (line_id,))


def get_line_with_most_alerts() -> Dict:
    query = """
        SELECT line_id, COUNT(*) AS total_alerts
        FROM alerts
        GROUP BY line_id
        ORDER BY total_alerts DESC
        LIMIT 1
    """
    return fetch_one(query)


def get_avg_actual_per_line() -> List[Dict]:
    query = "SELECT line_id, AVG(actual_value) AS avg_actual FROM alerts GROUP BY line_id ORDER BY line_id"
    return fetch_all(query)


def get_alerts_by_type(alert_type_id: int) -> List[Dict]:
    query = "SELECT * FROM alerts WHERE alert_type_id = %s ORDER BY timestamp DESC"
    return fetch_all(query, (alert_type_id,))


def get_count_alerts_by_type() -> List[Dict]:
    query = "SELECT alert_type_id, COUNT(*) AS total FROM alerts GROUP BY alert_type_id ORDER BY total DESC"
    return fetch_all(query)


def get_alerts_by_status(status_id: int) -> List[Dict]:
    query = "SELECT * FROM alerts WHERE status_id = %s ORDER BY timestamp DESC"
    return fetch_all(query, (status_id,))


def get_count_alerts_by_status() -> List[Dict]:
    query = "SELECT status_id, COUNT(*) AS total FROM alerts GROUP BY status_id ORDER BY total DESC"
    return fetch_all(query)


def get_alerts_exceeding_threshold() -> List[Dict]:
    query = "SELECT * FROM alerts WHERE actual_value > threshold ORDER BY timestamp DESC"
    return fetch_all(query)


def get_avg_diff_actual_threshold() -> Dict:
    query = "SELECT AVG(actual_value - threshold) AS avg_diff FROM alerts"
    return fetch_one(query)


def get_max_actual_value() -> Dict:
    query = "SELECT MAX(actual_value) AS max_actual FROM alerts"
    return fetch_one(query)


def get_alerts_deviation_over(percent: float = 20.0) -> List[Dict]:
    query = "SELECT * FROM alerts WHERE (actual_value - threshold) / NULLIF(threshold,0) > %s ORDER BY timestamp DESC"
    return fetch_all(query, (percent/100.0,))


def get_alerts_count_by_day(limit: int = 100) -> List[Dict]:
    query = "SELECT DATE(timestamp) AS date, COUNT(*) AS count FROM alerts GROUP BY DATE(timestamp) ORDER BY date DESC LIMIT %s"
    return fetch_all(query, (limit,))


def get_alerts_exceeding_threshold_summary() -> Dict[str, Any]:
    rows = get_alerts_exceeding_threshold()
    return {"count": len(rows) if isinstance(rows, list) else 0, "rows": rows}















# from typing import Optional, List, Dict, Any
# from db import fetch_all, fetch_one, column_exists
# from config import settings
# from datetime import datetime, timedelta


# # ============================================================================
# # USERS QUERIES (users_mst)
# # ============================================================================

# def _users_columns() -> List[str]:
#     table = settings.users_table if hasattr(settings, 'users_table') else 'users_mst'
#     cols = [
#         getattr(settings, 'col_id', 'id'),
#         getattr(settings, 'col_name', 'username'),
#         getattr(settings, 'col_email', 'email'),
#         getattr(settings, 'col_is_active', 'isactive'),
#         getattr(settings, 'col_role', 'usertype'),
#         'gender', 'designation', 'address', 'employment_type', 'password',
#         'contact', 'employee_id', getattr(settings, 'col_created_at', 'created_at'), 'updated_at', 'dob', 'blood_group'
#     ]
#     # filter to existing columns
#     return [c for c in cols if column_exists(table, c)]


# def list_all_users() -> List[Dict]:
#     table = getattr(settings, 'users_table', 'users_mst')
#     cols = _users_columns()
#     select_cols = ', '.join(cols) if cols else '*'
#     order_col = getattr(settings, 'col_id', 'id')
#     return fetch_all(f"SELECT {select_cols} FROM {table} ORDER BY {order_col}")


# def list_active_users() -> List[Dict]:
#     table = getattr(settings, 'users_table', 'users_mst')
#     col_active = getattr(settings, 'col_is_active', 'isactive')
#     cols = _users_columns()
#     select_cols = ', '.join(cols) if cols else '*'
#     order_col = getattr(settings, 'col_id', 'id')
#     if not column_exists(table, col_active):
#         return []
#     return fetch_all(f"SELECT {select_cols} FROM {table} WHERE {col_active} = TRUE ORDER BY {order_col}")


# def list_inactive_users() -> List[Dict]:
#     table = getattr(settings, 'users_table', 'users_mst')
#     col_active = getattr(settings, 'col_is_active', 'isactive')
#     cols = _users_columns()
#     select_cols = ', '.join(cols) if cols else '*'
#     order_col = getattr(settings, 'col_id', 'id')
#     if not column_exists(table, col_active):
#         return []
#     return fetch_all(f"SELECT {select_cols} FROM {table} WHERE {col_active} = FALSE ORDER BY {order_col}")


# def get_active_users_count() -> int:
#     table = getattr(settings, 'users_table', 'users_mst')
#     col_active = getattr(settings, 'col_is_active', 'isactive')
#     if not column_exists(table, col_active):
#         return 0
#     row = fetch_one(f"SELECT COUNT(*) AS c FROM {table} WHERE {col_active} = TRUE")
#     return int(row.get('c', 0)) if row else 0


# def get_inactive_users_count() -> int:
#     table = getattr(settings, 'users_table', 'users_mst')
#     col_active = getattr(settings, 'col_is_active', 'isactive')
#     if not column_exists(table, col_active):
#         return 0
#     row = fetch_one(f"SELECT COUNT(*) AS c FROM {table} WHERE {col_active} = FALSE")
#     return int(row.get('c', 0)) if row else 0


# def get_users_by_role() -> List[Dict]:
#     table = getattr(settings, 'users_table', 'users_mst')
#     col_role = getattr(settings, 'col_role', 'usertype')
#     if not column_exists(table, col_role):
#         row = fetch_one(f"SELECT COUNT(*) AS count FROM {table}")
#         total = int(row.get('count', 0)) if row else 0
#         return [{"role": "unknown", "count": total}] if total > 0 else []
#     return fetch_all(
#         f"SELECT COALESCE({col_role}::text, 'unknown') AS role, COUNT(*) AS count FROM {table} GROUP BY COALESCE({col_role}::text, 'unknown') ORDER BY role"
#     )


# def search_users_by_name(term: str) -> List[Dict]:
#     table = getattr(settings, 'users_table', 'users_mst')
#     col_name = getattr(settings, 'col_name', 'username')
#     cols = _users_columns()
#     select_cols = ', '.join(cols) if cols else '*'
#     if not column_exists(table, col_name):
#         return []
#     return fetch_all(
#         f"SELECT {select_cols} FROM {table} WHERE LOWER({col_name}) LIKE LOWER(%s) ORDER BY {col_name}",
#         (f"%{term}%",),
#     )

# # ============================================================================
# # TASK BOARD QUERIES
# # ============================================================================

# def get_all_reports() -> List[Dict]:
#     """Get all task reports with full details including notes"""
#     query = """
#         SELECT 
#             t.task_id,
#             t.asset_master_id AS machine_id,
#             am.machine_name,
#             am.model_id AS model_number,
#             am.model_line AS line_id,
#             lm.line_name,
#             t.date AS date_of_service,
#             t.maintanence_type AS reason_id,
#             mt.service_name AS reason,
#             t.status,
#             um.username AS assigned_to,
#             t.description,
#             t.assigned_at,
#             t.completed_at,
#             t.approved_at,
#             t.started_at,
#             t.priority,
#             CASE 
#                 WHEN t.completed_at IS NOT NULL AND t.started_at IS NOT NULL THEN
#                     EXTRACT(EPOCH FROM (t.completed_at - t.started_at))::INTEGER
#                 ELSE NULL
#             END AS time_taken_seconds,
#             COALESCE(json_agg(
#                 json_build_object('note', tn.note, 'created_at', tn.created_at)
#             ) FILTER (WHERE tn.id IS NOT NULL), '[]') AS notes
#         FROM task_board t
#         INNER JOIN model_master am ON am.id = t.asset_master_id
#         LEFT JOIN line_mst lm ON am.model_line = lm.line_id
#         INNER JOIN maintanence_type_mst mt ON t.maintanence_type = mt.service_id
#         INNER JOIN users_mst um ON um.id = t.assigned_to
#         LEFT JOIN task_notes tn ON t.task_id = tn.task_id
#         WHERE t.is_active = TRUE
#         GROUP BY 
#             t.task_id, t.asset_master_id, am.machine_name, am.model_id, 
#             am.model_line, lm.line_name, t.date, t.maintanence_type, 
#             mt.service_name, t.status, um.username, t.description, 
#             t.assigned_at, t.completed_at, t.approved_at, t.started_at, t.priority
#         ORDER BY t.date DESC
#     """
#     return fetch_all(query)


# def get_tasks_by_status(status: int) -> List[Dict]:
#     """Get tasks filtered by status"""
#     query = """
#         SELECT 
#             t.task_id, t.description, t.status, t.priority,
#             am.machine_name, um.username AS assigned_to,
#             t.date, mt.service_name AS maintenance_type
#         FROM task_board t
#         INNER JOIN model_master am ON am.id = t.asset_master_id
#         INNER JOIN users_mst um ON um.id = t.assigned_to
#         INNER JOIN maintanence_type_mst mt ON t.maintanence_type = mt.service_id
#         WHERE t.is_active = TRUE AND t.status = %s
#         ORDER BY t.date DESC
#     """
#     return fetch_all(query, (status,))


# def get_tasks_by_priority(priority: str) -> List[Dict]:
#     """Get tasks filtered by priority"""
#     query = """
#         SELECT 
#             t.task_id, t.description, t.status, t.priority,
#             am.machine_name, um.username AS assigned_to,
#             t.date, mt.service_name AS maintenance_type
#         FROM task_board t
#         INNER JOIN model_master am ON am.id = t.asset_master_id
#         INNER JOIN users_mst um ON um.id = t.assigned_to
#         INNER JOIN maintanence_type_mst mt ON t.maintanence_type = mt.service_id
#         WHERE t.is_active = TRUE AND LOWER(t.priority) = LOWER(%s)
#         ORDER BY t.date DESC
#     """
#     return fetch_all(query, (priority,))


# def get_tasks_by_date_range(from_date: str, to_date: str) -> List[Dict]:
#     """Get tasks completed within date range (inclusive on dates)."""
#     query = """
#         SELECT 
#             t.task_id, t.description, t.status, t.priority,
#             am.machine_name, um.username AS assigned_to,
#             t.date, t.completed_at, mt.service_name AS maintenance_type
#         FROM task_board t
#         INNER JOIN model_master am ON am.id = t.asset_master_id
#         INNER JOIN users_mst um ON um.id = t.assigned_to
#         INNER JOIN maintanence_type_mst mt ON t.maintanence_type = mt.service_id
#         WHERE t.is_active = TRUE
#           AND t.completed_at IS NOT NULL
#           AND t.completed_at >= %s::date
#           AND t.completed_at < (%s::date + INTERVAL '1 day')
#         ORDER BY t.completed_at DESC
#     """
#     return fetch_all(query, (from_date, to_date))


# def get_reports_for_lines(line_ids: List[int]) -> List[Dict]:
#     """Get reports filtered by line IDs"""
#     if not line_ids:
#         return []
    
#     query = """
#         SELECT 
#             t.task_id,
#             t.asset_master_id AS machine_id,
#             am.machine_name,
#             am.model_id AS model_number,
#             am.model_line AS line_id,
#             lm.line_name,
#             t.date AS date_of_service,
#             t.maintanence_type AS reason,
#             t.status,
#             um.username AS assigned_to,
#             t.description,
#             t.assigned_at,
#             t.completed_at,
#             t.approved_at,
#             COALESCE(json_agg(tn.note) FILTER (WHERE tn.id IS NOT NULL), '[]') AS notes
#         FROM task_board t
#         INNER JOIN model_master am ON am.id = t.asset_master_id
#         LEFT JOIN line_mst lm ON am.model_line = lm.line_id
#         INNER JOIN users_mst um ON um.id = t.assigned_to
#         LEFT JOIN task_notes tn ON t.task_id = tn.task_id
#         WHERE t.is_active = TRUE AND am.model_line = ANY(%s)
#         GROUP BY 
#             t.task_id, t.asset_master_id, am.machine_name, am.model_id, 
#             am.model_line, lm.line_name, t.date, t.maintanence_type, 
#             t.status, um.username, t.description, t.assigned_at, 
#             t.completed_at, t.approved_at, t.started_at
#         ORDER BY t.date DESC
#     """
#     return fetch_all(query, (line_ids,))


# def get_report_filter_data(status=None, reason=None, plants=None, areas=None, 
#                           lines=None, users=None, machines=None, 
#                           from_date=None, to_date=None) -> List[Dict]:
#     """Get filtered reports based on multiple criteria"""
#     query = """
#         SELECT 
#             tb.status,
#             tb.task_id,
#             mm.id as machine_pk,
#             mm.model_id as model_number,
#             mm.machine_name,
#             tb.date as date_of_service,
#             tb.description,
#             tb.assigned_at,
#             tb.completed_at,
#             tb.approved_at,
#             mt.service_name as reason,
#             mm.model_plant,
#             mm.area_id,
#             am.area_name,
#             mm.model_line,
#             pm.plant_name,
#             lm.line_name,
#             us.id as user_id,
#             us.username as assigned_to,
#             COALESCE(
#                 json_agg(
#                     json_build_object('note', tn.note)
#                 ) FILTER (WHERE tn.id IS NOT NULL), '[]'
#             ) AS notes
#         FROM task_board tb
#         LEFT JOIN maintanence_type_mst mt ON tb.maintanence_type = mt.service_id
#         LEFT JOIN model_master mm ON tb.asset_master_id = mm.id
#         LEFT JOIN plant_mst pm ON mm.model_plant = pm.plant_id
#         LEFT JOIN line_mst lm ON mm.model_line = lm.line_id
#         LEFT JOIN users_mst us ON tb.assigned_to = us.id
#         LEFT JOIN area_mst am ON mm.area_id = am.area_id
#         LEFT JOIN task_notes tn ON tb.task_id = tn.task_id
#         WHERE tb.is_active = TRUE
#     """
    
#     params = []
    
#     if status:
#         placeholders = ','.join(['%s'] * len(status))
#         query += f" AND tb.status IN ({placeholders})"
#         params.extend(status)
    
#     if reason:
#         placeholders = ','.join(['%s'] * len(reason))
#         query += f" AND tb.maintanence_type IN ({placeholders})"
#         params.extend(reason)
    
#     if plants:
#         placeholders = ','.join(['%s'] * len(plants))
#         query += f" AND mm.model_plant IN ({placeholders})"
#         params.extend(plants)
    
#     if areas:
#         placeholders = ','.join(['%s'] * len(areas))
#         query += f" AND mm.area_id IN ({placeholders})"
#         params.extend(areas)
    
#     if lines:
#         placeholders = ','.join(['%s'] * len(lines))
#         query += f" AND mm.model_line IN ({placeholders})"
#         params.extend(lines)
    
#     if users:
#         placeholders = ','.join(['%s'] * len(users))
#         query += f" AND tb.assigned_to IN ({placeholders})"
#         params.extend(users)
    
#     if machines:
#         placeholders = ','.join(['%s'] * len(machines))
#         query += f" AND tb.asset_master_id IN ({placeholders})"
#         params.extend(machines)
    
#     if from_date and to_date:
#         query += " AND tb.date BETWEEN %s AND %s"
#         params.extend([from_date, to_date])
    
#     query += """
#         GROUP BY 
#             tb.status, tb.task_id, mm.id, mm.model_id, mm.machine_name,
#             tb.date, tb.description, tb.assigned_at, tb.completed_at, 
#             tb.approved_at, tb.started_at, mt.service_name, mm.model_plant, 
#             mm.area_id, am.area_name, mm.model_line, pm.plant_name, 
#             lm.line_name, us.id, us.username
#         ORDER BY tb.date DESC
#     """
    
#     return fetch_all(query, tuple(params))


# # ============================================================================
# # MODEL MASTER QUERIES
# # ============================================================================

# def get_all_machines() -> List[Dict]:
#     """Get all machines"""
#     query = """
#         SELECT 
#             mm.id, mm.model_id, mm.machine_name, mm.oem, mm.oem_contact,
#             mm.amc_start_date, mm.amc_end_date, mm.status,
#             pm.plant_name, lm.line_name, am.area_name
#         FROM model_master mm
#         LEFT JOIN plant_mst pm ON mm.model_plant = pm.plant_id
#         LEFT JOIN line_mst lm ON mm.model_line = lm.line_id
#         LEFT JOIN area_mst am ON mm.area_id = am.area_id
#         WHERE mm.status = TRUE
#         ORDER BY mm.machine_name
#     """
#     return fetch_all(query)


# def get_machines_by_plant(plant_id: int) -> List[Dict]:
#     """Get machines by plant"""
#     query = """
#         SELECT 
#             mm.id, mm.model_id, mm.machine_name, mm.oem,
#             pm.plant_name, lm.line_name
#         FROM model_master mm
#         LEFT JOIN plant_mst pm ON mm.model_plant = pm.plant_id
#         LEFT JOIN line_mst lm ON mm.model_line = lm.line_id
#         WHERE mm.model_plant = %s AND mm.status = TRUE
#         ORDER BY mm.machine_name
#     """
#     return fetch_all(query, (plant_id,))


# def get_machines_by_line(line_id: int) -> List[Dict]:
#     """Get machines by line"""
#     query = """
#         SELECT 
#             mm.id, mm.model_id, mm.machine_name, mm.oem,
#             lm.line_name, pm.plant_name
#         FROM model_master mm
#         LEFT JOIN line_mst lm ON mm.model_line = lm.line_id
#         LEFT JOIN plant_mst pm ON mm.model_plant = pm.plant_id
#         WHERE mm.model_line = %s AND mm.status = TRUE
#         ORDER BY mm.machine_name
#     """
#     return fetch_all(query, (line_id,))


# def search_machines_by_name(term: str) -> List[Dict]:
#     """Search machines by name"""
#     query = """
#         SELECT 
#             mm.id, mm.model_id, mm.machine_name, mm.oem,
#             pm.plant_name, lm.line_name
#         FROM model_master mm
#         LEFT JOIN plant_mst pm ON mm.model_plant = pm.plant_id
#         LEFT JOIN line_mst lm ON mm.model_line = lm.line_id
#         WHERE LOWER(mm.machine_name) LIKE LOWER(%s) AND mm.status = TRUE
#         ORDER BY mm.machine_name
#     """
#     return fetch_all(query, (f'%{term}%',))


# # ============================================================================
# # LINE QUERIES
# # ============================================================================

# def get_all_lines() -> List[Dict]:
#     """Get all active lines"""
#     query = """
#         SELECT 
#             lm.line_id, lm.line_name, 
#             um.username AS supervisor_name,
#             am.area_name,
#             pm.plant_name
#         FROM line_mst lm
#         LEFT JOIN users_mst um ON lm.line_supervisor = um.id
#         LEFT JOIN area_mst am ON lm.area_id = am.area_id
#         LEFT JOIN plant_mst pm ON am.plant = pm.plant_id
#         WHERE lm.is_active = TRUE
#         ORDER BY lm.line_name
#     """
#     return fetch_all(query)


# def get_lines_by_area(area_id: int) -> List[Dict]:
#     """Get lines by area"""
#     query = """
#         SELECT 
#             lm.line_id, lm.line_name, 
#             um.username AS supervisor_name
#         FROM line_mst lm
#         LEFT JOIN users_mst um ON lm.line_supervisor = um.id
#         WHERE lm.area_id = %s AND lm.is_active = TRUE
#         ORDER BY lm.line_name
#     """
#     return fetch_all(query, (area_id,))


# # ============================================================================
# # PLANT QUERIES
# # ============================================================================

# def get_all_plants() -> List[Dict]:
#     """Get all active plants"""
#     query = """
#         SELECT 
#             pm.plant_id, pm.plant_name, pm.address, pm.pincode,
#             pm.gst_number, um.username AS manager_name
#         FROM plant_mst pm
#         LEFT JOIN users_mst um ON pm.plant_manager = um.id
#         WHERE pm.is_active = TRUE
#         ORDER BY pm.plant_name
#     """
#     return fetch_all(query)


# def get_plant_by_id(plant_id: int) -> Dict:
#     """Get plant by ID"""
#     query = """
#         SELECT 
#             pm.plant_id, pm.plant_name, pm.address, pm.pincode,
#             pm.gst_number, pm.business_registration_number,
#             um.username AS manager_name, pm.start_time, pm.end_time
#         FROM plant_mst pm
#         LEFT JOIN users_mst um ON pm.plant_manager = um.id
#         WHERE pm.plant_id = %s AND pm.is_active = TRUE
#     """
#     return fetch_one(query, (plant_id,))


# # ============================================================================
# # AREA QUERIES
# # ============================================================================

# def get_all_areas() -> List[Dict]:
#     """Get all active areas"""
#     query = """
#         SELECT 
#             am.area_id, am.area_name,
#             pm.plant_name,
#             um.username AS supervisor_name
#         FROM area_mst am
#         LEFT JOIN plant_mst pm ON am.plant = pm.plant_id
#         LEFT JOIN users_mst um ON am.area_supervisor = um.id
#         WHERE am.is_active = TRUE
#         ORDER BY am.area_name
#     """
#     return fetch_all(query)


# def get_areas_by_plant(plant_id: int) -> List[Dict]:
#     """Get areas by plant"""
#     query = """
#         SELECT 
#             am.area_id, am.area_name,
#             um.username AS supervisor_name
#         FROM area_mst am
#         LEFT JOIN users_mst um ON am.area_supervisor = um.id
#         WHERE am.plant = %s AND am.is_active = TRUE
#         ORDER BY am.area_name
#     """
#     return fetch_all(query, (plant_id,))


# # ============================================================================
# # MAINTENANCE TYPE QUERIES
# # ============================================================================

# def get_all_maintenance_types() -> List[Dict]:
#     """Get all active maintenance types"""
#     query = """
#         SELECT service_id, service_name
#         FROM maintanence_type_mst
#         WHERE is_active = TRUE
#         ORDER BY service_name
#     """
#     return fetch_all(query)


# # ============================================================================
# # TASK NOTES QUERIES
# # ============================================================================

# def get_notes_by_task(task_id: int) -> List[Dict]:
#     """Get notes for a specific task"""
#     query = """
#         SELECT 
#             tn.id, tn.note, tn.created_at,
#             um.username AS created_by_name
#         FROM task_notes tn
#         LEFT JOIN users_mst um ON tn.created_by = um.id
#         WHERE tn.task_id = %s
#         ORDER BY tn.created_at DESC
#     """
#     return fetch_all(query, (task_id,))


# # ============================================================================
# # STATISTICS QUERIES
# # ============================================================================

# def get_task_statistics() -> Dict:
#     """Get overall task statistics"""
#     query = """
#         SELECT 
#             COUNT(*) as total_tasks,
#             COUNT(CASE WHEN status = 0 THEN 1 END) as pending_tasks,
#             COUNT(CASE WHEN status = 1 THEN 1 END) as in_progress_tasks,
#             COUNT(CASE WHEN status = 2 THEN 1 END) as on_hold_tasks,
#             COUNT(CASE WHEN status = 3 THEN 1 END) as completed_tasks,
#             COUNT(CASE WHEN priority = 'High' THEN 1 END) as high_priority,
#             COUNT(CASE WHEN priority = 'medium' THEN 1 END) as medium_priority,
#             COUNT(CASE WHEN priority = 'Low' THEN 1 END) as low_priority
#         FROM task_board
#         WHERE is_active = TRUE
#     """
#     return fetch_one(query)


# def get_maintenance_type_breakdown() -> List[Dict]:
#     """Get task count by maintenance type"""
#     query = """
#         SELECT 
#             mt.service_name,
#             COUNT(tb.task_id) as task_count
#         FROM maintanence_type_mst mt
#         LEFT JOIN task_board tb ON mt.service_id = tb.maintanence_type AND tb.is_active = TRUE
#         WHERE mt.is_active = TRUE
#         GROUP BY mt.service_id, mt.service_name
#         ORDER BY task_count DESC
#     """
#     return fetch_all(query)


# def get_user_task_workload() -> List[Dict]:
#     """Get task workload by user"""
#     query = """
#         SELECT 
#             um.username,
#             COUNT(tb.task_id) as total_tasks,
#             COUNT(CASE WHEN tb.status != 3 THEN 1 END) as active_tasks,
#             COUNT(CASE WHEN tb.status = 3 THEN 1 END) as completed_tasks
#         FROM users_mst um
#         LEFT JOIN task_board tb ON um.id = tb.assigned_to AND tb.is_active = TRUE
#         WHERE um.isactive = TRUE
#         GROUP BY um.id, um.username
#         ORDER BY active_tasks DESC
#     """
#     return fetch_all(query)