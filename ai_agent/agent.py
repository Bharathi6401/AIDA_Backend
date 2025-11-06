# agent.py - Enhanced AI Agent with Dynamic Query Capabilities

import os
import re
from typing import Any, Dict, List, Callable
from llama_cpp import Llama
from datetime import datetime

from queries import (
    # User queries
    get_active_users_count, get_inactive_users_count, get_users_by_role,
    search_users_by_name, list_all_users, list_active_users, list_inactive_users,
    
    # Task/Report queries
    get_all_reports, get_tasks_by_status, get_tasks_by_priority,
    get_tasks_by_date_range, get_reports_for_lines, get_report_filter_data,
    
    # Machine queries
    get_all_machines, get_machines_by_plant, get_machines_by_line,
    search_machines_by_name,
    
    # Line queries
    get_all_lines, get_lines_by_area,
    
    # Plant queries
    get_all_plants, get_plant_by_id,
    
    # Area queries
    get_all_areas, get_areas_by_plant,
    
    # Maintenance queries
    get_all_maintenance_types, get_notes_by_task,
    
    # Statistics queries
    get_task_statistics, get_maintenance_type_breakdown, get_user_task_workload,
    
    # NEW: Asset reading queries
    get_all_asset_readings, get_asset_readings_by_parameter,
    get_asset_readings_by_date_range, get_asset_reading_statistics,
    get_asset_reading_anomalies, get_latest_readings_by_parameter,
    get_asset_readings_by_device_parameter, get_asset_reading_aggregates,
    # helper/aggregates for plants and sensors
    get_readings_last_24_hours, get_asset_count_by_plant, get_latest_readings_by_plant,
    get_avg_reading_per_plant, get_top_plants_by_energy, get_count_readings_per_parameter,
    get_readings_below_zero, get_total_readings_today, get_parameter_readings_by_plant,
    get_readings_by_plant,
    # Machine->Device->Parameter->Reading helpers
    get_all_readings_full, get_readings_between_dates, get_high_temperature_readings,
    get_readings_count_per_machine, get_most_recent_value_per_parameter_per_device, get_avg_reading_per_parameter,
    
    # NEW: Plant advanced queries
    get_plants_by_location, get_plants_by_state, get_plant_statistics,
    search_plants_by_name, get_plants_created_recently,
    # convenience helpers added
    get_all_parameters, get_all_devices, get_available_machines_count, get_list_available_machines,
    get_available_machines_summary, get_all_parameters_summary, get_all_devices_summary
)
from queries import (
    get_devices_by_status, get_devices_by_status_summary, get_devices_status_counts, get_device_status
)

from intents import parse_intent_advanced, Intent


SYSTEM_PROMPT = (
    "You are an AI assistant for an industrial management system. "
    "You have access to multiple database tables: users_mst, task_board, model_master, "
    "line_mst, plant_mst, area_mst, maintanence_type_mst, task_notes, asset_reading. "
    "For database questions, select and call exactly one tool with precise arguments. "
    "Task status values: 0=pending, 1=in_progress, 2=on_hold, 3=completed. "
    "Priority values: High, Medium, Low. "
    "Be concise and helpful. Always try to understand user intent even with informal queries."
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
    {"name": "get_tasks_by_status", "description": "Get tasks by status (0=pending, 1=in_progress, 2=on_hold, 3=completed)", "args": {"status": "int"}},
    {"name": "get_tasks_by_priority", "description": "Get tasks by priority (High, Medium, Low)", "args": {"priority": "str"}},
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
    {"name": "get_plants_by_location", "description": "Get plants by location/city", "args": {"location": "str"}},
    {"name": "get_plants_by_state", "description": "Get plants by state ID", "args": {"state_id": "int"}},
    {"name": "get_plant_statistics", "description": "Get plant statistics", "args": {}},
    {"name": "search_plants_by_name", "description": "Search plants by name", "args": {"term": "str"}},
    {"name": "get_plants_created_recently", "description": "Get recently created plants", "args": {"days": "int"}},
    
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
    
    # NEW: Asset Reading tools
    {"name": "get_all_asset_readings", "description": "Get all asset readings", "args": {}},
    {"name": "get_asset_readings_by_parameter", "description": "Get readings by parameter ID", "args": {"parameter_id": "int"}},
    {"name": "get_asset_readings_by_device_parameter", "description": "Get readings by device parameter ID", "args": {"device_parameter_id": "int"}},
    {"name": "get_asset_readings_by_date_range", "description": "Get readings within date range", "args": {"from_date": "str", "to_date": "str"}},
    {"name": "get_asset_reading_statistics", "description": "Get reading statistics (avg, max, min)", "args": {}},
    {"name": "get_asset_reading_anomalies", "description": "Get anomaly readings (values above threshold)", "args": {"threshold_percent": "float"}},
    {"name": "get_latest_readings_by_parameter", "description": "Get latest reading for each parameter", "args": {}},
    {"name": "get_asset_reading_aggregates", "description": "Get aggregated readings by time period", "args": {"period": "str"}},
    {"name": "get_readings_last_24_hours", "description": "Get readings from the last 24 hours", "args": {}},
    {"name": "get_asset_count_by_plant", "description": "Get number of assets per plant", "args": {}},
    {"name": "get_latest_readings_by_plant", "description": "Get latest readings with plant mapping", "args": {"limit": "int"}},
    {"name": "get_avg_reading_per_plant", "description": "Get average reading per plant", "args": {}},
    {"name": "get_top_plants_by_energy", "description": "Get top plants by average energy reading", "args": {"limit": "int"}},
    {"name": "get_count_readings_per_parameter", "description": "Get count of readings per parameter", "args": {}},
    {"name": "get_readings_below_zero", "description": "Get readings with value < 0", "args": {}},
    {"name": "get_total_readings_today", "description": "Get total readings recorded today", "args": {}},
    {"name": "get_parameter_readings_by_plant", "description": "Get readings for a specific parameter grouped by plant", "args": {"parameter_id": "int"}},
    {"name": "get_readings_by_plant", "description": "Get readings for a plant by name", "args": {"plant_name": "str"}},
    {"name": "get_all_readings_full", "description": "Get all readings with machine/device/parameter metadata", "args": {"limit": "int"}},
    {"name": "get_readings_between_dates", "description": "Get readings between two dates (from_date,to_date)", "args": {"from_date": "str", "to_date": "str", "limit": "int"}},
    {"name": "get_high_temperature_readings", "description": "Get readings likely representing high temperature (threshold)", "args": {"threshold": "float", "limit": "int"}},
    {"name": "get_readings_count_per_machine", "description": "Get count of readings grouped by machine", "args": {"limit": "int"}},
    {"name": "get_most_recent_value_per_parameter_per_device", "description": "Get most recent value for each parameter per device", "args": {"limit": "int"}},
    {"name": "get_avg_reading_per_parameter", "description": "Get average reading grouped by machine/device/parameter", "args": {"limit": "int"}},
    # Convenience / user-friendly tools
    {"name": "get_available_machines_count", "description": "Count of machines currently available/active", "args": {}},
    {"name": "get_list_available_machines", "description": "List of available machines", "args": {}},
    {"name": "get_all_parameters", "description": "List available parameters (asset_parameter)", "args": {}},
    {"name": "get_all_devices", "description": "List available devices (device_mst)", "args": {}},
    {"name": "get_available_machines_summary", "description": "Return count and list (sample) of available machines", "args": {"limit": "int"}},
    {"name": "get_all_parameters_summary", "description": "Return count and sample list of parameters (with latest reading)", "args": {"limit": "int"}},
    {"name": "get_all_devices_summary", "description": "Return count and sample list of devices", "args": {"limit": "int"}},
    {"name": "get_devices_by_status_summary", "description": "Return count and sample list of devices for a given status (name)", "args": {"status_name": "str", "limit": "int"}},
    {"name": "get_devices_status_counts", "description": "Get device counts grouped by status", "args": {}},
    {"name": "get_device_status", "description": "Get status/details for a specific device by id or name/tag", "args": {"device_identifier": "str"}},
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
    "get_plants_by_location": lambda location: {"rows": get_plants_by_location(location)},
    "get_plants_by_state": lambda state_id: {"rows": get_plants_by_state(state_id)},
    "get_plant_statistics": lambda: {"data": get_plant_statistics()},
    "search_plants_by_name": lambda term: {"rows": search_plants_by_name(term)},
    "get_plants_created_recently": lambda days=30: {"rows": get_plants_created_recently(days)},
    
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
    
    # NEW: Asset Reading tools
    "get_all_asset_readings": lambda: {"rows": get_all_asset_readings()},
    "get_asset_readings_by_parameter": lambda parameter_id: {"rows": get_asset_readings_by_parameter(parameter_id)},
    "get_asset_readings_by_device_parameter": lambda device_parameter_id: {"rows": get_asset_readings_by_device_parameter(device_parameter_id)},
    "get_asset_readings_by_date_range": lambda from_date, to_date: {"rows": get_asset_readings_by_date_range(from_date, to_date)},
    "get_asset_reading_statistics": lambda: {"data": get_asset_reading_statistics()},
    "get_asset_reading_anomalies": lambda threshold_percent=20.0: {"rows": get_asset_reading_anomalies(threshold_percent)},
    "get_latest_readings_by_parameter": lambda: {"rows": get_latest_readings_by_parameter()},
    "get_asset_reading_aggregates": lambda period='day': {"rows": get_asset_reading_aggregates(period)},
    # New helper implementations
    "get_readings_last_24_hours": lambda: {"rows": get_readings_last_24_hours()},
    "get_asset_count_by_plant": lambda: {"rows": get_asset_count_by_plant()},
    "get_latest_readings_by_plant": lambda limit=100: {"rows": get_latest_readings_by_plant(limit)},
    "get_avg_reading_per_plant": lambda: {"rows": get_avg_reading_per_plant()},
    "get_top_plants_by_energy": lambda limit=5: {"rows": get_top_plants_by_energy(limit)},
    "get_count_readings_per_parameter": lambda: {"rows": get_count_readings_per_parameter()},
    "get_readings_below_zero": lambda: {"rows": get_readings_below_zero()},
    "get_all_readings_full": lambda limit=1000: {"rows": get_all_readings_full(limit)},
    "get_readings_between_dates": lambda from_date, to_date, limit=500: {"rows": get_readings_between_dates(from_date, to_date, limit)},
    "get_high_temperature_readings": lambda threshold=80.0, limit=500: {"rows": get_high_temperature_readings(threshold, limit)},
    "get_readings_count_per_machine": lambda limit=1000: {"rows": get_readings_count_per_machine(limit)},
    "get_most_recent_value_per_parameter_per_device": lambda limit=1000: {"rows": get_most_recent_value_per_parameter_per_device(limit)},
    "get_avg_reading_per_parameter": lambda limit=1000: {"rows": get_avg_reading_per_parameter(limit)},
    "get_total_readings_today": lambda: {"data": get_total_readings_today()},
    "get_parameter_readings_by_plant": lambda parameter_id: {"rows": get_parameter_readings_by_plant(parameter_id)},
    "get_readings_by_plant": lambda plant_name: {"rows": get_readings_by_plant(plant_name)},
    # Convenience / user-friendly tools
    "get_available_machines_count": lambda: {"count": get_available_machines_count()},
    "get_list_available_machines": lambda: {"rows": get_list_available_machines()},
    "get_all_parameters": lambda: {"rows": get_all_parameters()},
    "get_all_devices": lambda: {"rows": get_all_devices()},
    "get_available_machines_summary": lambda limit=100: {"data": get_available_machines_summary(limit)},
    "get_all_parameters_summary": lambda limit=100: {"data": get_all_parameters_summary(limit)},
    "get_all_devices_summary": lambda limit=100: {"data": get_all_devices_summary(limit)},
    "get_devices_by_status_summary": lambda status_name, limit=100: {"data": get_devices_by_status_summary(status_name, limit)},
    "get_devices_status_counts": lambda: {"rows": get_devices_status_counts()},
    "get_device_status": lambda device_identifier: {"row": get_device_status(device_identifier)},
}


class UsersAgent:
    def __init__(self, model_path: str | None = None):
        model_path = model_path or os.getenv('AI_MODEL_PATH', '/models/Phi-3-mini-4k-instruct-q4.gguf')
        self.llm = Llama(model_path=model_path, n_ctx=2048, n_threads=int(os.getenv('N_THREADS', '4')))

    def _is_conversational_query(self, question: str) -> bool:
        """Check if the query is conversational/casual"""
        q_lower = question.lower().strip()
        
        greetings = ['hi', 'hello', 'hey', 'greetings', 'good morning', 'good afternoon', 
                    'good evening', 'good night', 'hola', 'namaste']
        
        casual = [
            'how are you', 'how do you do', 'how is it going', 'whats up', 'what\'s up',
            'how have you been', 'how r u', 'sup', 'wassup',
            'what is your name', 'who are you', 'tell me about yourself',
            'what can you do', 'what do you do', 'help me', 'can you help',
            'what are your capabilities', 'what features', 'what functions',
            'thank you', 'thanks', 'thank u', 'ty', 'thx',
            'bye', 'goodbye', 'see you', 'see ya', 'later', 'take care',
        ]
        
        for greeting in greetings:
            if q_lower == greeting or q_lower.startswith(greeting + ' ') or q_lower.startswith(greeting + '?'):
                return True
        
        for phrase in casual:
            if phrase in q_lower:
                return True
        
        clean_q = q_lower.replace('?', '').replace('!', '').replace('.', '').strip()
        if len(clean_q) <= 3:
            return True
        
        return False

    def _is_database_question(self, question: str) -> bool:
        """Check if question is asking for database information"""
        q_lower = question.lower().strip()
        
        db_keywords = [
            'how many', 'count', 'list', 'show', 'get', 'display', 'fetch',
            'all', 'total', 'number of', 'give me', 'which', 'what are',
            'user', 'users', 'task', 'tasks', 'report', 'reports',
            'machine', 'machines', 'line', 'lines', 'plant', 'plants',
            'area', 'areas', 'maintenance', 'note', 'notes', 'work',
            'reading', 'readings', 'sensor', 'parameter', 'device',
            'active', 'inactive', 'pending', 'completed', 'in progress', 'on hold',
            'priority', 'high', 'medium', 'low', 'urgent', 'critical',
            'between', 'from', 'to', 'period', 'date', 'range',
            'search', 'find', 'filter', 'by', 'for', 'in',
            'statistics', 'stats', 'summary', 'overview', 'breakdown',
            'average', 'maximum', 'minimum', 'latest', 'recent',
            'anomaly', 'anomalies', 'trend', 'value', 'data'
        ]
        
        for keyword in db_keywords:
            if keyword in q_lower:
                return True
        
        return False

    def _parse_date(self, value: str) -> str | None:
        """Parse various date formats to ISO 'YYYY-MM-DD'"""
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
        """Normalize from/to dates in args to ISO format"""
        from_date = args.get('from_date')
        to_date = args.get('to_date')
        iso_from = self._parse_date(from_date) if isinstance(from_date, str) else None
        iso_to = self._parse_date(to_date) if isinstance(to_date, str) else None
        if iso_from:
            args['from_date'] = iso_from
        if iso_to:
            args['to_date'] = iso_to
        try:
            if iso_from and iso_to and iso_from > iso_to:
                args['from_date'], args['to_date'] = iso_to, iso_from
        except Exception:
            pass
        return args

    def _build_prompt(self, question: str) -> str:
        """Build prompt for LLM"""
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
        """Call LLM and get response"""
        out = self.llm(prompt=prompt, max_tokens=512, stop=["\n\n"], temperature=0.1)
        return out["choices"][0]["text"].strip()

    def route(self, question: str) -> Dict[str, Any]:
        """Route question to appropriate tool"""
        
        if self._is_conversational_query(question):
            return {
                "tool": "no_relevant_data",
                "args": {},
                "result": {"message": "Hello! I'm your industrial management assistant. I can help you with information about users, tasks, machines, plants, areas, and sensor readings. What would you like to know?"}
            }

        if not self._is_database_question(question):
            return {
                "tool": "no_relevant_data",
                "args": {},
                "result": {"message": "I can help you with database queries about users, tasks, machines, plants, areas, and sensor readings. Could you please rephrase your question?"}
            }

        # Quick-pattern routing for common sensor/plant queries (handles many frequent questions)
        q_lower = question.lower()
        # Last 24 hours readings
        if 'last 24' in q_lower or 'last 24 hours' in q_lower or '24 hours' in q_lower:
            return {"tool": "get_readings_last_24_hours", "args": {}, "result": TOOLS_IMPL["get_readings_last_24_hours"]()}

        # Assets per plant
        if 'assets per plant' in q_lower or 'number of assets per plant' in q_lower or 'assets per' in q_lower and 'plant' in q_lower:
            return {"tool": "get_asset_count_by_plant", "args": {}, "result": TOOLS_IMPL["get_asset_count_by_plant"]()}

        # Count readings per parameter
        if 'count of readings per parameter' in q_lower or 'count readings per parameter' in q_lower or 'readings per parameter' in q_lower and 'count' in q_lower:
            return {"tool": "get_count_readings_per_parameter", "args": {}, "result": TOOLS_IMPL["get_count_readings_per_parameter"]()}

        # Readings below zero
        if 'below 0' in q_lower or 'readings below 0' in q_lower or 'below zero' in q_lower:
            return {"tool": "get_readings_below_zero", "args": {}, "result": TOOLS_IMPL["get_readings_below_zero"]()}

        # Anomalies
        if 'anomal' in q_lower:  # covers 'anomaly' or 'anomalies'
            return {"tool": "get_asset_reading_anomalies", "args": {"threshold_percent": 20.0}, "result": TOOLS_IMPL["get_asset_reading_anomalies"](20.0)}

        # Top plants by energy
        if 'top' in q_lower and 'plant' in q_lower and ('energy' in q_lower or 'energy readings' in q_lower):
            return {"tool": "get_top_plants_by_energy", "args": {"limit": 5}, "result": TOOLS_IMPL["get_top_plants_by_energy"](5)}

        # Machine -> Device -> Parameter -> Reading queries
        # 1) Show all readings from all machines
        if any(phrase in q_lower for phrase in ['show me all readings', 'all readings from all machines', 'give me all readings from all machines', 'complete list of readings']):
            return {"tool": "get_all_readings_full", "args": {"limit": 1000}, "result": TOOLS_IMPL["get_all_readings_full"](1000)}

        # 2) Readings between dates (e.g., between 2025-09-18 and 2025-09-19)
        m_dates = re.search(r"between\s+(\d{4}-\d{2}-\d{2})\s+and\s+(\d{4}-\d{2}-\d{2})", q_lower)
        if m_dates:
            from_date, to_date = m_dates.group(1), m_dates.group(2)
            return {"tool": "get_readings_between_dates", "args": {"from_date": from_date, "to_date": to_date}, "result": TOOLS_IMPL["get_readings_between_dates"](from_date, to_date)}

        # 3) High temperature readings
        if ('high temperature' in q_lower or 'temperature above' in q_lower or 'high temp' in q_lower or 'above °c' in q_lower or 'above c' in q_lower or ('temperature' in q_lower and 'above' in q_lower)):
            # try to capture numeric threshold
            m_thresh = re.search(r"(?:above|greater than)\s*(\d+(?:\.\d+)?)", q_lower)
            threshold = float(m_thresh.group(1)) if m_thresh else 80.0
            return {"tool": "get_high_temperature_readings", "args": {"threshold": threshold}, "result": TOOLS_IMPL["get_high_temperature_readings"](threshold)}

        # 4) How many readings does each machine have
        if any(phrase in q_lower for phrase in ['how many readings does each machine have', 'readings per machine', 'how many readings per machine', 'count readings per machine']):
            return {"tool": "get_readings_count_per_machine", "args": {}, "result": TOOLS_IMPL["get_readings_count_per_machine"]()}

        # 5) Most recent value of each parameter for every device
        if any(phrase in q_lower for phrase in ['most recent value of each parameter', 'latest value of each parameter for every device', 'most recent value for each parameter per device', 'latest per parameter per device']):
            return {"tool": "get_most_recent_value_per_parameter_per_device", "args": {}, "result": TOOLS_IMPL["get_most_recent_value_per_parameter_per_device"]()}

        # 6) Average reading for each parameter
        if any(phrase in q_lower for phrase in ['average reading for each parameter', 'avg reading for each parameter', 'average reading per parameter']):
            return {"tool": "get_avg_reading_per_parameter", "args": {}, "result": TOOLS_IMPL["get_avg_reading_per_parameter"]()}

        # Average reading per plant
        if 'average reading per plant' in q_lower or 'avg reading per plant' in q_lower or 'average reading per plant' in q_lower:
            return {"tool": "get_avg_reading_per_plant", "args": {}, "result": TOOLS_IMPL["get_avg_reading_per_plant"]()}

        # Latest readings by plant
        if 'latest readings by plant' in q_lower or 'latest readings for each plant' in q_lower:
            return {"tool": "get_latest_readings_by_plant", "args": {"limit": 100}, "result": TOOLS_IMPL["get_latest_readings_by_plant"](100)}

        # Show all readings for a named plant (try simple parse, else fall back to LLM)
        m = re.search(r"show all readings for (?:plant )?([a-zA-Z0-9 \-]+)", q_lower)
        if m:
            plant_name = m.group(1).strip()
            return {"tool": "get_readings_by_plant", "args": {"plant_name": plant_name}, "result": TOOLS_IMPL["get_readings_by_plant"](plant_name)}

        # Status-based routing (running/stopped/maintenance/idle/normal and summaries)
        status_synonyms = {
            'running': ['running', 'up and running', 'operational', 'operating', 'is running', 'running status'],
            'stopped': ['stopped', 'not running', 'turned off', 'off', 'stopped state'],
            'maintenance': ['maintenance', 'under maintenance', 'being serviced', 'maintenance mode', 'in maintenance', 'being repaired', 'repair'],
            'idle': ['idle', 'sitting idle', 'not being used', 'idle currently', 'idle devices'],
            'normal': ['normal', 'operating normally', 'working fine', 'normal condition']
        }

        # Mixed / summary requests across statuses
        if any(phrase in q_lower for phrase in ['status summary', 'status of all machines', 'machine status summary', 'status overview', 'status of devices', 'how many machines are running vs stopped', 'running vs stopped', 'running vs']):
            return {"tool": "get_devices_status_counts", "args": {}, "result": TOOLS_IMPL["get_devices_status_counts"]()}

        # Specific status queries (e.g., which machines are running?)
        for canonical, synonyms in status_synonyms.items():
            if any(s in q_lower for s in synonyms):
                # If user asks about a specific device by name (status of device X)
                mdev = re.search(r"status of (?:device|machine|asset) ([a-zA-Z0-9_\- ]+)", q_lower)
                if mdev:
                    dev_ident = mdev.group(1).strip()
                    return {"tool": "get_device_status", "args": {"device_identifier": dev_ident}, "result": TOOLS_IMPL["get_device_status"](dev_ident)}

                # Otherwise return status-specific summary (count + rows)
                if any(w in q_lower for w in ('which', 'show', 'list', 'what', 'how many', 'can you tell', 'are any')):
                    return {"tool": "get_devices_by_status_summary", "args": {"status_name": canonical}, "result": TOOLS_IMPL["get_devices_by_status_summary"](canonical)}

        # Machines paraphrase handling: many ways to ask for count/list of machines
        if (('how many' in q_lower or 'what\'s the total' in q_lower or 'what is the total' in q_lower or 'total number' in q_lower or 'count' in q_lower)
            and 'machine' in q_lower) or (('available' in q_lower or 'free' in q_lower or 'open for use' in q_lower or 'can i access' in q_lower) and 'machine' in q_lower):
            # Return a combined summary: count + a sample list (single response)
            return {"tool": "get_available_machines_summary", "args": {}, "result": TOOLS_IMPL["get_available_machines_summary"]()}

        # Parameters paraphrase handling
        if 'parameter' in q_lower or 'parameters' in q_lower:
            if any(w in q_lower for w in ('what parameters', 'which parameters', 'list the parameters', 'list parameters', 'available parameters', 'parameters are available', 'what are the options for parameters', 'what parameters are supported', 'which parameters can be set')):
                return {"tool": "get_all_parameters_summary", "args": {}, "result": TOOLS_IMPL["get_all_parameters_summary"]()}

        # Devices paraphrase handling
        if 'device' in q_lower or 'devices' in q_lower:
            if any(w in q_lower for w in ('what devices', 'which devices', 'list devices', 'available devices', 'devices are available', 'what kind of devices')):
                return {"tool": "get_all_devices_summary", "args": {}, "result": TOOLS_IMPL["get_all_devices_summary"]()}

        # Try intent parser first
        intent_result = parse_intent_advanced(question)
        tool = intent_result.get('tool')
        args = intent_result.get('args', {})
        
        if tool and tool in TOOLS_IMPL:
            try:
                if tool == 'get_tasks_by_date_range' and isinstance(args, dict):
                    args = self._normalize_date_range_args(args)
                elif tool == 'get_asset_readings_by_date_range' and isinstance(args, dict):
                    args = self._normalize_date_range_args(args)
                
                result = TOOLS_IMPL[tool](**args)
                return {"tool": tool, "args": args, "result": result}
            except TypeError as e:
                try:
                    result = TOOLS_IMPL[tool]()
                    return {"tool": tool, "args": {}, "result": result}
                except:
                    pass

        # Try LLM as fallback
        try:
            prompt = self._build_prompt(question)
            raw = self._call_llm(prompt)
            
            import json
            call = json.loads(raw)
            tool = call.get('tool')
            args = call.get('args', {}) or {}
            
            if tool and tool in TOOLS_IMPL:
                if tool == 'get_tasks_by_date_range' and isinstance(args, dict):
                    args = self._normalize_date_range_args(args)
                elif tool == 'get_asset_readings_by_date_range' and isinstance(args, dict):
                    args = self._normalize_date_range_args(args)
                
                result = TOOLS_IMPL[tool](**args)
                return {"tool": tool, "args": args, "result": result}
        except Exception:
            pass

        return {
            "tool": "no_relevant_data",
            "args": {},
            "result": {"message": "I couldn't find relevant data for your query. Please try rephrasing or provide more details."}
        }














# # ai_agent/agent.py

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
#             'all', 'total', 'number of', 'give me', 'which', 'what are',
            
#             # Entities
#             'user', 'users', 'task', 'tasks', 'report', 'reports',
#             'machine', 'machines', 'line', 'lines', 'plant', 'plants',
#             'area', 'areas', 'maintenance', 'note', 'notes', 'work',
            
#             # Status/Filters
#             'active', 'inactive', 'pending', 'completed', 'in progress', 'on hold',
#             'ongoing', 'finished', 'done',
            
#             # Priority keywords - IMPORTANT!
#             'priority', 'high', 'medium', 'low', 'urgent', 'critical', 
#             'important', 'top', 'least', 'standard', 'average', 'minor',
#             'emergency', 'asap', 'immediate', 'not urgent', 'less important',
            
#             # Time/Dates
#             'between', 'from', 'to', 'period', 'date', 'range',
            
#             # Actions
#             'search', 'find', 'filter', 'by', 'for', 'in',
            
#             # Statistics
#             'statistics', 'stats', 'summary', 'overview', 'breakdown', 'dashboard'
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
#         """Route question to appropriate tool"""
        
#         # First, check if this is a conversational query
#         if self._is_conversational_query(question):
#             return {
#                 "tool": "no_relevant_data",
#                 "args": {},
#                 "result": {"message": "11111111111111111111111111111111111111111111111111I"}
#             }

#         # Check if this is a database question
#         if not self._is_database_question(question):
#             return {
#                 "tool": "no_relevant_data",
#                 "args": {},
#                 "result": {"message": "22222222222222222222222222222222222222222222222222222222222222"}
#             }

#         # PRIORITY 1: Try intent parser first (it has better pattern matching for priority/status)
#         intent_result = parse_intent_advanced(question)
#         tool = intent_result.get('tool')
#         args = intent_result.get('args', {})
        
#         # If intent parser found a valid tool, use it
#         if tool and tool in TOOLS_IMPL:
#             try:
#                 # Normalize arguments for known tools
#                 if tool == 'get_tasks_by_date_range' and isinstance(args, dict):
#                     args = self._normalize_date_range_args(args)
#                 result = TOOLS_IMPL[tool](**args)
#                 return {"tool": tool, "args": args, "result": result}
#             except TypeError as e:
#                 # Retry with no args if args mismatch
#                 try:
#                     result = TOOLS_IMPL[tool]()
#                     return {"tool": tool, "args": {}, "result": result}
#                 except:
#                     pass

#         # PRIORITY 2: Try LLM as fallback
#         try:
#             prompt = self._build_prompt(question)
#             raw = self._call_llm(prompt)
            
#             import json
#             call = json.loads(raw)
#             tool = call.get('tool')
#             args = call.get('args', {}) or {}
            
#             if tool and tool in TOOLS_IMPL:
#                 # Normalize arguments for known tools
#                 if tool == 'get_tasks_by_date_range' and isinstance(args, dict):
#                     args = self._normalize_date_range_args(args)
#                 result = TOOLS_IMPL[tool](**args)
#                 return {"tool": tool, "args": args, "result": result}
#         except Exception:
#             pass

#         # If all methods fail, return no data found
#         return {
#             "tool": "no_relevant_data",
#             "args": {},
#             "result": {"message": "I wasn't able to find any results for that. Try rephrasing your question or adding more information"}
#         }


