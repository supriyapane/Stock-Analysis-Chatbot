// Shows the SQL query result as a scrollable table.
// Receives `sql_result` from the bot message.
import React from "react";
import "../css/ResultTable.css";

export default function ResultTable({ sql_result }) {
  // Don't render if there's no data or an error
  if (!sql_result || sql_result.error || !sql_result.rows?.length) return null;

  return (
    <div className="result-table-wrap">
      <p className="result-label">📊 Query Results ({sql_result.rows.length} rows)</p>
      <div className="table-scroll">
        <table className="result-table">
          <thead>
            <tr>
              <th>#</th>
              {sql_result.columns.map((col, i) => (
                <th key={i}>{col}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {sql_result.rows.map((row, i) => (
              <tr key={i}>
                <td>{i + 1}</td>
                {row.map((cell, j) => (
                  <td key={j}>{cell !== null ? String(cell) : "—"}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}