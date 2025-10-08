import os
from typing import Any, Dict, List, Callable
from llama_cpp import Llama

from queries import (
    get_active_users_count,
    get_inactive_users_count,
    get_users_by_role,
    search_users_by_name,
    list_all_users,
    list_active_users,
    list_inactive_users,
)

from queries import (
    get_all_reports,
    get_tasks_by_status,
    get_tasks_by_priority,
    get_tasks_by_date_range,
    get_reports_for_lines,
    get_report_filter_data,
    get_all_machines,
    get_machines_by_plant,
    get_machines_by_line,
    search_machines_by_name,
    get_all_lines,
    get_lines_by_area,
    get_all_plants,
    get_plant_by_id,
    get_all_areas,
    get_areas_by_plant,
    get_all_maintenance_types,
    get_notes_by_task,
    get_task_statistics,
    get_maintenance_type_breakdown,
    get_user_task_workload,
)

from intents import parse_intent_advanced, Intent


SYSTEM_PROMPT = (
    "You are an AI assistant for an industrial management system. "
    "You have access to multiple database tables: users_mst, task_board, model_master, "
    "line_mst, plant_mst, area_mst, maintanence_type_mst, and task_notes. "
    "For database questions, select and call exactly one tool with precise arguments. "
    "Task status values: 0=pending, 1=in_progress, 2=on_hold, 3=completed. "
    "Be concise and helpful."
)

TOOLS_SPEC = [
    # User tools
    {"name": "get_active_users_count", "description": "Count of active users", "args": {}},
    {"name": "get_inactive_users_count", "description": "Count of inactive users", "args": {}},
    {"name": "get_users_by_role", "description": "User count grouped by role", "args": {}},
    {"name": "list_all_users", "description": "List all users", "args": {}},
    {"name": "list_active_users", "description": "List active users", "args": {}},
    {"name": "list_inactive_users", "description": "List inactive users", "args": {}},
    {"name": "search_users_by_name", "description": "Search users by name", "args": {"term": "str"}},
    
    # Task/Report tools
    {"name": "get_all_reports", "description": "Get all task reports with details", "args": {}},
    {"name": "get_tasks_by_status", "description": "Get tasks by status (0=pending, 1=in_progress/inprogress/ongoing, 2=on_hold, 3=completed/done/finished)", "args": {"status": "int"}},
    {"name": "get_tasks_by_priority", "description": "Get tasks by priority (High, medium, Low)", "args": {"priority": "str"}},
    {"name": "get_tasks_by_date_range", "description": "Get tasks within date range", "args": {"from_date": "str", "to_date": "str"}},
    {"name": "get_reports_for_lines", "description": "Get reports for specific lines", "args": {"line_ids": "list[int]"}},
    {"name": "get_report_filter_data", "description": "Get filtered reports", "args": {"status": "list", "reason": "list", "plants": "list", "areas": "list", "lines": "list", "users": "list", "machines": "list", "from_date": "str", "to_date": "str"}},
    
    # Machine tools
    {"name": "get_all_machines", "description": "Get all machines", "args": {}},
    {"name": "get_machines_by_plant", "description": "Get machines by plant ID", "args": {"plant_id": "int"}},
    {"name": "get_machines_by_line", "description": "Get machines by line ID", "args": {"line_id": "int"}},
    {"name": "search_machines_by_name", "description": "Search machines by name", "args": {"term": "str"}},
    
    # Line tools
    {"name": "get_all_lines", "description": "Get all lines", "args": {}},
    {"name": "get_lines_by_area", "description": "Get lines by area ID", "args": {"area_id": "int"}},
    
    # Plant tools
    {"name": "get_all_plants", "description": "Get all plants", "args": {}},
    {"name": "get_plant_by_id", "description": "Get plant details by ID", "args": {"plant_id": "int"}},
    
    # Area tools
    {"name": "get_all_areas", "description": "Get all areas", "args": {}},
    {"name": "get_areas_by_plant", "description": "Get areas by plant ID", "args": {"plant_id": "int"}},
    
    # Maintenance tools
    {"name": "get_all_maintenance_types", "description": "Get all maintenance types", "args": {}},
    {"name": "get_notes_by_task", "description": "Get notes for a task", "args": {"task_id": "int"}},
    
    # Statistics tools
    {"name": "get_task_statistics", "description": "Get overall task statistics", "args": {}},
    {"name": "get_maintenance_type_breakdown", "description": "Get task count by maintenance type", "args": {}},
    {"name": "get_user_task_workload", "description": "Get task workload by user", "args": {}},
]

TOOLS_IMPL: Dict[str, Callable[..., Any]] = {
    # User tools
    "get_active_users_count": lambda: {"count": get_active_users_count()},
    "get_inactive_users_count": lambda: {"count": get_inactive_users_count()},
    "get_users_by_role": lambda: {"rows": get_users_by_role()},
    "list_all_users": lambda: {"rows": list_all_users()},
    "list_active_users": lambda: {"rows": list_active_users()},
    "list_inactive_users": lambda: {"rows": list_inactive_users()},
    "search_users_by_name": lambda term: {"rows": search_users_by_name(term)},
    
    # Task/Report tools
    "get_all_reports": lambda: {"rows": get_all_reports()},
    "get_tasks_by_status": lambda status: {"rows": get_tasks_by_status(status)},
    "get_tasks_by_priority": lambda priority: {"rows": get_tasks_by_priority(priority)},
    "get_tasks_by_date_range": lambda from_date, to_date: {"rows": get_tasks_by_date_range(from_date, to_date)},
    "get_reports_for_lines": lambda line_ids: {"rows": get_reports_for_lines(line_ids)},
    "get_report_filter_data": lambda **kwargs: {"rows": get_report_filter_data(**kwargs)},
    
    # Machine tools
    "get_all_machines": lambda: {"rows": get_all_machines()},
    "get_machines_by_plant": lambda plant_id: {"rows": get_machines_by_plant(plant_id)},
    "get_machines_by_line": lambda line_id: {"rows": get_machines_by_line(line_id)},
    "search_machines_by_name": lambda term: {"rows": search_machines_by_name(term)},
    
    # Line tools
    "get_all_lines": lambda: {"rows": get_all_lines()},
    "get_lines_by_area": lambda area_id: {"rows": get_lines_by_area(area_id)},
    
    # Plant tools
    "get_all_plants": lambda: {"rows": get_all_plants()},
    "get_plant_by_id": lambda plant_id: {"row": get_plant_by_id(plant_id)},
    
    # Area tools
    "get_all_areas": lambda: {"rows": get_all_areas()},
    "get_areas_by_plant": lambda plant_id: {"rows": get_areas_by_plant(plant_id)},
    
    # Maintenance tools
    "get_all_maintenance_types": lambda: {"rows": get_all_maintenance_types()},
    "get_notes_by_task": lambda task_id: {"rows": get_notes_by_task(task_id)},
    
    # Statistics tools
    "get_task_statistics": lambda: {"data": get_task_statistics()},
    "get_maintenance_type_breakdown": lambda: {"rows": get_maintenance_type_breakdown()},
    "get_user_task_workload": lambda: {"rows": get_user_task_workload()},
}


class UsersAgent:
    def __init__(self, model_path: str | None = None):
        model_path = model_path or os.getenv('AI_MODEL_PATH', '/models/Phi-3-mini-4k-instruct-q4.gguf')
        self.llm = Llama(model_path=model_path, n_ctx=2048, n_threads=int(os.getenv('N_THREADS', '4')))

    def _is_conversational_query(self, question: str) -> bool:
        """Check if the query is conversational/casual rather than a data query"""
        q_lower = question.lower().strip()
        
        # Greetings
        greetings = ['hi', 'hello', 'hey', 'greetings', 'good morning', 'good afternoon', 
                    'good evening', 'good night', 'hola', 'namaste']
        
        # Small talk / casual questions
        casual = [
            'how are you', 'how do you do', 'how is it going', 'whats up', 'what\'s up',
            'how have you been', 'how r u', 'sup', 'wassup',
            'what is your name', 'who are you', 'tell me about yourself',
            'what can you do', 'what do you do', 'help me', 'can you help',
            'what are your capabilities', 'what features', 'what functions',
            'thank you', 'thanks', 'thank u', 'ty', 'thx',
            'bye', 'goodbye', 'see you', 'see ya', 'later', 'take care',
            'nice to meet you', 'pleasure to meet you',
            'i need help', 'i need assistance', 'assist me',
            'what are you', 'tell me more', 'how do i', 'how can i',
            'where am i', 'where i am', 'where are we', 'what is this place'
        ]
        
        # Check if it's a greeting (exact match or starts with)
        for greeting in greetings:
            if q_lower == greeting or q_lower.startswith(greeting + ' ') or q_lower.startswith(greeting + '?'):
                return True
        
        # Check if it's casual talk
        for phrase in casual:
            if phrase in q_lower:
                return True
        
        # Check if it's just punctuation or very short (less than 3 chars)
        clean_q = q_lower.replace('?', '').replace('!', '').replace('.', '').strip()
        if len(clean_q) <= 3:
            return True
        
        return False

    def _is_database_question(self, question: str) -> bool:
        """Check if the question is asking for database information"""
        q_lower = question.lower().strip()
        
        # Database-related keywords
        db_keywords = [
            # Counting/Listing
            'how many', 'count', 'list', 'show', 'get', 'display', 'fetch',
            'all', 'total', 'number of',
            
            # Entities
            'user', 'users', 'task', 'tasks', 'report', 'reports',
            'machine', 'machines', 'line', 'lines', 'plant', 'plants',
            'area', 'areas', 'maintenance', 'note', 'notes',
            
            # Status/Filters
            'active', 'inactive', 'pending', 'completed', 'in progress', 'on hold',
            'priority', 'high', 'medium', 'low',
            
            # Time/Dates
            'between', 'from', 'to', 'period', 'date', 'range',
            
            # Actions
            'search', 'find', 'filter', 'by', 'for', 'in'
        ]
        
        # Check if question contains database keywords
        for keyword in db_keywords:
            if keyword in q_lower:
                return True
        
        return False

    def _parse_date(self, value: str) -> str | None:
        """Parse various common date formats and return ISO 'YYYY-MM-DD'."""
        from datetime import datetime
        if not value:
            return None
        value = value.strip()
        for fmt in ('%Y-%m-%d', '%d-%m-%Y', '%d/%m/%Y', '%m-%d-%Y', '%d.%m.%Y'):
            try:
                return datetime.strptime(value, fmt).date().isoformat()
            except Exception:
                continue
        return None

    def _normalize_date_range_args(self, args: Dict[str, Any]) -> Dict[str, Any]:
        """Normalize from/to dates in args to ISO format and correct ordering."""
        from_date = args.get('from_date')
        to_date = args.get('to_date')
        iso_from = self._parse_date(from_date) if isinstance(from_date, str) else None
        iso_to = self._parse_date(to_date) if isinstance(to_date, str) else None
        if iso_from:
            args['from_date'] = iso_from
        if iso_to:
            args['to_date'] = iso_to
        # swap if from > to
        try:
            if iso_from and iso_to and iso_from > iso_to:
                args['from_date'], args['to_date'] = iso_to, iso_from
        except Exception:
            pass
        return args

    def _build_prompt(self, question: str) -> str:
        tools_lines = []
        for t in TOOLS_SPEC:
            tools_lines.append(f"- name: {t['name']} | {t['description']} | args: {t['args']}")
        tools_text = "\n".join(tools_lines)
        return (
            f"System:\n{SYSTEM_PROMPT}\n\n"
            f"Tools:\n{tools_text}\n\n"
            f"User Question: {question}\n\n"
            f"Assistant: Return ONLY JSON like {{\"tool\": \"name\", \"args\": {{...}}}}\n"
        )

    def _call_llm(self, prompt: str) -> str:
        out = self.llm(prompt=prompt, max_tokens=512, stop=["\n\n"], temperature=0.1)
        return out["choices"][0]["text"].strip()

    def route(self, question: str) -> Dict[str, Any]:
        # First, check if this is a conversational query
        if self._is_conversational_query(question):
            return {
                "tool": "no_relevant_data",
                "args": {},
                "result": {"message": "I'm an AI assistant for industrial management. I can help you with database queries about users, tasks, machines, lines, plants, areas, and maintenance. What would you like to know?"}
            }

        # Check if this is a database question
        if not self._is_database_question(question):
            return {
                "tool": "no_relevant_data",
                "args": {},
                "result": {"message": "I can only answer questions about the industrial management database. Please ask about users, tasks, reports, machines, lines, plants, areas, or maintenance."}
            }

        # Try LLM tool selection first
        prompt = self._build_prompt(question)
        raw = self._call_llm(prompt)
        tool = None
        args = {}
        
        try:
            import json
            call = json.loads(raw)
            tool = call.get('tool')
            args = call.get('args', {}) or {}
        except Exception:
            pass

        # Fallback to intent parser if LLM fails
        if not tool or tool not in TOOLS_IMPL:
            intent_result = parse_intent_advanced(question)
            intent_tool = intent_result.get('tool')
            # Only use intent result if it returns a valid tool (not None)
            if intent_tool and intent_tool in TOOLS_IMPL:
                tool = intent_tool
                args = intent_result.get('args', {})

        # CRITICAL FIX: If still no valid tool, return "no data found" instead of defaulting to reports
        if not tool or tool not in TOOLS_IMPL:
            return {
                "tool": "no_relevant_data",
                "args": {},
                "result": {"message": "I couldn't understand your question. Please ask about users, tasks, reports, machines, lines, plants, areas, or maintenance."}
            }

        # Execute the tool
        try:
            # Normalize arguments for known tools
            if tool == 'get_tasks_by_date_range' and isinstance(args, dict):
                args = self._normalize_date_range_args(args)
            result = TOOLS_IMPL[tool](**args)
            return {"tool": tool, "args": args, "result": result}
        except TypeError as e:
            # Retry with no args if args mismatch
            try:
                result = TOOLS_IMPL[tool]()
                return {"tool": tool, "args": {}, "result": result}
            except:
                # If execution fails, return error instead of fallback
                return {
                    "tool": "no_relevant_data",
                    "args": {},
                    "result": {"message": f"Failed to execute query. Please rephrase your question."}
                }















# import os
# from typing import Any, Dict, List, Callable
# from llama_cpp import Llama

# from queries import (
#     get_active_users_count,
#     get_inactive_users_count,
#     get_users_by_role,
#     search_users_by_name,
#     list_all_users,
#     list_active_users,
#     list_inactive_users,
# )

# from queries import (
#     get_all_reports,
#     get_tasks_by_status,
#     get_tasks_by_priority,
#     get_tasks_by_date_range,
#     get_reports_for_lines,
#     get_report_filter_data,
#     get_all_machines,
#     get_machines_by_plant,
#     get_machines_by_line,
#     search_machines_by_name,
#     get_all_lines,
#     get_lines_by_area,
#     get_all_plants,
#     get_plant_by_id,
#     get_all_areas,
#     get_areas_by_plant,
#     get_all_maintenance_types,
#     get_notes_by_task,
#     get_task_statistics,
#     get_maintenance_type_breakdown,
#     get_user_task_workload,
# )

# from intents import parse_intent_advanced, Intent


# SYSTEM_PROMPT = (
#     "You are an AI assistant for an industrial management system. "
#     "You have access to multiple database tables: users_mst, task_board, model_master, "
#     "line_mst, plant_mst, area_mst, maintanence_type_mst, and task_notes. "
#     "For database questions, select and call exactly one tool with precise arguments. "
#     "Task status values: 0=pending, 1=in_progress, 2=on_hold, 3=completed. "
#     "Be concise and helpful."
# )

# TOOLS_SPEC = [
#     # User tools
#     {"name": "get_active_users_count", "description": "Count of active users", "args": {}},
#     {"name": "get_inactive_users_count", "description": "Count of inactive users", "args": {}},
#     {"name": "get_users_by_role", "description": "User count grouped by role", "args": {}},
#     {"name": "list_all_users", "description": "List all users", "args": {}},
#     {"name": "list_active_users", "description": "List active users", "args": {}},
#     {"name": "list_inactive_users", "description": "List inactive users", "args": {}},
#     {"name": "search_users_by_name", "description": "Search users by name", "args": {"term": "str"}},
    
#     # Task/Report tools
#     {"name": "get_all_reports", "description": "Get all task reports with details", "args": {}},
#     {"name": "get_tasks_by_status", "description": "Get tasks by status (0=pending, 1=in_progress/inprogress/ongoing, 2=on_hold, 3=completed/done/finished)", "args": {"status": "int"}},
#     {"name": "get_tasks_by_priority", "description": "Get tasks by priority (High, medium, Low)", "args": {"priority": "str"}},
#     {"name": "get_tasks_by_date_range", "description": "Get tasks within date range", "args": {"from_date": "str", "to_date": "str"}},
#     {"name": "get_reports_for_lines", "description": "Get reports for specific lines", "args": {"line_ids": "list[int]"}},
#     {"name": "get_report_filter_data", "description": "Get filtered reports", "args": {"status": "list", "reason": "list", "plants": "list", "areas": "list", "lines": "list", "users": "list", "machines": "list", "from_date": "str", "to_date": "str"}},
    
#     # Machine tools
#     {"name": "get_all_machines", "description": "Get all machines", "args": {}},
#     {"name": "get_machines_by_plant", "description": "Get machines by plant ID", "args": {"plant_id": "int"}},
#     {"name": "get_machines_by_line", "description": "Get machines by line ID", "args": {"line_id": "int"}},
#     {"name": "search_machines_by_name", "description": "Search machines by name", "args": {"term": "str"}},
    
#     # Line tools
#     {"name": "get_all_lines", "description": "Get all lines", "args": {}},
#     {"name": "get_lines_by_area", "description": "Get lines by area ID", "args": {"area_id": "int"}},
    
#     # Plant tools
#     {"name": "get_all_plants", "description": "Get all plants", "args": {}},
#     {"name": "get_plant_by_id", "description": "Get plant details by ID", "args": {"plant_id": "int"}},
    
#     # Area tools
#     {"name": "get_all_areas", "description": "Get all areas", "args": {}},
#     {"name": "get_areas_by_plant", "description": "Get areas by plant ID", "args": {"plant_id": "int"}},
    
#     # Maintenance tools
#     {"name": "get_all_maintenance_types", "description": "Get all maintenance types", "args": {}},
#     {"name": "get_notes_by_task", "description": "Get notes for a task", "args": {"task_id": "int"}},
    
#     # Statistics tools
#     {"name": "get_task_statistics", "description": "Get overall task statistics", "args": {}},
#     {"name": "get_maintenance_type_breakdown", "description": "Get task count by maintenance type", "args": {}},
#     {"name": "get_user_task_workload", "description": "Get task workload by user", "args": {}},
# ]

# TOOLS_IMPL: Dict[str, Callable[..., Any]] = {
#     # User tools
#     "get_active_users_count": lambda: {"count": get_active_users_count()},
#     "get_inactive_users_count": lambda: {"count": get_inactive_users_count()},
#     "get_users_by_role": lambda: {"rows": get_users_by_role()},
#     "list_all_users": lambda: {"rows": list_all_users()},
#     "list_active_users": lambda: {"rows": list_active_users()},
#     "list_inactive_users": lambda: {"rows": list_inactive_users()},
#     "search_users_by_name": lambda term: {"rows": search_users_by_name(term)},
    
#     # Task/Report tools
#     "get_all_reports": lambda: {"rows": get_all_reports()},
#     "get_tasks_by_status": lambda status: {"rows": get_tasks_by_status(status)},
#     "get_tasks_by_priority": lambda priority: {"rows": get_tasks_by_priority(priority)},
#     "get_tasks_by_date_range": lambda from_date, to_date: {"rows": get_tasks_by_date_range(from_date, to_date)},
#     "get_reports_for_lines": lambda line_ids: {"rows": get_reports_for_lines(line_ids)},
#     "get_report_filter_data": lambda **kwargs: {"rows": get_report_filter_data(**kwargs)},
    
#     # Machine tools
#     "get_all_machines": lambda: {"rows": get_all_machines()},
#     "get_machines_by_plant": lambda plant_id: {"rows": get_machines_by_plant(plant_id)},
#     "get_machines_by_line": lambda line_id: {"rows": get_machines_by_line(line_id)},
#     "search_machines_by_name": lambda term: {"rows": search_machines_by_name(term)},
    
#     # Line tools
#     "get_all_lines": lambda: {"rows": get_all_lines()},
#     "get_lines_by_area": lambda area_id: {"rows": get_lines_by_area(area_id)},
    
#     # Plant tools
#     "get_all_plants": lambda: {"rows": get_all_plants()},
#     "get_plant_by_id": lambda plant_id: {"row": get_plant_by_id(plant_id)},
    
#     # Area tools
#     "get_all_areas": lambda: {"rows": get_all_areas()},
#     "get_areas_by_plant": lambda plant_id: {"rows": get_areas_by_plant(plant_id)},
    
#     # Maintenance tools
#     "get_all_maintenance_types": lambda: {"rows": get_all_maintenance_types()},
#     "get_notes_by_task": lambda task_id: {"rows": get_notes_by_task(task_id)},
    
#     # Statistics tools
#     "get_task_statistics": lambda: {"data": get_task_statistics()},
#     "get_maintenance_type_breakdown": lambda: {"rows": get_maintenance_type_breakdown()},
#     "get_user_task_workload": lambda: {"rows": get_user_task_workload()},
# }


# class UsersAgent:
#     def __init__(self, model_path: str | None = None):
#         model_path = model_path or os.getenv('AI_MODEL_PATH', '/models/Phi-3-mini-4k-instruct-q4.gguf')
#         self.llm = Llama(model_path=model_path, n_ctx=2048, n_threads=int(os.getenv('N_THREADS', '4')))

#     def _is_conversational_query(self, question: str) -> bool:
#         """Check if the query is conversational/casual rather than a data query"""
#         q_lower = question.lower().strip()
        
#         # Greetings
#         greetings = ['hi', 'hello', 'hey', 'greetings', 'good morning', 'good afternoon', 
#                     'good evening', 'good night', 'hola', 'namaste']
        
#         # Small talk / casual questions
#         casual = [
#             'how are you', 'how do you do', 'how is it going', 'whats up', 'what\'s up',
#             'how have you been', 'how r u', 'sup', 'wassup',
#             'what is your name', 'who are you', 'tell me about yourself',
#             'what can you do', 'what do you do', 'help me', 'can you help',
#             'what are your capabilities', 'what features', 'what functions',
#             'thank you', 'thanks', 'thank u', 'ty', 'thx',
#             'bye', 'goodbye', 'see you', 'see ya', 'later', 'take care',
#             'nice to meet you', 'pleasure to meet you',
#             'i need help', 'i need assistance', 'assist me',
#             'what are you', 'tell me more', 'how do i', 'how can i',
#             'where am i', 'where i am', 'where are we', 'what is this place'
#         ]
        
#         # Check if it's a greeting (exact match or starts with)
#         for greeting in greetings:
#             if q_lower == greeting or q_lower.startswith(greeting + ' ') or q_lower.startswith(greeting + '?'):
#                 return True
        
#         # Check if it's casual talk
#         for phrase in casual:
#             if phrase in q_lower:
#                 return True
        
#         # Check if it's just punctuation or very short (less than 3 chars)
#         clean_q = q_lower.replace('?', '').replace('!', '').replace('.', '').strip()
#         if len(clean_q) <= 3:
#             return True
        
#         return False

#     def _is_database_question(self, question: str) -> bool:
#         """Check if the question is asking for database information"""
#         q_lower = question.lower().strip()
        
#         # Database-related keywords
#         db_keywords = [
#             # Counting/Listing
#             'how many', 'count', 'list', 'show', 'get', 'display', 'fetch',
#             'all', 'total', 'number of',
            
#             # Entities
#             'user', 'users', 'task', 'tasks', 'report', 'reports',
#             'machine', 'machines', 'line', 'lines', 'plant', 'plants',
#             'area', 'areas', 'maintenance', 'note', 'notes',
            
#             # Status/Filters
#             'active', 'inactive', 'pending', 'completed', 'in progress', 'on hold',
#             'priority', 'high', 'medium', 'low',
            
#             # Time/Dates
#             'between', 'from', 'to', 'period', 'date', 'range',
            
#             # Actions
#             'search', 'find', 'filter', 'by', 'for', 'in'
#         ]
        
#         # Check if question contains database keywords
#         for keyword in db_keywords:
#             if keyword in q_lower:
#                 return True
        
#         return False

#     def _parse_date(self, value: str) -> str | None:
#         """Parse various common date formats and return ISO 'YYYY-MM-DD'."""
#         from datetime import datetime
#         if not value:
#             return None
#         value = value.strip()
#         for fmt in ('%Y-%m-%d', '%d-%m-%Y', '%d/%m/%Y', '%m-%d-%Y', '%d.%m.%Y'):
#             try:
#                 return datetime.strptime(value, fmt).date().isoformat()
#             except Exception:
#                 continue
#         return None

#     def _normalize_date_range_args(self, args: Dict[str, Any]) -> Dict[str, Any]:
#         """Normalize from/to dates in args to ISO format and correct ordering."""
#         from_date = args.get('from_date')
#         to_date = args.get('to_date')
#         iso_from = self._parse_date(from_date) if isinstance(from_date, str) else None
#         iso_to = self._parse_date(to_date) if isinstance(to_date, str) else None
#         if iso_from:
#             args['from_date'] = iso_from
#         if iso_to:
#             args['to_date'] = iso_to
#         # swap if from > to
#         try:
#             if iso_from and iso_to and iso_from > iso_to:
#                 args['from_date'], args['to_date'] = iso_to, iso_from
#         except Exception:
#             pass
#         return args

#     def _build_prompt(self, question: str) -> str:
#         tools_lines = []
#         for t in TOOLS_SPEC:
#             tools_lines.append(f"- name: {t['name']} | {t['description']} | args: {t['args']}")
#         tools_text = "\n".join(tools_lines)
#         return (
#             f"System:\n{SYSTEM_PROMPT}\n\n"
#             f"Tools:\n{tools_text}\n\n"
#             f"User Question: {question}\n\n"
#             f"Assistant: Return ONLY JSON like {{\"tool\": \"name\", \"args\": {{...}}}}\n"
#         )

#     def _call_llm(self, prompt: str) -> str:
#         out = self.llm(prompt=prompt, max_tokens=512, stop=["\n\n"], temperature=0.1)
#         return out["choices"][0]["text"].strip()

#     def route(self, question: str) -> Dict[str, Any]:
#         # First, check if this is a conversational query
#         if self._is_conversational_query(question):
#             return {
#                 "tool": "no_relevant_data",
#                 "args": {},
#                 "result": {"message": "no_relevant_data"}
#             }

#         # Check if this is a database question
#         if not self._is_database_question(question):
#             return {
#                 "tool": "no_relevant_data",
#                 "args": {},
#                 "result": {"message": "I can only answer questions about the industrial management database."}
#             }

#         # Try LLM tool selection first
#         prompt = self._build_prompt(question)
#         raw = self._call_llm(prompt)
#         tool = None
#         args = {}
        
#         try:
#             import json
#             call = json.loads(raw)
#             tool = call.get('tool')
#             args = call.get('args', {}) or {}
#         except Exception:
#             pass

#         # Fallback to intent parser if LLM fails
#         if not tool or tool not in TOOLS_IMPL:
#             intent_result = parse_intent_advanced(question)
#             if intent_result.get('tool'):
#                 tool = intent_result['tool']
#                 args = intent_result.get('args', {})

#         # CRITICAL FIX: If still no valid tool, return "no data found" instead of defaulting to reports
#         if not tool or tool not in TOOLS_IMPL:
#             return {
#                 "tool": "no_relevant_data",
#                 "args": {},
#                 "result": {"message": "I couldn't understand your question."}
#             }

#         # Execute the tool
#         try:
#             # Normalize arguments for known tools
#             if tool == 'get_tasks_by_date_range' and isinstance(args, dict):
#                 args = self._normalize_date_range_args(args)
#             result = TOOLS_IMPL[tool](**args)
#             return {"tool": tool, "args": args, "result": result}
#         except TypeError as e:
#             # Retry with no args if args mismatch
#             try:
#                 result = TOOLS_IMPL[tool]()
#                 return {"tool": tool, "args": {}, "result": result}
#             except:
#                 # If execution fails, return error instead of fallback
#                 return {
#                     "tool": "no_relevant_data",
#                     "args": {},
#                     "result": {"message": f"Failed to execute query. Please rephrase your question."}
#                 }














# import os
# from typing import Any, Dict, List, Callable
# from llama_cpp import Llama

# from queries import (
#     get_active_users_count,
#     get_inactive_users_count,
#     get_users_by_role,
#     search_users_by_name,
#     list_all_users,
#     list_active_users,
#     list_inactive_users,
# )

# from queries import (
#     get_all_reports,
#     get_tasks_by_status,
#     get_tasks_by_priority,
#     get_tasks_by_date_range,
#     get_reports_for_lines,
#     get_report_filter_data,
#     get_all_machines,
#     get_machines_by_plant,
#     get_machines_by_line,
#     search_machines_by_name,
#     get_all_lines,
#     get_lines_by_area,
#     get_all_plants,
#     get_plant_by_id,
#     get_all_areas,
#     get_areas_by_plant,
#     get_all_maintenance_types,
#     get_notes_by_task,
#     get_task_statistics,
#     get_maintenance_type_breakdown,
#     get_user_task_workload,
# )

# from intents import parse_intent_advanced, Intent


# SYSTEM_PROMPT = (
#     "You are an AI assistant for an industrial management system. "
#     "You have access to multiple database tables: users_mst, task_board, model_master, "
#     "line_mst, plant_mst, area_mst, maintanence_type_mst, and task_notes. "
#     "For database questions, select and call exactly one tool with precise arguments. "
#     "Task status values: 0=pending, 1=in_progress, 2=on_hold, 3=completed. "
#     "Be concise and helpful."
# )

# TOOLS_SPEC = [
#     # User tools
#     {"name": "get_active_users_count", "description": "Count of active users", "args": {}},
#     {"name": "get_inactive_users_count", "description": "Count of inactive users", "args": {}},
#     {"name": "get_users_by_role", "description": "User count grouped by role", "args": {}},
#     {"name": "list_all_users", "description": "List all users", "args": {}},
#     {"name": "list_active_users", "description": "List active users", "args": {}},
#     {"name": "list_inactive_users", "description": "List inactive users", "args": {}},
#     {"name": "search_users_by_name", "description": "Search users by name", "args": {"term": "str"}},
    
#     # Task/Report tools
#     {"name": "get_all_reports", "description": "Get all task reports with details", "args": {}},
#     {"name": "get_tasks_by_status", "description": "Get tasks by status (0=pending, 1=in_progress/inprogress/ongoing, 2=on_hold, 3=completed/done/finished)", "args": {"status": "int"}},
#     {"name": "get_tasks_by_priority", "description": "Get tasks by priority (High, medium, Low)", "args": {"priority": "str"}},
#     {"name": "get_tasks_by_date_range", "description": "Get tasks within date range", "args": {"from_date": "str", "to_date": "str"}},
#     {"name": "get_reports_for_lines", "description": "Get reports for specific lines", "args": {"line_ids": "list[int]"}},
#     {"name": "get_report_filter_data", "description": "Get filtered reports", "args": {"status": "list", "reason": "list", "plants": "list", "areas": "list", "lines": "list", "users": "list", "machines": "list", "from_date": "str", "to_date": "str"}},
    
#     # Machine tools
#     {"name": "get_all_machines", "description": "Get all machines", "args": {}},
#     {"name": "get_machines_by_plant", "description": "Get machines by plant ID", "args": {"plant_id": "int"}},
#     {"name": "get_machines_by_line", "description": "Get machines by line ID", "args": {"line_id": "int"}},
#     {"name": "search_machines_by_name", "description": "Search machines by name", "args": {"term": "str"}},
    
#     # Line tools
#     {"name": "get_all_lines", "description": "Get all lines", "args": {}},
#     {"name": "get_lines_by_area", "description": "Get lines by area ID", "args": {"area_id": "int"}},
    
#     # Plant tools
#     {"name": "get_all_plants", "description": "Get all plants", "args": {}},
#     {"name": "get_plant_by_id", "description": "Get plant details by ID", "args": {"plant_id": "int"}},
    
#     # Area tools
#     {"name": "get_all_areas", "description": "Get all areas", "args": {}},
#     {"name": "get_areas_by_plant", "description": "Get areas by plant ID", "args": {"plant_id": "int"}},
    
#     # Maintenance tools
#     {"name": "get_all_maintenance_types", "description": "Get all maintenance types", "args": {}},
#     {"name": "get_notes_by_task", "description": "Get notes for a task", "args": {"task_id": "int"}},
    
#     # Statistics tools
#     {"name": "get_task_statistics", "description": "Get overall task statistics", "args": {}},
#     {"name": "get_maintenance_type_breakdown", "description": "Get task count by maintenance type", "args": {}},
#     {"name": "get_user_task_workload", "description": "Get task workload by user", "args": {}},
# ]

# TOOLS_IMPL: Dict[str, Callable[..., Any]] = {
#     # User tools
#     "get_active_users_count": lambda: {"count": get_active_users_count()},
#     "get_inactive_users_count": lambda: {"count": get_inactive_users_count()},
#     "get_users_by_role": lambda: {"rows": get_users_by_role()},
#     "list_all_users": lambda: {"rows": list_all_users()},
#     "list_active_users": lambda: {"rows": list_active_users()},
#     "list_inactive_users": lambda: {"rows": list_inactive_users()},
#     "search_users_by_name": lambda term: {"rows": search_users_by_name(term)},
    
#     # Task/Report tools
#     "get_all_reports": lambda: {"rows": get_all_reports()},
#     "get_tasks_by_status": lambda status: {"rows": get_tasks_by_status(status)},
#     "get_tasks_by_priority": lambda priority: {"rows": get_tasks_by_priority(priority)},
#     "get_tasks_by_date_range": lambda from_date, to_date: {"rows": get_tasks_by_date_range(from_date, to_date)},
#     "get_reports_for_lines": lambda line_ids: {"rows": get_reports_for_lines(line_ids)},
#     "get_report_filter_data": lambda **kwargs: {"rows": get_report_filter_data(**kwargs)},
    
#     # Machine tools
#     "get_all_machines": lambda: {"rows": get_all_machines()},
#     "get_machines_by_plant": lambda plant_id: {"rows": get_machines_by_plant(plant_id)},
#     "get_machines_by_line": lambda line_id: {"rows": get_machines_by_line(line_id)},
#     "search_machines_by_name": lambda term: {"rows": search_machines_by_name(term)},
    
#     # Line tools
#     "get_all_lines": lambda: {"rows": get_all_lines()},
#     "get_lines_by_area": lambda area_id: {"rows": get_lines_by_area(area_id)},
    
#     # Plant tools
#     "get_all_plants": lambda: {"rows": get_all_plants()},
#     "get_plant_by_id": lambda plant_id: {"row": get_plant_by_id(plant_id)},
    
#     # Area tools
#     "get_all_areas": lambda: {"rows": get_all_areas()},
#     "get_areas_by_plant": lambda plant_id: {"rows": get_areas_by_plant(plant_id)},
    
#     # Maintenance tools
#     "get_all_maintenance_types": lambda: {"rows": get_all_maintenance_types()},
#     "get_notes_by_task": lambda task_id: {"rows": get_notes_by_task(task_id)},
    
#     # Statistics tools
#     "get_task_statistics": lambda: {"data": get_task_statistics()},
#     "get_maintenance_type_breakdown": lambda: {"rows": get_maintenance_type_breakdown()},
#     "get_user_task_workload": lambda: {"rows": get_user_task_workload()},
# }


# class UsersAgent:
#     def __init__(self, model_path: str | None = None):
#         model_path = model_path or os.getenv('AI_MODEL_PATH', '/models/Phi-3-mini-4k-instruct-q4.gguf')
#         self.llm = Llama(model_path=model_path, n_ctx=2048, n_threads=int(os.getenv('N_THREADS', '4')))

#     def _is_conversational_query(self, question: str) -> bool:
#         """Check if the query is conversational/casual rather than a data query"""
#         q_lower = question.lower().strip()
        
#         # Greetings
#         greetings = ['hi', 'hello', 'hey', 'greetings', 'good morning', 'good afternoon', 
#                     'good evening', 'good night', 'hola', 'namaste']
        
#         # Small talk / casual questions
#         casual = [
#             'how are you', 'how do you do', 'how is it going', 'whats up', 'what\'s up',
#             'how have you been', 'how r u', 'sup', 'wassup',
#             'what is your name', 'who are you', 'tell me about yourself',
#             'what can you do', 'what do you do', 'help me', 'can you help',
#             'what are your capabilities', 'what features', 'what functions',
#             'thank you', 'thanks', 'thank u', 'ty', 'thx',
#             'bye', 'goodbye', 'see you', 'see ya', 'later', 'take care',
#             'nice to meet you', 'pleasure to meet you',
#             'i need help', 'i need assistance', 'assist me',
#             'what are you', 'tell me more', 'how do i', 'how can i'
#         ]
        
#         # Check if it's a greeting (exact match or starts with)
#         for greeting in greetings:
#             if q_lower == greeting or q_lower.startswith(greeting + ' ') or q_lower.startswith(greeting + '?'):
#                 return True
        
#         # Check if it's casual talk
#         for phrase in casual:
#             if phrase in q_lower:
#                 return True
        
#         # Check if it's just punctuation or very short (less than 3 chars)
#         clean_q = q_lower.replace('?', '').replace('!', '').replace('.', '').strip()
#         if len(clean_q) <= 3:
#             return True
        
#         return False

#     def _parse_date(self, value: str) -> str | None:
#         """Parse various common date formats and return ISO 'YYYY-MM-DD'."""
#         from datetime import datetime
#         if not value:
#             return None
#         value = value.strip()
#         for fmt in ('%Y-%m-%d', '%d-%m-%Y', '%d/%m/%Y', '%m-%d-%Y', '%d.%m.%Y'):
#             try:
#                 return datetime.strptime(value, fmt).date().isoformat()
#             except Exception:
#                 continue
#         return None

#     def _normalize_date_range_args(self, args: Dict[str, Any]) -> Dict[str, Any]:
#         """Normalize from/to dates in args to ISO format and correct ordering."""
#         from_date = args.get('from_date')
#         to_date = args.get('to_date')
#         iso_from = self._parse_date(from_date) if isinstance(from_date, str) else None
#         iso_to = self._parse_date(to_date) if isinstance(to_date, str) else None
#         if iso_from:
#             args['from_date'] = iso_from
#         if iso_to:
#             args['to_date'] = iso_to
#         # swap if from > to
#         try:
#             if iso_from and iso_to and iso_from > iso_to:
#                 args['from_date'], args['to_date'] = iso_to, iso_from
#         except Exception:
#             pass
#         return args

#     def _build_prompt(self, question: str) -> str:
#         tools_lines = []
#         for t in TOOLS_SPEC:
#             tools_lines.append(f"- name: {t['name']} | {t['description']} | args: {t['args']}")
#         tools_text = "\n".join(tools_lines)
#         return (
#             f"System:\n{SYSTEM_PROMPT}\n\n"
#             f"Tools:\n{tools_text}\n\n"
#             f"User Question: {question}\n\n"
#             f"Assistant: Return ONLY JSON like {{\"tool\": \"name\", \"args\": {{...}}}}\n"
#         )

#     def _call_llm(self, prompt: str) -> str:
#         out = self.llm(prompt=prompt, max_tokens=512, stop=["\n\n"], temperature=0.1)
#         return out["choices"][0]["text"].strip()

#     def route(self, question: str) -> Dict[str, Any]:
#         # First, check if this is a conversational query
#         if self._is_conversational_query(question):
#             return {
#                 "tool": "no_relevant_data",
#                 "args": {},
#                 "result": {"message": "No relevant data found"}
#             }

#         # If not conversational, proceed with tool selection
#         # PRIORITIZE LLM tool selection, fallback to intent
#         prompt = self._build_prompt(question)
#         raw = self._call_llm(prompt)
#         try:
#             import json
#             call = json.loads(raw)
#             tool = call.get('tool')
#             args = call.get('args', {}) or {}
#         except Exception:
#             tool, args = None, None

#         if not tool or tool not in TOOLS_IMPL:
#             intent_result = parse_intent_advanced(question)
#             if intent_result.get('tool'):
#                 tool = intent_result['tool']
#                 args = intent_result.get('args', {})

#         # Final fallback if no tool selected
#         if not tool or tool not in TOOLS_IMPL:
#             tool = 'get_all_reports'
#             args = {}

#         try:
#             # Normalize arguments for known tools
#             if tool == 'get_tasks_by_date_range' and isinstance(args, dict):
#                 args = self._normalize_date_range_args(args)
#             result = TOOLS_IMPL[tool](**args)
#             return {"tool": tool, "args": args, "result": result}
#         except TypeError as e:
#             # Retry with no args if args mismatch
#             try:
#                 result = TOOLS_IMPL[tool]()
#                 return {"tool": tool, "args": {}, "result": result}
#             except:
#                 # Final fallback
#                 result = TOOLS_IMPL['get_all_reports']()
#                 return {"tool": "get_all_reports", "args": {}, "result": result}





