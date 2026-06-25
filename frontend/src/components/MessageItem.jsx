import React, { useState } from "react";
import ResultTable from "./ResultTable";
import SuggestionChips from "./SuggestionChips";
import "../css/MessageItem.css";

export default function MessageItem({ msg, onSuggestionClick, loading }) {
  const isUser = msg.role === "user";
  const [showThinking, setShowThinking] = useState(true); // ← auto open

  if (isUser) {
    return (
      <div className="message-row message-row-user">
        <div className="message user-message">
          {msg.text}
        </div>
      </div>
    );
  }

  return (
    <div className="message-row message-row-bot">

      {/* 1. Bot answer bubble */}
      <div className="message bot-message">
        {msg.text}
      </div>

      {/* 2. Thinking dropdown — auto open, can collapse */}
      {msg.thinking && (
        <div className="thinking-wrap">
          <button
            className={`thinking-toggle ${showThinking ? "thinking-toggle-open" : ""}`}
            onClick={() => setShowThinking(!showThinking)}
          >
            <span className="thinking-icon">🧠</span>
            <span className="thinking-label">
              {showThinking ? "Hide Thinking" : "View Thinking"}
            </span>
            <span className="thinking-arrow">
              {showThinking ? "▲" : "▼"}
            </span>
          </button>

          {showThinking && (
            <div className="thinking-box">
              <div className="thinking-box-header">
                <span>🔍 Internal Processing Steps</span>
                <button
                  className="thinking-copy-btn"
                  onClick={() => navigator.clipboard.writeText(msg.thinking)}
                >
                  📋 Copy
                </button>
              </div>
              <div className="thinking-steps">
                {msg.thinking.split("─────────────────────────").map((step, i) => (
                  step.trim() && (
                    <div key={i} className="thinking-step">
                      <pre className="thinking-content">{step.trim()}</pre>
                    </div>
                  )
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* 3. SQL box */}
      {msg.sql && (
        <div className="sql-box">
          <span className="sql-label">SQL:</span>
          <code>{msg.sql}</code>
        </div>
      )}

      {/* 4. Result table */}
      <ResultTable sql_result={msg.sql_result} />

      {/* 5. Suggestions */}
      <SuggestionChips
        suggestions={msg.suggestions}
        onSelect={onSuggestionClick}
        disabled={loading}
      />

    </div>
  );
}