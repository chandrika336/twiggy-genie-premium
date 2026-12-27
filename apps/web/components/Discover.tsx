"use client";
import { useEffect, useState } from "react";
import FoodImg from "@/components/FoodImg";
import { api } from "@/lib/api";
type Dish = { id: string; name: string; price: number; rating: number; delivery_eta_mins: number; allergens: string[] };

export default function Discover({ token, city, onChange }: { token: string; city: string; onChange: () => void }) {
  const [dishes, setDishes] = useState<(Dish & { place: string })[] | null>(null);
  const [note, setNote] = useState("");
  const [cat, setCat] = useState(0);
  useEffect(() => {
    api<{ restaurants: { name: string; matching_dishes: Dish[] }[] }>("/api/restaurants?limit=25", token)
      .then((r) => setDishes(r.restaurants.flatMap((p) => p.matching_dishes.map((d) => ({ ...d, place: p.name })))))
      .catch((e: Error) => setNote(e.message));
  }, [token, city]);
  if (!dishes) return <div className="card h-40 animate-pulse">{note || "Loading dishes…"}</div>;
  const rows = [["Top rated near you", [...dishes].sort((a, b) => b.rating - a.rating)],
    ["Quick bites under ₹150", dishes.filter((d) => d.price <= 150)],
    ["Fastest to arrive", [...dishes].sort((a, b) => a.delivery_eta_mins - b.delivery_eta_mins)]] as const;
  return (
    <div className="space-y-4">
      {note && <p role="status" className="card">{note}</p>}
      <div className="flex gap-2 overflow-x-auto">{rows.map(([title], i) =>
        <button key={title} aria-pressed={cat === i} className={`chip whitespace-nowrap ${cat === i ? "bg-leaf text-white" : ""}`} onClick={() => setCat(i)}>{title}</button>)}</div>
      {[rows[cat]].map(([title, list]) => (
        <section key={title}><h2 className="font-display text-xl text-leaf">{title}</h2>
          <div className="grid grid-cols-2 gap-3 py-2 lg:grid-cols-3">{list.slice(0, 12).map((d) => (
            <article key={d.id} className="card">
              <FoodImg name={d.name} /><b>{d.name}</b><p className="text-sm">{d.place}</p><p>₹{d.price}, ★{d.rating}, {d.delivery_eta_mins} min</p>
              <p className={`text-sm font-semibold ${d.allergens.length ? "text-chilli" : "text-amber-600"}`}>{d.allergens.length ? `Contains ${d.allergens.join(", ")}` : "No allergens listed, not a guarantee"}</p>
              <button className="btn mt-2 w-full" onClick={() => api("/api/cart/items", token, "POST", { dish_id: d.id, quantity: 1 })
                .then(() => { setNote(`${d.name} added to your cart.`); onChange(); }).catch((e: Error) => setNote(e.message))}>Add to cart</button>
            </article>))}</div>
        </section>))}
    </div>
  );
}
