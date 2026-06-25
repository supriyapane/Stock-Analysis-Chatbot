// Renders clickable suggestion chips below a bot message.
// `suggestions` is a string array; `onSelect` fires when a chip is clicked.
import React from "react";
import "../css/SuggestionChips.css";

export default function SuggestionChips({ suggestions = [], onSelect, disabled }) {
  if (!suggestions.length) return null;

  return (
    <div className="suggestions-wrap">
      <p className="suggestions-title">🔍 You might also ask:</p>
      <div className="suggestions-list">
        {suggestions.map((text, i) => (
          <button
            key={i}
            className="suggestion-chip"
            onClick={() => onSelect(text)}
            disabled={disabled}
          >
            {text}
          </button>
        ))}
      </div>
    </div>
  );
}