"use client";
import { useEffect, useState } from "react";
import { api, sse, type Order } from "@/lib/api";

const STEPS = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"];

export default function Tracker({ token, order }: { token: string; order: Order }) {
  const [live, setLive] = useState(order);
  const [error, setError] = useState("");

  useEffect(() => {
    const abort = new AbortController();
    sse<Order>(`/api/orders/${order.order_id}/stream`, token, setLive, { signal: abort.signal })
      .catch(() => { if (!abort.signal.aborted) setError("Live updates stopped. Reload to reconnect."); });
    return () => abort.abort();
  }, [order.order_id, token]);

  const [now, setNow] = useState(Date.now());
  useEffect(() => { const id = setInterval(() => setNow(Date.now()), 1000); return () => clearInterval(id); }, []);
  const placed = (live as Order & { created_at?: number }).created_at;
  const left = placed ? Math.max(0, Math.round(placed + live.eta_mins * 60 - now / 1000)) : 0;
  const at = STEPS.indexOf(live.status);
  return (
    <div className="rounded-lg bg-leaf p-4 text-white">
      <p className="font-display text-xl">{live.restaurant_name} · ₹{live.total}</p>
      {left > 0 && at >= 0 && at < 4 && <p>Arriving in about {Math.floor(left / 60)}:{String(left % 60).padStart(2, "0")}</p>}
      {live.status === "CANCELLED" ? <p>Order cancelled.</p> : (
        <ol aria-label="Order progress" className="mt-2">
          {STEPS.map((step, i) => (
            <li key={step} aria-current={i === at ? "step" : undefined} className="flex gap-3">
              <span className="flex flex-col items-center">
                <span className={`size-3 rounded-full ${i === at ? "animate-pulse bg-haldi" : i < at ? "bg-haldi" : "bg-white/30"}`} />
                {i < STEPS.length - 1 && <span className={`h-4 w-0.5 ${i < at ? "bg-haldi" : "bg-white/30"}`} />}
              </span>
              <span className={`-mt-1.5 ${i === at ? "font-semibold" : "opacity-70"}`}>
                {step.replaceAll("_", " ").toLowerCase()}
              </span>
            </li>
          ))}
        </ol>
      )}
      {(live.status === "PLACED" || live.status === "ACCEPTED") && (
        <button className="mt-2 underline" onClick={() =>
          api<Order>(`/api/orders/${live.order_id}/cancel`, token, "POST").then(setLive)
            .catch((e: Error) => setError(e.message))}>
          Cancel order
        </button>
      )}
      {error && <p role="alert">{error}</p>}
    </div>
  );
}
