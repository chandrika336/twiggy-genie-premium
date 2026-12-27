"use client";
import { useCallback, useEffect, useState } from "react";
import Auth from "@/components/Auth";
import Chat from "@/components/Chat";
import ProfileForm from "@/components/ProfileForm";
import Explore, { SmartCart } from "@/components/Explore";
import Discover from "@/components/Discover";
import { History, Logo } from "@/components/Extras";
import Tracker from "@/components/Tracker";
import { api, type Cart, type Order, type Profile } from "@/lib/api";

export default function Home() {
  const [token, setToken] = useState<string | null>(null);
  const [profile, setProfile] = useState<Profile | null>(null);
  const [cart, setCart] = useState<Cart | null>(null);
  const [order, setOrder] = useState<Order | null>(null);
  const [editing, setEditing] = useState(false);
  const [error, setError] = useState("");
  const [drawer, setDrawer] = useState(false);
  const [tab, setTab] = useState("Chat");

  const signOut = useCallback(() => {
    try { localStorage.removeItem("tg_token"); } catch {}
    setToken(null); setProfile(null); setCart(null); setOrder(null);
  }, []);

  useEffect(() => {
    try { setToken(localStorage.getItem("tg_token")); } catch {}
  }, []);

  const refresh = useCallback(async () => {
    if (!token) return;
    try {
      const [me, current] = await Promise.all([api<Profile>("/api/me", token), api<Cart>("/api/cart", token)]);
      setProfile(me); setCart(current); setError("");
    } catch (err) {
      const message = (err as Error).message;
      if (message.includes("token")) signOut();
      else setError("Can't reach the server. It may be waking up; reload in a minute.");
    }
  }, [token, signOut]);

  useEffect(() => {
    refresh();
    if (token) api<Order[]>("/api/orders", token).then((o) => setOrder(o[0] ?? null)).catch(() => {});
  }, [refresh, token]);

  if (!token) {
    return <Auth onToken={(t) => { try { localStorage.setItem("tg_token", t); } catch {} setToken(t); }} />;
  }

  return (
    <main className="mx-auto max-w-7xl p-4 pb-32 md:pl-52">
      <header className="mb-4 flex items-center justify-between">
        <h1 className="font-display text-3xl font-extrabold text-leaf"><span className="flex items-center gap-2"><Logo />Twiggy Genie</span></h1>
        <nav className="flex flex-wrap items-center gap-3">
          <select className="chip bg-transparent" aria-label="Delivery city" value={profile?.city ?? "Bengaluru"}
            onChange={(e) => api("/api/me", token, "PATCH", { city: e.target.value }).then(refresh).catch((x: Error) => setError(x.message))}>
            {["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"].map((c) => <option key={c}>{c}</option>)}</select>
          <a href="/judge">Judge Dashboard</a>
          <button onClick={() => document.documentElement.classList.toggle("dark")}>🌓 Theme</button>
          <button className="underline" onClick={() => setEditing(!editing)}>
            {editing ? "Close profile" : "Profile"}
          </button>
          <button className="underline" onClick={signOut}>Log out</button>
        </nav>
      </header>
      {error && <p role="alert" className="mb-2 text-chilli">{error}</p>}
      <div className="mb-4 rounded-2xl bg-leaf/10 p-6"><h2 className="font-display text-2xl">Your cravings, intelligently fulfilled.</h2>
        <button className="btn mt-3" onClick={() => setTab("Discover")}>Explore dishes</button></div>
      <div role="tablist" className="mb-4 flex gap-2 overflow-x-auto md:fixed md:inset-y-0 md:left-0 md:w-48 md:flex-col md:bg-white md:p-4 md:pt-24">{["Chat", "Build a meal", "Discover", "Orders"].map((t) =>
        <button key={t} role="tab" aria-selected={tab === t} className={`whitespace-nowrap rounded-xl px-4 py-3 text-left font-semibold ${tab === t ? "bg-leaf text-white" : "opacity-60"}`} onClick={() => setTab(t)}>{t}</button>)}</div>
      <div className="grid gap-4 md:grid-cols-[1fr_20rem]">
        <div className="min-w-0">
          <div className={tab === "Chat" ? "" : "hidden"}><Chat token={token} onChange={refresh} onOrder={setOrder} /></div>
          {tab === "Build a meal" && profile && <Explore token={token} profile={profile} onChange={refresh} />}
          {tab === "Discover" && <Discover token={token} city={profile?.city ?? ""} onChange={refresh} />}
          {tab === "Orders" && <History token={token} onChange={refresh} />}
        </div>
        <aside className="space-y-4 md:sticky md:top-4 md:max-h-[95vh] md:self-start md:overflow-y-auto">
          {editing && profile && <ProfileForm token={token} profile={profile} onSaved={refresh} />}
          <SmartCart token={token} cart={cart} budget={profile?.budget ?? 500} onChange={refresh} onOrder={setOrder} />
          {order && <Tracker key={order.order_id} token={token} order={order} />}
        </aside>
      </div>
      <button className="btn fixed bottom-20 right-4 z-20 shadow-lg md:hidden" onClick={() => setDrawer(!drawer)}>
        🛒 {cart?.items.reduce((n, i) => n + i.quantity, 0) ?? 0} items, ₹{cart?.total ?? 0}</button>
      {drawer && <div role="dialog" aria-label="Cart" className="pop fixed inset-y-0 right-0 z-30 w-80 max-w-full overflow-y-auto bg-white p-3 shadow-2xl md:hidden">
        <button className="underline" onClick={() => setDrawer(false)}>Close</button>
        <SmartCart token={token} cart={cart} budget={profile?.budget ?? 500} onChange={refresh} onOrder={setOrder} /></div>}
    </main>
  );
}
