import React, { useState, useEffect } from "react";
import axios from "axios";
import AIAnswerCard from "./components/AIAnswerCard";
import HistoryButton from "./components/HistoryButton";

export default function App() {
  const [q, setQ] = useState("");
  const [resp, setResp] = useState(null);
  const [sources, setSources] = useState([]);
  const [loading, setLoading] = useState(false);
  // mockMode removed — backend now returns simple status

  // demo user - replace with real auth
  const userId = "user_demo_1";

  async function doQuery() {
    if (!q) return;
    setLoading(true);
    try {
      const r = await axios.post("http://localhost:8000/api/query", { q, user_id: userId });
      setResp({ summary: r.data.summary, full_text: r.data.full_text });
      setSources(Array.isArray(r.data.sources) ? r.data.sources : []);
    } catch (e) {
      console.error(e);
      setResp({ summary: "Error", full_text: "Could not fetch results. Check backend." });
      setSources([]);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    // optional health check (no UI change required)
    axios.get("http://localhost:8000/api/status").catch(() => {});
  }, []);

  return (
    <div className="min-h-screen p-6">
      <header className="flex items-center justify-between max-w-6xl mx-auto">
        <h1 className="text-2xl font-semibold">Kiwee</h1>
        <div className="flex items-center gap-3">
          <HistoryButton userId={userId} />
        </div>
      </header>

      <main className="mt-10 max-w-6xl mx-auto grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* mock banner removed */}
        <div className="lg:col-span-2">
          <div className="flex gap-3">
            <input
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="Ask Kiwee — e.g. 'Hii kiwee'"
              className="flex-1 px-4 py-3 rounded-lg bg-slate-800 text-white"
            />
            <button onClick={doQuery} className="px-4 py-3 bg-indigo-600 rounded-lg">
              {loading ? "Searching…" : "Search"}
            </button>
          </div>

          <div className="mt-6">
            {resp ? <AIAnswerCard summary={resp.summary} full_text={resp.full_text} /> : (
              <div className="p-6 bg-slate-800 rounded-xl text-gray-400">Type a query and hit Search.</div>
            )}
          </div>
        </div>

          <aside className="space-y-3">
            <div className="p-4 bg-slate-800 rounded-xl">
              <div className="text-sm text-gray-400">Related Sites</div>
              <div className="mt-3 space-y-2">
                {sources.length === 0 && <div className="text-gray-500 text-sm">No related sites (SerpAPI not configured).</div>}
                {sources.map((s) => (
                  <a key={s.link} href={s.link} target="_blank" rel="noreferrer" className="block p-3 bg-gray-900 rounded-md">
                    <div className="font-medium">{s.title}</div>
                    <div className="text-xs text-gray-400 mt-1">{s.snippet}</div>
                    <div className="text-xs text-gray-500 mt-1">{s.source}</div>
                  </a>
                ))}
            </div>
          </div>

          <div className="p-4 bg-slate-800 rounded-xl text-sm text-gray-400">
            Tips:<br />
            • Try queries like “What is Kiwee?” or “How to deploy Kiwee”.<br />
            • Use the History button to view past queries.
          </div>
        </aside>
      </main>
    </div>
  );
}
