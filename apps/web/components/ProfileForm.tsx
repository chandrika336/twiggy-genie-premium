"use client";
import { useState } from "react";
import { api, type Profile } from "@/lib/api";

const ALLERGENS = ["dairy", "gluten", "soy", "peanut", "tree_nut", "egg", "shellfish"];
const CITIES = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"];

export default function ProfileForm({ token, profile, onSaved }:
  { token: string; profile: Profile; onSaved: () => void }) {
  const [draft, setDraft] = useState(profile);
  const [note, setNote] = useState("");
  const set = (patch: Partial<Profile>) => { setDraft({ ...draft, ...patch }); setNote(""); };

  async function save() {
    const { name, diet, allergens, budget, city, address } = draft;
    try {
      await api("/api/me", token, "PATCH", { name, diet, allergens, budget, city, address });
      setNote("Saved");
      onSaved();
    } catch (err) {
      setNote((err as Error).message);
    }
  }

  return (
    <div className="space-y-2 rounded-lg bg-white p-4">
      <label className="block">Diet
        <select className="field" value={draft.diet} onChange={(e) => set({ diet: e.target.value })}>
          <option value="veg">Veg</option><option value="nonveg">Non-veg</option>
          <option value="eggetarian">Eggetarian</option><option value="jain">Jain</option>
        </select>
      </label>
      <fieldset>
        <legend>Allergies</legend>
        {ALLERGENS.map((a) => (
          <label key={a} className="mr-3 inline-flex items-center gap-1">
            <input type="checkbox" checked={draft.allergens.includes(a)} onChange={(e) => set({
              allergens: e.target.checked ? [...draft.allergens, a] : draft.allergens.filter((x) => x !== a),
            })} />
            {a.replace("_", " ")}
          </label>
        ))}
      </fieldset>
      <label className="block">City
        <select className="field" value={draft.city} onChange={(e) => set({ city: e.target.value })}>
          {CITIES.map((c) => <option key={c}>{c}</option>)}
        </select>
      </label>
      <label className="block">Delivery address
        <input className="field" value={draft.address} onChange={(e) => set({ address: e.target.value })} />
      </label>
      <label className="block">Usual budget (₹)
        <input className="field" type="number" min={0} value={draft.budget}
          onChange={(e) => set({ budget: Number(e.target.value) })} />
      </label>
      <button className="btn" onClick={save}>Save profile</button>
      <span role="status" className="ml-2">{note}</span>
    </div>
  );
}
