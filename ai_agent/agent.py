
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
    "For greetings or casual conversation, respond naturally without using tools. "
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
        model_path = model_path or os.getenv('AI_MODEL_PATH', 'model/Phi-3-mini-4k-instruct-q4.gguf')
        self.llm = Llama(model_path=model_path, n_ctx=2048, n_threads=int(os.getenv('N_THREADS', '4')))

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
        # Check for conversational questions first
        q_lower = question.lower().strip()
        
        conversational_responses = {
            'hi': 'Hello! I am an AI assistant for the industrial management system. I can help you with queries about users, tasks, machines, plants, lines, areas, and reports.',
            'hello': 'Hello! I am an AI assistant for the industrial management system. I can help you with queries about users, tasks, machines, plants, lines, areas, and reports.',
            'how are you': 'I am doing well, thank you! I am ready to help you with data queries.',
            'how are you?': 'I am doing well, thank you! I am ready to help you with data queries.',
            'what can you do': 'I can help you query data from multiple tables: users, tasks, machines, plants, lines, areas, maintenance types, and generate various reports. Ask me anything!',
            'what can you do?': 'I can help you query data from multiple tables: users, tasks, machines, plants, lines, areas, maintenance types, and generate various reports. Ask me anything!',
        }
        
        for key, response in conversational_responses.items():
            if key in q_lower or q_lower.startswith(key):
                return {"tool": "conversational", "args": {}, "result": {"response": response}}

        # PRIORITIZE LLM tool selection, fallback to intent
        prompt = self._build_prompt(question)
        raw = self._call_llm(prompt)
        try:
            import json
            call = json.loads(raw)
            tool = call.get('tool')
            args = call.get('args', {}) or {}
        except Exception:
            tool, args = None, None

        if not tool or tool not in TOOLS_IMPL:
            intent_result = parse_intent_advanced(question)
            if intent_result.get('tool'):
                tool = intent_result['tool']
                args = intent_result.get('args', {})

        # Final fallback if no tool selected
        if not tool or tool not in TOOLS_IMPL:
            tool = 'get_all_reports'
            args = {}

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
                # Final fallback
                result = TOOLS_IMPL['get_all_reports']()
                return {"tool": "get_all_reports", "args": {}, "result": result}


