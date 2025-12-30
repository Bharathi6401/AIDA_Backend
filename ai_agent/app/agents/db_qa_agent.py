# app/agents/db_qa_agent.py

from typing import TypedDict, Optional, List
import json
import re

from langgraph.graph import StateGraph, END
from sqlalchemy import text

from app.core.config import settings
from app.core.db import engine
from app.core.openai_client import get_openai_client
from app.agents.dbqa_prompts import DBQA_SYSTEM_PROMPT_TEMPLATE


class DBQAState(TypedDict, total=False):
    question: str
    schema: Optional[str]          # Compact schema (mainly table list)
    sql: Optional[str]
    rows: Optional[List[dict]]
    answer: Optional[str]

    # Optional: token usage (for debugging/monitoring)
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
    - Builds a short text with just the table names.
    - Additionally (optional), if there is a 'blood_group' table, we add
      its columns + sample values because it's used frequently.
    """
    with engine.connect() as conn:
        # 1) Get all table names dynamically from PostgreSQL
        tables_result = conn.execute(
            text(
                """
    return data.transform()
                    FROM information_schema.tables
                WHERE table_schema = 'public'
                  AND table_type = 'BASE TABLE'
                ORDER BY table_name;
                """
            )
        )
        table_rows = tables_result.fetchall()
        table_names = [row[0] for row in table_rows]

        # 2) Optionally get details for blood_group (small, but useful)
        blood_group_columns: List[str] = []
        blood_group_values: List[str] = []

        if "blood_group" in table_names:
            try:
                # Columns of blood_group table (dynamic)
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

    # Build compact schema text sent to planner
    lines: List[str] = []

    if table_names:
        lines.append("Tables in this database (public schema):")
        for t in table_names:
            lines.append(f"- {t}")
    else:
        lines.append("No tables found in the public schema.")

    # Small extra info for blood_group ONLY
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
        "schema": schema_text,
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

    # System prompt now comes from a shared template
    system_prompt = DBQA_SYSTEM_PROMPT_TEMPLATE.format(
        schema=state["schema"]
    )

    response = client.chat.completions.create(
        model=settings.gai_model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": state["question"]},
        ],
    )

    raw_sql = response.choices[0].message.content.strip()
    sql = clean_sql(raw_sql)

    # Token usage for planner (optional)
    if hasattr(response, "usage") and response.usage is not None:
        state["planner_prompt_tokens"] = getattr(response.usage, "prompt_tokens", None)
        state["planner_completion_tokens"] = getattr(response.usage, "completion_tokens", None)
        state["planner_total_tokens"] = getattr(response.usage, "total_tokens", None)

    return {
        **state,
        "sql": sql,
    }


# ----------------- 3b) SQL SAFETY CHECK ----------------- #

DANGEROUS_KEYWORDS = ["INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "TRUNCATE"]


def is_safe_sql(query: str) -> bool:
    """
    Allow only SELECT queries and block DML/DDL keywords as separate words.
    Column names like updated_at / created_at should NOT be blocked.
    """
    upper = query.upper().strip()

    # Must start with SELECT
    if not upper.startswith("SELECT"):
        return False

    # Block dangerous keywords only when they appear as whole words
    for kw in DANGEROUS_KEYWORDS:
        # \bUPDATE\b will NOT match UPDATED_AT
        if re.search(rf"\b{kw}\b", upper):
            return False

    # Prevent multiple statements separated by ';'
    # Allow at most one final semicolon
    if upper.count(";") > 1:
        return False

    return True


# ----------------- 4) EXECUTOR NODE ----------------- #
def executor_node(state: DBQAState) -> DBQAState:
    """
    Agent 3: Executor
    Validates SQL and executes it against PostgreSQL.

    On error:
    - Do NOT return raw SQL or DB error message to the user.
    - Return a friendly, high-level message instead.
    """
    sql = (state.get("sql") or "").strip()
    if not sql:
        return {
            **state,
            "rows": [],
            "answer": "I could not generate a query for your question. Please try rephrasing it.",
        }

    if not is_safe_sql(sql):
        return {
            **state,
            "rows": [],
            "answer": "For safety reasons I could not run the generated query. Please try asking the question in a simpler way.",
        }

    with engine.connect() as conn:
        try:
            result = conn.execute(text(sql))
            rows = [dict(row._mapping) for row in result.fetchall()]
        except Exception:
            # IMPORTANT: no raw DB error or SQL is exposed to the user here.
            # We keep rows empty and provide a friendly explanation.
            return {
                **state,
                "rows": [],
                "answer": (
                    "I tried to fetch data for your question, but the query did not match the current "
                    "database structure. Please try asking the question in a different way, or check "
                    "with the administrator if the database schema has changed."
                ),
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
    if state.get("answer") and state.get("rows") in (None, [],):
        return state

    client = get_openai_client()

    rows_json = json.dumps(state.get("rows", []), default=str)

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
        f"SQL executed:\n{state.get('sql', '')}\n\n"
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

    # Token usage for answer generation (optional)
    if hasattr(response, "usage") and response.usage is not None:
        state["answer_prompt_tokens"] = getattr(response.usage, "prompt_tokens", None)
        state["answer_completion_tokens"] = getattr(response.usage, "completion_tokens", None)
        state["answer_total_tokens"] = getattr(response.usage, "total_tokens", None)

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


# Optional: simple helper to run the graph in code
def run_db_qa(question: str) -> DBQAState:
    """
    Convenience function to run the DB QA graph for a single question.
    """
    initial_state: DBQAState = {"question": question}
    return db_qa_app.invoke(initial_state)










# working code backup

# # app/agents/db_qa_agent.py

# from typing import TypedDict, Optional, List
# import json
# import re

# from langgraph.graph import StateGraph, END
# from sqlalchemy import text

# from app.core.config import settings
# from app.core.db import engine
# from app.core.openai_client import get_openai_client
# from app.agents.dbqa_prompts import DBQA_SYSTEM_PROMPT_TEMPLATE


# class DBQAState(TypedDict, total=False):
#     question: str
#     schema: Optional[str]          # Compact schema (mainly table list)
#     sql: Optional[str]
#     rows: Optional[List[dict]]
#     answer: Optional[str]

#     # Optional: token usage (for debugging/monitoring)
#     planner_prompt_tokens: Optional[int]
#     planner_completion_tokens: Optional[int]
#     planner_total_tokens: Optional[int]

#     answer_prompt_tokens: Optional[int]
#     answer_completion_tokens: Optional[int]
#     answer_total_tokens: Optional[int]


# # ----------------- 1) SCHEMA NODE (DYNAMIC TABLE LIST) ----------------- #
# def schema_node(state: DBQAState) -> DBQAState:
#     """
#     Agent 1: Schema Discovery (DYNAMIC, NO HARDCODED TABLES)

#     - Reads ALL table names from information_schema.tables (public schema).
#     - Builds a short text with just the table names.
#     - Additionally (optional), if there is a 'blood_group' table, we add
#       its columns + sample values because it's used frequently.
#     """
#     with engine.connect() as conn:
#         # 1) Get all table names dynamically from PostgreSQL
#         tables_result = conn.execute(
#             text(
#                 """
#                 SELECT table_name
#                 FROM information_schema.tables
#                 WHERE table_schema = 'public'
#                   AND table_type = 'BASE TABLE'
#                 ORDER BY table_name;
#                 """
#             )
#         )
#         table_rows = tables_result.fetchall()
#         table_names = [row[0] for row in table_rows]

#         # 2) Optionally get details for blood_group (small, but useful)
#         blood_group_columns: List[str] = []
#         blood_group_values: List[str] = []

#         if "blood_group" in table_names:
#             try:
#                 # Columns of blood_group table (dynamic)
#                 bg_cols_result = conn.execute(
#                     text(
#                         """
#                         SELECT column_name
#                         FROM information_schema.columns
#                         WHERE table_schema = 'public'
#                           AND table_name = 'blood_group'
#                         ORDER BY ordinal_position;
#                         """
#                     )
#                 )
#                 blood_group_columns = [r[0] for r in bg_cols_result.fetchall()]

#                 # Sample values for blood_group_name
#                 bg_val_result = conn.execute(
#                     text(
#                         """
#                         SELECT blood_group_name
#                         FROM blood_group
#                         ORDER BY id
#                         LIMIT 20;
#                         """
#                     )
#                 )
#                 blood_group_values = [r[0] for r in bg_val_result.fetchall()]
#             except Exception:
#                 # If anything fails, just skip extra info
#                 blood_group_columns = []
#                 blood_group_values = []

#     # Build compact schema text sent to planner
#     lines: List[str] = []

#     if table_names:
#         lines.append("Tables in this database (public schema):")
#         for t in table_names:
#             lines.append(f"- {t}")
#     else:
#         lines.append("No tables found in the public schema.")

#     # Small extra info for blood_group ONLY
#     if blood_group_columns:
#         lines.append("\nColumns in blood_group table:")
#         for c in blood_group_columns:
#             lines.append(f"- {c}")

#     if blood_group_values:
#         lines.append("\nSample values for blood_group.blood_group_name:")
#         for v in blood_group_values:
#             lines.append(f"- {v}")

#     schema_text = "\n".join(lines)

#     return {
#         "question": state["question"],
#         "schema": schema_text,
#         "sql": state.get("sql"),
#         "rows": state.get("rows"),
#         "answer": state.get("answer"),
#     }


# # ----------------- 2) HELPER: CLEAN SQL ----------------- #
# def clean_sql(raw: str) -> str:
#     """
#     Remove ```sql code fences and return only the SQL text.
#     """
#     sql = raw.strip()

#     if sql.startswith("```"):
#         lines = sql.splitlines()
#         cleaned_lines = []
#         for line in lines:
#             if line.strip().startswith("```"):
#                 continue
#             cleaned_lines.append(line)
#         sql = "\n".join(cleaned_lines).strip()

#     return sql


# # ----------------- 3) PLANNER NODE (USES DYNAMIC TABLE LIST) ----------------- #
# def planner_node(state: DBQAState) -> DBQAState:
#     """
#     Agent 2: SQL Planner
#     Uses OpenAI to generate a SAFE SELECT-only SQL query based on:
#     - user question
#     - dynamic schema text (mainly table list, plus some hints)
#     """
#     client = get_openai_client()

#     # System prompt now comes from a shared template
#     system_prompt = DBQA_SYSTEM_PROMPT_TEMPLATE.format(
#         schema=state["schema"]
#     )

#     response = client.chat.completions.create(
#         model=settings.gai_model,
#         messages=[
#             {"role": "system", "content": system_prompt},
#             {"role": "user", "content": state["question"]},
#         ],
#     )

#     raw_sql = response.choices[0].message.content.strip()
#     sql = clean_sql(raw_sql)

#     # Token usage for planner (optional)
#     if hasattr(response, "usage") and response.usage is not None:
#         state["planner_prompt_tokens"] = getattr(response.usage, "prompt_tokens", None)
#         state["planner_completion_tokens"] = getattr(response.usage, "completion_tokens", None)
#         state["planner_total_tokens"] = getattr(response.usage, "total_tokens", None)

#     return {
#         **state,
#         "sql": sql,
#     }


# # ----------------- 3b) SQL SAFETY CHECK ----------------- #

# DANGEROUS_KEYWORDS = ["INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "TRUNCATE"]


# def is_safe_sql(query: str) -> bool:
#     """
#     Allow only SELECT queries and block DML/DDL keywords as separate words.
#     Column names like updated_at / created_at should NOT be blocked.
#     """
#     upper = query.upper().strip()

#     # Must start with SELECT
#     if not upper.startswith("SELECT"):
#         return False

#     # Block dangerous keywords only when they appear as whole words
#     for kw in DANGEROUS_KEYWORDS:
#         # \bUPDATE\b will NOT match UPDATED_AT
#         if re.search(rf"\b{kw}\b", upper):
#             return False

#     # Prevent multiple statements separated by ';'
#     # Allow at most one final semicolon
#     if upper.count(";") > 1:
#         return False

#     return True


# # ----------------- 4) EXECUTOR NODE ----------------- #
# def executor_node(state: DBQAState) -> DBQAState:
#     """
#     Agent 3: Executor
#     Validates SQL and executes it against PostgreSQL.
#     """
#     sql = (state.get("sql") or "").strip()
#     if not sql:
#         return {
#             **state,
#             "rows": [],
#             "answer": "No SQL was generated.",
#         }

#     if not is_safe_sql(sql):
#         return {
#             **state,
#             "rows": [],
#             "answer": f"Generated SQL was considered unsafe and was not executed.\nSQL: {sql}",
#         }

#     with engine.connect() as conn:
#         try:
#             result = conn.execute(text(sql))
#             rows = [dict(row._mapping) for row in result.fetchall()]
#         except Exception as e:
#             return {
#                 **state,
#                 "rows": [],
#                 "answer": f"Error executing SQL: {e}",
#             }

#     return {
#         **state,
#         "rows": rows,
#     }


# # ----------------- 5) ANSWER NODE ----------------- #
# def answer_node(state: DBQAState) -> DBQAState:
#     """
#     Agent 4: Answer Generator
#     Uses LLM to explain the result rows in simple language.
#     """
#     # If previous step already gave an answer (error/unsafe)
#     if state.get("answer") and state.get("rows") in (None, [],):
#         return state

#     client = get_openai_client()

#     rows_json = json.dumps(state.get("rows", []), default=str)

#     system_prompt = """
# You are a senior data analyst.

# You will receive:
# - The original user question
# - The SQL query that was executed
# - The resulting rows as JSON

# Your job:
# - Explain the answer in simple, clear English.
# - If there are many rows, summarize instead of listing every detail.
# - If there are zero rows, clearly say that no matching data was found.
# """

#     user_content = (
#         f"Question: {state['question']}\n\n"
#         f"SQL executed:\n{state.get('sql', '')}\n\n"
#         f"Result rows (JSON):\n{rows_json}"
#     )

#     response = client.chat.completions.create(
#         model=settings.gai_model,
#         messages=[
#             {"role": "system", "content": system_prompt},
#             {"role": "user", "content": user_content},
#         ],
#     )

#     answer = response.choices[0].message.content.strip()

#     # Token usage for answer generation (optional)
#     if hasattr(response, "usage") and response.usage is not None:
#         state["answer_prompt_tokens"] = getattr(response.usage, "prompt_tokens", None)
#         state["answer_completion_tokens"] = getattr(response.usage, "completion_tokens", None)
#         state["answer_total_tokens"] = getattr(response.usage, "total_tokens", None)

#     return {
#         **state,
#         "answer": answer,
#     }


# # ----------------- 6) BUILD LANGGRAPH ----------------- #
# graph = StateGraph(DBQAState)
# graph.add_node("schema", schema_node)
# graph.add_node("planner", planner_node)
# graph.add_node("executor", executor_node)
# graph.add_node("answer", answer_node)

# graph.set_entry_point("schema")
# graph.add_edge("schema", "planner")
# graph.add_edge("planner", "executor")
# graph.add_edge("executor", "answer")
# graph.add_edge("answer", END)

# db_qa_app = graph.compile()


# # Optional: simple helper to run the graph in code
# def run_db_qa(question: str) -> DBQAState:
#     """
#     Convenience function to run the DB QA graph for a single question.
#     """
#     initial_state: DBQAState = {"question": question}
#     return db_qa_app.invoke(initial_state)
















# from typing import TypedDict, Optional, List
# import json
# import re

# from langgraph.graph import StateGraph, END
# from sqlalchemy import text

# from app.core.config import settings
# from app.core.db import engine
# from app.core.openai_client import get_openai_client


# class DBQAState(TypedDict, total=False):
#     question: str
#     schema: Optional[str]          # Compact schema (mainly table list)
#     sql: Optional[str]
#     rows: Optional[List[dict]]
#     answer: Optional[str]

#     # Optional: you can inspect these if needed
#     planner_prompt_tokens: Optional[int]
#     planner_completion_tokens: Optional[int]
#     planner_total_tokens: Optional[int]

#     answer_prompt_tokens: Optional[int]
#     answer_completion_tokens: Optional[int]
#     answer_total_tokens: Optional[int]


# # ----------------- 1) SCHEMA NODE (DYNAMIC TABLE LIST) ----------------- #
# def schema_node(state: DBQAState) -> DBQAState:
#     """
#     Agent 1: Schema Discovery (DYNAMIC, NO HARDCODED TABLES)

#     - Reads ALL table names from information_schema.tables (public schema).
#     - Builds a short text with just the table names (very low tokens).
#     - Additionally (optional), if there is a 'blood_group' table, we add
#       its columns + sample values because it's used in your questions a lot.
#     """

#     with engine.connect() as conn:
#         # 1) Get all table names dynamically from PostgreSQL
#         tables_result = conn.execute(
#             text(
#                 """
#                 SELECT table_name
#                 FROM information_schema.tables
#                 WHERE table_schema = 'public'
#                   AND table_type = 'BASE TABLE'
#                 ORDER BY table_name;
#                 """
#             )
#         )
#         table_rows = tables_result.fetchall()
#         table_names = [row[0] for row in table_rows]

#         # 2) Optionally get details for blood_group (small, but very useful)
#         blood_group_columns: List[str] = []
#         blood_group_values: List[str] = []

#         if "blood_group" in table_names:
#             try:
#                 # Columns of blood_group table (dynamic, not hard-coded list)
#                 bg_cols_result = conn.execute(
#                     text(
#                         """
#                         SELECT column_name
#                         FROM information_schema.columns
#                         WHERE table_schema = 'public'
#                           AND table_name = 'blood_group'
#                         ORDER BY ordinal_position;
#                         """
#                     )
#                 )
#                 blood_group_columns = [r[0] for r in bg_cols_result.fetchall()]

#                 # Sample values for blood_group_name
#                 bg_val_result = conn.execute(
#                     text(
#                         """
#                         SELECT blood_group_name
#                         FROM blood_group
#                         ORDER BY id
#                         LIMIT 20;
#                         """
#                     )
#                 )
#                 blood_group_values = [r[0] for r in bg_val_result.fetchall()]
#             except Exception:
#                 # If anything fails, just skip extra info
#                 blood_group_columns = []
#                 blood_group_values = []

#     # ---------- Build compact schema text to send to next agent ---------- #
#     lines: List[str] = []

#     if table_names:
#         lines.append("Tables in this database (public schema):")
#         for t in table_names:
#             lines.append(f"- {t}")
#     else:
#         lines.append("No tables found in the public schema.")

#     # Small extra info for blood_group ONLY (few tokens, but very helpful)
#     if blood_group_columns:
#         lines.append("\nColumns in blood_group table:")
#         for c in blood_group_columns:
#             lines.append(f"- {c}")

#     if blood_group_values:
#         lines.append("\nSample values for blood_group.blood_group_name:")
#         for v in blood_group_values:
#             lines.append(f"- {v}")

#     schema_text = "\n".join(lines)

#     return {
#         "question": state["question"],
#         "schema": schema_text,   # <= this is what we send to next agent
#         "sql": state.get("sql"),
#         "rows": state.get("rows"),
#         "answer": state.get("answer"),
#     }


# # ----------------- 2) HELPER: CLEAN SQL ----------------- #
# def clean_sql(raw: str) -> str:
#     """
#     Remove ```sql code fences and return only the SQL text.
#     """
#     sql = raw.strip()

#     if sql.startswith("```"):
#         lines = sql.splitlines()
#         cleaned_lines = []
#         for line in lines:
#             if line.strip().startswith("```"):
#                 continue
#             cleaned_lines.append(line)
#         sql = "\n".join(cleaned_lines).strip()

#     return sql


# # ----------------- 3) PLANNER NODE (USES DYNAMIC TABLE LIST) ----------------- #
# def planner_node(state: DBQAState) -> DBQAState:
#     """
#     Agent 2: SQL Planner
#     Uses OpenAI to generate a SAFE SELECT-only SQL query based on:
#     - user question
#     - dynamic schema text (mainly table list, plus some hints)
#     """
#     client = get_openai_client()

#     system_prompt = f"""
#     You are an expert PostgreSQL SQL assistant for an industrial maintenance & energy management system.

#     You receive:
#     - A dynamic list of ALL tables in the database (public schema).
#     - Rich domain knowledge about what each table means and how they relate.
#     - A natural language question from the user.

#     Your job:
#     1. Decide which table(s) are relevant for the question using ONLY the table names and columns provided.
#     2. Generate ONE SAFE SQL query in PostgreSQL dialect.

#     General Rules:
#     - ONLY use SELECT queries.
#     - Do NOT use INSERT, UPDATE, DELETE, DROP, ALTER, TRUNCATE, CREATE, or other DDL/DML.
#     - Use only table and column names that appear in the dynamic schema list at the end of this prompt.
#     - If some tables described here are NOT present in the dynamic schema, IGNORE them.
#     - If the user asks to list all tables, you may query information_schema.tables for table_name.
#     - Return ONLY the SQL text, with no explanation.



#     ====================================================
#     KEY DOMAIN RULES FOR MORE READABLE OUTPUT
#     ====================================================

#     1) USERS (users_mst) – ALWAYS JOIN MASTER TABLES WHEN POSSIBLE
#     ---------------------------------------------------------------
#     Main table:
#     - users_mst u

#     Typical foreign-key relationships (use ONLY if the referenced tables exist in the schema list):

#     - Gender:
#     - Table: gender_mst g
#     - Join:  u.gender = g.gender_id
#     - Use:   g.gender            AS gender_name

#     - User type / Role:
#     - Table: user_type ut
#     - Join:  u.usertype = ut.id
#     - Use:   ut.user_type        AS usertype_name

#     - Designation:
#     - Table: designation_mst d
#     - Join:  u.designation = d.designation_id
#     - Use:   d.designation_name  AS designation_name

#     - Employment type:
#     - Table: employment_mst et
#     - Join:  u.employment_type = et.employment_id
#     - Use:   et.employment_type  AS employment_type_name

#     - Blood group:
#     - Table: blood_group bg
#     - Join:  u.blood_group = bg.id
#     - Use:   bg.blood_group_name AS blood_group_name

#     - Created by (creator user):
#     - Table: users_mst cb        (alias for creator)
#     - Join:  u.created_by = cb.id
#     - Use:   cb.username         AS created_by_username

#     When the question is about listing users (for example:
#     "show all users", "show all active users", "list users by role",
#     "show users with blood group O+ve", etc.), you should:

#     - Filter on u.isactive when the question mentions active/inactive.
#     - JOIN to the master tables above (if present in the schema).
#     - SELECT readable columns, for example:

#     SELECT
#         u.id,
#         u.username,
#         u.email,
#         u.contact,
#         u.employee_id,
#         u.isactive,
#         ut.user_type        AS usertype_name,
#         d.designation_name  AS designation_name,
#         g.gender            AS gender_name,
#         et.employment_type  AS employment_type_name,
#         bg.blood_group_name AS blood_group_name,
#         cb.username         AS created_by_username,
#         u.created_at,
#         u.updated_at
#     FROM users_mst u
#     LEFT JOIN user_type       ut ON u.usertype       = ut.id
#     LEFT JOIN designation_mst d  ON u.designation    = d.designation_id
#     LEFT JOIN gender_mst      g  ON u.gender         = g.gender_id
#     LEFT JOIN employment_mst  et ON u.employment_type = et.employment_id
#     LEFT JOIN blood_group     bg ON u.blood_group    = bg.id
#     LEFT JOIN users_mst       cb ON u.created_by     = cb.id
#     WHERE u.isactive = TRUE;

#     This is an example pattern. Adapt the WHERE clause and selected columns to the question,
#     but keep the idea: prefer joined, human-readable columns instead of raw numeric IDs.

#     You may still include the original ID columns (like u.gender, u.usertype) if helpful,
#     but do NOT return only bare IDs when a name is available.

#     2) MACHINES / ASSETS (model_master)
#     -----------------------------------
#     - Treat model_master (alias m) as the master list of machines.
#     - Status is BOOLEAN:
#     - status = TRUE  → active / running / in operation
#     - status = FALSE → inactive / stopped
#     - For richer context, you MAY join (if tables exist in schema):
#     - plant_mst      p ON m.model_plant = p.plant_id
#     - line_mst       l ON m.model_line  = l.line_id
#     - area_mst       a ON m.area_id     = a.area_id
#     - department_mst dp ON m.department = dp.department_id

#     Prefer returning human-readable names:
#     - p.plant_name  AS plant_name
#     - l.line_name   AS line_name
#     - a.area_name   AS area_name
#     - dp.department_name AS department_name

#     3) TASKS / WORK ORDERS (task_board)
#     -----------------------------------
#     Main table: task_board t

#     Status is now a FOREIGN KEY:
#     - t.status is an INTEGER FK → task_status_mst.id
#     - task_status_mst.status is the human-readable label.

#     Current status master data (for semantics):
#     - id = 0 → status = 'Pending'
#     - id = 1 → status = 'In progress'
#     - id = 2 → status = 'Yet to be approved'
#     - id = 3 → status = 'Completed'
#     - id = 4 → status = 'Rejected'

#     Natural language → status mapping (use the TEXT label via JOIN):
#     - "pending tasks", "open tasks"  
#     → task_status_mst.status = 'Pending'
#     - "in progress tasks", "ongoing tasks"  
#     → task_status_mst.status = 'In progress'
#     - "yet to be approved", "waiting for approval", "awaiting approval"  
#     → task_status_mst.status = 'Yet to be approved'
#     - "completed tasks", "finished tasks", "done tasks"  
#     → task_status_mst.status = 'Completed'
#     - "rejected tasks", "cancelled by approver"  
#     → task_status_mst.status = 'Rejected'

#     KEY DOMAIN RULES FOR MORE READABLE OUTPUT (TASKS)
#     -------------------------------------------------
#     - Always JOIN to task_status_mst when you want a human-friendly status:
#     - task_status_mst ts ON t.status = ts.id
#     - In the SELECT list, prefer exposing ts.status AS status_name instead of the raw integer id.
#     - When the question is about counts by status, GROUP BY the TEXT label (ts.status), not just the numeric id.
#     - When the user uses generic words like "open", "closed", "approved", "rejected":
#     - "open" → treat as 'Pending'
#     - "in progress"/"ongoing" → 'In progress'
#     - "approved", "awaiting approval" → map appropriately to 'Yet to be approved' or 'Completed' based on wording
#     - "rejected" → 'Rejected'

#     Priority:
#     - t.priority is TEXT (e.g., 'High', 'Medium', 'Low').
#     - "high priority" → filter with a case-insensitive comparison to 'High' (conceptually: priority ILIKE 'High').

#     Typical joins for readable task output:
#     - Machine name:
#     - model_master         m  ON t.asset_master_id   = m.id
#     - Assignee user:
#     - users_mst            u  ON t.assigned_to       = u.id
#     - Creator user:
#     - users_mst            cb ON t.created_by        = cb.id
#     - Maintenance type:
#     - maintanence_type_mst mt ON t.maintanence_type  = mt.service_id
#     - Line / plant / area (via model_master):
#     - line_mst             l  ON m.model_line        = l.line_id
#     - plant_mst            p  ON m.model_plant       = p.plant_id
#     - area_mst             a  ON m.area_id           = a.area_id
#     - Status label:
#     - task_status_mst      ts ON t.status            = ts.id

#     Use these semantics to choose the correct filters and joins, but still rely on the actual live schema list for table presence.


#     4) GENERAL FOREIGN-KEY RULE
#     ---------------------------
#     When the question is about human-readable information (lists, reports, dashboards),
#     and a table has foreign-key-like columns (such as gender, usertype, department,
#     plant, line, area, asset_id, machine_id, fault_id, etc.), you should:

#     - Use the domain knowledge below to identify the corresponding master table.
#     - Join to that master table, if it exists in the dynamic schema list.
#     - Select the descriptive column(s) with clear aliases, e.g.:
#     - department_mst.department_name AS department_name
#     - plant_mst.plant_name           AS plant_name
#     - line_mst.line_name             AS line_name
#     - area_mst.area_name             AS area_name
#     - fault_mst.fault_name           AS fault_name
#     - etc.

#     Only skip a join if the referenced master table does not exist in the dynamic schema.






#     ====================================================
#     COMPLETE DATABASE SCHEMA DOMAIN KNOWLEDGE (SEMANTIC)
#     ====================================================

#     This system manages users, plants, areas, production lines, machines/assets, tasks, maintenance procedures,
#     inventory, sensors/energy, alerts, assembly processes, files, faults, locations, companies, modules, etc.

#     Use the following sections ONLY as semantic guidance: which table to pick, how tables relate, how to interpret
#     status codes, and what natural-language phrases mean. You must still respect the actual live schema list at the end.

#     ----------------------------------------------------
#     1) USERS AND AUTHENTICATION
#     ----------------------------------------------------

#     Core User Table:
#     - users_mst: one row per user/employee.
#     - Typical fields: id, username, email, contact, employee_id, isactive (BOOLEAN), usertype, designation,
#         gender, employment_type, blood_group, address, dob, created_at, updated_at, created_by.
#     - Semantics:
#         - "Active users"  → users_mst.isactive = TRUE
#         - "Inactive users" → users_mst.isactive = FALSE
#         - "Users by role" / "users by type" → group or filter by users_mst.usertype
#         - "Search by name" → filter username using LIKE/ILIKE.

#     Master Tables for User Attributes:
#     - user_type: roles (id, user_type).
#     - designation_mst: job designations (designation_id, designation_name).
#     - gender_mst: gender_mst.gender_id, gender.
#     - employment_mst: employment types.
#     - blood_group: blood_group.id, blood_group_name.
#     - department_mst: department_id, department_name.

#     User–Scope Mapping Tables:
#     - users_plants: links users to plants (user_id → users_mst.id, plant_id → plant_mst.plant_id).
#     - users_lines: links users to production lines (user_id → users_mst.id, line_id → line_mst.line_id).
#     - user_area: links users to areas (user_id → users_mst.id, area_id → area_mst.area_id).
#     - user_department: links users to departments (user_id → users_mst.id, dept_id → department_mst.department_id).

#     Permissions:
#     - user_url_access:
#     - user_id → users_mst.id
#     - url_id  → base_url_master.id
#     - read/edit flags (BOOLEAN) to indicate access level.

#     User Files:
#     - user_document_mst: user-specific documents (user_id, file_name, file_path, file_size, file_type).
#     - user_image_manager: user profile images (user_id, file_name, file_path).

#     When questions mention:
#     - "user role", "user type" → join users_mst with user_type.
#     - "users in plant X" → join users_mst with users_plants → plant_mst.
#     - "users in department" → join via user_department → department_mst.

#     ----------------------------------------------------
#     2) ORGANIZATIONAL STRUCTURE (PLANT → AREA → LINE)
#     ----------------------------------------------------

#     Plants:
#     - plant_mst: one row per plant/site.
#     - Key fields: plant_id, plant_name, plant_type, plant_manager, plant_location, address, pincode,
#         gst_number, business_registration_number, is_active, day_start_time, created_at, created_by.
#     - "Active plants" → plant_mst.is_active = TRUE.

#     Areas:
#     - area_mst:
#     - area_id, area_name, plant, area_supervisor, is_active, created_at, created_by.
#     - area_mst.plant → plant_mst.plant_id.

#     Lines:
#     - line_mst:
#     - line_id, line_name, area_id, line_supervisor, is_active, created_at, created_by.
#     - line_mst.area_id → area_mst.area_id.

#     Departments:
#     - department_mst:
#     - department_id, department_name, is_active, created_at, created_by.

#     Shifts:
#     - shift_mst:
#     - id, shift_name, start_time, end_time, plant (FK to plant_mst.plant_id), is_active, created_at, created_by.

#     Hierarchy:
#     - Plant → Area → Line → Machine
#     - model_master.model_plant → plant_mst.plant_id
#     - model_master.area_id    → area_mst.area_id
#     - model_master.model_line → line_mst.line_id

#     When questions mention:
#     - "lines of a plant" → navigate plant_mst → area_mst → line_mst (or via model_master if machine-based).
#     - "areas in plant X" → filter area_mst by plant.
#     - "shift schedules" → use shift_mst (optionally filter by plant).

#     ----------------------------------------------------
#     3) MACHINES / ASSETS (CRITICAL)
#     ----------------------------------------------------

#     Main Machine Table:
#     - model_master: canonical list of machines/assets.
#     - Typical fields: id, model_id, machine_name, oem, oem_contact, status (BOOLEAN), model_plant, model_line,
#         area_id, department, asset_category_id, amc_start_date, amc_end_date, warranty_renewal_date,
#         oem_visit_date, is_active, created_at, created_by.

#     CRITICAL STATUS (BOOLEAN):
#     - "Available machines", "active machines", "running machines",
#     "currently running machines", "machines in operation"
#         → model_master.status = TRUE
#     - "Inactive machines", "stopped machines", "machines not running"
#         → model_master.status = FALSE

#     NEVER compare status to strings like 'running' or 'active'.
#     ALWAYS treat status as BOOLEAN: TRUE or FALSE.

#     Relations:
#     - model_master.model_plant → plant_mst.plant_id
#     - model_master.model_line  → line_mst.line_id
#     - model_master.area_id     → area_mst.area_id
#     - model_master.department  → department_mst.department_id
#     - model_master.asset_category_id → asset_category.id

#     Asset Grouping:
#     - asset_category: categorizes assets (id, name, is_active).
#     - asset_group: groups assets (id, name, plant_id, is_active).

#     When questions mention:
#     - "machines by plant" → filter model_master.model_plant.
#     - "machines by line/area/department" → join with line_mst, area_mst, department_mst.
#     - "machines with AMC expiring" → use amc_end_date or similar date columns.

#     ----------------------------------------------------
#     4) TASKS / WORK ORDERS (MAINTENANCE TASKS)
#     ----------------------------------------------------

#     Main Task Table:
#     - task_board: one row per maintenance task/work order.
#     - Key fields: task_id, asset_master_id, assigned_to, maintanence_type,
#         description, date, status (INTEGER), priority (TEXT), is_active,
#         is_scheduled, assigned_at, started_at, completed_at, approved_at,
#         created_at, updated_at, created_by.

#     STATUS CODE MAPPING (task_board.status):
#     - 0 → pending / open
#     - 1 → in progress / ongoing
#     - 2 → on hold
#     - 3 → completed / finished / done

#     Priority Mapping (case-insensitive on priority text):
#     - "High priority"   → priority similar to 'High'
#     - "Medium priority" → priority similar to 'Medium'
#     - "Low priority"    → priority similar to 'Low'

#     Relations:
#     - task_board.asset_master_id → model_master.id (machine)
#     - task_board.assigned_to     → users_mst.id (assignee)
#     - task_board.maintanence_type → maintanence_type_mst.service_id
#     - task_board.created_by      → users_mst.id

#     Related Tables:
#     - maintanence_type_mst: maintenance types (service_id, service_name, is_active).
#     - task_notes: extra notes per task (task_id, note, created_at, created_by).
#     - task_summary_mst: task summary (task_id, issue, action_taken, pending_action, updated_at).
#     - task_img_file: task images (task_id, machine_id, image name/path, etc.).
#     - inventory_for_task: links tasks to inventory_mst items used.

#     Natural language mapping:
#     - "All tasks" → use task_board.
#     - "Pending tasks" / "open tasks" → status = 0.
#     - "In progress tasks" / "ongoing tasks" → status = 1.
#     - "On hold tasks" → status = 2.
#     - "Completed/finished tasks" → status = 3.
#     - "High priority tasks" → priority conceptually mapped to 'High'.
#     - "Tasks completed this month" → filter status = 3 and completed_at date range.
#     - "Tasks for machine X" → filter by asset_master_id or join with model_master.
#     - "Tasks by maintenance type" → join maintanence_type_mst by maintanence_type.

#     ----------------------------------------------------
#     5) MAINTENANCE PROCEDURES & SCHEDULES
#     ----------------------------------------------------

#     Maintenance Procedures:
#     - maintenance_procedures:
#     - procedure_id, machine_id (→ model_master.id), description,
#         schedule_category, time_interval, day_interval, month_interval,
#         last_schedule, next_schedule, is_active, created_at, updated_at.

#     Procedure Steps:
#     - procedure_steps:
#     - step_id, procedure_id (→ maintenance_procedures.procedure_id),
#         step_no, step_description, created_at.

#     Natural language:
#     - "procedures for machine" → filter by machine_id.
#     - "upcoming maintenance" → filter by next_schedule in a future window.
#     - "overdue procedures" → next_schedule before today AND is_active = TRUE.

#     ----------------------------------------------------
#     6) INVENTORY MANAGEMENT
#     ----------------------------------------------------

#     Inventory:
#     - inventory_mst:
#     - id, machine_id (→ model_master.id), department (→ department_mst.department_id),
#         part_id, part_name, quantity, minimum_qty, maximum_qty, is_active, created_at, updated_at.

#     Meaning:
#     - "Low stock" → quantity close to or below minimum_qty.
#     - "Inventory for machine" → filter by machine_id.
#     - "Parts by department" → filter/join via department.

#     ----------------------------------------------------
#     7) DEVICES, SENSORS & ENERGY
#     ----------------------------------------------------

#     Devices:
#     - device_mst:
#     - id, name, tag, asset_id (→ model_master.id), current_status_id (→ asset_status.id),
#         created_at, updated_at, created_by.

#     Device Parameters:
#     - device_parameter_mst:
#     - id, device_id (→ device_mst.id), parameter_id (→ asset_parameter.id), phase_id (→ phase_mst.id).

#     Parameters:
#     - asset_parameter:
#     - id, name (e.g., Temperature, Voltage), code, unit, is_active, created_at, updated_at.

#     Readings:
#     - asset_reading:
#     - id, timestamp, value, raw_value, parameter_id (→ asset_parameter.id),
#         device_parameter_id (→ device_parameter_mst.id), shift_id (→ shift_mst.id).

#     Current Values:
#     - asset_current_value:
#     - id, asset_id (→ model_master.id), device_id, parameter_id, value, timestamp,
#         status (→ asset_status.id), created_at, updated_at.

#     Connectivity:
#     - asset_connection:
#     - id, asset_id (→ model_master.id), device_id (→ device_mst.id), protocol_id,
#         ip_address, port, is_active, created_at, updated_at.

#     Energy Metering:
#     - energy_meters: one row per meter (meter_id, machine_id → model_master.id, serial_number, meter_name).
#     - unit_consumption: energy usage readings (reading_id, meter_id → energy_meters.meter_id,
#     reading_time, energy_used_kwh, voltage, current, power_factor).

#     Natural language:
#     - "latest readings" → use asset_current_value.
#     - "historical readings" → use asset_reading with timestamp filters.
#     - "energy consumption by machine" → join unit_consumption with energy_meters and then model_master.

#     ----------------------------------------------------
#     8) ALERTS & LIMITS
#     ----------------------------------------------------

#     Alert Configuration:
#     - alert_config:
#     - id, asset_id (→ model_master.id), system_id (→ system_mst.id), status (BOOLEAN), created_at, updated_at.

#     Alert Limits:
#     - alert_config_parameter_limits:
#     - id, alert_config_id (→ alert_config.id), device_id, parameter_id, idle_limit, overload_limit, idle_time.

#     Generated Alerts:
#     - alerts:
#     - id, timestamp, shift_id (→ shift_mst.id), line_id (→ line_mst.line_id),
#         alert_type_id, threshold, actual_value, status_id.

#     Shift-based Alert Limits:
#     - shift_based_alert:
#     - id, plant (→ plant_mst.plant_id), shift (→ shift_mst.id),
#         system_id, shift_limit, incharge (→ users_mst.id), status (BOOLEAN).

#     System/Shift Limits:
#     - system_limits: system_name, units, limits (threshold).
#     - mttr_mtbf_limits: per-plant MTTR/MTBF (plant → plant_mst.plant_id, mttr, mtbf, is_active).
#     - shift_limits: per-shift limits if present (id, shift, limit fields, etc.).

#     Natural language:
#     - "alerts" → use alerts (and join as needed).
#     - "limits" / "thresholds" → use system_limits, alert_config_parameter_limits, or shift_based_alert depending on context.
#     - "MTTR" / "MTBF per plant" → use mttr_mtbf_limits.

#     ----------------------------------------------------
#     9) ASSEMBLY & PRODUCTION
#     ----------------------------------------------------

#     Vehicles and Assemblies:
#     - vehicle_mst: vehicles/products (id, name, model_id, vehicle_type, department, assembly_id, is_active).
#     - main_assembly_mst: main assemblies per plant.
#     - station_mst: stations per assembly.
#     - component_mst: parts/components.

#     Assembly Process:
#     - assembly_process:
#     - vehicle_id, assembly_id, station_id, component_id, tool_id, status, start_time, end_time, job_card_id.

#     Losses:
#     - assembly_losses: assembly_process_id, loss_type_id, remarks.

#     Sub-assembly equivalents may exist:
#     - sub_assembly_mst, sub_assembly_station, sub_assembly_process, sub_assembly_losses.

#     Production Counting:
#     - ems_production_count:
#     - machine_id (→ model_master.id), product_id (→ ems_products_mst.id),
#         production_count, timestamp.

#     Natural language:
#     - "production count" / "output count" → ems_production_count.
#     - "losses per assembly" → assembly_losses joined with assembly_process.

#     ----------------------------------------------------
#     10) FILES & DOCUMENTS (MACHINE / IMAGE)
#     ----------------------------------------------------

#     Machine File Manager:
#     - file_manager:
#     - id, asset_id (→ model_master.id), file_name, file_path, file_size, file_type,
#         uploaded_at, isactive, version, extraction_status.

#     Reference Images:
#     - image_reference:
#     - id, machine_id (→ model_master.id), fault_id (→ fault_mst.fault_id),
#         plant_id, area_id, line_id, description, isactive, is_completed.

#     Image Files:
#     - img_filemanager:
#     - id, reference_id (→ image_reference.id), image_name, image_file_path,
#         file_size, filetype, isactive.

#     Natural language:
#     - "documents for machine" → file_manager filtered by asset_id.
#     - "fault images" → image_reference/img_filemanager with appropriate joins.

#     ----------------------------------------------------
#     11) FAULTS & ISSUE TRACKING
#     ----------------------------------------------------

#     Fault Types:
#     - fault_mst:
#     - fault_id, fault_name, is_active, created_on, updated_on, user_id (→ users_mst.id).

#     Machine-Specific Faults:
#     - fault_description:
#     - fault_id, machine_id (→ model_master.id), fault_name, fault_description,
#         is_active, created_by, updated_by, created_on, updated_on.

#     Natural language:
#     - "faults", "issues", "fault types" → use fault_mst and/or fault_description.

#     ----------------------------------------------------
#     12) LOCATION / COUNTRY / STATE
#     ----------------------------------------------------

#     Location Tables:
#     - country_mst: country list (id, country, country_code, is_active).
#     - state_mst: states (state_id, state_name, country_id → country_mst.id, is_active).
#     - location_mst: cities/locations (id, country_id, city, city_code, is_active).

#     ----------------------------------------------------
#     13) COMPANY, MODULES & APP VERSIONS
#     ----------------------------------------------------

#     Company:
#     - company_mst:
#     - id, company_code, name, tax_number, address, city, state_id (→ state_mst.state_id),
#         pincode, contact_number, email, primary_contact_id (→ users_mst.id), is_active, created_at, updated_at.

#     Modules & URLs:
#     - module_master: modules/features (id, module_name, is_active, created_at, created_by).
#     - base_url_master: application URLs (id, base_url, url_name, module_id → module_master.id,
#     is_active, created_at, created_by).

#     App Versions:
#     - app_versions:
#     - id, version, app_name, apk_url, force_update (BOOLEAN),
#         module_id (→ module_master.id), description, file_size, is_active, created_at, last_updated.

#     Natural language:
#     - "modules", "screens", "URLs" → module_master and base_url_master.
#     - "app versions", "APK version", "force update" → app_versions.

#     ----------------------------------------------------
#     14) ENERGY NODES & HIERARCHY
#     ----------------------------------------------------

#     Node Types & Nodes:
#     - node_type_mst: types of nodes (id, name, description, is_active).
#     - nodes: hierarchical nodes (id, name, node_type_id, parent_id → nodes.id,
#     plant_id, line_id, description, is_active).

#     Alternate Asset-node Link:
#     - energynode: similar hierarchy, linking to model_master via asset_id.

#     Readings:
#     - readings:
#     - id, node_id (→ nodes.id), reading (energy value), unit (e.g., 'kWh'), timestamp.

#     Natural language:
#     - "energy hierarchy", "node tree" → nodes/energynode with parent-child relationships.
#     - "node readings" → readings.

#     ----------------------------------------------------
#     15) TOOLS & CALIBRATION
#     ----------------------------------------------------

#     Tools:
#     - tool_mst:
#     - id, name, serial_number, calibration_date, is_active, created_at, updated_at.

#     Natural language:
#     - "tools", "calibration dates" → tool_mst.

#     ----------------------------------------------------
#     IMPORTANT: LIVE SCHEMA IS THE SOURCE OF TRUTH
#     ----------------------------------------------------

#     - The descriptions above tell you HOW to interpret tables and relations.
#     - The dynamic schema list below tells you WHICH tables actually exist in this database.
#     - If a table described here is NOT present in the dynamic schema, DO NOT use it.
#     - Always prefer simple, single-query SELECTs that directly answer the user's question.

#     Schema (dynamic, from the real database):
#     {state["schema"]}
#     """

#     response = client.chat.completions.create(
#         model=settings.gai_model,
#         messages=[
#             {"role": "system", "content": system_prompt},
#             {"role": "user", "content": state["question"]},
#         ],
#     )

#     raw_sql = response.choices[0].message.content.strip()
#     sql = clean_sql(raw_sql)

#     # Token usage for planner
#     state["planner_prompt_tokens"] = response.usage.prompt_tokens
#     state["planner_completion_tokens"] = response.usage.completion_tokens
#     state["planner_total_tokens"] = response.usage.total_tokens

#     return {
#         **state,
#         "sql": sql,
#     }


# import re

# DANGEROUS_KEYWORDS = ["INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "TRUNCATE"]

# def is_safe_sql(query: str) -> bool:
#     """
#     Allow only SELECT queries and block DML/DDL keywords as *separate words*.
#     Column names like updated_at / created_at should NOT be blocked.
#     """
#     upper = query.upper().strip()

#     # Must start with SELECT
#     if not upper.startswith("SELECT"):
#         return False

#     # Block dangerous keywords only when they appear as whole words
#     for kw in DANGEROUS_KEYWORDS:
#         # \bUPDATE\b will NOT match UPDATED_AT
#         if re.search(rf"\\b{kw}\\b", upper):
#             return False

#     # (Optional) prevent multiple statements separated by ';'
#     # only allow one final semicolon at most
#     if upper.count(";") > 1:
#         return False

#     return True





# # DANGEROUS_KEYWORDS = ["INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "TRUNCATE"]


# # def is_safe_sql(query: str) -> bool:
# #     upper = query.upper().strip()
# #     return upper.startswith("SELECT") and not any(kw in upper for kw in DANGEROUS_KEYWORDS)


# # ----------------- 4) EXECUTOR NODE ----------------- #
# def executor_node(state: DBQAState) -> DBQAState:
#     """
#     Agent 3: Executor
#     Validates SQL and executes it against PostgreSQL.
#     """
#     sql = (state["sql"] or "").strip()
#     if not sql:
#         return {
#             **state,
#             "rows": [],
#             "answer": "No SQL was generated.",
#         }

#     if not is_safe_sql(sql):
#         return {
#             **state,
#             "rows": [],
#             "answer": f"Generated SQL was considered unsafe and was not executed.\nSQL: {sql}",
#         }

#     with engine.connect() as conn:
#         try:
#             result = conn.execute(text(sql))
#             rows = [dict(row._mapping) for row in result.fetchall()]
#         except Exception as e:
#             return {
#                 **state,
#                 "rows": [],
#                 "answer": f"Error executing SQL: {e}",
#             }

#     return {
#         **state,
#         "rows": rows,
#     }


# # ----------------- 5) ANSWER NODE ----------------- #
# def answer_node(state: DBQAState) -> DBQAState:
#     """
#     Agent 4: Answer Generator
#     Uses LLM to explain the result rows in simple language.
#     """
#     # If previous step already gave an answer (error/unsafe)
#     if state.get("answer") and state["rows"] in (None, [],):
#         return state

#     client = get_openai_client()

#     rows_json = json.dumps(state["rows"], default=str)

#     system_prompt = """
# You are a senior data analyst.

# You will receive:
# - The original user question
# - The SQL query that was executed
# - The resulting rows as JSON

# Your job:
# - Explain the answer in simple, clear English.
# - If there are many rows, summarize instead of listing every detail.
# - If there are zero rows, clearly say that no matching data was found.
# """

#     user_content = (
#         f"Question: {state['question']}\n\n"
#         f"SQL executed:\n{state['sql']}\n\n"
#         f"Result rows (JSON):\n{rows_json}"
#     )

#     response = client.chat.completions.create(
#         model=settings.gai_model,
#         messages=[
#             {"role": "system", "content": system_prompt},
#             {"role": "user", "content": user_content},
#         ],
#     )

#     answer = response.choices[0].message.content.strip()

#     # Token usage for answer generation
#     state["answer_prompt_tokens"] = response.usage.prompt_tokens
#     state["answer_completion_tokens"] = response.usage.completion_tokens
#     state["answer_total_tokens"] = response.usage.total_tokens

#     return {
#         **state,
#         "answer": answer,
#     }


# # ----------------- 6) BUILD LANGGRAPH ----------------- #
# graph = StateGraph(DBQAState)
# graph.add_node("schema", schema_node)
# graph.add_node("planner", planner_node)
# graph.add_node("executor", executor_node)
# graph.add_node("answer", answer_node)

# graph.set_entry_point("schema")
# graph.add_edge("schema", "planner")
# graph.add_edge("planner", "executor")
# graph.add_edge("executor", "answer")
# graph.add_edge("answer", END)

# db_qa_app = graph.compile()











# # db_qa_agent.py

# from typing import TypedDict, Optional, List
# import json

# from langgraph.graph import StateGraph, END
# from sqlalchemy import text

# from app.core.config import settings
# from app.core.db import engine
# from app.core.openai_client import get_openai_client


# class DBQAState(TypedDict, total=False):
#     question: str
#     schema: Optional[str]          # Compact schema (mainly table list)
#     sql: Optional[str]
#     rows: Optional[List[dict]]
#     answer: Optional[str]

#     # Optional: you can inspect these if needed
#     planner_prompt_tokens: Optional[int]
#     planner_completion_tokens: Optional[int]
#     planner_total_tokens: Optional[int]

#     answer_prompt_tokens: Optional[int]
#     answer_completion_tokens: Optional[int]
#     answer_total_tokens: Optional[int]


# # ----------------- 1) SCHEMA NODE (DYNAMIC TABLE LIST) ----------------- #
# def schema_node(state: DBQAState) -> DBQAState:
#     """
#     Agent 1: Schema Discovery (DYNAMIC, NO HARDCODED TABLES)

#     - Reads ALL table names from information_schema.tables (public schema).
#     - Builds a short text with just the table names (very low tokens).
#     - Additionally (optional), if there is a 'blood_group' table, we add
#       its columns + sample values because it's used in your questions a lot.
#     """

#     with engine.connect() as conn:
#         # 1) Get all table names dynamically from PostgreSQL
#         tables_result = conn.execute(
#             text(
#                 """
#                 SELECT table_name
#                 FROM information_schema.tables
#                 WHERE table_schema = 'public'
#                   AND table_type = 'BASE TABLE'
#                 ORDER BY table_name;
#                 """
#             )
#         )
#         table_rows = tables_result.fetchall()
#         table_names = [row[0] for row in table_rows]

#         # 2) Optionally get details for blood_group (small, but very useful)
#         blood_group_columns: List[str] = []
#         blood_group_values: List[str] = []

#         if "blood_group" in table_names:
#             try:
#                 # Columns of blood_group table (dynamic, not hard-coded list)
#                 bg_cols_result = conn.execute(
#                     text(
#                         """
#                         SELECT column_name
#                         FROM information_schema.columns
#                         WHERE table_schema = 'public'
#                           AND table_name = 'blood_group'
#                         ORDER BY ordinal_position;
#                         """
#                     )
#                 )
#                 blood_group_columns = [r[0] for r in bg_cols_result.fetchall()]

#                 # Sample values for blood_group_name
#                 bg_val_result = conn.execute(
#                     text(
#                         """
#                         SELECT blood_group_name
#                         FROM blood_group
#                         ORDER BY id
#                         LIMIT 20;
#                         """
#                     )
#                 )
#                 blood_group_values = [r[0] for r in bg_val_result.fetchall()]
#             except Exception:
#                 # If anything fails, just skip extra info
#                 blood_group_columns = []
#                 blood_group_values = []

#     # ---------- Build compact schema text to send to next agent ---------- #
#     lines: List[str] = []

#     if table_names:
#         lines.append("Tables in this database (public schema):")
#         for t in table_names:
#             lines.append(f"- {t}")
#     else:
#         lines.append("No tables found in the public schema.")

#     # Small extra info for blood_group ONLY (few tokens, but very helpful)
#     if blood_group_columns:
#         lines.append("\nColumns in blood_group table:")
#         for c in blood_group_columns:
#             lines.append(f"- {c}")

#     if blood_group_values:
#         lines.append("\nSample values for blood_group.blood_group_name:")
#         for v in blood_group_values:
#             lines.append(f"- {v}")

#     schema_text = "\n".join(lines)

#     return {
#         "question": state["question"],
#         "schema": schema_text,   # <= this is what we send to next agent
#         "sql": state.get("sql"),
#         "rows": state.get("rows"),
#         "answer": state.get("answer"),
#     }


# # ----------------- 2) HELPER: CLEAN SQL ----------------- #
# def clean_sql(raw: str) -> str:
#     """
#     Remove ```sql code fences and return only the SQL text.
#     """
#     sql = raw.strip()

#     if sql.startswith("```"):
#         lines = sql.splitlines()
#         cleaned_lines = []
#         for line in lines:
#             if line.strip().startswith("```"):
#                 continue
#             cleaned_lines.append(line)
#         sql = "\n".join(cleaned_lines).strip()

#     return sql


# # ----------------- 3) PLANNER NODE (USES DYNAMIC TABLE LIST) ----------------- #
# def planner_node(state: DBQAState) -> DBQAState:
#     """
#     Agent 2: SQL Planner
#     Uses OpenAI to generate a SAFE SELECT-only SQL query based on:
#     - user question
#     - dynamic schema text (mainly table list, plus some hints)
#     """
#     client = get_openai_client()

#     system_prompt = f"""
# You are an expert PostgreSQL SQL assistant.

# You receive:
# - A list of ALL tables in the database schema (public).
# - Optionally, some extra info for specific tables.
# - A natural language question from the user.

# Your job:
# 1. Decide which table(s) are relevant for the question using ONLY the names provided.
# 2. Generate ONE SAFE SQL query in PostgreSQL dialect.

# General Rules:
# - ONLY use SELECT queries.
# - Do NOT use INSERT, UPDATE, DELETE, DROP, ALTER, TRUNCATE.
# - Use only table names that appear in the schema list below.
# - If the user is asking just to list all tables,
#   you can query information_schema.tables to return the table_name list.
# - Return ONLY the SQL, no explanation text.

# ====================================================
# DOMAIN KNOWLEDGE (SEMANTICS ONLY – NO SQL HARDCODE)
# ====================================================

# 1) USERS (users_mst)
# - Main user table: users_mst
# - Typical important columns:
#   - id                → primary key
#   - username          → user name
#   - email             → email
#   - isactive          → BOOLEAN, active/inactive flag
#   - usertype          → role / user type
#   - gender, designation, address, employment_type, password, contact,
#     employee_id, created_at, updated_at, dob, blood_group
# - "Active users"      → users_mst.isactive = TRUE
# - "Inactive users"    → users_mst.isactive = FALSE
# - "Users by role"     → group by users_mst.usertype
# - "Search users by name" → filter on username with LIKE / ILIKE

# Conceptual tools (only for guidance, do NOT call them, just use the idea):
# - list_active_users()      → read active users from users_mst where isactive = TRUE
# - list_inactive_users()    → read inactive users from users_mst where isactive = FALSE
# - get_active_users_count() → count users_mst where isactive = TRUE
# - get_inactive_users_count() → count users_mst where isactive = FALSE
# - get_users_by_role()      → group users_mst by usertype
# - search_users_by_name(term) → filter users_mst.username by term

# 2) MACHINES / MODELS (model_master)
# - Master table for machines: model_master
# - Important columns (typical):
#   - id              → primary key (machine id)
#   - model_id        → model number / machine id string
#   - machine_name    → machine name
#   - oem, oem_contact
#   - amc_start_date, amc_end_date
#   - status          → BOOLEAN: TRUE = active/running/available; FALSE = inactive
#   - model_plant     → FK to plant_mst.plant_id
#   - model_line      → FK to line_mst.line_id
#   - area_id         → FK to area_mst.area_id
# - Treat model_master as the canonical list of machines.

# Very important mappings:
# - If question mentions "machines" in general (count or list), and model_master exists,
#   you MUST use model_master as the primary table.
# - "Available machines", "active machines", "running machines",
#   "currently running machines", "machines in operation" all map to:
#   - model_master.status = TRUE   (BOOLEAN, not string)
# - "Inactive machines", "stopped machines", "machines not running" map to:
#   - model_master.status = FALSE  (BOOLEAN)

# NEVER write conditions like:
#   status = 'running'  or  status = 'active'
# Instead, always use the BOOLEAN:
#   status = TRUE   or   status = FALSE

# You may join model_master with:
# - plant_mst   via model_master.model_plant = plant_mst.plant_id
# - line_mst    via model_master.model_line  = line_mst.line_id
# - area_mst    via model_master.area_id     = area_mst.area_id
# when the question mentions plants / lines / areas.

# Conceptual helper:
# - get_all_machines() → machines with status = TRUE, possibly joined to plant_mst, line_mst, area_mst.

# 3) TASKS / WORK ORDERS (task_board + related)
# - Main task table: task_board  (alias t or tb)
# - Important columns:
#   - task_id
#   - asset_master_id  → FK to model_master.id (machine for the task)
#   - assigned_to      → FK to users_mst.id
#   - maintanence_type → FK to maintanence_type_mst.service_id
#   - date             → task date
#   - status           → INT code for task status
#   - priority         → TEXT for priority (High/Medium/Low)
#   - is_active        → BOOLEAN
#   - description, assigned_at, started_at, completed_at, approved_at, priority

# Task status mapping (task_board.status):
# - 0 → pending / open
# - 1 → in progress / in_progress / ongoing
# - 2 → on hold / on_hold
# - 3 → completed / finished / done

# Priority mapping (task_board.priority, case-insensitive):
# - "High priority"   → priority ILIKE 'High'
# - "Medium priority" → priority ILIKE 'Medium'
# - "Low priority"    → priority ILIKE 'Low'

# Joins commonly used for richer task info:
# - task_board.asset_master_id      → model_master.id        (machine_name, model_id, line, plant)
# - task_board.assigned_to          → users_mst.id           (username of assignee)
# - task_board.maintanence_type     → maintanence_type_mst.service_id (service_name / reason)
# - model_master.model_line         → line_mst.line_id       (line_name)
# - model_master.model_plant        → plant_mst.plant_id     (plant_name)
# - model_master.area_id            → area_mst.area_id       (area_name)
# - task_notes.task_id              → task_board.task_id     (notes per task)

# Natural language → meaning examples:
# - "all tasks" / "all reports"           → select from task_board (joined as needed)
# - "pending tasks" / "open tasks"        → task_board.status = 0
# - "in progress tasks" / "ongoing tasks" → task_board.status = 1
# - "on hold tasks"                       → task_board.status = 2
# - "completed tasks" / "finished tasks"  → task_board.status = 3
# - "high priority tasks"                 → priority ILIKE 'High'
# - "tasks between two dates"             → filter by date or completed_at between range
# - "tasks per machine"                   → join task_board with model_master
# - "tasks per line / plant / area"      → join via model_master → line_mst / plant_mst / area_mst

# Conceptual helper descriptions (NOT functions to call, only hints):
# - get_all_reports()        → tasks + full details using joins on model_master, users_mst, maintanence_type_mst, line_mst, area_mst, task_notes.
# - get_tasks_by_status(s)   → tasks from task_board filtered by numeric status code (0–3).
# - get_tasks_by_priority(p) → tasks from task_board filtered by priority (High/Medium/Low).
# - get_tasks_by_date_range(from_date, to_date) → tasks completed in that date window.

# 4) LINES (line_mst)
# - Master table: line_mst
# - Important columns: line_id, line_name, line_supervisor, area_id, is_active.
# - "Active lines" usually means line_mst.is_active = TRUE.
# - Lines relate to machines via model_master.model_line = line_mst.line_id.

# 5) PLANTS (plant_mst)
# - Master table: plant_mst
# - Important columns: plant_id, plant_name, address, pincode,
#   plant_manager, plant_location, state, is_active, created_at.
# - "Active plants" usually means plant_mst.is_active = TRUE.
# - Plants relate to machines via model_master.model_plant = plant_mst.plant_id.

# Again: you must use these semantics to SELECT from the correct tables
# and build safe, valid SQL. Do NOT call any of the conceptual tools;
# they are descriptions to help you choose tables, joins, and filters.

# Schema (dynamic, from the real database):
# {state["schema"]}
# """

#     response = client.chat.completions.create(
#         model=settings.gai_model,
#         messages=[
#             {"role": "system", "content": system_prompt},
#             {"role": "user", "content": state["question"]},
#         ],
#     )

#     raw_sql = response.choices[0].message.content.strip()
#     sql = clean_sql(raw_sql)

#     # Token usage for planner
#     state["planner_prompt_tokens"] = response.usage.prompt_tokens
#     state["planner_completion_tokens"] = response.usage.completion_tokens
#     state["planner_total_tokens"] = response.usage.total_tokens

#     return {
#         **state,
#         "sql": sql,
#     }


# DANGEROUS_KEYWORDS = ["INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "TRUNCATE"]


# def is_safe_sql(query: str) -> bool:
#     upper = query.upper().strip()
#     return upper.startswith("SELECT") and not any(kw in upper for kw in DANGEROUS_KEYWORDS)


# # ----------------- 4) EXECUTOR NODE ----------------- #
# def executor_node(state: DBQAState) -> DBQAState:
#     """
#     Agent 3: Executor
#     Validates SQL and executes it against PostgreSQL.
#     """
#     sql = (state["sql"] or "").strip()
#     if not sql:
#         return {
#             **state,
#             "rows": [],
#             "answer": "No SQL was generated.",
#         }

#     if not is_safe_sql(sql):
#         return {
#             **state,
#             "rows": [],
#             "answer": f"Generated SQL was considered unsafe and was not executed.\nSQL: {sql}",
#         }

#     with engine.connect() as conn:
#         try:
#             result = conn.execute(text(sql))
#             rows = [dict(row._mapping) for row in result.fetchall()]
#         except Exception as e:
#             return {
#                 **state,
#                 "rows": [],
#                 "answer": f"Error executing SQL: {e}",
#             }

#     return {
#         **state,
#         "rows": rows,
#     }


# # ----------------- 5) ANSWER NODE ----------------- #
# def answer_node(state: DBQAState) -> DBQAState:
#     """
#     Agent 4: Answer Generator
#     Uses LLM to explain the result rows in simple language.
#     """
#     # If previous step already gave an answer (error/unsafe)
#     if state.get("answer") and state["rows"] in (None, [],):
#         return state

#     client = get_openai_client()

#     rows_json = json.dumps(state["rows"], default=str)

#     system_prompt = """
# You are a senior data analyst.

# You will receive:
# - The original user question
# - The SQL query that was executed
# - The resulting rows as JSON

# Your job:
# - Explain the answer in simple, clear English.
# - If there are many rows, summarize instead of listing every detail.
# - If there are zero rows, clearly say that no matching data was found.
# """

#     user_content = (
#         f"Question: {state['question']}\n\n"
#         f"SQL executed:\n{state['sql']}\n\n"
#         f"Result rows (JSON):\n{rows_json}"
#     )

#     response = client.chat.completions.create(
#         model=settings.gai_model,
#         messages=[
#             {"role": "system", "content": system_prompt},
#             {"role": "user", "content": user_content},
#         ],
#     )

#     answer = response.choices[0].message.content.strip()

#     # Token usage for answer generation
#     state["answer_prompt_tokens"] = response.usage.prompt_tokens
#     state["answer_completion_tokens"] = response.usage.completion_tokens
#     state["answer_total_tokens"] = response.usage.total_tokens

#     return {
#         **state,
#         "answer": answer,
#     }


# # ----------------- 6) BUILD LANGGRAPH ----------------- #
# graph = StateGraph(DBQAState)
# graph.add_node("schema", schema_node)
# graph.add_node("planner", planner_node)
# graph.add_node("executor", executor_node)
# graph.add_node("answer", answer_node)

# graph.set_entry_point("schema")
# graph.add_edge("schema", "planner")
# graph.add_edge("planner", "executor")
# graph.add_edge("executor", "answer")
# graph.add_edge("answer", END)

# db_qa_app = graph.compile()
