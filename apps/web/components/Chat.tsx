"use client";
import { useEffect, useRef, useState } from "react";
import FoodImg from "@/components/FoodImg";
import { api, sse, type Cart, type ChatEvent, type Order } from "@/lib/api";

type Trace = Extract<ChatEvent, { type: "tool" }>;
type Message = { from: "you" | "genie"; text: string; trace: Trace[] };

export default function Chat({ token, onChange, onOrder }:
  { token: string; onChange: () => void; onOrder: (o: Order) => void }) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [session] = useState(() => Math.random().toString(36).slice(2));
  const [rated, setRated] = useState<Record<number, string>>({});
  const [cards, setCards] = useState<Cart["items"]>([]);
  const end = useRef<HTMLDivElement>(null);

  const [lang, setLang] = useState("en-IN");
  const [speak, setSpeak] = useState(false);
  function listen() {
    const w = window as any, R = w.SpeechRecognition ?? w.webkitSpeechRecognition;
    if (!R) return setInput("Voice input is not supported in this browser");
    const r = new R(); r.lang = lang;
    r.onresult = (e: any) => setInput(e.results[0][0].transcript);
    r.start();
  }
  const last = messages[messages.length - 1];
  useEffect(() => {
    if (speak && !busy && last?.from === "genie") {
      const u = new SpeechSynthesisUtterance(last.text); u.lang = lang;
      speechSynthesis.cancel(); speechSynthesis.speak(u);
    }
  }, [busy]);

  useEffect(() => {
    const h = (e: Event) => send((e as CustomEvent<string>).detail);
    window.addEventListener("genie:say", h);
    return () => window.removeEventListener("genie:say", h);
  });

  useEffect(() => { end.current?.scrollIntoView({ block: "nearest" }); }, [messages]);

  async function send(message: string) {
    if (!message.trim() || busy) return;
    setBusy(true);
    setCards([]);
    setInput("");
    setMessages((m) => [...m, { from: "you", text: message, trace: [] }, { from: "genie", text: "", trace: [] }]);
    const patch = (fn: (m: Message) => Message) => setMessages((all) => [...all.slice(0, -1), fn(all[all.length - 1])]);
    try {
      await sse<ChatEvent>("/api/chat", token, (event) => {
        if (event.type === "text") patch((m) => ({ ...m, text: m.text + event.delta }));
        if (event.type === "tool") { patch((m) => ({ ...m, trace: [...m.trace, event] })); onChange(); }
        if (event.type === "error") patch((m) => ({ ...m, text: m.text + event.text }));
        if (event.type === "order") onOrder(event.order);
      }, { method: "POST", body: JSON.stringify({ message, session_id: session }) });
    } catch (err) {
      patch((m) => ({ ...m, text: `${(err as Error).message}. Send your message again.` }));
    } finally {
      setBusy(false);
      api<Cart>("/api/cart", token).then((k) => setCards(k.items)).catch(() => {});
      window.dispatchEvent(new Event("genie:done"));
      onChange();
    }
  }

  return (
    <section className="flex max-h-[80vh] min-h-[28rem] flex-col rounded-lg bg-white">
      <div className="flex-1 space-y-4 overflow-y-auto p-4" aria-live="polite">
        {messages.length === 0 && (
          <div>
            <p className="font-display text-2xl text-leaf">What are you eating today?</p>
            <div className="my-3 grid grid-cols-2 gap-3">{["Masala dosa", "Veg biryani", "Paneer tikka", "Gulab jamun"].map((f) =>
              <button key={f} className="card text-left" onClick={() => send(`${f} under 400`)}><b>{f}</b><br /><span className="text-sm">Under ₹400</span></button>)}</div>
            {["masala dosa under 400", "kuch teekha chahiye, 300 ke andar", "the usual"].map((s) => (
              <button key={s} className="mr-2 mt-2 rounded-full border border-leaf px-3 py-1" onClick={() => send(s)}>
                {s}
              </button>
            ))}
          </div>
        )}
        {messages.map((m, i) => (
          <div key={i} className={m.from === "you" ? "text-right" : ""}>
            {m.trace.length > 0 && (
              <details className="mb-1 border-l-4 border-haldi pl-2 text-sm">
                <summary>Genie activity: {m.trace.length} actions</summary>
                {m.trace.map((t, j) => (
                  <p key={j} className={t.ok ? "" : "text-chilli"} title={JSON.stringify(t.args)}>
                    {t.ok ? "✓" : "✗"} <strong>{({ search_restaurants: "Searched the catalogue", add_to_cart: "Updated your cart", preview_order: "Prepared the order for your confirmation", place_order: "Placed the order" } as Record<string, string>)[t.name] ?? t.name}</strong> {t.summary} ({t.ms} ms)
                  </p>
                ))}
              </details>
            )}
            <p className={`inline-block whitespace-pre-wrap rounded-lg px-3 py-2 text-left ${
              m.from === "you" ? "bg-leaf text-white" : "bg-mint"}`}>{m.text || <span className="animate-pulse" role="status">● {m.trace.length ? `Working, ${m.trace.length} actions done` : "Understanding your request"}</span>}</p>
            {m.from === "genie" && m.text && <div className="mt-1 flex gap-3 text-sm">
              {["👍 Helpful", "👎 Not helpful"].map((v) => <button key={v} aria-pressed={rated[i] === v} className={rated[i] === v ? "font-bold" : "opacity-60"}
                onClick={() => { setRated({ ...rated, [i]: v }); try { localStorage.setItem(`tg_fb:${session}:${i}`, v); } catch {} }}>{v}</button>)}
              <button className="opacity-60" onClick={() => navigator.clipboard?.writeText(m.text)}>📋 Copy</button></div>}
          </div>
        ))}
        {cards.length > 0 && <div><p className="text-sm font-semibold">In your cart now</p><div className="flex gap-3 overflow-x-auto py-1">{cards.map((k) =>
          <article key={k.dish_id} className="card pop w-40 shrink-0"><FoodImg name={k.name} className="h-24 w-full" /><b className="text-sm">{k.name}</b><p>Qty {k.quantity}, ₹{k.line_total}</p></article>)}</div></div>}
        <div ref={end} />
      </div>
      <div className="flex flex-wrap gap-2 px-3 pb-2">
        {[["🌶️ Spicy", "something spicy"], ["🥗 Healthy", "a healthy meal"], ["💰 Budget", "a meal under 200"], ["🔄 Reorder", "the usual"]].map(([l, t]) =>
          <button key={l} className="chip" disabled={busy} onClick={() => send(t)}>{l}</button>)}
        <select className="chip bg-transparent" aria-label="Voice language" value={lang} onChange={(e) => setLang(e.target.value)}>
          <option value="en-IN">English / Hinglish</option><option value="hi-IN">हिन्दी</option></select>
        <button className="chip" aria-pressed={speak} onClick={() => setSpeak(!speak)}>{speak ? "🔊 Read aloud on" : "🔇 Read aloud off"}</button>
      </div>
      <form className="flex gap-2 border-t border-leaf/20 p-3" onSubmit={(e) => { e.preventDefault(); send(input); }}>
        <input className="field" aria-label="Message Genie" placeholder="2 paneer dishes under ₹500" maxLength={1000}
          value={input} onChange={(e) => setInput(e.target.value)} />
        <button type="button" className="btn" aria-label="Speak your order" onClick={listen}>🎤</button>
        <button className="btn" disabled={busy}>Send</button>
      </form>
    </section>
  );
}
