from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from query_engine import question_to_sql
from chat_history import (
    save_message,
    get_session_messages,
    get_all_sessions,
    delete_session,
)
import asyncio
import uuid

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class Question(BaseModel):
    question: str
    session_id: str = None


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/chat")
async def chat(q: Question):
    try:
        session_id = q.session_id or str(uuid.uuid4())

        # Save user message
        save_message(session_id, "user", q.question)

        result = await asyncio.wait_for(
            asyncio.get_event_loop().run_in_executor(
                None, question_to_sql, q.question
            ),
            timeout=300.0
        )

        # ── Build detailed thinking ──
        thinking_parts = []

        # Step 1 — Route detection
        if result.get("sql"):
            thinking_parts.append("🔍 Route Detected: Normal SQL Query")
        else:
            thinking_parts.append("🔍 Route Detected: LightGBM Prediction Engine")

        # Step 2 — Question analysis
        thinking_parts.append(
            f"❓ User Question:\n{q.question}"
        )

        # Step 3 — SQL generated
        if result.get("sql"):
            thinking_parts.append(
                f"📋 SQL Query Generated:\n{result.get('sql', '')}"
            )

        # Step 4 — Result info
        if result.get("sql_result") and not result["sql_result"].get("error"):
            cols = result["sql_result"].get("columns", [])
            rows = result["sql_result"].get("rows", [])
            thinking_parts.append(
                f"📊 Query Executed Successfully:\n"
                f"Columns : {', '.join(cols)}\n"
                f"Rows    : {len(rows)} rows returned"
            )
        elif result.get("sql_result") and result["sql_result"].get("error"):
            thinking_parts.append(
                f"❌ SQL Error:\n{result['sql_result'].get('error')}"
            )

        # Step 5 — Prediction info
        if not result.get("sql"):
            sql_res = result.get("sql_result", {})
            rows = sql_res.get("rows", [])
            if rows:
                thinking_parts.append(
                    "🤖 LightGBM Model Results:\n" +
                    "\n".join([f"  {r[0]}: {r[1]}" for r in rows])
                )

        # Step 6 — Answer generated
        thinking_parts.append(
            f"💬 Answer Generated:\n{result.get('answer', '')[:200]}..."
            if len(result.get('answer', '')) > 200
            else f"💬 Answer Generated:\n{result.get('answer', '')}"
        )

        thinking = "\n\n─────────────────────────\n\n".join(thinking_parts)

        # Save bot message with thinking
        save_message(
            session_id,
            "bot",
            result.get("answer", ""),
            sql_query=result.get("sql", ""),
            sql_result=result.get("sql_result", None),
            suggestions=result.get("suggestions", []),
            thinking=thinking,
        )

        return {
            "answer":      result.get("answer", ""),
            "sql":         result.get("sql", ""),
            "thinking":    thinking,
            "sql_result":  result.get("sql_result", None),
            "suggestions": result.get("suggestions", []),
            "session_id":  session_id,
        }

    except asyncio.TimeoutError:
        return {
            "answer":      "⏱️ Request timed out. Please try again.",
            "sql":         "",
            "thinking":    "⏱️ Request timed out after 300 seconds.",
            "sql_result":  {"columns": [], "rows": [], "error": "timeout"},
            "suggestions": [],
            "session_id":  q.session_id,
        }

    except Exception as e:
        return {
            "answer":      f"❌ Error: {str(e)}",
            "sql":         "",
            "thinking":    f"❌ Exception occurred:\n{str(e)}",
            "sql_result":  {"columns": [], "rows": [], "error": str(e)},
            "suggestions": [],
            "session_id":  q.session_id,
        }


@app.get("/history/sessions")
def get_sessions():
    sessions = get_all_sessions()
    return {"sessions": sessions}


@app.get("/history/{session_id}")
def get_session(session_id: str):
    messages = get_session_messages(session_id)
    return {"messages": messages}


@app.delete("/history/{session_id}")
def remove_session(session_id: str):
    delete_session(session_id)
    return {"message": "Session deleted"}