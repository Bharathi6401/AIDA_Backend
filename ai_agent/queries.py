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
        'contact', 'employee_id', getattr(settings, 'col_created_at', 'created_at'), 'updated_at', 'dob', 'blood_group'
    ]
    # filter to existing columns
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
    """Get all task reports with full details including notes"""
    query = """
        SELECT 
            t.task_id,
            t.asset_master_id AS machine_id,
            am.machine_name,
            am.model_id AS model_number,
            am.model_line AS line_id,
            lm.line_name,
            t.date AS date_of_service,
            t.maintanence_type AS reason_id,
            mt.service_name AS reason,
            t.status,
            um.username AS assigned_to,
            t.description,
            t.assigned_at,
            t.completed_at,
            t.approved_at,
            t.started_at,
            t.priority,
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
    """Get tasks filtered by status"""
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
    """Get tasks filtered by priority"""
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
    """Get tasks completed within date range (inclusive on dates)."""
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
    """Get reports filtered by line IDs"""
    if not line_ids:
        return []
    
    query = """
        SELECT 
            t.task_id,
            t.asset_master_id AS machine_id,
            am.machine_name,
            am.model_id AS model_number,
            am.model_line AS line_id,
            lm.line_name,
            t.date AS date_of_service,
            t.maintanence_type AS reason,
            t.status,
            um.username AS assigned_to,
            t.description,
            t.assigned_at,
            t.completed_at,
            t.approved_at,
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
    """Get filtered reports based on multiple criteria"""
    query = """
        SELECT 
            tb.status,
            tb.task_id,
            mm.id as machine_pk,
            mm.model_id as model_number,
            mm.machine_name,
            tb.date as date_of_service,
            tb.description,
            tb.assigned_at,
            tb.completed_at,
            tb.approved_at,
            mt.service_name as reason,
            mm.model_plant,
            mm.area_id,
            am.area_name,
            mm.model_line,
            pm.plant_name,
            lm.line_name,
            us.id as user_id,
            us.username as assigned_to,
            COALESCE(
                json_agg(
                    json_build_object('note', tn.note)
                ) FILTER (WHERE tn.id IS NOT NULL), '[]'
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
    """Get all machines"""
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
    """Get machines by plant"""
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
    """Get machines by line"""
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
    """Search machines by name"""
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
    """Get all active lines"""
    query = """
        SELECT 
            lm.line_id, lm.line_name, 
            um.username AS supervisor_name,
            am.area_name,
            pm.plant_name
        FROM line_mst lm
        LEFT JOIN users_mst um ON lm.line_supervisor = um.id
        LEFT JOIN area_mst am ON lm.area_id = am.area_id
        LEFT JOIN plant_mst pm ON am.plant = pm.plant_id
        WHERE lm.is_active = TRUE
        ORDER BY lm.line_name
    """
    return fetch_all(query)


def get_lines_by_area(area_id: int) -> List[Dict]:
    """Get lines by area"""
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
# PLANT QUERIES
# ============================================================================

def get_all_plants() -> List[Dict]:
    """Get all active plants"""
    query = """
        SELECT 
            pm.plant_id, pm.plant_name, pm.address, pm.pincode,
            pm.gst_number, um.username AS manager_name
        FROM plant_mst pm
        LEFT JOIN users_mst um ON pm.plant_manager = um.id
        WHERE pm.is_active = TRUE
        ORDER BY pm.plant_name
    """
    return fetch_all(query)


def get_plant_by_id(plant_id: int) -> Dict:
    """Get plant by ID"""
    query = """
        SELECT 
            pm.plant_id, pm.plant_name, pm.address, pm.pincode,
            pm.gst_number, pm.business_registration_number,
            um.username AS manager_name, pm.start_time, pm.end_time
        FROM plant_mst pm
        LEFT JOIN users_mst um ON pm.plant_manager = um.id
        WHERE pm.plant_id = %s AND pm.is_active = TRUE
    """
    return fetch_one(query, (plant_id,))


# ============================================================================
# AREA QUERIES
# ============================================================================

def get_all_areas() -> List[Dict]:
    """Get all active areas"""
    query = """
        SELECT 
            am.area_id, am.area_name,
            pm.plant_name,
            um.username AS supervisor_name
        FROM area_mst am
        LEFT JOIN plant_mst pm ON am.plant = pm.plant_id
        LEFT JOIN users_mst um ON am.area_supervisor = um.id
        WHERE am.is_active = TRUE
        ORDER BY am.area_name
    """
    return fetch_all(query)


def get_areas_by_plant(plant_id: int) -> List[Dict]:
    """Get areas by plant"""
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
    """Get all active maintenance types"""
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
    """Get notes for a specific task"""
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
    """Get overall task statistics"""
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
    """Get task count by maintenance type"""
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
    """Get task workload by user"""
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