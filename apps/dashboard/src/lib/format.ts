export const CATEGORY: Record<string, string> = { Fundamentos: "#3B82F6", "Programação": "#D95926", Ofensiva: "#0E9AA7", Defensiva: "#C98500", Engenharia: "#D55181", Transversal: "#8B7CF0" };
export const when = (ts?: number | null) => ts ? new Date(ts * 1000).toLocaleString("pt-BR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }) : "nunca";
export const day = (ts: number) => new Date(ts * 1000).toLocaleDateString("pt-BR");
export const dur = (s: number) => { const m = Math.floor(s / 60); return m >= 60 ? `${Math.floor(m / 60)}h${String(m % 60).padStart(2, "0")}` : m ? `${m} min` : `${Math.floor(s)} s`; };
export const num = (v: number) => v.toLocaleString("pt-BR", { maximumFractionDigits: 1 });
export const cmds = (n: number) => `${n} ${n === 1 ? "comando" : "comandos"}`;
export const NEUTRAL = ["sucesso", "sem_correspondencia", "interrompido", "experimento"];

export type Point = [number, number];
export const polar = (i: number, n: number, r: number): Point => { const a = (i / n) * 2 * Math.PI - Math.PI / 2; return [Math.cos(a) * r, Math.sin(a) * r]; };
export const polygon = (values: number[], radius: number) => values.map((v, i) => polar(i, values.length, (Math.max(0, Math.min(100, v)) / 100) * radius).map((x) => x.toFixed(2)).join(",")).join(" ");
