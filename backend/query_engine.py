from sqlalchemy import create_engine, inspect, text
from sqlalchemy import engine as sa_engine
from llama_index.core import SQLDatabase, Settings
from llama_index.core.query_engine import NLSQLTableQueryEngine
from llama_index.llms.ollama import Ollama
from llama_index.embeddings.ollama import OllamaEmbedding
from config import DB_CONFIG
import ast
import pandas as pd
import numpy as np
from decimal import Decimal
from datetime import date, datetime

# ── Patch SQLAlchemy 2.x for LlamaIndex ──
if not hasattr(sa_engine.Engine, "execute"):
    def _execute_patch(self, query, *args, **kwargs):
        with self.connect() as conn:
            return conn.execute(
                text(str(query)) if isinstance(query, str) else query,
                *args, **kwargs
            )
    sa_engine.Engine.execute = _execute_patch

Settings.llm = Ollama(model="llama3", request_timeout=300.0)
Settings.embed_model = OllamaEmbedding(
    model_name="nomic-embed-text",
    request_timeout=300.0
)

_engine_cache = None

DIVIDER = "\n\n─────────────────────────\n\n"


def _get_engine():
    global _engine_cache
    if _engine_cache is None:
        cfg = DB_CONFIG
        url = (
            f"mysql+pymysql://{cfg['user']}:{cfg['password']}"
            f"@{cfg['host']}:{cfg['port']}/{cfg['database']}"
        )
        _engine_cache = create_engine(url)
    return _engine_cache


def _sanitize(value):
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return value


def execute_sql(engine, sql: str) -> dict:
    try:
        clean_sql = sql.split(";")[0].strip() + ";"
        with engine.connect() as conn:
            result = conn.execute(text(clean_sql))
            columns = list(result.keys())
            rows = [
                [_sanitize(cell) for cell in row]
                for row in result.fetchall()
            ]
            return {"columns": columns, "rows": rows, "error": None}
    except Exception as e:
        return {"columns": [], "rows": [], "error": str(e)}


def is_prediction_question(question: str) -> bool:
    keywords = [
        "predict", "forecast", "estimate", "expected",
        "future", "will be", "should be", "next month",
        "next year", "projected", "trend"
    ]
    return any(w in question.lower() for w in keywords)


def get_target_column(question: str, columns: list) -> str:
    q = question.lower()
    mapping = {
        "inward":        "inwardQty",
        "available":     "availableQty",
        "issued":        "issuedQty",
        "rejected":      "rejectedQty",
        "returned":      "returnedQty",
        "selling price": "sellingPrice",
        "margin price":  "marginPrice",
        "margin percent":"marginPer",
        "margin":        "marginPer",
        "price":         "sellingPrice",
        "quantity":      "inwardQty",
        "qty":           "inwardQty",
        "stock":         "inwardQty",
    }
    for keyword, col in mapping.items():
        if keyword in q and col in columns:
            return col
    for col in ["inwardQty", "availableQty", "issuedQty"]:
        if col in columns:
            return col
    return None


def get_part_filter(question: str, pdf) -> str:
    q = question.lower()
    if "partName" in pdf.columns:
        for part in pdf["partName"].dropna().unique():
            if str(part).lower() in q:
                return str(part)
    return None


def get_workshop_filter(question: str, pdf) -> str:
    q = question.lower()
    if "workshopId_id" in pdf.columns:
        for w in pdf["workshopId_id"].dropna().unique():
            if f"workshop {w}" in q or f"workshop{w}" in q:
                return str(w)
    return None


def run_lgbm_prediction(engine, question: str) -> dict:
    try:
        import lightgbm as lgb
        from sklearn.preprocessing import LabelEncoder
        from sklearn.model_selection import train_test_split

        table = DB_CONFIG["table"]

        with engine.connect() as conn:
            pdf = pd.read_sql(text(f"SELECT * FROM `{table}`"), conn)

        columns = list(pdf.columns)
        print(f"[LGBM] Columns: {columns}")
        print(f"[LGBM] Rows: {len(pdf)}")

        target_col = get_target_column(question, columns)
        print(f"[LGBM] Target: {target_col}")

        if not target_col:
            return {"error": f"Could not detect target. Columns: {columns}"}
        if target_col not in pdf.columns:
            return {"error": f"Column '{target_col}' not found."}

        df_model = pdf.copy().dropna(subset=[target_col])

        part_filter     = get_part_filter(question, df_model)
        workshop_filter = get_workshop_filter(question, df_model)
        print(f"[LGBM] Part: {part_filter}, Workshop: {workshop_filter}")

        if part_filter and "partName" in df_model.columns:
            filtered = df_model[df_model["partName"].str.lower() == part_filter.lower()]
            if len(filtered) >= 5:
                df_model = filtered

        if workshop_filter and "workshopId_id" in df_model.columns:
            filtered = df_model[df_model["workshopId_id"].astype(str) == workshop_filter]
            if len(filtered) >= 5:
                df_model = filtered

        if len(df_model) < 5:
            df_model = pdf.copy().dropna(subset=[target_col])

        print(f"[LGBM] Rows after filter: {len(df_model)}")

        feature_cols = []
        df_model = df_model.copy()

        for col in ["partName", "workshopId_id"]:
            if col in df_model.columns:
                le = LabelEncoder()
                df_model[col + "_enc"] = le.fit_transform(df_model[col].astype(str))
                feature_cols.append(col + "_enc")

        for col in ["inwardQty", "availableQty", "issuedQty",
                    "rejectedQty", "returnedQty", "sellingPrice",
                    "marginPer", "marginPrice"]:
            if col in df_model.columns and col != target_col:
                df_model[col] = pd.to_numeric(df_model[col], errors="coerce").fillna(0)
                feature_cols.append(col)

        print(f"[LGBM] Features: {feature_cols}")

        if len(feature_cols) < 1 or len(df_model) < 5:
            return {"error": "Not enough data to train model."}

        X = df_model[feature_cols]
        y = pd.to_numeric(df_model[target_col], errors="coerce").fillna(0)

        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42
        )

        model = lgb.LGBMRegressor(n_estimators=200, random_state=42, verbose=-1)
        model.fit(X_train, y_train)

        score       = model.score(X_test, y_test)
        predictions = model.predict(X)

        predicted_avg = round(float(np.mean(predictions)), 2)
        predicted_min = round(float(np.min(predictions)), 2)
        predicted_max = round(float(np.max(predictions)), 2)

        importance   = sorted(zip(feature_cols, model.feature_importances_), key=lambda x: -x[1])
        top_features = [f[0].replace("_enc", "") for f in importance[:3]]

        return {
            "target":           target_col,
            "part_filter":      part_filter,
            "workshop_filter":  workshop_filter,
            "predicted_avg":    predicted_avg,
            "predicted_min":    predicted_min,
            "predicted_max":    predicted_max,
            "accuracy":         round(score * 100, 1),
            "top_features":     top_features,
            "total_rows":       len(df_model),
            "feature_cols":     feature_cols,
            "error":            None,
        }

    except ImportError:
        return {"error": "Run: pip3.10 install lightgbm scikit-learn"}
    except Exception as e:
        import traceback
        print(f"[LGBM ERROR]\n{traceback.format_exc()}")
        return {"error": str(e)}


def explain_prediction(question: str, lgbm_result: dict) -> str:
    llm = Ollama(model="llama3", request_timeout=300.0)
    prompt = f"""
You are a helpful inventory data analyst.

User asked: "{question}"

LightGBM ML Model Results:
- Predicting column  : {lgbm_result['target']}
- Part filter        : {lgbm_result.get('part_filter') or 'All parts'}
- Workshop filter    : {lgbm_result.get('workshop_filter') or 'All workshops'}
- Predicted average  : {lgbm_result['predicted_avg']}
- Predicted minimum  : {lgbm_result['predicted_min']}
- Predicted maximum  : {lgbm_result['predicted_max']}
- Model accuracy     : {lgbm_result['accuracy']}%
- Top factors        : {', '.join(lgbm_result['top_features'])}
- Trained on rows    : {lgbm_result['total_rows']}

Give a clear friendly plain English explanation.
No markdown. Plain text only.
"""
    return llm.complete(prompt).text.strip()


def generate_suggestions(question: str, answer: str) -> list:
    llm = Ollama(model="llama3", request_timeout=300.0)
    prompt = f"""
The user asked: "{question}"
The answer was: "{answer}"

Generate exactly 4 short follow-up questions about inventory/stock data.
Return ONLY a Python list of 4 strings, nothing else.
Example: ["question 1?", "question 2?", "question 3?", "question 4?"]
"""
    try:
        response      = llm.complete(prompt)
        text_response = response.text.strip()
        suggestions   = ast.literal_eval(text_response)
        if isinstance(suggestions, list):
            return suggestions[:4]
    except Exception:
        pass
    try:
        lines = [
            l.strip().strip('-').strip('*').strip()
            for l in text_response.split('\n') if '?' in l
        ]
        return lines[:4] if lines else _default_suggestions()
    except Exception:
        return _default_suggestions()


def _default_suggestions():
    return [
        "Show total inward quantity?",
        "Which part has highest inward quantity?",
        "List all parts by workshop?",
        "Show inward quantity by date?",
    ]


def question_to_sql(question: str) -> dict:
    try:
        engine = _get_engine()
        table  = DB_CONFIG["table"]

        # ── PREDICTION PATH ──
        if is_prediction_question(question):
            thinking_parts = []
            thinking_parts.append(
                f"🔍 Route Detected: LightGBM Prediction Engine\n"
                f"❓ Question: {question}"
            )

            lgbm_result = run_lgbm_prediction(engine, question)

            if lgbm_result.get("error"):
                thinking_parts.append(f"❌ Prediction Error:\n{lgbm_result['error']}")
                answer     = f"Prediction error: {lgbm_result['error']}"
                sql_result = {"columns": [], "rows": [], "error": lgbm_result["error"]}
            else:
                thinking_parts.append(
                    f"🎯 Target Column   : {lgbm_result['target']}\n"
                    f"🔎 Part Filter     : {lgbm_result.get('part_filter') or 'All parts'}\n"
                    f"🏭 Workshop Filter : {lgbm_result.get('workshop_filter') or 'All workshops'}\n"
                    f"📊 Training Rows   : {lgbm_result['total_rows']}\n"
                    f"🧩 Features Used   : {', '.join(lgbm_result.get('feature_cols', []))}"
                )
                thinking_parts.append(
                    f"📈 Model Results:\n"
                    f"  Predicted Average : {lgbm_result['predicted_avg']}\n"
                    f"  Predicted Minimum : {lgbm_result['predicted_min']}\n"
                    f"  Predicted Maximum : {lgbm_result['predicted_max']}\n"
                    f"  Model Accuracy    : {lgbm_result['accuracy']}%\n"
                    f"  Top Factors       : {', '.join(lgbm_result['top_features'])}"
                )

                answer = explain_prediction(question, lgbm_result)

                thinking_parts.append(
                    f"💬 Ollama Explanation Generated:\n"
                    f"{answer[:300]}{'...' if len(answer) > 300 else ''}"
                )

                sql_result = {
                    "columns": ["Metric", "Value"],
                    "rows": [
                        ["Predicting",       lgbm_result["target"]],
                        ["Part Filter",      lgbm_result.get("part_filter") or "All parts"],
                        ["Workshop Filter",  lgbm_result.get("workshop_filter") or "All workshops"],
                        ["Predicted Average",lgbm_result["predicted_avg"]],
                        ["Predicted Minimum",lgbm_result["predicted_min"]],
                        ["Predicted Maximum",lgbm_result["predicted_max"]],
                        ["Model Accuracy",   f"{lgbm_result['accuracy']}%"],
                        ["Top Factors",      ', '.join(lgbm_result["top_features"])],
                        ["Trained on Rows",  lgbm_result["total_rows"]],
                    ],
                    "error": None,
                }

            suggestions = generate_suggestions(question, answer)
            thinking_parts.append(
                f"🔍 Suggestions Generated:\n" +
                "\n".join([f"  • {s}" for s in suggestions])
            )

            return {
                "question":   question,
                "sql":        "",
                "answer":     answer,
                "sql_result": sql_result,
                "suggestions":suggestions,
                "thinking":   DIVIDER.join(thinking_parts),
            }

        # ── NORMAL SQL PATH ──
        thinking_parts = []
        thinking_parts.append(
            f"🔍 Route Detected: Normal SQL Query\n"
            f"❓ Question: {question}"
        )

        inspector = inspect(engine)
        columns   = [col["name"] for col in inspector.get_columns(table)]

        thinking_parts.append(
            f"📋 Table Info:\n"
            f"  Table   : {table}\n"
            f"  Columns : {', '.join(columns)}"
        )

        sql_db        = SQLDatabase(engine, include_tables=[table])
        query_engine  = NLSQLTableQueryEngine(
            sql_database=sql_db,
            tables=[table],
            verbose=True,
        )

        enhanced_question = f"""
You are a helpful inventory data assistant.
Table name: {table}
Columns available: {', '.join(columns)}
User question: {question}

Instructions:
- Write correct SQL for the above table
- Give a clear friendly human readable answer
- Do NOT show raw numbers only, explain them
- Use simple English in the answer
"""
        response  = query_engine.query(enhanced_question)
        sql_query = ""
        if hasattr(response, "metadata") and response.metadata:
            sql_query = response.metadata.get("sql_query", "").strip()

        thinking_parts.append(
            f"📝 SQL Query Generated:\n{sql_query if sql_query else 'No SQL generated'}"
        )

        answer     = str(response)
        sql_result = {"columns": [], "rows": [], "error": None}

        if sql_query:
            sql_result = execute_sql(engine, sql_query)
            if sql_result.get("error"):
                thinking_parts.append(f"❌ SQL Execution Error:\n{sql_result['error']}")
            else:
                cols = sql_result.get("columns", [])
                rows = sql_result.get("rows", [])
                thinking_parts.append(
                    f"✅ SQL Executed Successfully:\n"
                    f"  Columns : {', '.join(cols)}\n"
                    f"  Rows    : {len(rows)} rows returned"
                )

        thinking_parts.append(
            f"💬 Ollama Answer Generated:\n"
            f"{answer[:300]}{'...' if len(answer) > 300 else ''}"
        )

        suggestions = generate_suggestions(question, answer)
        thinking_parts.append(
            f"🔍 Suggestions Generated:\n" +
            "\n".join([f"  • {s}" for s in suggestions])
        )

        return {
            "question":    question,
            "sql":         sql_query,
            "answer":      answer,
            "sql_result":  sql_result,
            "suggestions": suggestions,
            "thinking":    DIVIDER.join(thinking_parts),
        }

    except Exception as e:
        return {
            "question":    question,
            "sql":         "",
            "answer":      f"Error: {str(e)}",
            "sql_result":  {"columns": [], "rows": [], "error": str(e)},
            "suggestions": _default_suggestions(),
            "thinking":    f"❌ Exception:\n{str(e)}",
        }
# ```

# ---

# ### What thinking now shows
# ```
# Normal question:
# ─────────────────────────
# 🔍 Route Detected: Normal SQL Query
# ❓ Question: inward quantity of bumper
# ─────────────────────────
# 📋 Table Info:
#   Table   : stock_data_33_ee
#   Columns : inwardQty, partName, billDate, workshopId_id
# ─────────────────────────
# 📝 SQL Query Generated:
# SELECT SUM(inwardQty) FROM stock_data_33_ee WHERE...
# ─────────────────────────
# ✅ SQL Executed Successfully:
#   Columns : TotalInwardQuantity
#   Rows    : 1 rows returned
# ─────────────────────────
# 💬 Ollama Answer Generated:
# The total inward quantity for bumper is...
# ─────────────────────────
# 🔍 Suggestions Generated:
#   • Which workshop has highest inward?
#   • Show inward by date?

# Prediction question:
# ─────────────────────────
# 🔍 Route Detected: LightGBM Prediction Engine
# ❓ Question: predict inward for bumper
# ─────────────────────────
# 🎯 Target Column   : inwardQty
# 🔎 Part Filter     : BUMPER (CENTER)
# 🏭 Workshop Filter : All workshops
# 📊 Training Rows   : 245
# 🧩 Features Used   : partName_enc, workshopId_id_enc
# ─────────────────────────
# 📈 Model Results:
#   Predicted Average : 45230.5
#   Predicted Minimum : 1000.0
#   Predicted Maximum : 99999.0
#   Model Accuracy    : 87.3%
#   Top Factors       : partName, workshopId_id
# ─────────────────────────
# 💬 Ollama Explanation Generated:
# Based on the ML model...