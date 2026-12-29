import { animate } from "framer-motion";
import { Maximize2, Minimize2, Minus, Plus } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { api } from "../lib/api";
import { CATEGORY, num, polar, polygon, when } from "../lib/format";
import { type Skill, useAction, useApi, useStore } from "../lib/store";
import { Button } from "./ui";

const R = 200;

/** Interpola os valores com mola para expandir e retrair o polígono. */
function useSpring(target: number[], calm: boolean): number[] {
  const [value, setValue] = useState(() => target.map(() => 0));
  const now = useRef(value);
  const key = target.join();
  useEffect(() => {
    const from = target.map((_, i) => now.current[i] ?? 0);
    const step = (t: number) => { now.current = target.map((v, i) => from[i] + (v - from[i]) * t); setValue(now.current); };
    if (calm) { step(1); return; }
    const c = animate(0, 1, { type: "spring", stiffness: 90, damping: 15, onUpdate: step });
    return () => c.stop();
  }, [key, calm]);
  return value.length === target.length ? value : target.map((_, i) => value[i] ?? 0);
}

export default function Radar({ controls = false }: { controls?: boolean }) {
  const { radar, settings, open, last } = useStore();
  const [cats, setCats] = useState<string[]>([]);
  const [picked, setPicked] = useState<string[]>([]);
  const [days, setDays] = useState(0);
  const [zoom, setZoom] = useState(1);
  const [full, setFull] = useState(false);
  const [hover, setHover] = useState<number | null>(null);
  const [table, setTable] = useState(false);
  const { busy, run } = useAction();
  const svg = useRef<SVGSVGElement>(null);
  const at = useMemo(() => days ? Math.floor(Date.now() / 1000 - days * 86400) : 0, [days]);
  const past = useApi(at ? `/radar?at=${at}` : null).data?.skills as Skill[] | undefined;
  const calm = Boolean(settings?.ui.reduced_motion) || matchMedia("(prefers-reduced-motion: reduce)").matches;
  const all = useMemo(() => [...radar].sort((a, b) => Object.keys(CATEGORY).indexOf(a.category) - Object.keys(CATEGORY).indexOf(b.category)), [radar]);
  const shown = all.filter((s) => (!cats.length || cats.includes(s.category)) && (!picked.length || picked.includes(s.id)));
  const skills = shown.length >= 3 ? shown : all.filter((s) => shown.some((x) => x.category === s.category) || s.category === "Fundamentos");
  const n = skills.length;
  const values = useSpring(skills.map((s) => s.score ?? 0), calm);
  const upper = useSpring(skills.map((s) => s.upper ?? 0), calm);
  const old = skills.map((s) => past?.find((p) => p.id === s.id)?.score ?? 0);
  const tip = hover === null ? null : skills[hover];

  useEffect(() => { if (!full) return; const k = (e: KeyboardEvent) => e.key === "Escape" && setFull(false); addEventListener("keydown", k); return () => removeEventListener("keydown", k); }, [full]);

  const source = () => {
    const copy = svg.current!.cloneNode(true) as SVGSVGElement;
    copy.setAttribute("xmlns", "http://www.w3.org/2000/svg"); copy.setAttribute("width", "1736"); copy.setAttribute("height", "1280"); copy.setAttribute("viewBox", "-380 -280 760 560");
    copy.querySelector(".sweep")?.remove();
    const bg = document.createElementNS("http://www.w3.org/2000/svg", "rect");
    for (const [k, v] of Object.entries({ x: "-380", y: "-280", width: "760", height: "560", fill: "#05070A" })) bg.setAttribute(k, v);
    copy.prepend(bg); copy.style.fontFamily = "Inter, sans-serif";
    return new XMLSerializer().serializeToString(copy);
  };
  const exportAs = (fmt: "png" | "svg" | "pdf") => run(async () => {
    const url = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(source())}`;
    let data = url;
    if (fmt !== "svg") {
      const img = new Image(); img.src = url; await img.decode();
      const c = document.createElement("canvas"); c.width = 1736; c.height = 1280; c.getContext("2d")!.drawImage(img, 0, 0, 1736, 1280);
      data = c.toDataURL(fmt === "png" ? "image/png" : "image/jpeg", 0.94);
    }
    return api("POST", "/export/image", { name: `skill-radar.${fmt}`, data });
  }, (r: any) => `Salvo em ${r.path}`);

  if (!n) return null;
  const w = 760 / zoom, h = 560 / zoom;
  return <div className={full ? "fixed inset-0 z-40 flex flex-col bg-ground p-6" : "relative flex h-full flex-col"}>
    {controls && <div className="mb-3 flex flex-wrap items-center gap-2">
      {Object.entries(CATEGORY).map(([c, color]) => { const on = cats.includes(c); return <button key={c} type="button" aria-pressed={on} onClick={() => { setPicked([]); setCats(on ? cats.filter((x) => x !== c) : [...cats, c]); }} className={`flex items-center gap-1.5 rounded-full border px-3 py-1 ${on ? "border-ink/60 bg-raised" : "border-line text-mute"}`}><i className="h-2 w-2 rounded-full" style={{ background: color }} />{c}</button>; })}
      <select aria-label="Comparar com" className="!w-auto" value={days} onChange={(e) => setDays(+e.target.value)}><option value={0}>Sem comparação</option><option value={1}>Ontem</option><option value={7}>Há 7 dias</option><option value={30}>Há 30 dias</option><option value={90}>Há 90 dias</option></select>
      <details className="relative"><summary className="cursor-pointer rounded-md border border-line px-3 py-1.5">Competências{picked.length ? ` (${picked.length})` : ""}</summary><div className="absolute z-10 mt-1 max-h-72 w-64 overflow-auto rounded-md border border-line bg-raised p-3">{all.map((s) => <label key={s.id} className="flex items-center gap-2 py-0.5"><input type="checkbox" checked={picked.includes(s.id)} onChange={(e) => { setCats([]); setPicked(e.target.checked ? [...picked, s.id] : picked.filter((x) => x !== s.id)); }} />{s.name}</label>)}<p className="mt-2 text-[13px] text-mute">Escolha ao menos três.</p></div></details>
      <span className="ml-auto flex gap-1"><Button kind="ghost" onClick={() => setTable(!table)}>{table ? "Ver gráfico" : "Ver tabela"}</Button>{(["png", "svg", "pdf"] as const).map((f) => <Button key={f} kind="ghost" disabled={busy || table} onClick={() => exportAs(f)}>{f.toUpperCase()}</Button>)}</span>
    </div>}
    {table ? <div className="overflow-auto"><table className="w-full"><thead><tr><th>Competência</th><th>Demonstrado</th><th>Possível até</th><th>Confiança</th><th>Evidências</th><th>Última atividade</th></tr></thead><tbody>{skills.map((s) => <tr key={s.id}><td><button type="button" className="text-link hover:underline" onClick={() => open(s.id)}>{s.name}</button></td><td>{s.score === null ? "Ainda não avaliado" : num(s.score)}</td><td>{s.upper === null ? "" : num(s.upper)}</td><td>{Math.round(s.confidence * 100)}%</td><td>{s.evidence_count}</td><td>{when(s.last)}</td></tr>)}</tbody></table></div>
      : <div className="relative min-h-0 flex-1" onWheel={(e) => { if (e.ctrlKey || controls) setZoom((z) => Math.max(1, Math.min(3, z - e.deltaY / 600))); }}>
        <svg ref={svg} viewBox={`${-w / 2} ${-h / 2} ${w} ${h}`} className="h-full max-h-full w-full select-none" role="group" aria-label="Radar de competências, de 0 a 100">
          <defs><radialGradient id="fill"><stop offset="0" stopColor="#2563EB" stopOpacity=".25" /><stop offset="1" stopColor="#00E5FF" stopOpacity=".38" /></radialGradient><linearGradient id="beam" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stopColor="#00E5FF" stopOpacity="0" /><stop offset="1" stopColor="#00E5FF" stopOpacity=".5" /></linearGradient></defs>
          {[25, 50, 75, 100].map((v) => <polygon key={v} points={polygon(Array(n).fill(v), R)} fill="none" stroke="#1c2738" strokeWidth={1} />)}
          {skills.map((s, i) => { const [x, y] = polar(i, n, R); return <line key={s.id} x2={x} y2={y} stroke="#1c2738" />; })}
          {[25, 50, 75, 100].map((v) => <text key={v} x={4} y={-(v / 100) * R + 11} fontSize={9} fill="#93a1b5">{v}</text>)}
          {!calm && <line key={last?.event.id ?? 0} className="sweep" x2={R} stroke="url(#beam)" strokeWidth={1.5} style={{ transformOrigin: "0 0" }} />}
          <polygon points={polygon(upper, R)} fill="#2563EB" fillOpacity={0.05} stroke="#2563EB" strokeOpacity={0.4} strokeDasharray="2 4" />
          {past && <polygon points={polygon(old, R)} fill="none" stroke="#FFB020" strokeWidth={1.5} strokeDasharray="6 4" />}
          <polygon points={polygon(values, R)} fill="url(#fill)" stroke="#00E5FF" strokeWidth={2} strokeLinejoin="round" />
          {skills.map((s, i) => {
            const [px, py] = polar(i, n, (values[i] / 100) * R), [lx, ly] = polar(i, n, R + 16), left = lx < -8, mid = Math.abs(lx) <= 8;
            return <g key={s.id} tabIndex={0} role="button" aria-label={`${s.name}: ${s.score === null ? "ainda não avaliado" : num(s.score)}`} className="cursor-pointer outline-none" onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)} onFocus={() => setHover(i)} onBlur={() => setHover(null)} onClick={() => open(s.id)} onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); open(s.id); } }}>
              <path d={`M0 0L${polar(i - 0.5, n, R + 8).join(" ")}L${polar(i + 0.5, n, R + 8).join(" ")}Z`} fill="#00E5FF" fillOpacity={hover === i ? 0.06 : 0} />
              {s.score !== null && <circle cx={px} cy={py} r={hover === i ? 6.5 : 4.5} fill="#00E5FF" stroke="#05070A" strokeWidth={2} />}
              <circle cx={polar(i, n, R + 5)[0]} cy={polar(i, n, R + 5)[1]} r={2.5} fill={CATEGORY[s.category]} />
              <text x={lx} y={ly + (mid ? (ly < 0 ? -2 : 8) : 4)} textAnchor={mid ? "middle" : left ? "end" : "start"} fontSize={11} fontWeight={hover === i ? 600 : 400} fill={s.score === null ? "#93a1b5" : "#F1F5F9"}>{s.name}</text>
            </g>;
          })}
        </svg>
        {tip && <div role="tooltip" className="pointer-events-none absolute top-2 left-2 w-60 rounded-md border border-line bg-raised/95 p-3 text-[13px]">
          <b className="text-sm">{tip.name}</b>
          {tip.score === null ? <p>Ainda não avaliado. {tip.missing ? `Faltam ${tip.missing} evidências.` : "Falta variedade de evidências."}</p> : <><p>{num(tip.score)} demonstrados, até {num(tip.upper!)} possíveis</p><p className="text-mute">{tip.evidence_count} evidências, {Math.round(tip.confidence * 100)}% de confiança</p>{past && <p className="text-mute">Antes: {old[hover!] ? num(old[hover!]) : "não avaliado"}</p>}</>}
        </div>}
        <div className="absolute right-0 bottom-0 flex gap-1"><Button kind="ghost" aria-label="Afastar" onClick={() => setZoom((z) => Math.max(1, z - 0.25))}><Minus size={15} /></Button><Button kind="ghost" aria-label="Aproximar" onClick={() => setZoom((z) => Math.min(3, z + 0.25))}><Plus size={15} /></Button><Button kind="ghost" aria-label={full ? "Sair da tela cheia" : "Tela cheia"} onClick={() => setFull(!full)}>{full ? <Minimize2 size={15} /> : <Maximize2 size={15} />}</Button></div>
      </div>}
    {!table && <div className="flex flex-wrap justify-center gap-x-5 gap-y-1 pt-2 text-[13px] text-mute"><span><i className="mr-1.5 inline-block h-0.5 w-4 bg-neon align-middle" />Demonstrado</span><span><i className="mr-1.5 inline-block w-4 border-t border-dashed border-electric align-middle" />Possível, sem evidência ainda</span>{past && <span><i className="mr-1.5 inline-block w-4 border-t-2 border-dashed border-warn align-middle" />Período anterior</span>}</div>}
  </div>;
}
