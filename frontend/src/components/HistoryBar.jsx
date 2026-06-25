// The small bar at the bottom with the "Chat History" button.
import React from "react";
import "../css/HistoryBar.css";

export default function HistoryBar({ onOpen }) {
  return (
    <div className="history-bar">
      <button className="history-btn" onClick={onOpen}>
        Chat History
      </button>
    </div>
  );
}