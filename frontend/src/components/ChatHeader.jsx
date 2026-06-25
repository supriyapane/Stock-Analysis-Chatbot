import "../css/ChatHeader.css";
import React from "react";
// Top bar with the app title and a "New Chat" button.
// The button only appears when there are existing messages.

export default function ChatHeader({ hasMessages, onNewChat }) {
  return (
    <div className="chat-header">
      <h2>Stock Data Chat</h2>
      {hasMessages && (
        <button className="clear-btn" onClick={onNewChat}>
          New Chat
        </button>
      )}
    </div>
  );
}