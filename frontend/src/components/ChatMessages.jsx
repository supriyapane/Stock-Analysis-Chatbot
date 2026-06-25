import { useRef, useEffect } from "react";
import React from "react";
import MessageItem from "./MessageItem";
import "../css/ChatMessages.css";

export default function ChatMessages({ messages, loading, onSuggestionClick }) {
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  return (
    <div className="chat-messages">

      {messages.map((msg, i) => (
        <MessageItem
          key={i}
          msg={msg}
          onSuggestionClick={onSuggestionClick}
          loading={loading}
        />
      ))}

      {/* Loading bubble — shown while waiting for response */}
      {loading && (
        <div className="message-row message-row-bot">
          <div className="message bot-message loading-bubble">
            <span className="dot" />
            <span className="dot" />
            <span className="dot" />
          </div>
        </div>
      )}

      <div ref={bottomRef} />
    </div>
  );
}