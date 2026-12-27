"use client";
import { useEffect, useState } from "react";
import FoodImg from "@/components/FoodImg";
import { api, type Cart, type Order, type Profile } from "@/lib/api";

type Dish = { id: string; name: string; price: number; rating: number; delivery_eta_mins: number;
  allergens: string[]; spice_level: number; veg_type: string };
type Place = { id: string; name: string; cuisine: string; rating: number; matching_dishes: Dish[] };
type Pick = { place: Place; dishes: Dish[]; total: number };

const MOODS: Record<string, string> = { "🎲 Surprise me": "", "🌶️ Spicy": "", "🍲 Comfort": "biryani,dal,paratha",
  "🥗 Light": "idli,salad,dosa", "🍨 Sweet": "jamun,halwa,kheer,lassi", "⚡ Fast": "" };
const icon = (n: string) => /dosa|idli/i.test(n) ? "🥞" : /biryani|rice/i.test(n) ? "🍛" : /pizza/i.test(n) ? "🍕"
  : /lassi|soda|chai/i.test(n) ? "🥤" : /jamun|halwa|kheer/i.test(n) ? "🍮" : /naan|roti|paratha/i.test(n) ? "🫓" : "🍲";

export default function Explore({ token, profile, onChange }:
  { token: string; profile: Profile; onChange: () => void }) {
  const [mood, setMood] = useState("🎲 Surprise me");
  const [budget, setBudget] = useState(profile.budget);
  const [people, setPeople] = useState(1);
  const [sort, setSort] = useState("Best rated");
  const [blocked, setBlocked] = useState<Record<string, number>>({});
  const [places, setPlaces] = useState<Place[]>([]);
  const [note, setNote] = useState("");
  const [maxEta, setMaxEta] = useState(60);
  const [seed, setSeed] = useState(-1);
  const [favs, setFavs] = useState<Dish[]>([]);

  useEffect(() => { try { setFavs(JSON.parse(localStorage.getItem("tg_favs:" + profile.email) ?? "[]")); } catch {} }, [profile.email]);
  useEffect(() => {
    const q = new URLSearchParams({ limit: "25", max_price: String(budget), query: MOODS[mood], max_eta_mins: String(mood.includes("Fast") ? Math.min(30, maxEta) : maxEta) });
    api<{ restaurants: Place[]; blocked_matches: Record<string, number> }>(`/api/restaurants?${q}`, token)
      .then((r) => { setPlaces(r.restaurants); setBlocked(r.blocked_matches); setNote(""); }).catch((e: Error) => setNote(e.message));
  }, [mood, budget, maxEta, token, profile]);

  // Budget optimiser: tries every combination of each restaurant's matching dishes.
  const value = (ds: Dish[]) => {
    const total = ds.reduce((t, d) => t + d.price, 0);
    if (sort === "Lowest price") return -total;
    if (sort === "Fastest") return -Math.max(...ds.map((d) => d.delivery_eta_mins));
    return ds.reduce((t, d) => t + d.rating, 0) / ds.length;
  };
  const picks: Pick[] = places.flatMap((place) => {
    let sets: Dish[][] = [[]];
    for (const d of place.matching_dishes.filter((m) => !mood.includes("Spicy") || m.spice_level >= 2))
      sets = sets.concat(sets.map((s) => [...s, d]));
    const fits = sets.map((dishes) => ({ place, dishes, total: dishes.reduce((t, d) => t + d.price, 0) }))
      .filter((p) => p.dishes.length >= people && p.dishes.length <= people + 1 && p.total <= budget)
      .sort((a, b) => value(b.dishes) - value(a.dishes) || b.dishes.length - a.dishes.length);
    return fits.slice(0, 1);
  });
  const eta = (p: Pick) => Math.max(...p.dishes.map((d) => d.delivery_eta_mins));
  const avg = (p: Pick) => p.dishes.reduce((s, d) => s + d.rating, 0) / p.dishes.length;
  picks.sort((a, b) => sort === "Lowest price" ? a.total - b.total : sort === "Fastest" ? eta(a) - eta(b) : avg(b) - avg(a));

  const shown = seed < 0 || !picks.length ? picks.slice(0, 3) : [picks[seed % picks.length]];
  async function add(dishes: Dish[], quantity = 1) {
    try {
      await api("/api/cart", token, "DELETE");
      for (const d of dishes)
        await api<Cart>("/api/cart/items", token, "POST", { dish_id: d.id, quantity });
      setNote("Cart replaced with your choice. Review it before confirming.");
    } catch (e) { setNote((e as Error).message); }
    onChange();
  }
  function fav(d: Dish) {
    const next = favs.some((f) => f.id === d.id) ? favs.filter((f) => f.id !== d.id) : [...favs, d];
    setFavs(next);
    try { localStorage.setItem("tg_favs:" + profile.email, JSON.stringify(next)); } catch {}
  }

  return (
    <section className="space-y-3">
      <h2 className="font-display text-2xl text-leaf">Help me decide: what are you in the mood for?</h2>
      <div className="flex flex-wrap gap-2">{Object.keys(MOODS).map((m) =>
        <button key={m} aria-pressed={m === mood} className={`chip ${m === mood ? "bg-haldi text-black" : ""}`} onClick={() => setMood(m)}>{m}</button>)}</div>
      <div className="flex flex-wrap gap-3">
        <label>Budget ₹{budget}<input type="range" min={0} className="block w-56 accent-amber-500" max={2000} step={10} value={budget} onChange={(e) => setBudget(+e.target.value)} /></label>
        <button className="btn" onClick={() => setSeed(Math.floor(Math.random() * 1000))}>Surprise me</button>
        {seed >= 0 && <button className="chip" onClick={() => setSeed(-1)}>Show three</button>}
        <label>People<input type="number" min={1} max={4} className="field !w-20" value={people} onChange={(e) => setPeople(+e.target.value)} /></label>
        <label>Prefer<select className="field !w-36" value={sort} onChange={(e) => setSort(e.target.value)}>
          {["Best rated", "Lowest price", "Fastest"].map((s) => <option key={s}>{s}</option>)}</select></label>
      </div>
      {Object.entries(blocked).map(([why, n]) => <p key={why} className="rounded-md bg-red-600/15 px-2 text-sm">🛡️ Rejected {n} dishes: {why}</p>)}
      {note && <p role="status">{note}</p>}
      {!picks.length && <div className="card"><p>No matching meal found under ₹{budget} within {maxEta} minutes. Your diet and allergy filters stay on.</p>
        <div className="mt-2 flex flex-wrap gap-2"><button className="chip" onClick={() => setBudget(budget + 50)}>Raise budget to ₹{budget + 50}</button>
          <button className="chip" onClick={() => { setMaxEta(maxEta + 15); if (mood.includes("Fast")) setMood("🎲 Surprise me"); }}>Allow longer delivery</button>
          <button className="chip" onClick={() => setMood("🎲 Surprise me")}>Explore other cuisines</button></div></div>}
      <p className="text-sm">Top three combos, compared</p>
      <div className="grid gap-3 md:grid-cols-3">{shown.map((p, n) => (
        <article key={p.place.id} className={`card pop flex flex-col ${n === 0 ? "!border-2 !border-haldi" : ""}`}>
          {n === 0 && seed < 0 && <p className="text-sm font-semibold">Best match</p>}
          <h3 className="font-semibold">{p.place.name}</h3>
          <p className="font-display text-3xl">₹{p.total}</p>
          <p className="font-semibold" title="60% dish rating, 20% savings, 20% speed, after your diet and allergy filters">Match score (rating 60, savings 20, speed 20): {Math.round(avg(p) * 12 + Math.max(0, 1 - p.total / (budget || 1)) * 20 + Math.max(0, 1 - eta(p) / 60) * 20)}/100</p>
          <p className="text-sm">{p.place.cuisine}, ★{p.place.rating}, about {eta(p)} min</p>
          {p.dishes.map((d) => (
            <div key={d.id} className="mt-2 flex gap-2">
              <FoodImg name={d.name} className="size-20" />
              <p className="flex-1 text-sm">1 × {d.name}, ₹{d.price}, ★{d.rating}<br /><span className={d.allergens.length ? "text-chilli" : "text-amber-600"}>{d.allergens.length ? `Contains ${d.allergens.join(", ")}` : "No allergens listed"}</span></p>
              <button aria-label={`Favourite ${d.name}`} onClick={() => fav(d)}>{favs.some((f) => f.id === d.id) ? "♥" : "♡"}</button>
            </div>))}
          <details className="mt-2 text-sm"><summary>Why this recommendation?</summary><ul className="list-disc pl-5">
            <li>₹{budget - p.total} below your budget.</li><li>Passes your {profile.diet} preference.</li>
            <li>Estimated delivery in {eta(p)} minutes.</li>
            <li>{profile.allergens.length ? `No listed ${profile.allergens.join(" or ")} allergen.` : "No allergens set in your profile."}</li>
            <li>Average dish rating {avg(p).toFixed(1)}.</li></ul></details>
          <button className="btn mt-2 w-full" onClick={() => add(p.dishes)}>Add combo</button>
          <div className="mt-2 flex flex-wrap gap-1">
            <button className="chip" onClick={() => add(p.dishes, 2)}>Make it two</button>
            <button className="chip" onClick={() => setBudget(Math.max(0, p.total - 1))}>Find cheaper</button>
            <button className="chip" onClick={() => setMaxEta(eta(p) - 1)}>Find faster</button></div>
        </article>))}</div>
      {favs.length > 0 && <div className="flex flex-wrap gap-2">Favourites:{favs.map((d) =>
        <button key={d.id} className="chip" onClick={() => add([d])}>{d.name}</button>)}</div>}
    </section>
  );
}

export function SmartCart({ token, cart, budget, onChange, onOrder }:
  { token: string; cart: Cart | null; budget: number; onChange: () => void; onOrder: (o: Order) => void }) {
  const [check, setCheck] = useState<{ confirmation_id: string; cart: Cart; delivery_address: string } | null>(null);
  const [error, setError] = useState("");
  useEffect(() => setCheck(null), [JSON.stringify(cart)]);
  const [clearing, setClearing] = useState(false);
  const run = (p: Promise<unknown>) => p.then(() => { setError(""); onChange(); }).catch((e: Error) => setError(e.message));
  if (!cart?.items.length) return <div className="slip p-4"><h2 className="font-display text-xl">Your cart</h2><p>Empty. Ask Genie for something.</p></div>;
  return (
    <div className="slip p-4">
      <h2 className="font-display text-xl">Your cart: {cart.restaurant_name}</h2>
      {cart.items.map((i) => (
        <p key={i.dish_id} className="mt-1 flex items-center gap-2">
          <span className="flex-1">{i.name}</span>
          {[-1, 0, 1].map((s) => s === 0 ? <b key={s}>{i.quantity}</b> :
            <button key={s} className="chip" aria-label={`${s > 0 ? "More" : "Fewer"} ${i.name}`}
              onClick={() => run(api("/api/cart/items", token, "POST", { dish_id: i.dish_id, quantity: i.quantity + s, mode: "set" }))}>{s > 0 ? "+" : "−"}</button>)}
          <span>₹{i.line_total}</span>
        </p>))}
      <progress className="mt-2 w-full accent-amber-500" max={budget || 1} value={cart.total} aria-label="Budget used" />
      <p>₹{cart.total} of ₹{budget}{cart.total > budget && <b className="text-chilli"> (over budget)</b>}</p>
      {cart.warnings.map((w) => <p key={w} className="text-chilli">{w}</p>)}
      <div className="card mt-2 !border-2 !border-haldi"><b>🛡️ Safety Shield</b>
        <p className={check ? "text-green-600" : "text-amber-600"}>{check ? "✓" : "○"} Dietary restrictions {check ? "checked by server" : "not yet verified"}</p>
        <p className={check ? "text-green-600" : "text-amber-600"}>{check ? "✓" : "○"} Listed allergens {check ? "checked by server" : "not yet verified"}</p>
        <p>{cart.total <= budget ? "✓ Within budget" : "⚠ Over budget"}</p><p>✓ Your confirmation is required</p></div>
      {!check ? <button className="btn mt-2" onClick={() => api<NonNullable<typeof check>>("/api/orders/preview", token, "POST")
          .then((c) => { setCheck(c); setError(""); }).catch((e: Error) => setError(e.message))}>Check order</button> : (
        <div role="dialog" aria-label="Review your order" className="fixed inset-0 z-40 grid place-items-center bg-black/50 p-4"><div className="card w-full max-w-md">
          <h3 className="font-display text-2xl">Review your order</h3>
          <p>{check.cart.restaurant_name}</p>
          {check.cart.items.map((i) => <p key={i.dish_id} className="flex justify-between"><span>{i.quantity} × {i.name}</span><span>₹{i.line_total}</span></p>)}
          <p className="flex justify-between border-t pt-1 font-bold"><span>Total</span><span>₹{check.cart.total}</span></p>
          <p>{check.cart.total > budget ? `⚠ ₹${check.cart.total - budget} over your budget` : `₹${budget - check.cart.total} left in your budget`}</p>
          <button className="mr-3 underline" onClick={() => setCheck(null)}>Back to cart</button>
          <p>Deliver to {check.delivery_address}. Confirmation required.</p>
          <button className="btn mt-2" onClick={() => api<Order>("/api/orders", token, "POST", {
            confirmation_id: check.confirmation_id,
            confirm_high_value: check.cart.requires_high_value_confirmation })
            .then((o) => { onOrder(o); onChange(); }).catch((e: Error) => {
              setError(e.message);
              const next = e.message.match(/cnf2_[\w-]+/)?.[0];
              setCheck(next ? { ...check, confirmation_id: next } : null);
            })}>
            Confirm order of ₹{check.cart.total}</button>
        </div></div>)}
      <button className="ml-2 underline" onClick={() => setClearing(true)}>Clear cart</button>
      {clearing && <div role="alertdialog" className="card mt-2">Remove everything?
        <button className="chip ml-2" onClick={() => { setClearing(false); run(api("/api/cart", token, "DELETE")); }}>Yes, clear</button>
        <button className="chip ml-2" onClick={() => setClearing(false)}>Keep</button></div>}
      {error && <p role="alert" className="text-chilli">{error}</p>}
    </div>
  );
}
