import React, { useState } from "react";
import axios from "axios";

export default function HistoryButton({ userId }) {
  const [open, setOpen] = useState(false);
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(false);
  const [mode, setMode] = useState("array");
  const [query, setQuery] = useState("");

  async function loadHistory(newMode = mode) {
    setLoading(true);
    try {
      const res = await axios.get("http://localhost:8000/api/history", {
        params: { user_id: userId, mode: newMode, limit: 500 },
      });
      setHistory(res.data.history || []);
      setMode(newMode);
      setOpen(true);
    } catch (e) {
      console.error(e);
      setHistory([]);
      setOpen(true);
    } finally {
      setLoading(false);
    }
  }

  const filtered = history.filter((h) =>
    (h.query || "").toLowerCase().includes(query.toLowerCase())
  );

  return (
    <>
      <button
        onClick={() => loadHistory("array")}
        className="px-3 py-1 rounded-md bg-indigo-600 text-white hover:bg-indigo-700"
      >
        {loading ? "Loading…" : "History"}
      </button>

      {open && (
        <div className="fixed inset-0 z-50 flex items-center justify-center">
          <div className="absolute inset-0 bg-black/40" onClick={() => setOpen(false)} />

          <div className="relative z-10 w-full max-w-3xl mx-4 bg-white/5 rounded-2xl shadow-lg overflow-hidden">
            <div className="flex items-center justify-between px-4 py-3 border-b border-white/5">
              <h3 className="text-lg font-semibold">Your message history</h3>

              <div className="flex items-center gap-2">
                <div className="flex gap-1 bg-white/5 p-1 rounded">
                  <button onClick={() => loadHistory("array")} className={`px-2 py-1 text-sm ${mode==="array"?"bg-white/10 rounded":""}`}>Array</button>
                  <button onClick={() => loadHistory("queue")} className={`px-2 py-1 text-sm ${mode==="queue"?"bg-white/10 rounded":""}`}>Queue</button>
                  <button onClick={() => loadHistory("stack")} className={`px-2 py-1 text-sm ${mode==="stack"?"bg-white/10 rounded":""}`}>Stack</button>
                </div>

                <input placeholder="Search history" value={query} onChange={(e)=>setQuery(e.target.value)} className="px-2 py-1 rounded-md bg-gray-900 text-sm" />
                <button onClick={()=>{setOpen(false); setHistory([])}} className="px-3 py-1 rounded-md bg-red-50 text-red-700">Close</button>
              </div>
            </div>

            <div className="max-h-96 overflow-auto p-4 space-y-3">
              {history.length === 0 && <div className="text-gray-400">No history available.</div>}
              {filtered.map((item) => (
                <div key={item.id} className="p-3 border rounded-md bg-gray-800">
                  <div className="text-xs text-gray-400">{new Date(item.timestamp * 1000).toLocaleString()}</div>
                  <div className="mt-1 text-sm whitespace-pre-wrap">{item.query}</div>
                  <div className="mt-2 text-xs text-gray-400">{item.summary}</div>
                </div>
              ))}
            </div>

            <div className="flex justify-end gap-2 p-3 border-t border-white/5">
              <button className="px-3 py-1 rounded-md bg-gray-700" onClick={() => navigator.clipboard && navigator.clipboard.writeText(JSON.stringify(history))}>
                Copy JSON
              </button>
              <button onClick={() => { setQuery(""); setHistory([]); setOpen(false) }} className="px-3 py-1 rounded-md bg-red-600">Clear & Close</button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
