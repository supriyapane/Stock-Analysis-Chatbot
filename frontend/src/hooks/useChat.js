import { useState, useEffect } from "react";

const API_URL = "http://localhost:8000";
const SESSION_KEY = "stock_session_id";

export default function useChat() {
  const [messages, setMessages] = useState([]);
  const [loading, setLoading]   = useState(false);
  const [sessionId, setSessionId] = useState(null);

  useEffect(() => {
    const saved = localStorage.getItem(SESSION_KEY);
    if (saved) {
      setSessionId(saved);
      loadSessionMessages(saved);
    } else {
      startNewSession();
    }
  }, []);

  const startNewSession = () => {
    const newId = crypto.randomUUID();
    setSessionId(newId);
    localStorage.setItem(SESSION_KEY, newId);
    setMessages([]);
  };

  const loadSessionMessages = async (sid) => {
    try {
      const res  = await fetch(`${API_URL}/history/${sid}`);
      const data = await res.json();
      if (data.messages?.length) {
        setMessages(
          data.messages.map((m) => ({
            role:        m.role,
            text:        m.text,
            sql:         m.sql         || null,
            thinking:    m.thinking    || null,
            sql_result:  m.sql_result  || null,
            suggestions: m.suggestions || [],
          }))
        );
      }
    } catch (e) {
      console.error("Failed to load session:", e);
    }
  };

  const sendMessage = async (question) => {
    if (!question?.trim() || loading) return;

    setMessages((prev) => [...prev, { role: "user", text: question }]);
    setLoading(true);

    try {
      const controller = new AbortController();
      const timeout    = setTimeout(() => controller.abort(), 300000);

      const res = await fetch(`${API_URL}/chat`, {
        method:  "POST",
        headers: { "Content-Type": "application/json" },
        body:    JSON.stringify({ question, session_id: sessionId }),
        signal:  controller.signal,
      });

      clearTimeout(timeout);
      const data = await res.json();

      if (data.session_id && data.session_id !== sessionId) {
        setSessionId(data.session_id);
        localStorage.setItem(SESSION_KEY, data.session_id);
      }

      setMessages((prev) => [
        ...prev,
        {
          role:        "bot",
          text:        data.answer      || "No answer returned.",
          sql:         data.sql         || null,
          thinking:    data.thinking    || null,
          sql_result:  data.sql_result  || null,
          suggestions: data.suggestions || [],
        },
      ]);

    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          role:        "bot",
          text:        err.name === "AbortError"
            ? "⏱️ Request timed out. Please try again."
            : "❌ Could not reach server.",
          sql:         null,
          thinking:    null,
          sql_result:  null,
          suggestions: [],
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  const fetchSessions = async () => {
    try {
      const res  = await fetch(`${API_URL}/history/sessions`);
      const data = await res.json();
      return data.sessions || [];
    } catch (e) {
      return [];
    }
  };

  const loadSession = (sid) => {
    setSessionId(sid);
    localStorage.setItem(SESSION_KEY, sid);
    loadSessionMessages(sid);
  };

  const deleteSession = async (sid) => {
    try {
      await fetch(`${API_URL}/history/${sid}`, { method: "DELETE" });
      if (sid === sessionId) startNewSession();
    } catch (e) {
      console.error("Failed to delete:", e);
    }
  };

  return {
    messages,
    loading,
    sessionId,
    startNewSession,
    sendMessage,
    fetchSessions,
    loadSession,
    deleteSession,
  };
}