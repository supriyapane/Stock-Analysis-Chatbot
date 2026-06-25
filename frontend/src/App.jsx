// ─────────────────────────────────────────────
// App.jsx  –  Root component
//
// Responsibilities:
//   • Owns UI state (showHistory, sessions list)
//   • Wires together all child components
//   • Delegates chat logic to the useChat hook
// ─────────────────────────────────────────────

import { useState } from "react";
import React from "react";
import "./css/index.css";

import useChat from "./hooks/useChat";

import ChatHeader   from "./components/ChatHeader";
import ChatMessages from "./components/ChatMessages";
import ChatInput    from "./components/ChatInput";
import HistoryBar   from "./components/HistoryBar";
import HistoryModal from "./components/HistoryModal";

export default function App() {
  const {
    messages,
    loading,
    startNewSession,
    sendMessage,
    fetchSessions,
    loadSession,
    deleteSession,
  } = useChat();

  const [showHistory, setShowHistory] = useState(false);
  const [sessions, setSessions]       = useState([]);

  const handleOpenHistory = async () => {
    const data = await fetchSessions();
    setSessions(data);
    setShowHistory(true);
  };

  const handleLoadSession = (sid) => {
    loadSession(sid);
    setShowHistory(false);
  };

  const handleDeleteSession = async (sid) => {
    await deleteSession(sid);
    setSessions((prev) => prev.filter((s) => s.session_id !== sid));
  };

  return (
    <div className="chat-container">
      <ChatHeader
        hasMessages={messages.length > 0}
        onNewChat={startNewSession}
      />
      <ChatMessages
        messages={messages}
        loading={loading}
        onSuggestionClick={sendMessage}
      />
      <ChatInput
        onSend={sendMessage}
        disabled={loading}
      />
      <HistoryBar onOpen={handleOpenHistory} />
      {showHistory && (
        <HistoryModal
          sessions={sessions}
          onClose={() => setShowHistory(false)}
          onLoadSession={handleLoadSession}
          onDeleteSession={handleDeleteSession}
        />
      )}
    </div>
  );
}