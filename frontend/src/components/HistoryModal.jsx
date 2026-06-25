// Modal overlay that lists all past chat sessions.
// Clicking a session loads it; the trash icon deletes it.
import React from "react";
import "../css/HistoryModal.css";

export default function HistoryModal({ sessions, onClose, onLoadSession, onDeleteSession }) {
  return (
    <div className="modal-overlay" onClick={onClose}>
      {/* Stop clicks inside the modal from closing it */}
      <div className="modal" onClick={(e) => e.stopPropagation()}>

        <div className="modal-header">
          <h3>💬 Chat History</h3>
          <button className="modal-close" onClick={onClose}>✕</button>
        </div>

        {!sessions.length ? (
          <div className="modal-empty">No history found.</div>
        ) : (
          <div className="modal-list">
            {sessions.map((session, i) => (
              <div key={i} className="history-item">

                {/* Clickable session preview */}
                <div
                  className="history-content"
                  onClick={() => onLoadSession(session.session_id)}
                >
                  <div className="history-date">🕐 {session.date}</div>
                  {session.preview.map((q, j) => (
                    <div key={j} className="history-question">💬 {q}</div>
                  ))}
                  <div className="history-count">{session.total_messages} messages</div>
                </div>

                {/* Delete button */}
                <button
                  className="history-delete"
                  onClick={(e) => {
                    e.stopPropagation();
                    onDeleteSession(session.session_id);
                  }}
                >
                  🗑️
                </button>

              </div>
            ))}
          </div>
        )}

      </div>
    </div>
  );
}