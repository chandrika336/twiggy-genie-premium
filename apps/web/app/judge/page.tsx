"use client";
import { useEffect, useState } from "react";
import Chat from "@/components/Chat";
import Tracker from "@/components/Tracker";
import Tests from "@/components/Tests";
import { Playground } from "@/components/Extras";
import type { Order } from "@/lib/api";

const TOUR = ["something spicy under 300, I am vegetarian, no peanuts", "make it two"];
export default function Judge() {
  const [token, setToken] = useState("");
  const [order, setOrder] = useState<Order | null>(null);
  const [step, setStep] = useState(-1);
  useEffect(() => { try { setToken(localStorage.getItem("tg_token") ?? ""); } catch {} }, []);
  useEffect(() => {
    if (step < 0 || step >= TOUR.length) return;
    const next = () => setTimeout(() => setStep((s) => s + 1), 2500);
    window.addEventListener("genie:done", next, { once: true });
    window.dispatchEvent(new CustomEvent("genie:say", { detail: TOUR[step] }));
    return () => window.removeEventListener("genie:done", next);
  }, [step]);
  if (!token) return <main className="p-4"><a href="/" className="underline">Log in first</a>, then return here.</main>;
  return (
    <main className="pop mx-auto max-w-5xl space-y-4 p-4">
      <nav className="flex gap-4 underline"><a href="/">App</a><a href="/how">Architecture</a><a href="/results">Evaluation</a></nav>
      <h1 className="font-display text-3xl text-leaf">Judge Dashboard</h1>
      <button className="btn" onClick={() => setStep(0)} disabled={step >= 0 && step < TOUR.length}>Start Judge Demo</button>
      <p role="status">{step < 0 ? "The demo adds peanut and vegetarian preferences to this account." : step < TOUR.length ? `Running step ${step + 1} of ${TOUR.length}` : "Review the preview, then type haan to confirm. Genie never confirms for you."}</p>
      <Chat token={token} onChange={() => {}} onOrder={setOrder} />
      {order && <Tracker key={order.order_id} token={token} order={order} />}
      <Tests />
      <Playground />
    </main>
  );
}
