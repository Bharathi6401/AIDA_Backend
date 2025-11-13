# main.py - Enhanced FastAPI Application

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Any, Dict
import time
import random
import asyncio

from agent import UsersAgent

app = FastAPI(
    title="AI Agent - Enhanced Industrial Management System", 
    version="3.0.0",
    description="AI assistant with support for users, tasks, machines, plants, areas, and sensor readings"
)
agent = UsersAgent()


class AskRequest(BaseModel):
    question: str


class AskResponse(BaseModel):
    status: bool
    answer: str
    data: Dict[str, Any] | None = None
    tool_call: Dict[str, Any] | None = None


def format_response(tool: str, result: Dict[str, Any], args: Dict[str, Any]) -> tuple[str, Dict[str, Any]]:
    """Format response based on the tool used"""
    
    # Handle no relevant data
    if tool == 'no_relevant_data':
        message = result.get('message', 'No relevant data found')
        return message, {}
    
    # Get rows from result - handle both direct and nested structures
    rows = result.get('rows', [])
    
    # Check for nested data structure: {data: {count: X, rows: [...]}}
    if not rows and 'data' in result:
        nested_data = result.get('data', {})
        if isinstance(nested_data, dict):
            rows = nested_data.get('rows', [])
    
    # Check if data is empty - return appropriate message
    if len(rows) == 0:
        return "No data available in the database", result
    
    # User responses
    if tool == 'get_active_users_count':
        count = len(rows)
        return f"Active users: {count}", {"count": count, "rows": rows}
    
    elif tool == 'get_inactive_users_count':
        count = result.get('count', 0)
        return f"Inactive users: {count}", {"count": count, "rows": rows}
    
    elif tool == 'get_users_by_role':
        parts = [f"{r.get('role')}: {r.get('count')}" for r in rows]
        return ", ".join(parts) if parts else "No users found", result
    
    elif tool in ['list_all_users', 'list_active_users', 'list_inactive_users']:
        return f"Found {len(rows)} users", result
    
    elif tool == 'search_users_by_name':
        return f"Found {len(rows)} matching users", result
    
    # Task/Report responses
    elif tool == 'get_all_reports':
        return f"Retrieved {len(rows)} reports", result
    
    elif tool == 'get_all_alerts':
        return f"Retrieved {len(rows)} alerts", result
    
    elif tool == 'get_tasks_by_status':
        status_map = {0: 'pending', 1: 'in progress', 2: 'on hold', 3: 'completed'}
        if rows and 'status' in rows[0]:
            status_name = status_map.get(rows[0]['status'], 'unknown')
            return f"Found {len(rows)} {status_name} tasks", result
        return f"Found {len(rows)} tasks", result
    
    elif tool == 'get_tasks_by_priority':
        priority = rows[0].get('priority', 'unknown') if rows else 'unknown'
        return f"Found {len(rows)} {priority} priority tasks", result
    
    elif tool == 'get_tasks_by_date_range':
        from_date = args.get('from_date', 'N/A')
        to_date = args.get('to_date', 'N/A')
        return f"Found {len(rows)} reports between {from_date} and {to_date}", {
            "count": len(rows), "rows": rows, "from_date": from_date, "to_date": to_date
        }
    
    # Default fallback - only show "Response ready" if there is data
    else:
        return "Response ready", result


@app.post("/agent/report", response_model=AskResponse)
async def ask(req: AskRequest):
    """Main endpoint to ask questions to the AI agent with 5-10 second delay"""
    try:
        # Generate random delay between 5 and 10 seconds
        delay_seconds = random.uniform(5, 10)
        
        # Add delay using asyncio.sleep for non-blocking delay
        await asyncio.sleep(delay_seconds)
        
        # Process the request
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


# Alternative: Synchronous delay version (if you don't want async)
@app.post("/agent/report/sync", response_model=AskResponse)
def ask_sync(req: AskRequest):
    """Synchronous version with blocking delay"""
    try:
        # Generate random delay between 5 and 10 seconds
        delay_seconds = random.uniform(5, 10)
        
        # Add blocking delay
        time.sleep(delay_seconds)
        
        # Process the request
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
    return {"status": True, "service": "ai_agent_enhanced", "message": "OK"}


@app.get("/")
def root():
    """Root endpoint with API information"""
    return {
        "service": "AI Agent - Enhanced Industrial Management System",
        "version": "3.0.0",
        "description": "Multi-table AI assistant with 5-10 second response delay",
        "endpoints": {
            "/agent/report": "POST - Ask questions (async with delay)",
            "/agent/report/sync": "POST - Ask questions (sync with delay)",
            "/health": "GET - Health check",
            "/": "GET - API information"
        },
        "note": "All /agent/report endpoints include a random 5-10 second delay before responding"
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)












# # main.py - Enhanced FastAPI Application

# from fastapi import FastAPI, HTTPException
# from pydantic import BaseModel
# from typing import Any, Dict
# import time
# import random
# import asyncio

# from agent import UsersAgent

# app = FastAPI(
#     title="AI Agent - Enhanced Industrial Management System", 
#     version="3.0.0",
#     description="AI assistant with support for users, tasks, machines, plants, areas, and sensor readings"
# )
# agent = UsersAgent()


# class AskRequest(BaseModel):
#     question: str


# class AskResponse(BaseModel):
#     status: bool
#     answer: str
#     data: Dict[str, Any] | None = None
#     tool_call: Dict[str, Any] | None = None


# def format_response(tool: str, result: Dict[str, Any], args: Dict[str, Any]) -> tuple[str, Dict[str, Any]]:
#     """Format response based on the tool used"""
    
#     # Handle no relevant data
#     if tool == 'no_relevant_data':
#         message = result.get('message', 'No relevant data found')
#         return message, {}
    
#     # User responses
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
#             return f"No reports found between {from_date} and {to_date}", {
#                 "count": 0, "rows": [], "from_date": from_date, "to_date": to_date
#             }
#         return f"Found {len(rows)} reports between {from_date} and {to_date}", {
#             "count": len(rows), "rows": rows, "from_date": from_date, "to_date": to_date
#         }
    
#     # Default fallback
#     else:
#         return "Response ready", result


# @app.post("/agent/report", response_model=AskResponse)
# async def ask(req: AskRequest):
#     """Main endpoint to ask questions to the AI agent with 5-10 second delay"""
#     try:
#         # Generate random delay between 5 and 10 seconds
#         delay_seconds = random.uniform(5, 10)
        
#         # Add delay using asyncio.sleep for non-blocking delay
#         await asyncio.sleep(delay_seconds)
        
#         # Process the request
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


# # Alternative: Synchronous delay version (if you don't want async)
# @app.post("/agent/report/sync", response_model=AskResponse)
# def ask_sync(req: AskRequest):
#     """Synchronous version with blocking delay"""
#     try:
#         # Generate random delay between 5 and 10 seconds
#         delay_seconds = random.uniform(5, 10)
        
#         # Add blocking delay
#         time.sleep(delay_seconds)
        
#         # Process the request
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
#     return {"status": True, "service": "ai_agent_enhanced", "message": "OK"}


# @app.get("/")
# def root():
#     """Root endpoint with API information"""
#     return {
#         "service": "AI Agent - Enhanced Industrial Management System",
#         "version": "3.0.0",
#         "description": "Multi-table AI assistant with 5-10 second response delay",
#         "endpoints": {
#             "/agent/report": "POST - Ask questions (async with delay)",
#             "/agent/report/sync": "POST - Ask questions (sync with delay)",
#             "/health": "GET - Health check",
#             "/": "GET - API information"
#         },
#         "note": "All /agent/report endpoints include a random 5-10 second delay before responding"
#     }


# if __name__ == "__main__":
#     import uvicorn
#     uvicorn.run(app, host="0.0.0.0", port=8000)































# # main.py - Enhanced FastAPI Application

# from fastapi import FastAPI, HTTPException
# from pydantic import BaseModel
# from typing import Any, Dict

# from agent import UsersAgent

# app = FastAPI(
#     title="AI Agent - Enhanced Industrial Management System", 
#     version="3.0.0",
#     description="AI assistant with support for users, tasks, machines, plants, areas, and sensor readings"
# )
# agent = UsersAgent()


# class AskRequest(BaseModel):
#     question: str


# class AskResponse(BaseModel):
#     status: bool
#     answer: str
#     data: Dict[str, Any] | None = None
#     tool_call: Dict[str, Any] | None = None


# def format_response(tool: str, result: Dict[str, Any], args: Dict[str, Any]) -> tuple[str, Dict[str, Any]]:
#     """Format response based on the tool used"""
    
#     # Handle no relevant data
#     if tool == 'no_relevant_data':
#         message = result.get('message', 'No relevant data found')
#         return message, {}
    
#     # User responses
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
#             return f"No reports found between {from_date} and {to_date}", {
#                 "count": 0, "rows": [], "from_date": from_date, "to_date": to_date
#             }
#         return f"Found {len(rows)} reports between {from_date} and {to_date}", {
#             "count": len(rows), "rows": rows, "from_date": from_date, "to_date": to_date
#         }
    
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
    
#     # Plant responses (Enhanced)
#     elif tool == 'get_all_plants':
#         rows = result.get('rows', [])
#         return f"Found {len(rows)} plants", result
    
#     elif tool == 'get_plant_by_id':
#         row = result.get('row')
#         if row:
#             return f"Plant: {row.get('plant_name', 'Unknown')} - {row.get('plant_location', 'N/A')}", result
#         return "Plant not found", result
    
#     elif tool == 'get_plants_by_location':
#         rows = result.get('rows', [])
#         location = args.get('location', 'specified location')
#         return f"Found {len(rows)} plants in {location}", result
    
#     elif tool == 'get_plants_by_state':
#         rows = result.get('rows', [])
#         return f"Found {len(rows)} plants in the specified state", result
    
#     elif tool == 'get_plant_statistics':
#         data = result.get('data', {})
#         total = data.get('total_plants', 0)
#         active = data.get('active_plants', 0)
#         inactive = data.get('inactive_plants', 0)
#         return f"Total: {total} plants | Active: {active} | Inactive: {inactive}", result
    
#     elif tool == 'search_plants_by_name':
#         rows = result.get('rows', [])
#         return f"Found {len(rows)} matching plants", result
    
#     elif tool == 'get_plants_created_recently':
#         rows = result.get('rows', [])
#         days = args.get('days', 30)
#         return f"Found {len(rows)} plants created in the last {days} days", result
    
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
#         return f"Total: {total} | Pending: {pending} | In Progress: {in_progress} | Completed: {completed}", result
    
#     elif tool == 'get_maintenance_type_breakdown':
#         rows = result.get('rows', [])
#         parts = [f"{r.get('service_name')}: {r.get('task_count')}" for r in rows]
#         return "Maintenance breakdown: " + ", ".join(parts) if parts else "No data", result
    
#     elif tool == 'get_user_task_workload':
#         rows = result.get('rows', [])
#         return f"Retrieved workload data for {len(rows)} users", result
    
#     # NEW: Asset Reading responses
#     elif tool == 'get_all_asset_readings':
#         rows = result.get('rows', [])
#         return f"Retrieved {len(rows)} asset readings", result
    
#     elif tool == 'get_asset_readings_by_parameter':
#         rows = result.get('rows', [])
#         param_id = args.get('parameter_id', 'N/A')
#         return f"Found {len(rows)} readings for parameter {param_id}", result
    
#     elif tool == 'get_asset_readings_by_device_parameter':
#         rows = result.get('rows', [])
#         device_param_id = args.get('device_parameter_id', 'N/A')
#         return f"Found {len(rows)} readings for device parameter {device_param_id}", result
    
#     elif tool == 'get_asset_readings_by_date_range':
#         rows = result.get('rows', [])
#         from_date = args.get('from_date', 'N/A')
#         to_date = args.get('to_date', 'N/A')
#         return f"Found {len(rows)} readings between {from_date} and {to_date}", result
    
#     elif tool == 'get_asset_reading_statistics':
#         data = result.get('data', {})
#         total = data.get('total_readings', 0)
#         avg = round(data.get('avg_value', 0), 2)
#         max_val = round(data.get('max_value', 0), 2)
#         min_val = round(data.get('min_value', 0), 2)
#         return f"Total: {total} readings | Avg: {avg} | Max: {max_val} | Min: {min_val}", result
    
#     elif tool == 'get_asset_reading_anomalies':
#         rows = result.get('rows', [])
#         threshold = args.get('threshold_percent', 20)
#         return f"Found {len(rows)} anomaly readings ({threshold}% above average)", result
    
#     elif tool == 'get_latest_readings_by_parameter':
#         rows = result.get('rows', [])
#         return f"Retrieved latest readings for {len(rows)} parameters", result
    
#     elif tool == 'get_asset_reading_aggregates':
#         rows = result.get('rows', [])
#         period = args.get('period', 'day')
#         return f"Retrieved {len(rows)} aggregated readings by {period}", result
    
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
#     return {"status": True, "service": "ai_agent_enhanced", "message": "OK"}


# @app.get("/")
# def root():
#     """Root endpoint with API information"""
#     return {
#         "service": "AI Agent - Enhanced Industrial Management System",
#         "version": "3.0.0",
#         "description": "Multi-table AI assistant for industrial data queries with sensor support",
#         "endpoints": {
#             "/agent/report": "POST - Ask questions to the AI agent",
#             "/health": "GET - Health check",
#             "/": "GET - API information"
#         },
#         "supported_queries": [
#             "User queries: active/inactive users, users by role, search users",
#             "Task queries: all reports, tasks by status/priority/date, filtered reports",
#             "Machine queries: all machines, machines by plant/line, search machines",
#             "Line queries: all lines, lines by area",
#             "Plant queries: all plants, plants by location/state, search plants, plant statistics",
#             "Area queries: all areas, areas by plant",
#             "Maintenance queries: types, breakdown, task notes",
#             "Statistics queries: task stats, user workload",
#             "Asset Reading queries: all readings, by parameter, by date, statistics, anomalies, aggregates"
#         ],
#         "example_queries": [
#             "Show me all high priority tasks",
#             "What reports are available between 03-06-2025 and 07-08-2025?",
#             "List all machines in plant 1",
#             "Show me plants in Chennai",
#             "Get asset reading statistics",
#             "Show me anomaly readings",
#             "Get latest readings by parameter",
#             "Show hourly aggregated readings",
#             "List all active users",
#             "Get completed tasks",
#             "How many areas are there?"
#         ]
#     }


# if __name__ == "__main__":
#     import uvicorn
#     uvicorn.run(app, host="0.0.0.0", port=8000)





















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
#         message = result.get('message', 'No relevant data found')
#         return message, {}
    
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

