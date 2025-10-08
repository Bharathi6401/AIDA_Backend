from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Any, Dict

from agent import UsersAgent

app = FastAPI(title="AI Agent - Industrial Management System", version="2.0.0")
agent = UsersAgent()


class AskRequest(BaseModel):
    question: str


class AskResponse(BaseModel):
    status: bool
    answer: str
    data: Dict[str, Any] | None = None
    tool_call: Dict[str, Any] | None = None


def format_response(tool: str, result: Dict[str, Any], args: Dict[str, Any]) -> tuple[str, Dict[str, Any]]:
    """Format the response based on the tool used"""
    
    # Handle no relevant data
    if tool == 'no_relevant_data':
        message = result.get('message', 'No relevant data found')
        return message, {}
    
    # User-related responses
    if tool == 'get_active_users_count':
        rows = result.get('rows', [])
        count = len(rows)
        return f"Active users: {count}", {"count": count, "rows": rows}
    
    elif tool == 'get_inactive_users_count':
        count = result.get('count', 0)
        rows = result.get('rows', [])
        return f"Inactive users: {count}", {"count": count, "rows": rows}
    
    elif tool == 'get_users_by_role':
        rows = result.get('rows', [])
        parts = [f"{r.get('role')}: {r.get('count')}" for r in rows]
        return ", ".join(parts) if parts else "No users found", result
    
    elif tool in ['list_all_users', 'list_active_users', 'list_inactive_users']:
        rows = result.get('rows', [])
        return f"Found {len(rows)} users", result
    
    elif tool == 'search_users_by_name':
        rows = result.get('rows', [])
        return f"Found {len(rows)} matching users", result
    
    # Task/Report responses
    elif tool == 'get_all_reports':
        rows = result.get('rows', [])
        return f"Retrieved {len(rows)} reports", result
    
    elif tool == 'get_tasks_by_status':
        rows = result.get('rows', [])
        status_map = {0: 'pending', 1: 'in progress', 2: 'on hold', 3: 'completed'}
        if rows and 'status' in rows[0]:
            status_name = status_map.get(rows[0]['status'], 'unknown')
            return f"Found {len(rows)} {status_name} tasks", result
        return f"Found {len(rows)} tasks", result
    
    elif tool == 'get_tasks_by_priority':
        rows = result.get('rows', [])
        priority = rows[0].get('priority', 'unknown') if rows else 'unknown'
        return f"Found {len(rows)} {priority} priority tasks", result
    
    elif tool == 'get_tasks_by_date_range':
        rows = result.get('rows', [])
        from_date = args.get('from_date', 'N/A')
        to_date = args.get('to_date', 'N/A')
        
        if len(rows) == 0:
            return f"No reports found for the period between {from_date} and {to_date}", {
                "count": 0, 
                "rows": [], 
                "from_date": from_date, 
                "to_date": to_date
            }
        else:
            return f"Found {len(rows)} reports for the period between {from_date} and {to_date}", {
                "count": len(rows),
                "rows": rows,
                "from_date": from_date,
                "to_date": to_date
            }
    
    elif tool == 'get_reports_for_lines':
        rows = result.get('rows', [])
        return f"Retrieved {len(rows)} reports for specified lines", result
    
    elif tool == 'get_report_filter_data':
        rows = result.get('rows', [])
        return f"Retrieved {len(rows)} filtered reports", result
    
    # Machine responses
    elif tool == 'get_all_machines':
        rows = result.get('rows', [])
        return f"Found {len(rows)} machines", result
    
    elif tool == 'get_machines_by_plant':
        rows = result.get('rows', [])
        return f"Found {len(rows)} machines in the specified plant", result
    
    elif tool == 'get_machines_by_line':
        rows = result.get('rows', [])
        return f"Found {len(rows)} machines in the specified line", result
    
    elif tool == 'search_machines_by_name':
        rows = result.get('rows', [])
        return f"Found {len(rows)} matching machines", result
    
    # Line responses
    elif tool == 'get_all_lines':
        rows = result.get('rows', [])
        return f"Found {len(rows)} lines", result
    
    elif tool == 'get_lines_by_area':
        rows = result.get('rows', [])
        return f"Found {len(rows)} lines in the specified area", result
    
    # Plant responses
    elif tool == 'get_all_plants':
        rows = result.get('rows', [])
        return f"Found {len(rows)} plants", result
    
    elif tool == 'get_plant_by_id':
        row = result.get('row')
        if row:
            return f"Plant details: {row.get('plant_name', 'Unknown')}", result
        return "Plant not found", result
    
    # Area responses
    elif tool == 'get_all_areas':
        rows = result.get('rows', [])
        return f"Found {len(rows)} areas", result
    
    elif tool == 'get_areas_by_plant':
        rows = result.get('rows', [])
        return f"Found {len(rows)} areas in the specified plant", result
    
    # Maintenance responses
    elif tool == 'get_all_maintenance_types':
        rows = result.get('rows', [])
        return f"Found {len(rows)} maintenance types", result
    
    elif tool == 'get_notes_by_task':
        rows = result.get('rows', [])
        return f"Found {len(rows)} notes for the task", result
    
    # Statistics responses
    elif tool == 'get_task_statistics':
        data = result.get('data', {})
        total = data.get('total_tasks', 0)
        pending = data.get('pending_tasks', 0)
        in_progress = data.get('in_progress_tasks', 0)
        completed = data.get('completed_tasks', 0)
        return f"Total: {total} tasks | Pending: {pending} | In Progress: {in_progress} | Completed: {completed}", result
    
    elif tool == 'get_maintenance_type_breakdown':
        rows = result.get('rows', [])
        parts = [f"{r.get('service_name')}: {r.get('task_count')}" for r in rows]
        return "Maintenance breakdown: " + ", ".join(parts) if parts else "No data", result
    
    elif tool == 'get_user_task_workload':
        rows = result.get('rows', [])
        return f"Retrieved workload data for {len(rows)} users", result
    
    # Default
    else:
        return "Response ready", result


@app.post("/agent/report", response_model=AskResponse)
def ask(req: AskRequest):
    """Main endpoint to ask questions to the AI agent"""
    try:
        routed = agent.route(req.question)
        tool = routed.get('tool')
        result = routed.get('result', {})
        args = routed.get('args', {})
        
        answer, data = format_response(tool, result, args)
        
        return AskResponse(
            status=True,
            answer=answer,
            data=data,
            tool_call={"tool": tool, "args": args}
        )
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/health")
def health():
    """Health check endpoint"""
    return {"status": True, "service": "ai_agent_extended", "message": "OK"}


@app.get("/")
def root():
    """Root endpoint with API information"""
    return {
        "service": "AI Agent - Industrial Management System",
        "version": "2.0.0",
        "description": "Multi-table AI assistant for industrial data queries",
        "endpoints": {
            "/ask": "POST - Ask questions to the AI agent",
            "/health": "GET - Health check",
            "/": "GET - API information"
        },
        "supported_queries": [
            "User queries (active/inactive users, users by role, search users)",
            "Task/Report queries (all reports, tasks by status/priority/date, filtered reports)",
            "Machine queries (all machines, machines by plant/line, search machines)",
            "Line queries (all lines, lines by area)",
            "Plant queries (all plants, plant details)",
            "Area queries (all areas, areas by plant)",
            "Maintenance queries (maintenance types, breakdown, task notes)",
            "Statistics queries (task statistics, user workload)"
        ],
        "example_date_queries": [
            "What reports are available for the period between 03-06-2025 and 07-08-2025?",
            "Show me tasks from 01-01-2025 to 31-01-2025",
            "Get reports between 15/03/2025 to 20/03/2025"
        ]
    }








# from fastapi import FastAPI, HTTPException
# from pydantic import BaseModel
# from typing import Any, Dict

# from agent import UsersAgent

# app = FastAPI(title="AI Agent - Industrial Management System", version="2.0.0")
# agent = UsersAgent()


# class AskRequest(BaseModel):
#     question: str


# class AskResponse(BaseModel):
#     status: bool
#     answer: str
#     data: Dict[str, Any] | None = None
#     tool_call: Dict[str, Any] | None = None


# def format_response(tool: str, result: Dict[str, Any], args: Dict[str, Any]) -> tuple[str, Dict[str, Any]]:
#     """Format the response based on the tool used"""
    
#     # Handle no relevant data
#     if tool == 'no_relevant_data':
#         return "No relevant data found", {}
    
#     # User-related responses
#     if tool == 'get_active_users_count':
#         rows = result.get('rows', [])
#         count = len(rows)
#         return f"Active users: {count}", {"count": count, "rows": rows}
    
#     elif tool == 'get_inactive_users_count':
#         count = result.get('count', 0)
#         rows = result.get('rows', [])
#         return f"Inactive users: {count}", {"count": count, "rows": rows}
    
#     elif tool == 'get_users_by_role':
#         rows = result.get('rows', [])
#         parts = [f"{r.get('role')}: {r.get('count')}" for r in rows]
#         return ", ".join(parts) if parts else "No users found", result
    
#     elif tool in ['list_all_users', 'list_active_users', 'list_inactive_users']:
#         rows = result.get('rows', [])
#         return f"Found {len(rows)} users", result
    
#     elif tool == 'search_users_by_name':
#         rows = result.get('rows', [])
#         return f"Found {len(rows)} matching users", result
    
#     # Task/Report responses
#     elif tool == 'get_all_reports':
#         rows = result.get('rows', [])
#         return f"Retrieved {len(rows)} reports", result
    
#     elif tool == 'get_tasks_by_status':
#         rows = result.get('rows', [])
#         status_map = {0: 'pending', 1: 'in progress', 2: 'on hold', 3: 'completed'}
#         if rows and 'status' in rows[0]:
#             status_name = status_map.get(rows[0]['status'], 'unknown')
#             return f"Found {len(rows)} {status_name} tasks", result
#         return f"Found {len(rows)} tasks", result
    
#     elif tool == 'get_tasks_by_priority':
#         rows = result.get('rows', [])
#         priority = rows[0].get('priority', 'unknown') if rows else 'unknown'
#         return f"Found {len(rows)} {priority} priority tasks", result
    
#     elif tool == 'get_tasks_by_date_range':
#         rows = result.get('rows', [])
#         from_date = args.get('from_date', 'N/A')
#         to_date = args.get('to_date', 'N/A')
        
#         if len(rows) == 0:
#             return f"No reports found for the period between {from_date} and {to_date}", {
#                 "count": 0, 
#                 "rows": [], 
#                 "from_date": from_date, 
#                 "to_date": to_date
#             }
#         else:
#             return f"Found {len(rows)} reports for the period between {from_date} and {to_date}", {
#                 "count": len(rows),
#                 "rows": rows,
#                 "from_date": from_date,
#                 "to_date": to_date
#             }
    
#     elif tool == 'get_reports_for_lines':
#         rows = result.get('rows', [])
#         return f"Retrieved {len(rows)} reports for specified lines", result
    
#     elif tool == 'get_report_filter_data':
#         rows = result.get('rows', [])
#         return f"Retrieved {len(rows)} filtered reports", result
    
#     # Machine responses
#     elif tool == 'get_all_machines':
#         rows = result.get('rows', [])
#         return f"Found {len(rows)} machines", result
    
#     elif tool == 'get_machines_by_plant':
#         rows = result.get('rows', [])
#         return f"Found {len(rows)} machines in the specified plant", result
    
#     elif tool == 'get_machines_by_line':
#         rows = result.get('rows', [])
#         return f"Found {len(rows)} machines in the specified line", result
    
#     elif tool == 'search_machines_by_name':
#         rows = result.get('rows', [])
#         return f"Found {len(rows)} matching machines", result
    
#     # Line responses
#     elif tool == 'get_all_lines':
#         rows = result.get('rows', [])
#         return f"Found {len(rows)} lines", result
    
#     elif tool == 'get_lines_by_area':
#         rows = result.get('rows', [])
#         return f"Found {len(rows)} lines in the specified area", result
    
#     # Plant responses
#     elif tool == 'get_all_plants':
#         rows = result.get('rows', [])
#         return f"Found {len(rows)} plants", result
    
#     elif tool == 'get_plant_by_id':
#         row = result.get('row')
#         if row:
#             return f"Plant details: {row.get('plant_name', 'Unknown')}", result
#         return "Plant not found", result
    
#     # Area responses
#     elif tool == 'get_all_areas':
#         rows = result.get('rows', [])
#         return f"Found {len(rows)} areas", result
    
#     elif tool == 'get_areas_by_plant':
#         rows = result.get('rows', [])
#         return f"Found {len(rows)} areas in the specified plant", result
    
#     # Maintenance responses
#     elif tool == 'get_all_maintenance_types':
#         rows = result.get('rows', [])
#         return f"Found {len(rows)} maintenance types", result
    
#     elif tool == 'get_notes_by_task':
#         rows = result.get('rows', [])
#         return f"Found {len(rows)} notes for the task", result
    
#     # Statistics responses
#     elif tool == 'get_task_statistics':
#         data = result.get('data', {})
#         total = data.get('total_tasks', 0)
#         pending = data.get('pending_tasks', 0)
#         in_progress = data.get('in_progress_tasks', 0)
#         completed = data.get('completed_tasks', 0)
#         return f"Total: {total} tasks | Pending: {pending} | In Progress: {in_progress} | Completed: {completed}", result
    
#     elif tool == 'get_maintenance_type_breakdown':
#         rows = result.get('rows', [])
#         parts = [f"{r.get('service_name')}: {r.get('task_count')}" for r in rows]
#         return "Maintenance breakdown: " + ", ".join(parts) if parts else "No data", result
    
#     elif tool == 'get_user_task_workload':
#         rows = result.get('rows', [])
#         return f"Retrieved workload data for {len(rows)} users", result
    
#     # Default
#     else:
#         return "Response ready", result


# @app.post("/agent/report", response_model=AskResponse)
# def ask(req: AskRequest):
#     """Main endpoint to ask questions to the AI agent"""
#     try:
#         routed = agent.route(req.question)
#         tool = routed.get('tool')
#         result = routed.get('result', {})
#         args = routed.get('args', {})
        
#         answer, data = format_response(tool, result, args)
        
#         return AskResponse(
#             status=True,
#             answer=answer,
#             data=data,
#             tool_call={"tool": tool, "args": args}
#         )
    
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=str(e))


# @app.get("/health")
# def health():
#     """Health check endpoint"""
#     return {"status": True, "service": "ai_agent_extended", "message": "OK"}


# @app.get("/")
# def root():
#     """Root endpoint with API information"""
#     return {
#         "service": "AI Agent - Industrial Management System",
#         "version": "2.0.0",
#         "description": "Multi-table AI assistant for industrial data queries",
#         "endpoints": {
#             "/ask": "POST - Ask questions to the AI agent",
#             "/health": "GET - Health check",
#             "/": "GET - API information"
#         },
#         "supported_queries": [
#             "User queries (active/inactive users, users by role, search users)",
#             "Task/Report queries (all reports, tasks by status/priority/date, filtered reports)",
#             "Machine queries (all machines, machines by plant/line, search machines)",
#             "Line queries (all lines, lines by area)",
#             "Plant queries (all plants, plant details)",
#             "Area queries (all areas, areas by plant)",
#             "Maintenance queries (maintenance types, breakdown, task notes)",
#             "Statistics queries (task statistics, user workload)"
#         ],
#         "example_date_queries": [
#             "What reports are available for the period between 03-06-2025 and 07-08-2025?",
#             "Show me tasks from 01-01-2025 to 31-01-2025",
#             "Get reports between 15/03/2025 to 20/03/2025"
#         ]
#     }

