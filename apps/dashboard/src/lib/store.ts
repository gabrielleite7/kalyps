import { useCallback, useEffect, useState } from "react";
import { create } from "zustand";
import { api, live } from "./api";

export type Skill = { id: string; name: string; category: string; level: number; score: number | null; upper: number | null; coverage: number; confidence: number; evidence_count: number; missing: number; last: number | null; indicators: { id: string; label: string; weight: number; value: number | null; evidences: number }[] };
export type Status = { version: string; observing: boolean; paused: boolean; private: boolean; offline: boolean; ai: boolean; session: null | { id: number; title: string; context: string; started_at: number; events: number; active_seconds: number }; contexts: Record<string, string>; docs: string; events_total: number };
export type Catalog = { skills: { id: string; name: string; category: string }[]; concepts: Record<string, string>; templates: { id: string; name: string; text: string }[]; scenarios: { id: string; name: string; technique: string; rule: string }[]; modes: Record<string, string>; contexts: Record<string, string> };
type Toast = { id: number; text: string; bad: boolean };

type State = {
  up: boolean; bootError: string; status: Status | null; radar: Skill[]; catalog: Catalog | null; settings: any; tick: number; page: string; skill: string | null; toasts: Toast[]; last: any;
  go: (p: string) => void; open: (s: string | null) => void; say: (t: string, bad?: boolean) => void; refresh: () => Promise<void>; set: (key: string, value: unknown) => Promise<void>; boot: () => () => void;
};

const readPage = () => /^#\/([\w-]+)/.exec(location.hash)?.[1] ?? "dashboard";

export const useStore = create<State>((put, get) => ({
  up: false, bootError: "", status: null, radar: [], catalog: null, settings: null, tick: 0, page: readPage(), skill: null, toasts: [], last: null,
  go: (p) => { location.hash = `#/${p}`; put({ page: p, skill: null }); },
  open: (skill) => put({ skill }),
  say: (text, bad = false) => {
    const id = Date.now() + Math.random();
    put({ toasts: [...get().toasts.slice(-3), { id, text, bad }] });
    setTimeout(() => put({ toasts: get().toasts.filter((t) => t.id !== id) }), bad ? 8000 : 4500);
  },
  refresh: async () => {
    const [status, radar, settings] = await Promise.all([api<Status>("GET", "/status"), api("GET", "/radar"), api("GET", "/settings")]);
    put({ status, radar: radar.skills, settings, tick: get().tick + 1, bootError: "" });
  },
  set: async (key, value) => {
    const r = await api("PUT", `/settings/${key}`, { value });
    put({ settings: { ...get().settings, [key]: r.value } });
  },
  boot: () => {
    let timer = 0;
    const soon = () => { clearTimeout(timer); timer = window.setTimeout(() => get().refresh().catch((e) => get().say(e.message, true)), 60); };
    const load = () => Promise.all([get().refresh(), api<Catalog>("GET", "/catalog").then((catalog) => put({ catalog }))]).catch((e: Error) => put({ bootError: e.message }));
    const stop = live((m) => {
      if (m.type === "pronto") void load();
      else {
        if (m.type === "evento") put({ last: m });
        soon();
      }
    }, (up) => { put({ up }); if (!up && !get().status) void load(); });
    const onHash = () => put({ page: readPage(), skill: null });
    addEventListener("hashchange", onHash);
    return () => { stop(); clearTimeout(timer); removeEventListener("hashchange", onHash); };
  },
}));

/** Busca dados e recarrega quando chegam eventos (live) ou por reload(). */
export function useApi<T = any>(path: string | null, watch = false) {
  const [state, set] = useState<{ data: T | null; error: string; path: string | null }>({ data: null, error: "", path: null });
  const [n, bump] = useState(0);
  const tick = useStore((s) => (watch ? s.tick : 0));
  useEffect(() => {
    if (!path) return;
    let on = true;
    api<T>("GET", path).then((data) => on && set({ data, error: "", path }), (e: Error) => on && set({ data: null, error: e.message, path }));
    return () => { on = false; };
  }, [path, n, tick]);
  return { data: state.path === path ? state.data : null, stale: state.data, error: state.path === path ? state.error : "", reload: useCallback(() => bump((x) => x + 1), []) };
}

/** Executa uma ação com indicação de andamento e erro visível. */
export function useAction() {
  const [busy, setBusy] = useState(false);
  const say = useStore((s) => s.say);
  const run = useCallback(async <T,>(fn: () => Promise<T>, done?: string | ((r: T) => string)) => {
    setBusy(true);
    try {
      const r = await fn();
      if (done) say(typeof done === "string" ? done : done(r));
      return r;
    } catch (e) { say((e as Error).message, true); }
    finally { setBusy(false); }
  }, [say]);
  return { busy, run };
}
