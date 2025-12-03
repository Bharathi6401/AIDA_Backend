# app/main.py

from fastapi import FastAPI, Response
from pydantic import BaseModel

from app.core.config import settings
from app.core.db import db_health_check
from app.agents.db_qa_agent import db_qa_app

import io
import csv
from docx import Document
from openpyxl import Workbook
from datetime import datetime, date, time
from typing import Any, List, Dict


app = FastAPI(
    title="Live DB Analytics AI Agent",
    version=settings.app_version,
)


# ----------------------------------------------------
# REQUEST / RESPONSE MODELS
# ----------------------------------------------------
class DBChatRequest(BaseModel):
    question: str


class DBChatResponse(BaseModel):
    sql: str | None = None
    rows: list[dict] | None = None
    answer: str

    planner_prompt_tokens: int | None = None
    planner_completion_tokens: int | None = None
    planner_total_tokens: int | None = None

    answer_prompt_tokens: int | None = None
    answer_completion_tokens: int | None = None
    answer_total_tokens: int | None = None


# ----------------------------------------------------
# HEALTH ENDPOINTS
# ----------------------------------------------------
@app.get("/health")
def health_check():
    return {"status": "ok", "service": "live-db-analytics-agent"}


@app.get("/db-health")
def db_health():
    return {"database": "ok" if db_health_check() else "error"}


# ----------------------------------------------------
# DETECT USER REQUEST FOR DOWNLOAD (NO HARDCODED TABLES)
# ----------------------------------------------------
def detect_export_intent(question: str):
    """
    Decide whether the user wants a file download and which type.
    Purely based on natural language in the question.
    """
    q = question.lower()

    # If no export-type words, treat as normal QA
    if not any(word in q for word in ["download", "export", "file", "save"]):
        return False, None

    # Try to infer format
    if "excel" in q or "xlsx" in q:
        return True, "xlsx"

    if "csv" in q:
        return True, "csv"

    if "doc" in q or "word" in q:
        return True, "docx"

    # Default if user said "download/export" but no format
    return True, "docx"


# ----------------------------------------------------
# NORMALIZATION FOR EXCEL (FIX TZ DATETIME ISSUE)
# ----------------------------------------------------
def normalize_for_excel(value: Any) -> Any:
    """
    Make sure values are safe for openpyxl / Excel:
    - Strip timezone from datetime/time (Excel does NOT support tz-aware).
    - Allow basic types as-is.
    - Fallback: convert to string.
    """
    if isinstance(value, (datetime, time)):
        if value.tzinfo is not None:
            return value.replace(tzinfo=None)
        return value

    if isinstance(value, date):
        # date has no tzinfo, safe
        return value

    if isinstance(value, (int, float, str, bool)) or value is None:
        return value

    # Anything else (Decimal, dict, list, etc.)
    return str(value)


# ----------------------------------------------------
# GENERATORS (NO HARDCODED COLUMNS)
# ----------------------------------------------------
def make_docx(rows: List[Dict[str, Any]]) -> bytes:
    doc = Document()
    doc.add_heading("Database Export", level=1)

    if not rows:
        doc.add_paragraph("No data found.")
    else:
        # Header row
        table = doc.add_table(rows=1, cols=len(rows[0]))
        hdr = table.rows[0].cells
        columns = list(rows[0].keys())
        for i, col in enumerate(columns):
            hdr[i].text = col

        # Data rows
        for row in rows:
            row_cells = table.add_row().cells
            for i, col in enumerate(columns):
                v = row.get(col)
                row_cells[i].text = "" if v is None else str(v)

    mem = io.BytesIO()
    doc.save(mem)
    mem.seek(0)
    return mem.getvalue()


def make_csv(rows: List[Dict[str, Any]]) -> bytes:
    mem = io.StringIO()

    if rows:
        columns = list(rows[0].keys())
        writer = csv.DictWriter(mem, fieldnames=columns)
        writer.writeheader()
        for row in rows:
            # Convert non-serializable values safely to str
            safe_row = {k: ("" if v is None else str(v)) for k, v in row.items()}
            writer.writerow(safe_row)

    return mem.getvalue().encode("utf-8")


def make_xlsx(rows: List[Dict[str, Any]]) -> bytes:
    """
    Create an Excel workbook from DB rows.
    Uses normalize_for_excel() so tz-aware datetimes don't crash openpyxl.
    """
    wb = Workbook()
    ws = wb.active
    ws.title = "Report"

    if rows:
        columns = list(rows[0].keys())
        # Header row
        ws.append(columns)

        # Data rows
        for row in rows:
            excel_row = [normalize_for_excel(row.get(col)) for col in columns]
            ws.append(excel_row)

    mem = io.BytesIO()
    wb.save(mem)
    mem.seek(0)
    return mem.getvalue()


# ----------------------------------------------------
# MAIN ENDPOINT (SINGLE /agent/report, NO HARDCODED TABLES)
# ----------------------------------------------------
@app.post("/agent/report")
def db_chat_endpoint(payload: DBChatRequest):

    # 1) Detect if the user wants a file download
    want_export, file_type = detect_export_intent(payload.question)

    # 2) Run the full DB QA pipeline (schema → planner → executor → answer)
    result = db_qa_app.invoke(
        {
            "question": payload.question,
            "schema": None,
            "sql": None,
            "rows": None,
            "answer": None,
        }
    )

    sql = result.get("sql")
    rows = result.get("rows") or []
    answer = result.get("answer") or "No answer generated."

    # 3) NORMAL JSON RESPONSE (no download requested)
    if not want_export:
        return DBChatResponse(
            sql=sql,
            rows=rows,
            answer=answer,
            planner_prompt_tokens=result.get("planner_prompt_tokens"),
            planner_completion_tokens=result.get("planner_completion_tokens"),
            planner_total_tokens=result.get("planner_total_tokens"),
            answer_prompt_tokens=result.get("answer_prompt_tokens"),
            answer_completion_tokens=result.get("answer_completion_tokens"),
            answer_total_tokens=result.get("answer_total_tokens"),
        )

    # 4) DOWNLOAD RESPONSE (user explicitly asked to export/download)
    filename = "database_report"

    if file_type == "docx":
        file_data = make_docx(rows)
        return Response(
            content=file_data,
            media_type=(
                "application/vnd.openxmlformats-officedocument."
                "wordprocessingml.document"
            ),
            headers={"Content-Disposition": f'attachment; filename="{filename}.docx"'},
        )

    if file_type == "csv":
        file_data = make_csv(rows)
        return Response(
            content=file_data,
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{filename}.csv"'},
        )

    if file_type == "xlsx":
        file_data = make_xlsx(rows)
        return Response(
            content=file_data,
            media_type=(
                "application/vnd.openxmlformats-officedocument."
                "spreadsheetml.sheet"
            ),
            headers={"Content-Disposition": f'attachment; filename="{filename}.xlsx"'},
        )

    # Fallback: if somehow file_type was weird, just return JSON
    return DBChatResponse(
        sql=sql,
        rows=rows,
        answer=answer,
        planner_prompt_tokens=result.get("planner_prompt_tokens"),
        planner_completion_tokens=result.get("planner_completion_tokens"),
        planner_total_tokens=result.get("planner_total_tokens"),
        answer_prompt_tokens=result.get("answer_prompt_tokens"),
        answer_completion_tokens=result.get("answer_completion_tokens"),
        answer_total_tokens=result.get("answer_total_tokens"),
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=False,  # in Docker we usually keep reload off
    )
