const STEPS = [["You ask", "Type or speak in English, Hindi or Hinglish."], ["Genie agent", "A rule-based planner by default, or Claude when an API key is set."],
  ["MCP tools", "Search, cart, preview, order and tracking."], ["Guardrails", "The server checks diet and listed allergens."],
  ["Confirmation", "A preview issues a single-use ID that expires."], ["Order", "Status streams live to the app."]];
export default function How() {
  return <main className="pop mx-auto max-w-xl p-4"><a href="/" className="underline">Back</a>
    <h1 className="font-display text-3xl text-leaf">How Genie works</h1>
    <ol>{STEPS.map(([t, d], i) => <li key={t} className="card mt-3"><b>{i + 1}. {t}</b><p>{d}</p></li>)}</ol>
    <p className="mt-3">Stack: Next.js, FastAPI, MCP, PostgreSQL (SQLite locally).</p></main>;
}
