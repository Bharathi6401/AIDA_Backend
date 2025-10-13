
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
    
    # Remove common question marks and punctuation for better matching
    q_clean = q.replace('?', '').replace('!', '').replace('.', '').strip()
    
    # ========================================================================
    # PRIORITY QUERIES - HIGHEST PRIORITY (Check FIRST)
    # ========================================================================
    
    # LOW PRIORITY - Check negative patterns FIRST to avoid conflicts
    low_priority_patterns = [
        r'\bnot\s*urgent\b',
        r'\bnon\s*urgent\b',
        r'\bless\s*important\b',
        r'\bnot\s*important\b',
        r'\bleast\s*important\b',
        r'\bwhat\s*are\s*less\s*important\b',
        r'\blow\s*priority\b',
        r'\blow-priority\b',
        r'\blow_priority\b',
        r'\bleast\s*priority\b',
        r'\bminor\b',
        r'\bcan\s*wait\b',
        r'\blowest\s*priority\b',
        r'\bpriority\b.*\blow\b',
        r'\blow\b.*\bpriority\b',
        r'\bminimal\s*priority\b',
        r'\blow\s*priority\s*task\b',
        r'\blow\s*priority\s*work\b',
        r'\blow\s*priority\s*report\b',
        r'\bleast\s*priority\s*task\b',
    ]
    
    for pattern in low_priority_patterns:
        if re.search(pattern, q_clean):
            return {'tool': 'get_tasks_by_priority', 'args': {'priority': 'Low'}}
    
    # MEDIUM PRIORITY
    medium_priority_patterns = [
        r'\bmedium\s*priority\b',
        r'\bmedium-priority\b',
        r'\bmedium_priority\b',
        r'\bmoderate\s*priority\b',
        r'\bnormal\s*priority\b',
        r'\bstandard\s*priority\b',
        r'\bregular\s*priority\b',
        r'\baverage\s*priority\b',
        r'\bmid\s*priority\b',
        r'\bpriority\b.*\bmedium\b',
        r'\bmedium\b.*\bpriority\b',
        r'\bmedium\s*priority\s*task\b',
        r'\bmedium\s*priority\s*work\b',
        r'\bmedium\s*priority\s*report\b',
        r'\bstandard\s*priority\s*task\b',
        r'\baverage\s*priority\s*task\b',
    ]
    
    for pattern in medium_priority_patterns:
        if re.search(pattern, q_clean):
            return {'tool': 'get_tasks_by_priority', 'args': {'priority': 'Medium'}}
    
    # HIGH PRIORITY - More comprehensive detection
    high_priority_patterns = [
        r'\bhigh\s*priority\b',
        r'\bhigh-priority\b',
        r'\bhigh_priority\b',
        r'\burgent\b',
        r'\bcritical\b',
        r'\bemergency\b',
        r'\basap\b',
        r'\bimmediate\b',
        r'\btop\s*priority\b',
        r'\bhighest\s*priority\b',
        r'\bhighest\b',
        r'\btop\b.*\bpriority\b',
        r'\bpriority\b.*\bhigh\b',
        r'\bhigh\b.*\bpriority\b',
        r'\bmost\s*important\b',
        r'\bvery\s*important\b',
        r'\btop\s*priority\s*work\b',
        r'\btop\s*priority\s*task\b',
        r'\btop\s*priority\s*report\b',
        r'\bhigh\s*priority\s*task\b',
        r'\bhigh\s*priority\s*work\b',
        r'\bhigh\s*priority\s*report\b',
        r'\b(give\s*me\s*)?(the\s*)?top\s*priority\s*(work|task|report)\b',
        r'\b(give\s*me\s*)?(the\s*)?top\s*priority\b',
        # Only match "important" if not preceded by "less" or "not"
        r'(?<!less\s)(?<!not\s)\bimportant\b',
    ]
    
    for pattern in high_priority_patterns:
        if re.search(pattern, q_clean):
            return {'tool': 'get_tasks_by_priority', 'args': {'priority': 'High'}}
    
    # ========================================================================
    # STATISTICS QUERIES - SECOND HIGHEST PRIORITY
    # ========================================================================
    
    statistics_patterns = [
        r'\bstatistics\b',
        r'\banalytics\b',
        r'\bstats\b',
        r'\bsummary\b',
        r'\boverview\b',
        r'\bdashboard\b',
        r'\bbreakdown\b',
        r'\btask\b.*\bcount\b',
        r'\breport\b.*\bcount\b',
        r'\bhow\s*many\b.*\btask',
        r'\bhow\s*many\b.*\breport',
        r'\btotal\b.*\btask',
        r'\btotal\b.*\breport',
    ]
    
    for pattern in statistics_patterns:
        if re.search(pattern, q_clean):
            # For general statistics queries, always return task statistics
            # Only exclude if it's asking for specific status/priority with task/report context
            if not (re.search(r'\b(pending|progress|completed|hold|high|low|medium)\b', q_clean) and 
                   re.search(r'\b(task|tasks|report|reports|work)\b', q_clean)):
                return {'tool': 'get_task_statistics', 'args': {}}
    
    # ========================================================================
    # AREA QUERIES
    # ========================================================================
    
    if re.search(r'\bhow\s*many\s*areas?\b', q) or re.search(r'\bcount\s*areas?\b', q):
        return {'tool': 'get_all_areas', 'args': {}}
    
    if any(phrase in q for phrase in ['all areas', 'list areas', 'show areas', 'get areas', 'available areas']):
        return {'tool': 'get_all_areas', 'args': {}}
    
    m = re.search(r'areas in plant (\d+)', q)
    if m:
        return {'tool': 'get_areas_by_plant', 'args': {'plant_id': int(m.group(1))}}
    
    # ========================================================================
    # USER QUERIES
    # ========================================================================
    
    if re.search(r'\bhow\s*many\s*users?\b', q):
        return {'tool': 'list_all_users', 'args': {}}
    
    if re.search(r"\bactive\b.*\busers?\b", q) and 'how many' in q:
        return {'tool': 'list_active_users', 'args': {}}
    
    if re.search(r"\binactive\b.*\busers?\b", q) and 'how many' in q:
        return {'tool': 'get_inactive_users_count', 'args': {}}
    
    if 'users by role' in q or ('count' in q and 'role' in q):
        return {'tool': 'get_users_by_role', 'args': {}}
    
    if any(phrase in q for phrase in ['all users', 'list users', 'show users']):
        return {'tool': 'list_all_users', 'args': {}}
    
    if 'user workload' in q or 'tasks per user' in q or 'user task' in q:
        return {'tool': 'get_user_task_workload', 'args': {}}
    
    m_name = re.search(r"(search|find) user[s]?\s+['\"]?([a-z0-9_\-\.]+)['\"]?", q)
    if m_name:
        return {'tool': 'search_users_by_name', 'args': {'term': m_name.group(2)}}
    
    # ========================================================================
    # MACHINE QUERIES
    # ========================================================================
    
    if re.search(r'\bhow\s*many\s*machines?\b', q) or re.search(r'\bcount\s*machines?\b', q):
        return {'tool': 'get_all_machines', 'args': {}}
    
    if any(phrase in q for phrase in ['all machines', 'list machines', 'show machines', 'available machines', 'check machines', 'check the machines']):
        return {'tool': 'get_all_machines', 'args': {}}
    
    m = re.search(r'machines in plant (\d+)', q)
    if m:
        return {'tool': 'get_machines_by_plant', 'args': {'plant_id': int(m.group(1))}}
    
    m = re.search(r'machines in line (\d+)', q)
    if m:
        return {'tool': 'get_machines_by_line', 'args': {'line_id': int(m.group(1))}}
    
    if 'search machine' in q or 'find machine' in q:
        m = re.search(r'(search|find) machine[s]?\s+["\']?([a-z0-9\s\-_]+)["\']?', q)
        if m:
            return {'tool': 'search_machines_by_name', 'args': {'term': m.group(2).strip()}}
    
    # ========================================================================
    # LINE QUERIES
    # ========================================================================
    
    if re.search(r'\bhow\s*many\s*lines?\b', q) or re.search(r'\bcount\s*lines?\b', q):
        return {'tool': 'get_all_lines', 'args': {}}
    
    if any(phrase in q for phrase in ['all lines', 'list lines', 'show lines', 'available lines']):
        return {'tool': 'get_all_lines', 'args': {}}
    
    m = re.search(r'lines in area (\d+)', q)
    if m:
        return {'tool': 'get_lines_by_area', 'args': {'area_id': int(m.group(1))}}
    
    # ========================================================================
    # PLANT QUERIES
    # ========================================================================
    
    if re.search(r'\bhow\s*many\s*plants?\b', q) or re.search(r'\bcount\s*plants?\b', q):
        return {'tool': 'get_all_plants', 'args': {}}
    
    if any(phrase in q for phrase in ['all plants', 'list plants', 'show plants', 'available plants']):
        return {'tool': 'get_all_plants', 'args': {}}
    
    m = re.search(r'plant (\d+)', q)
    if m and ('details' in q or 'info' in q or 'show' in q):
        return {'tool': 'get_plant_by_id', 'args': {'plant_id': int(m.group(1))}}
    
    # ========================================================================
    # MAINTENANCE QUERIES
    # ========================================================================
    
    if any(phrase in q for phrase in ['maintenance types', 'service types', 'all maintenance', 'list maintenance']):
        return {'tool': 'get_all_maintenance_types', 'args': {}}
    
    if 'maintenance breakdown' in q or 'tasks by maintenance' in q:
        return {'tool': 'get_maintenance_type_breakdown', 'args': {}}
    
    # ========================================================================
    # DATE RANGE QUERIES
    # ========================================================================
    
    date_patterns = [
        r'between\s+(\d{1,2}[-/\.]\d{1,2}[-/\.]\d{4})\s+(?:and|to)\s+(\d{1,2}[-/\.]\d{1,2}[-/\.]\d{4})',
        r'from\s+(\d{1,2}[-/\.]\d{1,2}[-/\.]\d{4})\s+to\s+(\d{1,2}[-/\.]\d{1,2}[-/\.]\d{4})',
        r'period\s+(?:between\s+)?(\d{1,2}[-/\.]\d{1,2}[-/\.]\d{4})\s+(?:and|to)\s+(\d{1,2}[-/\.]\d{1,2}[-/\.]\d{4})',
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
    # ALL REPORTS/TASKS
    # ========================================================================
    
    if any(word in q for word in ['task', 'tasks', 'report', 'reports', 'work', 'item', 'items']):
        if any(pattern in q for pattern in [
            'all', 'list all', 'show all', 'display all', 'get all',
            'full list', 'everything', 'complete list', 'entire list',
            'available', 'what are', 'what is', 'give me all',
            'fetch all', 'view all', 'see all'
        ]):
            if not re.search(r'\b(pending|progress|completed|hold|high|low|medium|priority)\b', q_clean):
                return {'tool': 'get_all_reports', 'args': {}}
    
    if re.search(r'\b(list|show|display|give|fetch)\s+(me\s+)?(all|the)?\s*(task|tasks|report|reports|work)', q):
        if not re.search(r'\b(pending|progress|completed|hold|high|low|medium)\b', q_clean):
            return {'tool': 'get_all_reports', 'args': {}}
    
    if re.search(r'what\s+(task|tasks|report|reports|work).*(available|there|exist)', q):
        return {'tool': 'get_all_reports', 'args': {}}
    
    if re.search(r'can you\s+(list|show|get|fetch|give)', q) and any(w in q for w in ['task', 'tasks', 'report', 'reports']):
        if not re.search(r'\b(pending|progress|completed|hold)\b', q_clean):
            return {'tool': 'get_all_reports', 'args': {}}

    # ========================================================================
    # STATUS QUERIES
    # ========================================================================
    
    # PENDING
    pending_patterns = [
        r'\bpending\b',
        r'\bnot\s*started\b',
        r'\byet\s*to\s*(begin|start)\b',
        r'\bwaiting\b',
        r'\bawaiting\b',
        r'\bto\s*be\s*started\b',
    ]
    
    for pattern in pending_patterns:
        if re.search(pattern, q_clean):
            return {'tool': 'get_tasks_by_status', 'args': {'status': 0}}
    
    # IN PROGRESS
    inprogress_patterns = [
        r'\bin\s*progress\b',
        r'\bin-progress\b',
        r'\binprogress\b',
        r'\bongoing\b',
        r'\bactive\b',
        r'\bstarted\b',
        r'\brunning\b',
        r'\bbeing\s*done\b',
        r'\bbeing\s*worked\b',
        r'\bunder\s*progress\b',
        r'\bworking\s*on\b',
    ]
    
    for pattern in inprogress_patterns:
        if re.search(pattern, q_clean):
            return {'tool': 'get_tasks_by_status', 'args': {'status': 1}}
    
    # ON HOLD
    onhold_patterns = [
        r'\bon\s*hold\b',
        r'\bon-hold\b',
        r'\bonhold\b',
        r'\bpaused\b',
        r'\bsuspended\b',
        r'\bhalted\b',
        r'\bblocked\b',
        r'\bstalled\b',
    ]
    
    for pattern in onhold_patterns:
        if re.search(pattern, q_clean):
            return {'tool': 'get_tasks_by_status', 'args': {'status': 2}}
    
    # COMPLETED
    completed_patterns = [
        r'\bcompleted\b',
        r'\bcomplete\b',
        r'\bfinished\b',
        r'\bdone\b',
        r'\bclosed\b',
        r'\bresolved\b',
        r'\bfinalized\b',
        r'\bended\b',
        r'\bwrapped\s*up\b',
    ]
    
    for pattern in completed_patterns:
        if re.search(pattern, q_clean):
            return {'tool': 'get_tasks_by_status', 'args': {'status': 3}}
    
    # ========================================================================
    # TASK NOTES QUERIES
    # ========================================================================
    
    m = re.search(r'notes for task (\d+)', q)
    if m:
        return {'tool': 'get_notes_by_task', 'args': {'task_id': int(m.group(1))}}
    
    # ========================================================================
    # NO MATCH
    # ========================================================================
    
    return {'tool': None, 'args': {}}
















# backup code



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
    
#     # Remove common question marks and punctuation for better matching
#     q_clean = q.replace('?', '').replace('!', '').replace('.', '').strip()
    
#     # ========================================================================
#     # AREA QUERIES - HIGHEST PRIORITY (before date range)
#     # ========================================================================
    
#     # "how many areas" - must be specific match
#     if re.search(r'\bhow many\s+areas?\b', q) or re.search(r'\bcount\s+areas?\b', q):
#         return {'tool': 'get_all_areas', 'args': {}}
    
#     # "all areas" or "list areas" or "show areas"
#     if any(phrase in q for phrase in ['all areas', 'list areas', 'show areas', 'get areas', 'available areas']):
#         return {'tool': 'get_all_areas', 'args': {}}
    
#     # Areas by plant
#     m = re.search(r'areas in plant (\d+)', q)
#     if m:
#         return {'tool': 'get_areas_by_plant', 'args': {'plant_id': int(m.group(1))}}
    
#     # ========================================================================
#     # USER QUERIES - HIGH PRIORITY
#     # ========================================================================
    
#     # "how many users"
#     if re.search(r'\bhow many\s+users?\b', q):
#         return {'tool': 'list_all_users', 'args': {}}
    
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
#     # MACHINE QUERIES - HIGH PRIORITY
#     # ========================================================================
    
#     # "how many machines"
#     if re.search(r'\bhow many\s+machines?\b', q) or re.search(r'\bcount\s+machines?\b', q):
#         return {'tool': 'get_all_machines', 'args': {}}
    
#     # All machines
#     if any(phrase in q for phrase in ['all machines', 'list machines', 'show machines', 'available machines', 'check machines', 'check the machines']):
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
#     # LINE QUERIES - HIGH PRIORITY
#     # ========================================================================
    
#     # "how many lines"
#     if re.search(r'\bhow many\s+lines?\b', q) or re.search(r'\bcount\s+lines?\b', q):
#         return {'tool': 'get_all_lines', 'args': {}}
    
#     # All lines
#     if any(phrase in q for phrase in ['all lines', 'list lines', 'show lines', 'available lines']):
#         return {'tool': 'get_all_lines', 'args': {}}
    
#     # Lines by area
#     m = re.search(r'lines in area (\d+)', q)
#     if m:
#         return {'tool': 'get_lines_by_area', 'args': {'area_id': int(m.group(1))}}
    
#     # ========================================================================
#     # PLANT QUERIES - HIGH PRIORITY
#     # ========================================================================
    
#     # "how many plants"
#     if re.search(r'\bhow many\s+plants?\b', q) or re.search(r'\bcount\s+plants?\b', q):
#         return {'tool': 'get_all_plants', 'args': {}}
    
#     # All plants
#     if any(phrase in q for phrase in ['all plants', 'list plants', 'show plants', 'available plants']):
#         return {'tool': 'get_all_plants', 'args': {}}
    
#     # Plant by ID
#     m = re.search(r'plant (\d+)', q)
#     if m and ('details' in q or 'info' in q or 'show' in q):
#         return {'tool': 'get_plant_by_id', 'args': {'plant_id': int(m.group(1))}}
    
#     # ========================================================================
#     # MAINTENANCE QUERIES - HIGH PRIORITY
#     # ========================================================================
    
#     # All maintenance types
#     if any(phrase in q for phrase in ['maintenance types', 'service types', 'all maintenance', 'list maintenance']):
#         return {'tool': 'get_all_maintenance_types', 'args': {}}
    
#     # Maintenance breakdown
#     if 'maintenance breakdown' in q or 'tasks by maintenance' in q:
#         return {'tool': 'get_maintenance_type_breakdown', 'args': {}}
    
#     # ========================================================================
#     # DATE RANGE QUERIES
#     # ========================================================================
    
#     # Enhanced date range detection with multiple patterns
#     date_patterns = [
#         r'between\s+(\d{1,2}[-/\.]\d{1,2}[-/\.]\d{4})\s+(?:and|to)\s+(\d{1,2}[-/\.]\d{1,2}[-/\.]\d{4})',
#         r'from\s+(\d{1,2}[-/\.]\d{1,2}[-/\.]\d{4})\s+to\s+(\d{1,2}[-/\.]\d{1,2}[-/\.]\d{4})',
#         r'period\s+(?:between\s+)?(\d{1,2}[-/\.]\d{1,2}[-/\.]\d{4})\s+(?:and|to)\s+(\d{1,2}[-/\.]\d{1,2}[-/\.]\d{4})',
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
#     # TASK STATISTICS - Check FIRST before other task queries
#     # ========================================================================
#     statistics_keywords = [
#         'statistics', 'stats', 'summary', 'overview', 'dashboard',
#         'breakdown', 'count', 'total', 'how many'
#     ]
    
#     # If asking about statistics/summary/overview/count of tasks/reports
#     if any(word in q for word in statistics_keywords):
#         if any(word in q for word in ['task', 'tasks', 'report', 'reports']):
#             # Check if it's a general count/stats question (not specific status)
#             if not any(status in q for status in ['pending', 'progress', 'completed', 'hold', 'urgent', 'high', 'low', 'medium']):
#                 return {'tool': 'get_task_statistics', 'args': {}}
    
#     # ========================================================================
#     # ALL REPORTS/TASKS - Enhanced Natural Language Detection
#     # ========================================================================
    
#     # Check if asking for "all" or "list" with tasks/reports
#     if any(word in q for word in ['task', 'tasks', 'report', 'reports', 'work', 'item', 'items']):
#         # Patterns for "all reports/tasks"
#         if any(pattern in q for pattern in [
#             'all', 'list all', 'show all', 'display all', 'get all',
#             'full list', 'everything', 'complete list', 'entire list',
#             'available', 'what are', 'what is', 'give me all',
#             'fetch all', 'view all', 'see all'
#         ]):
#             # Make sure not asking for specific status/priority
#             if not any(status in q for status in ['pending', 'progress', 'completed', 'hold', 'urgent', 'high', 'low', 'medium', 'priority']):
#                 return {'tool': 'get_all_reports', 'args': {}}
    
#     # Special patterns that indicate wanting all reports
#     if re.search(r'\b(list|show|display|give|fetch)\s+(me\s+)?(all|the)?\s*(task|tasks|report|reports|work)', q):
#         if not any(status in q for status in ['pending', 'progress', 'completed', 'hold', 'urgent', 'high', 'low', 'medium']):
#             return {'tool': 'get_all_reports', 'args': {}}
    
#     # "What reports are available"
#     if re.search(r'what\s+(task|tasks|report|reports|work).*(available|there|exist)', q):
#         return {'tool': 'get_all_reports', 'args': {}}
    
#     # "Can you list all the tasks"
#     if re.search(r'can you\s+(list|show|get|fetch|give)', q) and any(w in q for w in ['task', 'tasks', 'report', 'reports']):
#         if not any(status in q for status in ['pending', 'progress', 'completed', 'hold']):
#             return {'tool': 'get_all_reports', 'args': {}}

#     # ========================================================================
#     # HIGH PRIORITY - Enhanced Detection
#     # ========================================================================
#     high_priority_keywords = [
#         'high priority', 'high-priority', 'urgent', 'critical', 'important',
#         'emergency', 'asap', 'immediate', 'top priority', 'highest'
#     ]
    
#     if any(keyword in q_clean for keyword in high_priority_keywords):
#         # Check if asking about tasks/reports or implicitly
#         if any(word in q for word in ['task', 'tasks', 'report', 'reports', 'work', 'item', 'items']):
#             return {'tool': 'get_tasks_by_priority', 'args': {'priority': 'High'}}
#         # Implicit - if no other entity mentioned
#         elif not any(word in q for word in ['user', 'machine', 'plant', 'area', 'line']):
#             return {'tool': 'get_tasks_by_priority', 'args': {'priority': 'High'}}
    
#     # "Which tasks are high priority"
#     if re.search(r'which\s+(task|tasks|report|reports|work|item|items).*(high|urgent|critical|important|emergency)', q):
#         return {'tool': 'get_tasks_by_priority', 'args': {'priority': 'High'}}
    
#     # "Show me urgent tasks"
#     if re.search(r'(show|list|get|give|fetch)\s+(me\s+)?(urgent|critical|important|emergency|high)', q):
#         if any(w in q for w in ['task', 'tasks', 'report', 'reports', 'work']) or not any(w in q for w in ['user', 'machine', 'plant']):
#             return {'tool': 'get_tasks_by_priority', 'args': {'priority': 'High'}}

#     # ========================================================================
#     # MEDIUM PRIORITY
#     # ========================================================================
#     medium_priority_keywords = [
#         'medium priority', 'medium-priority', 'moderate', 'normal priority',
#         'standard priority', 'regular priority', 'average priority'
#     ]
    
#     if any(keyword in q_clean for keyword in medium_priority_keywords):
#         if any(word in q for word in ['task', 'tasks', 'report', 'reports']) or not any(word in q for word in ['user', 'machine', 'plant']):
#             return {'tool': 'get_tasks_by_priority', 'args': {'priority': 'medium'}}

#     # ========================================================================
#     # LOW PRIORITY
#     # ========================================================================
#     low_priority_keywords = [
#         'low priority', 'low-priority', 'least priority', 'minor',
#         'not urgent', 'less important', 'can wait'
#     ]
    
#     if any(keyword in q_clean for keyword in low_priority_keywords):
#         if any(word in q for word in ['task', 'tasks', 'report', 'reports']) or not any(word in q for word in ['user', 'machine', 'plant']):
#             return {'tool': 'get_tasks_by_priority', 'args': {'priority': 'Low'}}

#     # ========================================================================
#     # PENDING - Enhanced Detection
#     # ========================================================================
#     pending_keywords = [
#         'pending', 'not started', 'yet to begin', 'yet to start',
#         'waiting', 'awaiting', 'to be started', 'to-be-started'
#     ]
    
#     if any(keyword in q_clean for keyword in pending_keywords):
#         # Check if about tasks or implicit
#         if any(word in q for word in ['task', 'tasks', 'report', 'reports', 'work', 'item', 'items']):
#             return {'tool': 'get_tasks_by_status', 'args': {'status': 0}}
#         elif not any(word in q for word in ['user', 'machine', 'plant', 'area', 'line']):
#             return {'tool': 'get_tasks_by_status', 'args': {'status': 0}}
    
#     # "Which tasks are yet to begin"
#     if re.search(r'which\s+(task|tasks|report|reports|work|item).*(pending|not started|yet to)', q):
#         return {'tool': 'get_tasks_by_status', 'args': {'status': 0}}

#     # ========================================================================
#     # IN PROGRESS - Enhanced Detection
#     # ========================================================================
#     inprogress_keywords = [
#         'in progress', 'in-progress', 'inprogress', 'ongoing', 'active',
#         'started', 'running', 'being done', 'being worked', 'under progress',
#         'currently', 'working on'
#     ]
    
#     if any(keyword in q_clean for keyword in inprogress_keywords):
#         if any(word in q for word in ['task', 'tasks', 'report', 'reports', 'work', 'item', 'items']):
#             return {'tool': 'get_tasks_by_status', 'args': {'status': 1}}
#         elif not any(word in q for word in ['user', 'machine', 'plant', 'area', 'line']):
#             return {'tool': 'get_tasks_by_status', 'args': {'status': 1}}
    
#     # "List the work that's being done"
#     if re.search(r'(work|task|tasks|report|reports).*(being done|being worked|in progress|ongoing)', q):
#         return {'tool': 'get_tasks_by_status', 'args': {'status': 1}}

#     # ========================================================================
#     # ON HOLD
#     # ========================================================================
#     onhold_keywords = [
#         'on hold', 'on-hold', 'onhold', 'paused', 'suspended',
#         'halted', 'blocked', 'stalled', 'stopped'
#     ]
    
#     if any(keyword in q_clean for keyword in onhold_keywords):
#         if any(word in q for word in ['task', 'tasks', 'report', 'reports']) or not any(word in q for word in ['user', 'machine', 'plant']):
#             return {'tool': 'get_tasks_by_status', 'args': {'status': 2}}

#     # ========================================================================
#     # COMPLETED - Enhanced Detection
#     # ========================================================================
#     completed_keywords = [
#         'completed', 'complete', 'finished', 'done', 'closed',
#         'resolved', 'finalized', 'ended', 'wrapped up'
#     ]
    
#     if any(keyword in q_clean for keyword in completed_keywords):
#         if any(word in q for word in ['task', 'tasks', 'report', 'reports', 'work', 'item', 'items']):
#             return {'tool': 'get_tasks_by_status', 'args': {'status': 3}}
#         elif not any(word in q for word in ['user', 'machine', 'plant', 'area', 'line']):
#             return {'tool': 'get_tasks_by_status', 'args': {'status': 3}}
    
#     # "Show me the tasks that are done"
#     if re.search(r'(task|tasks|report|reports|work).*(done|completed|finished|closed|resolved)', q):
#         return {'tool': 'get_tasks_by_status', 'args': {'status': 3}}
    
#     # ========================================================================
#     # TASK NOTES QUERIES
#     # ========================================================================
    
#     # Notes by task
#     m = re.search(r'notes for task (\d+)', q)
#     if m:
#         return {'tool': 'get_notes_by_task', 'args': {'task_id': int(m.group(1))}}
    
#     # ========================================================================
#     # NO MATCH - Return None
#     # ========================================================================
    
#     return {'tool': None, 'args': {}}








