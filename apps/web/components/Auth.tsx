"use client";
import { useState } from "react";
import { api } from "@/lib/api";

export default function Auth({ onToken }: { onToken: (t: string) => void }) {
  const [mode, setMode] = useState<"login" | "signup">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const result = await api<{ token: string }>(`/api/auth/${mode}`, null, "POST", { email, password });
      onToken(result.token);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="mx-auto mt-16 max-w-sm px-4">
      <h1 className="font-display text-5xl font-extrabold text-leaf">Twiggy Genie</h1>
      <p className="mb-6 text-lg">Say what you feel like eating. Nothing is ordered until you say yes.</p>
      <form onSubmit={submit} className="space-y-3">
        <label className="block">Email
          <input className="field" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
        </label>
        <label className="block">Password (8+ characters)
          <input className="field" type="password" required minLength={8} value={password}
            onChange={(e) => setPassword(e.target.value)} />
        </label>
        {error && <p role="alert" className="text-chilli">{error}</p>}
        <button className="btn w-full" disabled={busy}>{mode === "login" ? "Log in" : "Create account"}</button>
      </form>
      <button className="mt-3 underline" onClick={() => setMode(mode === "login" ? "signup" : "login")}>
        {mode === "login" ? "New here? Create an account" : "Have an account? Log in"}
      </button>
    </main>
  );
}
