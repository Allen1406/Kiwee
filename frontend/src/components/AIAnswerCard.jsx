import React from "react";

export default function AIAnswerCard({ summary, full_text }) {
  return (
    <div className="p-5 rounded-2xl bg-slate-800 shadow-md">
      <div className="flex items-center justify-between">
        <div className="text-xs text-gray-400">AI Overview</div>
        <div className="flex gap-2">
          <button className="text-xs px-2 py-1 rounded bg-gray-700">En</button>
          <button className="text-xs px-2 py-1 rounded bg-gray-700">Listen</button>
        </div>
      </div>

      <h2 className="mt-3 text-lg font-semibold">{summary}</h2>
      <div className="mt-3 text-sm text-gray-200 whitespace-pre-wrap">{full_text}</div>
    </div>
  );
}
