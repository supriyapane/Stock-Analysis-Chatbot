from sqlalchemy import create_engine, text
from config import DB_CONFIG
import json

_cache = None


def _get_engine():
    global _cache
    if _cache is None:
        cfg = DB_CONFIG
        url = (
            f"mysql+pymysql://{cfg['user']}:{cfg['password']}"
            f"@{cfg['host']}:{cfg['port']}/{cfg['database']}"
        )
        _cache = create_engine(url)
    return _cache


def save_message(
    session_id: str,
    role: str,
    message: str,
    sql_query: str = "",
    sql_result=None,
    suggestions=None,
    thinking: str = "",
):
    engine = _get_engine()
    try:
        with engine.connect() as conn:
            conn.execute(text("""
                INSERT INTO chat_history
                (session_id, role, message, sql_query,
                 sql_result, suggestions, thinking)
                VALUES
                (:session_id, :role, :message, :sql_query,
                 :sql_result, :suggestions, :thinking)
            """), {
                "session_id":  session_id,
                "role":        role,
                "message":     message,
                "sql_query":   sql_query or "",
                "sql_result":  json.dumps(sql_result)  if sql_result  else None,
                "suggestions": json.dumps(suggestions) if suggestions else None,
                "thinking":    thinking or "",
            })
            conn.commit()
    except Exception as e:
        print(f"[save_message] Error: {e}")


def get_session_messages(session_id: str) -> list:
    engine = _get_engine()
    try:
        with engine.connect() as conn:
            result = conn.execute(text("""
                SELECT role, message, sql_query,
                       sql_result, suggestions, thinking, created_at
                FROM chat_history
                WHERE session_id = :session_id
                ORDER BY created_at ASC
            """), {"session_id": session_id})
            rows = result.fetchall()
            messages = []
            for row in rows:
                messages.append({
                    "role":        row[0],
                    "text":        row[1],
                    "sql":         row[2] or None,
                    "sql_result":  json.loads(row[3]) if row[3] else None,
                    "suggestions": json.loads(row[4]) if row[4] else [],
                    "thinking":    row[5] or None,
                    "created_at":  str(row[6]),
                })
            return messages
    except Exception as e:
        print(f"[get_session_messages] Error: {e}")
        return []


def get_all_sessions() -> list:
    engine = _get_engine()
    try:
        with engine.connect() as conn:
            result = conn.execute(text("""
                SELECT session_id,
                       MIN(created_at) as started_at,
                       COUNT(*) as total_messages
                FROM chat_history
                GROUP BY session_id
                ORDER BY started_at DESC
                LIMIT 20
            """))
            rows = result.fetchall()
            sessions = []
            for row in rows:
                sid = row[0]
                preview_result = conn.execute(text("""
                    SELECT message FROM chat_history
                    WHERE session_id = :sid AND role = 'user'
                    ORDER BY created_at ASC
                    LIMIT 2
                """), {"sid": sid})
                preview = [p[0] for p in preview_result.fetchall()]
                sessions.append({
                    "session_id":     sid,
                    "date":           str(row[1]),
                    "total_messages": row[2],
                    "preview":        preview,
                })
            return sessions
    except Exception as e:
        print(f"[get_all_sessions] Error: {e}")
        return []


def delete_session(session_id: str):
    engine = _get_engine()
    try:
        with engine.connect() as conn:
            conn.execute(text("""
                DELETE FROM chat_history
                WHERE session_id = :session_id
            """), {"session_id": session_id})
            conn.commit()
    except Exception as e:
        print(f"[delete_session] Error: {e}")