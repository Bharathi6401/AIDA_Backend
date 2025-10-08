from typing import Dict, Any
import re
from datetime import datetime


class Intent:
    # User intents
    ACTIVE_COUNT = 'active_count'
    INACTIVE_COUNT = 'inactive_count'
    USERS_BY_ROLE = 'users_by_role'
    RECENT_USERS = 'recent_users'
    LIST_BY_ROLE = 'list_by_role'
    SEARCH_BY_NAME = 'search_by_name'
    LIST_ALL_USERS = 'list_all_users'
    LIST_ACTIVE_USERS = 'list_active_users'
    LIST_INACTIVE_USERS = 'list_inactive_users'
    
    # Task/Report intents
    ALL_REPORTS = 'all_reports'
    TASKS_BY_STATUS = 'tasks_by_status'
    TASKS_BY_PRIORITY = 'tasks_by_priority'
    TASKS_BY_DATE = 'tasks_by_date'
    REPORTS_FOR_LINES = 'reports_for_lines'
    FILTERED_REPORTS = 'filtered_reports'
    
    # Machine intents
    ALL_MACHINES = 'all_machines'
    MACHINES_BY_PLANT = 'machines_by_plant'
    MACHINES_BY_LINE = 'machines_by_line'
    SEARCH_MACHINES = 'search_machines'
    
    # Line intents
    ALL_LINES = 'all_lines'
    LINES_BY_AREA = 'lines_by_area'
    
    # Plant intents
    ALL_PLANTS = 'all_plants'
    PLANT_BY_ID = 'plant_by_id'
    
    # Area intents
    ALL_AREAS = 'all_areas'
    AREAS_BY_PLANT = 'areas_by_plant'
    
    # Maintenance intents
    ALL_MAINTENANCE_TYPES = 'all_maintenance_types'
    NOTES_BY_TASK = 'notes_by_task'
    
    # Statistics intents
    TASK_STATISTICS = 'task_statistics'
    MAINTENANCE_BREAKDOWN = 'maintenance_breakdown'
    USER_WORKLOAD = 'user_workload'


def _parse_date(date_str: str) -> str:
    """Parse date from various formats to YYYY-MM-DD"""
    if not date_str:
        return None
    
    date_str = date_str.strip()
    
    # Try different date formats
    formats = [
        '%d-%m-%Y',  # 03-06-2025
        '%d/%m/%Y',  # 03/06/2025
        '%Y-%m-%d',  # 2025-06-03
        '%m-%d-%Y',  # 06-03-2025
        '%m/%d/%Y',  # 06/03/2025
        '%d.%m.%Y',  # 03.06.2025
    ]
    
    for fmt in formats:
        try:
            dt = datetime.strptime(date_str, fmt)
            return dt.strftime('%Y-%m-%d')
        except:
            continue
    
    return None


def parse_intent_advanced(question: str) -> Dict[str, Any]:
    """Advanced intent parser that handles multi-table queries"""
    q = (question or '').strip().lower()
    
    # ========================================================================
    # AREA QUERIES - HIGHEST PRIORITY (before date range)
    # ========================================================================
    
    # "how many areas" - must be specific match
    if re.search(r'\bhow many\s+areas?\b', q) or re.search(r'\bcount\s+areas?\b', q):
        return {'tool': 'get_all_areas', 'args': {}}
    
    # "all areas" or "list areas" or "show areas"
    if any(phrase in q for phrase in ['all areas', 'list areas', 'show areas', 'get areas', 'available areas']):
        return {'tool': 'get_all_areas', 'args': {}}
    
    # Areas by plant
    m = re.search(r'areas in plant (\d+)', q)
    if m:
        return {'tool': 'get_areas_by_plant', 'args': {'plant_id': int(m.group(1))}}
    
    # ========================================================================
    # USER QUERIES - HIGH PRIORITY
    # ========================================================================
    
    # "how many users"
    if re.search(r'\bhow many\s+users?\b', q):
        return {'tool': 'list_all_users', 'args': {}}
    
    # Active users count
    if re.search(r"\b(active)\b.*\b(users|user)\b", q) and 'how many' in q:
        return {'tool': 'list_active_users', 'args': {}}
    
    # Inactive users count
    if re.search(r"\b(inactive)\b.*\b(users|user)\b", q) and 'how many' in q:
        return {'tool': 'get_inactive_users_count', 'args': {}}
    
    # Users by role
    if 'users by role' in q or ('count' in q and 'role' in q):
        return {'tool': 'get_users_by_role', 'args': {}}
    
    # All users
    if any(phrase in q for phrase in ['all users', 'list users', 'show users']):
        return {'tool': 'list_all_users', 'args': {}}
    
    # User workload
    if 'user workload' in q or 'tasks per user' in q or 'user task' in q:
        return {'tool': 'get_user_task_workload', 'args': {}}
    
    # Search users by name
    m_name = re.search(r"(search|find) user[s]?\s+['\"]?([a-z0-9_\-\.]+)['\"]?", q)
    if m_name:
        return {'tool': 'search_users_by_name', 'args': {'term': m_name.group(2)}}
    
    # ========================================================================
    # MACHINE QUERIES - HIGH PRIORITY
    # ========================================================================
    
    # "how many machines"
    if re.search(r'\bhow many\s+machines?\b', q) or re.search(r'\bcount\s+machines?\b', q):
        return {'tool': 'get_all_machines', 'args': {}}
    
    # All machines
    if any(phrase in q for phrase in ['all machines', 'list machines', 'show machines', 'available machines', 'check machines', 'check the machines']):
        return {'tool': 'get_all_machines', 'args': {}}
    
    # Machines by plant
    m = re.search(r'machines in plant (\d+)', q)
    if m:
        return {'tool': 'get_machines_by_plant', 'args': {'plant_id': int(m.group(1))}}
    
    # Machines by line
    m = re.search(r'machines in line (\d+)', q)
    if m:
        return {'tool': 'get_machines_by_line', 'args': {'line_id': int(m.group(1))}}
    
    # Search machines
    if 'search machine' in q or 'find machine' in q:
        m = re.search(r'(search|find) machine[s]?\s+["\']?([a-z0-9\s\-_]+)["\']?', q)
        if m:
            return {'tool': 'search_machines_by_name', 'args': {'term': m.group(2).strip()}}
    
    # ========================================================================
    # LINE QUERIES - HIGH PRIORITY
    # ========================================================================
    
    # "how many lines"
    if re.search(r'\bhow many\s+lines?\b', q) or re.search(r'\bcount\s+lines?\b', q):
        return {'tool': 'get_all_lines', 'args': {}}
    
    # All lines
    if any(phrase in q for phrase in ['all lines', 'list lines', 'show lines', 'available lines']):
        return {'tool': 'get_all_lines', 'args': {}}
    
    # Lines by area
    m = re.search(r'lines in area (\d+)', q)
    if m:
        return {'tool': 'get_lines_by_area', 'args': {'area_id': int(m.group(1))}}
    
    # ========================================================================
    # PLANT QUERIES - HIGH PRIORITY
    # ========================================================================
    
    # "how many plants"
    if re.search(r'\bhow many\s+plants?\b', q) or re.search(r'\bcount\s+plants?\b', q):
        return {'tool': 'get_all_plants', 'args': {}}
    
    # All plants
    if any(phrase in q for phrase in ['all plants', 'list plants', 'show plants', 'available plants']):
        return {'tool': 'get_all_plants', 'args': {}}
    
    # Plant by ID
    m = re.search(r'plant (\d+)', q)
    if m and ('details' in q or 'info' in q or 'show' in q):
        return {'tool': 'get_plant_by_id', 'args': {'plant_id': int(m.group(1))}}
    
    # ========================================================================
    # MAINTENANCE QUERIES - HIGH PRIORITY
    # ========================================================================
    
    # All maintenance types
    if any(phrase in q for phrase in ['maintenance types', 'service types', 'all maintenance', 'list maintenance']):
        return {'tool': 'get_all_maintenance_types', 'args': {}}
    
    # Maintenance breakdown
    if 'maintenance breakdown' in q or 'tasks by maintenance' in q:
        return {'tool': 'get_maintenance_type_breakdown', 'args': {}}
    
    # ========================================================================
    # DATE RANGE QUERIES
    # ========================================================================
    
    # Enhanced date range detection with multiple patterns
    date_patterns = [
        # "between X and Y" or "between X to Y"
        r'between\s+(\d{1,2}[-/\.]\d{1,2}[-/\.]\d{4})\s+(?:and|to)\s+(\d{1,2}[-/\.]\d{1,2}[-/\.]\d{4})',
        # "from X to Y"
        r'from\s+(\d{1,2}[-/\.]\d{1,2}[-/\.]\d{4})\s+to\s+(\d{1,2}[-/\.]\d{1,2}[-/\.]\d{4})',
        # "period X to Y" or "period between X and Y"
        r'period\s+(?:between\s+)?(\d{1,2}[-/\.]\d{1,2}[-/\.]\d{4})\s+(?:and|to)\s+(\d{1,2}[-/\.]\d{1,2}[-/\.]\d{4})',
        # "X to Y" (simple)
        r'(\d{1,2}[-/\.]\d{1,2}[-/\.]\d{4})\s+to\s+(\d{1,2}[-/\.]\d{1,2}[-/\.]\d{4})',
    ]
    
    for pattern in date_patterns:
        match = re.search(pattern, q)
        if match:
            from_date_str = match.group(1)
            to_date_str = match.group(2)
            
            from_date = _parse_date(from_date_str)
            to_date = _parse_date(to_date_str)
            
            if from_date and to_date:
                # Ensure from_date <= to_date
                if from_date > to_date:
                    from_date, to_date = to_date, from_date
                
                return {
                    'tool': 'get_tasks_by_date_range',
                    'args': {
                        'from_date': from_date,
                        'to_date': to_date
                    }
                }
    
    # ========================================================================
    # REPORT/TASK QUERIES - Must explicitly mention reports/tasks
    # ========================================================================
    
    # All reports - ONLY if explicitly mentions "report" or "task"
    if ('report' in q or 'task' in q) and any(phrase in q for phrase in ['all reports', 'show reports', 'list reports', 'get reports', 'available reports', 'live reports', 'all tasks', 'show tasks']):
        return {'tool': 'get_all_reports', 'args': {}}
    
    # Tasks by status - MUST mention task/report
    if ('task' in q or 'report' in q):
        if 'pending' in q:
            return {'tool': 'get_tasks_by_status', 'args': {'status': 0}}
        
        # InProgress detection
        if any(phrase in q for phrase in ['inprogress', 'in progress', 'in-progress', 'ongoing', 'in_progress']):
            return {'tool': 'get_tasks_by_status', 'args': {'status': 1}}
        
        if 'on hold' in q or 'onhold' in q or 'on-hold' in q:
            return {'tool': 'get_tasks_by_status', 'args': {'status': 2}}
        
        # Completed detection
        if 'completed' in q or 'complete' in q or 'finished' in q or 'done' in q:
            return {'tool': 'get_tasks_by_status', 'args': {'status': 3}}
    
    # Tasks by priority - MUST mention task/report
    if ('task' in q or 'report' in q):
        if 'high priority' in q:
            return {'tool': 'get_tasks_by_priority', 'args': {'priority': 'High'}}
        if 'medium priority' in q:
            return {'tool': 'get_tasks_by_priority', 'args': {'priority': 'medium'}}
        if 'low priority' in q:
            return {'tool': 'get_tasks_by_priority', 'args': {'priority': 'Low'}}
    
    # Task statistics
    if any(phrase in q for phrase in ['task statistics', 'task stats', 'task summary', 'task overview', 'how many tasks']):
        return {'tool': 'get_task_statistics', 'args': {}}
    
    # ========================================================================
    # TASK NOTES QUERIES
    # ========================================================================
    
    # Notes by task
    m = re.search(r'notes for task (\d+)', q)
    if m:
        return {'tool': 'get_notes_by_task', 'args': {'task_id': int(m.group(1))}}
    
    # ========================================================================
    # NO MATCH - Return None instead of default fallback
    # ========================================================================
    
    return {'tool': None, 'args': {}}










# from typing import Dict, Any
# import re
# from datetime import datetime


# class Intent:
#     # User intents
#     ACTIVE_COUNT = 'active_count'
#     INACTIVE_COUNT = 'inactive_count'
#     USERS_BY_ROLE = 'users_by_role'
#     RECENT_USERS = 'recent_users'
#     LIST_BY_ROLE = 'list_by_role'
#     SEARCH_BY_NAME = 'search_by_name'
#     LIST_ALL_USERS = 'list_all_users'
#     LIST_ACTIVE_USERS = 'list_active_users'
#     LIST_INACTIVE_USERS = 'list_inactive_users'
    
#     # Task/Report intents
#     ALL_REPORTS = 'all_reports'
#     TASKS_BY_STATUS = 'tasks_by_status'
#     TASKS_BY_PRIORITY = 'tasks_by_priority'
#     TASKS_BY_DATE = 'tasks_by_date'
#     REPORTS_FOR_LINES = 'reports_for_lines'
#     FILTERED_REPORTS = 'filtered_reports'
    
#     # Machine intents
#     ALL_MACHINES = 'all_machines'
#     MACHINES_BY_PLANT = 'machines_by_plant'
#     MACHINES_BY_LINE = 'machines_by_line'
#     SEARCH_MACHINES = 'search_machines'
    
#     # Line intents
#     ALL_LINES = 'all_lines'
#     LINES_BY_AREA = 'lines_by_area'
    
#     # Plant intents
#     ALL_PLANTS = 'all_plants'
#     PLANT_BY_ID = 'plant_by_id'
    
#     # Area intents
#     ALL_AREAS = 'all_areas'
#     AREAS_BY_PLANT = 'areas_by_plant'
    
#     # Maintenance intents
#     ALL_MAINTENANCE_TYPES = 'all_maintenance_types'
#     NOTES_BY_TASK = 'notes_by_task'
    
#     # Statistics intents
#     TASK_STATISTICS = 'task_statistics'
#     MAINTENANCE_BREAKDOWN = 'maintenance_breakdown'
#     USER_WORKLOAD = 'user_workload'


# def _parse_date(date_str: str) -> str:
#     """Parse date from various formats to YYYY-MM-DD"""
#     if not date_str:
#         return None
    
#     date_str = date_str.strip()
    
#     # Try different date formats
#     formats = [
#         '%d-%m-%Y',  # 03-06-2025
#         '%d/%m/%Y',  # 03/06/2025
#         '%Y-%m-%d',  # 2025-06-03
#         '%m-%d-%Y',  # 06-03-2025
#         '%m/%d/%Y',  # 06/03/2025
#         '%d.%m.%Y',  # 03.06.2025
#     ]
    
#     for fmt in formats:
#         try:
#             dt = datetime.strptime(date_str, fmt)
#             return dt.strftime('%Y-%m-%d')
#         except:
#             continue
    
#     return None


# def parse_intent_advanced(question: str) -> Dict[str, Any]:
#     """Advanced intent parser that handles multi-table queries"""
#     q = (question or '').strip().lower()
    
#     # ========================================================================
#     # DATE RANGE QUERIES - HIGHEST PRIORITY
#     # ========================================================================
    
#     # Enhanced date range detection with multiple patterns
#     date_patterns = [
#         # "between X and Y" or "between X to Y"
#         r'between\s+(\d{1,2}[-/\.]\d{1,2}[-/\.]\d{4})\s+(?:and|to)\s+(\d{1,2}[-/\.]\d{1,2}[-/\.]\d{4})',
#         # "from X to Y"
#         r'from\s+(\d{1,2}[-/\.]\d{1,2}[-/\.]\d{4})\s+to\s+(\d{1,2}[-/\.]\d{1,2}[-/\.]\d{4})',
#         # "period X to Y" or "period between X and Y"
#         r'period\s+(?:between\s+)?(\d{1,2}[-/\.]\d{1,2}[-/\.]\d{4})\s+(?:and|to)\s+(\d{1,2}[-/\.]\d{1,2}[-/\.]\d{4})',
#         # "X to Y" (simple)
#         r'(\d{1,2}[-/\.]\d{1,2}[-/\.]\d{4})\s+to\s+(\d{1,2}[-/\.]\d{1,2}[-/\.]\d{4})',
#     ]
    
#     for pattern in date_patterns:
#         match = re.search(pattern, q)
#         if match:
#             from_date_str = match.group(1)
#             to_date_str = match.group(2)
            
#             from_date = _parse_date(from_date_str)
#             to_date = _parse_date(to_date_str)
            
#             if from_date and to_date:
#                 # Ensure from_date <= to_date
#                 if from_date > to_date:
#                     from_date, to_date = to_date, from_date
                
#                 return {
#                     'tool': 'get_tasks_by_date_range',
#                     'args': {
#                         'from_date': from_date,
#                         'to_date': to_date
#                     }
#                 }
    
#     # ========================================================================
#     # REPORT/TASK QUERIES
#     # ========================================================================
    
#     # All reports (only if no date range found)
#     if any(phrase in q for phrase in ['all reports', 'show reports', 'list reports', 'get reports', 'available reports', 'live reports']):
#         # Check if there's a hidden date request
#         if not any(word in q for word in ['between', 'from', 'to', 'period', 'date', 'range']):
#             return {'tool': 'get_all_reports', 'args': {}}
    
#     # Tasks by status - MUST be checked before "all reports"
#     if 'pending' in q and ('task' in q or 'report' in q):
#         return {'tool': 'get_tasks_by_status', 'args': {'status': 0}}
    
#     # InProgress detection (multiple variations)
#     if any(phrase in q for phrase in ['inprogress', 'in progress', 'in-progress', 'ongoing', 'in_progress']):
#         return {'tool': 'get_tasks_by_status', 'args': {'status': 1}}
    
#     if 'on hold' in q or 'onhold' in q or 'on-hold' in q:
#         return {'tool': 'get_tasks_by_status', 'args': {'status': 2}}
    
#     # Completed detection
#     if 'completed' in q or 'complete' in q or 'finished' in q or 'done' in q:
#         if 'task' in q or 'report' in q or 'all' in q:
#             return {'tool': 'get_tasks_by_status', 'args': {'status': 3}}
    
#     # Tasks by priority
#     if 'high priority' in q:
#         return {'tool': 'get_tasks_by_priority', 'args': {'priority': 'High'}}
#     if 'medium priority' in q:
#         return {'tool': 'get_tasks_by_priority', 'args': {'priority': 'medium'}}
#     if 'low priority' in q:
#         return {'tool': 'get_tasks_by_priority', 'args': {'priority': 'Low'}}
    
#     # Task statistics
#     if any(phrase in q for phrase in ['task statistics', 'task stats', 'task summary', 'task overview', 'how many tasks']):
#         return {'tool': 'get_task_statistics', 'args': {}}
    
#     # ========================================================================
#     # MACHINE QUERIES
#     # ========================================================================
    
#     # All machines
#     if any(phrase in q for phrase in ['all machines', 'list machines', 'show machines', 'available machines']):
#         return {'tool': 'get_all_machines', 'args': {}}
    
#     # Machines by plant
#     m = re.search(r'machines in plant (\d+)', q)
#     if m:
#         return {'tool': 'get_machines_by_plant', 'args': {'plant_id': int(m.group(1))}}
    
#     # Machines by line
#     m = re.search(r'machines in line (\d+)', q)
#     if m:
#         return {'tool': 'get_machines_by_line', 'args': {'line_id': int(m.group(1))}}
    
#     # Search machines
#     if 'search machine' in q or 'find machine' in q:
#         m = re.search(r'(search|find) machine[s]?\s+["\']?([a-z0-9\s\-_]+)["\']?', q)
#         if m:
#             return {'tool': 'search_machines_by_name', 'args': {'term': m.group(2).strip()}}
    
#     # ========================================================================
#     # LINE QUERIES
#     # ========================================================================
    
#     # All lines
#     if any(phrase in q for phrase in ['all lines', 'list lines', 'show lines', 'available lines']):
#         return {'tool': 'get_all_lines', 'args': {}}
    
#     # Lines by area
#     m = re.search(r'lines in area (\d+)', q)
#     if m:
#         return {'tool': 'get_lines_by_area', 'args': {'area_id': int(m.group(1))}}
    
#     # ========================================================================
#     # PLANT QUERIES
#     # ========================================================================
    
#     # All plants
#     if any(phrase in q for phrase in ['all plants', 'list plants', 'show plants', 'available plants']):
#         return {'tool': 'get_all_plants', 'args': {}}
    
#     # Plant by ID
#     m = re.search(r'plant (\d+)', q)
#     if m and ('details' in q or 'info' in q or 'show' in q):
#         return {'tool': 'get_plant_by_id', 'args': {'plant_id': int(m.group(1))}}
    
#     # ========================================================================
#     # AREA QUERIES
#     # ========================================================================
    
#     # All areas
#     if any(phrase in q for phrase in ['all areas', 'list areas', 'show areas', 'available areas']):
#         return {'tool': 'get_all_areas', 'args': {}}
    
#     # Areas by plant
#     m = re.search(r'areas in plant (\d+)', q)
#     if m:
#         return {'tool': 'get_areas_by_plant', 'args': {'plant_id': int(m.group(1))}}
    
#     # ========================================================================
#     # MAINTENANCE QUERIES
#     # ========================================================================
    
#     # All maintenance types
#     if any(phrase in q for phrase in ['maintenance types', 'service types', 'all maintenance', 'list maintenance']):
#         return {'tool': 'get_all_maintenance_types', 'args': {}}
    
#     # Maintenance breakdown
#     if 'maintenance breakdown' in q or 'tasks by maintenance' in q:
#         return {'tool': 'get_maintenance_type_breakdown', 'args': {}}
    
#     # ========================================================================
#     # TASK NOTES QUERIES
#     # ========================================================================
    
#     # Notes by task
#     m = re.search(r'notes for task (\d+)', q)
#     if m:
#         return {'tool': 'get_notes_by_task', 'args': {'task_id': int(m.group(1))}}
    
#     # ========================================================================
#     # USER QUERIES
#     # ========================================================================
    
#     # Active users count
#     if re.search(r"\b(active)\b.*\b(users|user)\b", q) and 'how many' in q:
#         return {'tool': 'list_active_users', 'args': {}}
    
#     # Inactive users count
#     if re.search(r"\b(inactive)\b.*\b(users|user)\b", q) and 'how many' in q:
#         return {'tool': 'get_inactive_users_count', 'args': {}}
    
#     # Users by role
#     if 'users by role' in q or ('count' in q and 'role' in q):
#         return {'tool': 'get_users_by_role', 'args': {}}
    
#     # All users
#     if any(phrase in q for phrase in ['all users', 'list users', 'show users']):
#         return {'tool': 'list_all_users', 'args': {}}
    
#     # User workload
#     if 'user workload' in q or 'tasks per user' in q or 'user task' in q:
#         return {'tool': 'get_user_task_workload', 'args': {}}
    
#     # Search users by name
#     m_name = re.search(r"(search|find) user[s]?\s+['\"]?([a-z0-9_\-\.]+)['\"]?", q)
#     if m_name:
#         return {'tool': 'search_users_by_name', 'args': {'term': m_name.group(2)}}
    
#     # ========================================================================
#     # DEFAULT FALLBACK
#     # ========================================================================
    
#     # Default to all reports
#     return {'tool': 'get_all_reports', 'args': {}}





