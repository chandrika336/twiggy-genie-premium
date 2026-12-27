const ROWS = [["Task success", "46/46 (100%)"], ["Constraint violations", "0"], ["Average tool calls", "3.70"], ["Average latency per case", "0.47 s"], ["Model cost", "$0 (no LLM calls)"]];
export default function Results() {
  return <main className="pop mx-auto max-w-xl p-4"><a href="/" className="underline">Back</a>
    <h1 className="font-display text-3xl text-leaf">Evaluation</h1>
    <h2 className="mt-3 font-semibold">Deterministic rule planner, run 27 Dec 2026</h2>
    <dl>{ROWS.map(([k, v]) => <div key={k} className="card mt-2 flex justify-between"><dt>{k}</dt><dd className="font-semibold">{v}</dd></div>)}</dl>
    <p className="mt-3">The planner was developed against these cases, so this is a regression check, not proof it generalises.</p>
    <h2 className="mt-3 font-semibold">Live LLM results</h2><p>Not run yet.</p></main>;
}
