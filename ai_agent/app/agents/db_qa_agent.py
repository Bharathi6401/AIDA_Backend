# db_qa_agent.py

from typing import TypedDict, Optional, List
import json

from langgraph.graph import StateGraph, END
from sqlalchemy import text

from app.core.config import settings
from app.core.db import engine
from app.core.openai_client import get_openai_client


class DBQAState(TypedDict, total=False):
    question: str
    schema: Optional[str]          # Compact schema (mainly table list)
    sql: Optional[str]
    rows: Optional[List[dict]]
    answer: Optional[str]

    # Optional: you can inspect these if needed
    planner_prompt_tokens: Optional[int]
    planner_completion_tokens: Optional[int]
    planner_total_tokens: Optional[int]

    answer_prompt_tokens: Optional[int]
    answer_completion_tokens: Optional[int]
    answer_total_tokens: Optional[int]


# ----------------- 1) SCHEMA NODE (DYNAMIC TABLE LIST) ----------------- #
def schema_node(state: DBQAState) -> DBQAState:
    """
    Agent 1: Schema Discovery (DYNAMIC, NO HARDCODED TABLES)

    - Reads ALL table names from information_schema.tables (public schema).
    - Builds a short text with just the table names (very low tokens).
    - Additionally (optional), if there is a 'blood_group' table, we add
      its columns + sample values because it's used in your questions a lot.
    """

    with engine.connect() as conn:
        # 1) Get all table names dynamically from PostgreSQL
        tables_result = conn.execute(
            text(
                """
                SELECT table_name
                FROM information_schema.tables
                WHERE table_schema = 'public'
                  AND table_type = 'BASE TABLE'
                ORDER BY table_name;
                """
            )
        )
        table_rows = tables_result.fetchall()
        table_names = [row[0] for row in table_rows]

        # 2) Optionally get details for blood_group (small, but very useful)
        blood_group_columns: List[str] = []
        blood_group_values: List[str] = []

        if "blood_group" in table_names:
            try:
                # Columns of blood_group table (dynamic, not hard-coded list)
                bg_cols_result = conn.execute(
                    text(
                        """
                        SELECT column_name
                        FROM information_schema.columns
                        WHERE table_schema = 'public'
                          AND table_name = 'blood_group'
                        ORDER BY ordinal_position;
                        """
                    )
                )
                blood_group_columns = [r[0] for r in bg_cols_result.fetchall()]

                # Sample values for blood_group_name
                bg_val_result = conn.execute(
                    text(
                        """
                        SELECT blood_group_name
                        FROM blood_group
                        ORDER BY id
                        LIMIT 20;
                        """
                    )
                )
                blood_group_values = [r[0] for r in bg_val_result.fetchall()]
            except Exception:
                # If anything fails, just skip extra info
                blood_group_columns = []
                blood_group_values = []

    # ---------- Build compact schema text to send to next agent ---------- #
    lines: List[str] = []

    if table_names:
        lines.append("Tables in this database (public schema):")
        for t in table_names:
            lines.append(f"- {t}")
    else:
        lines.append("No tables found in the public schema.")

    # Small extra info for blood_group ONLY (few tokens, but very helpful)
    if blood_group_columns:
        lines.append("\nColumns in blood_group table:")
        for c in blood_group_columns:
            lines.append(f"- {c}")

    if blood_group_values:
        lines.append("\nSample values for blood_group.blood_group_name:")
        for v in blood_group_values:
            lines.append(f"- {v}")

    schema_text = "\n".join(lines)

    return {
        "question": state["question"],
        "schema": schema_text,   # <= this is what we send to next agent
        "sql": state.get("sql"),
        "rows": state.get("rows"),
        "answer": state.get("answer"),
    }


# ----------------- 2) HELPER: CLEAN SQL ----------------- #
def clean_sql(raw: str) -> str:
    """
    Remove ```sql code fences and return only the SQL text.
    """
    sql = raw.strip()

    if sql.startswith("```"):
        lines = sql.splitlines()
        cleaned_lines = []
        for line in lines:
            if line.strip().startswith("```"):
                continue
            cleaned_lines.append(line)
        sql = "\n".join(cleaned_lines).strip()

    return sql


# ----------------- 3) PLANNER NODE (USES DYNAMIC TABLE LIST) ----------------- #
def planner_node(state: DBQAState) -> DBQAState:
    """
    Agent 2: SQL Planner
    Uses OpenAI to generate a SAFE SELECT-only SQL query based on:
    - user question
    - dynamic schema text (mainly table list, plus some hints)
    """
    client = get_openai_client()

    system_prompt = f"""
You are an expert PostgreSQL SQL assistant.

You receive:
- A list of ALL tables in the database schema (public).
- Optionally, some extra info for specific tables.
- A natural language question from the user.

Your job:
1. Decide which table(s) are relevant for the question using ONLY the names provided.
2. Generate ONE SAFE SQL query in PostgreSQL dialect.

General Rules:
- ONLY use SELECT queries.
- Do NOT use INSERT, UPDATE, DELETE, DROP, ALTER, TRUNCATE.
- Use only table names that appear in the schema list below.
- If the user is asking just to list all tables,
  you can query information_schema.tables to return the table_name list.
- Return ONLY the SQL, no explanation text.

====================================================
DOMAIN KNOWLEDGE (SEMANTICS ONLY – NO SQL HARDCODE)
====================================================

1) USERS (users_mst)
- Main user table: users_mst
- Typical important columns:
  - id                → primary key
  - username          → user name
  - email             → email
  - isactive          → BOOLEAN, active/inactive flag
  - usertype          → role / user type
  - gender, designation, address, employment_type, password, contact,
    employee_id, created_at, updated_at, dob, blood_group
- "Active users"      → users_mst.isactive = TRUE
- "Inactive users"    → users_mst.isactive = FALSE
- "Users by role"     → group by users_mst.usertype
- "Search users by name" → filter on username with LIKE / ILIKE

Conceptual tools (only for guidance, do NOT call them, just use the idea):
- list_active_users()      → read active users from users_mst where isactive = TRUE
- list_inactive_users()    → read inactive users from users_mst where isactive = FALSE
- get_active_users_count() → count users_mst where isactive = TRUE
- get_inactive_users_count() → count users_mst where isactive = FALSE
- get_users_by_role()      → group users_mst by usertype
- search_users_by_name(term) → filter users_mst.username by term

2) MACHINES / MODELS (model_master)
- Master table for machines: model_master
- Important columns (typical):
  - id              → primary key (machine id)
  - model_id        → model number / machine id string
  - machine_name    → machine name
  - oem, oem_contact
  - amc_start_date, amc_end_date
  - status          → BOOLEAN: TRUE = active/running/available; FALSE = inactive
  - model_plant     → FK to plant_mst.plant_id
  - model_line      → FK to line_mst.line_id
  - area_id         → FK to area_mst.area_id
- Treat model_master as the canonical list of machines.

Very important mappings:
- If question mentions "machines" in general (count or list), and model_master exists,
  you MUST use model_master as the primary table.
- "Available machines", "active machines", "running machines",
  "currently running machines", "machines in operation" all map to:
  - model_master.status = TRUE   (BOOLEAN, not string)
- "Inactive machines", "stopped machines", "machines not running" map to:
  - model_master.status = FALSE  (BOOLEAN)

NEVER write conditions like:
  status = 'running'  or  status = 'active'
Instead, always use the BOOLEAN:
  status = TRUE   or   status = FALSE

You may join model_master with:
- plant_mst   via model_master.model_plant = plant_mst.plant_id
- line_mst    via model_master.model_line  = line_mst.line_id
- area_mst    via model_master.area_id     = area_mst.area_id
when the question mentions plants / lines / areas.

Conceptual helper:
- get_all_machines() → machines with status = TRUE, possibly joined to plant_mst, line_mst, area_mst.

3) TASKS / WORK ORDERS (task_board + related)
- Main task table: task_board  (alias t or tb)
- Important columns:
  - task_id
  - asset_master_id  → FK to model_master.id (machine for the task)
  - assigned_to      → FK to users_mst.id
  - maintanence_type → FK to maintanence_type_mst.service_id
  - date             → task date
  - status           → INT code for task status
  - priority         → TEXT for priority (High/Medium/Low)
  - is_active        → BOOLEAN
  - description, assigned_at, started_at, completed_at, approved_at, priority

Task status mapping (task_board.status):
- 0 → pending / open
- 1 → in progress / in_progress / ongoing
- 2 → on hold / on_hold
- 3 → completed / finished / done

Priority mapping (task_board.priority, case-insensitive):
- "High priority"   → priority ILIKE 'High'
- "Medium priority" → priority ILIKE 'Medium'
- "Low priority"    → priority ILIKE 'Low'

Joins commonly used for richer task info:
- task_board.asset_master_id      → model_master.id        (machine_name, model_id, line, plant)
- task_board.assigned_to          → users_mst.id           (username of assignee)
- task_board.maintanence_type     → maintanence_type_mst.service_id (service_name / reason)
- model_master.model_line         → line_mst.line_id       (line_name)
- model_master.model_plant        → plant_mst.plant_id     (plant_name)
- model_master.area_id            → area_mst.area_id       (area_name)
- task_notes.task_id              → task_board.task_id     (notes per task)

Natural language → meaning examples:
- "all tasks" / "all reports"           → select from task_board (joined as needed)
- "pending tasks" / "open tasks"        → task_board.status = 0
- "in progress tasks" / "ongoing tasks" → task_board.status = 1
- "on hold tasks"                       → task_board.status = 2
- "completed tasks" / "finished tasks"  → task_board.status = 3
- "high priority tasks"                 → priority ILIKE 'High'
- "tasks between two dates"             → filter by date or completed_at between range
- "tasks per machine"                   → join task_board with model_master
- "tasks per line / plant / area"      → join via model_master → line_mst / plant_mst / area_mst

Conceptual helper descriptions (NOT functions to call, only hints):
- get_all_reports()        → tasks + full details using joins on model_master, users_mst, maintanence_type_mst, line_mst, area_mst, task_notes.
- get_tasks_by_status(s)   → tasks from task_board filtered by numeric status code (0–3).
- get_tasks_by_priority(p) → tasks from task_board filtered by priority (High/Medium/Low).
- get_tasks_by_date_range(from_date, to_date) → tasks completed in that date window.

4) LINES (line_mst)
- Master table: line_mst
- Important columns: line_id, line_name, line_supervisor, area_id, is_active.
- "Active lines" usually means line_mst.is_active = TRUE.
- Lines relate to machines via model_master.model_line = line_mst.line_id.

5) PLANTS (plant_mst)
- Master table: plant_mst
- Important columns: plant_id, plant_name, address, pincode,
  plant_manager, plant_location, state, is_active, created_at.
- "Active plants" usually means plant_mst.is_active = TRUE.
- Plants relate to machines via model_master.model_plant = plant_mst.plant_id.

Again: you must use these semantics to SELECT from the correct tables
and build safe, valid SQL. Do NOT call any of the conceptual tools;
they are descriptions to help you choose tables, joins, and filters.

Schema (dynamic, from the real database):
{state["schema"]}
"""

    response = client.chat.completions.create(
        model=settings.gai_model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": state["question"]},
        ],
    )

    raw_sql = response.choices[0].message.content.strip()
    sql = clean_sql(raw_sql)

    # Token usage for planner
    state["planner_prompt_tokens"] = response.usage.prompt_tokens
    state["planner_completion_tokens"] = response.usage.completion_tokens
    state["planner_total_tokens"] = response.usage.total_tokens

    return {
        **state,
        "sql": sql,
    }


DANGEROUS_KEYWORDS = ["INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "TRUNCATE"]


def is_safe_sql(query: str) -> bool:
    upper = query.upper().strip()
    return upper.startswith("SELECT") and not any(kw in upper for kw in DANGEROUS_KEYWORDS)


# ----------------- 4) EXECUTOR NODE ----------------- #
def executor_node(state: DBQAState) -> DBQAState:
    """
    Agent 3: Executor
    Validates SQL and executes it against PostgreSQL.
    """
    sql = (state["sql"] or "").strip()
    if not sql:
        return {
            **state,
            "rows": [],
            "answer": "No SQL was generated.",
        }

    if not is_safe_sql(sql):
        return {
            **state,
            "rows": [],
            "answer": f"Generated SQL was considered unsafe and was not executed.\nSQL: {sql}",
        }

    with engine.connect() as conn:
        try:
            result = conn.execute(text(sql))
            rows = [dict(row._mapping) for row in result.fetchall()]
        except Exception as e:
            return {
                **state,
                "rows": [],
                "answer": f"Error executing SQL: {e}",
            }

    return {
        **state,
        "rows": rows,
    }


# ----------------- 5) ANSWER NODE ----------------- #
def answer_node(state: DBQAState) -> DBQAState:
    """
    Agent 4: Answer Generator
    Uses LLM to explain the result rows in simple language.
    """
    # If previous step already gave an answer (error/unsafe)
    if state.get("answer") and state["rows"] in (None, [],):
        return state

    client = get_openai_client()

    rows_json = json.dumps(state["rows"], default=str)

    system_prompt = """
You are a senior data analyst.

You will receive:
- The original user question
- The SQL query that was executed
- The resulting rows as JSON

Your job:
- Explain the answer in simple, clear English.
- If there are many rows, summarize instead of listing every detail.
- If there are zero rows, clearly say that no matching data was found.
"""

    user_content = (
        f"Question: {state['question']}\n\n"
        f"SQL executed:\n{state['sql']}\n\n"
        f"Result rows (JSON):\n{rows_json}"
    )

    response = client.chat.completions.create(
        model=settings.gai_model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content},
        ],
    )

    answer = response.choices[0].message.content.strip()

    # Token usage for answer generation
    state["answer_prompt_tokens"] = response.usage.prompt_tokens
    state["answer_completion_tokens"] = response.usage.completion_tokens
    state["answer_total_tokens"] = response.usage.total_tokens

    return {
        **state,
        "answer": answer,
    }


# ----------------- 6) BUILD LANGGRAPH ----------------- #
graph = StateGraph(DBQAState)
graph.add_node("schema", schema_node)
graph.add_node("planner", planner_node)
graph.add_node("executor", executor_node)
graph.add_node("answer", answer_node)

graph.set_entry_point("schema")
graph.add_edge("schema", "planner")
graph.add_edge("planner", "executor")
graph.add_edge("executor", "answer")
graph.add_edge("answer", END)

db_qa_app = graph.compile()

