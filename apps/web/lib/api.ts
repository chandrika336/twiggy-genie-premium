export const API = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/$/, "");

export type Profile = {
  email: string; name: string; diet: string; allergens: string[]; budget: number; city: string; address: string;
};
export type Line = { dish_id: string; name: string; quantity: number; line_total: number };
export type Cart = {
  restaurant_name: string | null; items: Line[]; total: number; delivery_eta_mins: number | null; warnings: string[];
  requires_high_value_confirmation: boolean;
};
export type Order = {
  order_id: string; restaurant_name: string; status: string; total: number; eta_mins: number;
};
export type ChatEvent =
  | { type: "text"; delta: string }
  | { type: "tool"; name: string; args: Record<string, unknown>; ok: boolean; summary: string; ms: number }
  | { type: "order"; order: Order }
  | { type: "error"; text: string }
  | { type: "usage" | "done" };

export async function api<T>(path: string, token: string | null, method = "GET", body?: unknown): Promise<T> {
  const response = await fetch(API + path, {
    method,
    headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = data?.error?.message ?? data?.detail?.[0]?.msg ?? `Request failed (${response.status})`;
    throw new Error(detail);
  }
  return data as T;
}

/** Server-sent events over fetch, so the bearer token stays in a header and never in a URL. */
export async function sse<T>(path: string, token: string, onEvent: (event: T) => void,
                             init: RequestInit = {}): Promise<void> {
  const response = await fetch(API + path, {
    ...init, headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
  });
  if (!response.ok || !response.body) throw new Error(`Request failed (${response.status})`);
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) return;
    buffer += value;
    const frames = buffer.split("\n\n");
    buffer = frames.pop() ?? "";
    for (const frame of frames) {
      if (frame.startsWith("data: ")) onEvent(JSON.parse(frame.slice(6)) as T);
    }
  }
}
