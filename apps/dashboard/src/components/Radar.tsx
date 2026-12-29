import { animate } from "framer-motion";
import { Maximize2, Minimize2, Minus, Plus } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { api } from "../lib/api";
import { CATEGORY, num, type Point, polar, when } from "../lib/format";
import { type Skill, useAction, useApi, useStore } from "../lib/store";
import { aim, type Lens, magnify, makeLens, near, stepLens } from "../lib/lens";
import { makeWeb, onThread as rest, pluck, RINGS, shock, stepWeb, strand, type Web } from "../lib/web";
import { Button } from "./ui";

const R = 200, REACH = 185, GAIN = 2.3;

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

/** Anima a teia e a lente só enquanto elas se movem; paradas, não consomem CPU. */
function useWeb(n: number, calm: boolean) {
  const web = useRef<Web>(null);
  const lens = useRef<Lens>(null);
  lens.current ??= makeLens();
  const raf = useRef(0);
  const [, paint] = useState(0);
  if (web.current?.n !== n) web.current = makeWeb(n, R, !calm);
  const wake = () => {
    if (raf.current || calm) return;
    let past = performance.now(), debt = 0;
    const loop = (now: number) => {
      debt = Math.min(debt + now - past, 50); past = now;
      let alive = true;
      for (; debt >= 1000 / 60 && alive; debt -= 1000 / 60) { const a = stepWeb(web.current!), b = stepLens(lens.current!); alive = a || b; }
      paint((x) => x + 1);
      raf.current = alive ? requestAnimationFrame(loop) : 0;
    };
    raf.current = requestAnimationFrame(loop);
  };
  useEffect(() => {
    if (calm) { web.current = makeWeb(n, R, false); lens.current = makeLens(); paint((x) => x + 1); } else wake();
    return () => { cancelAnimationFrame(raf.current); raf.current = 0; };
  }, [n, calm]);
  return { web: web.current, lens: lens.current, wake };
}

/** Mantém o nome ampliado dentro da área visível. `side`: -1 cresce para a esquerda, 1 para a direita, 0 centrado. */
const inside = (x: number, len: number, edge: number, side: number) => side > 0 ? Math.min(x, edge - len) : side < 0 ? Math.max(x, len - edge) : x;

export default function Radar({ controls = false }: { controls?: boolean }) {
  const { radar, settings, open, last } = useStore();
  const [cats, setCats] = useState<string[]>([]);
  const [picked, setPicked] = useState<string[]>([]);
  const [days, setDays] = useState(0);
  const [zoom, setZoom] = useState(1);
  const [full, setFull] = useState(false);
  const [hover, setHover] = useState<number | null>(null);
  const [wave, setWave] = useState<{ id: number; at: Point }>({ id: 0, at: [0, 0] });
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
  const { web, lens, wake } = useWeb(n, calm);
  const onThread = (w: Web, axis: number, value: number, r: number) => magnify(lens, rest(w, axis, value, r), REACH, GAIN);
  const thread = (list: number[]) => strand(list.map((v, i) => onThread(web, i, v, R)));
  const drag = useRef<{ from: Point; moved: boolean } | null>(null);
  const focus = web.grab && drag.current?.moved ? web.grab.axis : hover;
  const tip = focus === null ? null : skills[focus];
  const old = skills.map((s) => past?.find((p) => p.id === s.id)?.score ?? 0);

  useEffect(() => { if (!full) return; const k = (e: KeyboardEvent) => e.key === "Escape" && setFull(false); addEventListener("keydown", k); return () => removeEventListener("keydown", k); }, [full]);

  const touch = (i: number, force: number) => { if (!calm && i >= 0) { pluck(web, i, force); wake(); } };
  const awake = useRef(performance.now()), past_ = useRef<Point>([0, 0]), speed = useRef(0);
  // de tempos em tempos uma brisa balança a teia, só com a janela em uso no último minuto
  useEffect(() => {
    if (calm) return;
    const t = setInterval(() => { if (!document.hidden && document.hasFocus() && !web.grab && performance.now() - awake.current < 60_000) { const i = Math.floor(Math.random() * n); for (const d of [-1, 0, 1]) touch((i + d + n) % n, d ? 0.7 : 1.2); } }, 4500);
    return () => clearInterval(t);
  }, [n, calm, web]);
  // um comando novo faz vibrar os fios das competências que ele praticou
  useEffect(() => { for (const id of last?.event.skills ?? []) touch(skills.findIndex((s) => s.id === id), 3); if (last && !calm) { shock(web, R, [0, 0], 4); setWave((w) => ({ id: w.id + 1, at: [0, 0] })); wake(); } }, [last?.event.id]);
  const point = (e: React.PointerEvent): Point => { const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(svg.current!.getScreenCTM()!.inverse()); return [p.x, p.y]; };
  const hold = (e: React.PointerEvent) => {
    drag.current = null;
    if (calm || e.button) return;
    const from = point(e), far = Math.hypot(...from);
    if (far > R + 24) return;
    shock(web, R, from, 7); setWave((w) => ({ id: w.id + 1, at: from })); wake();
    if (far < 12) return;
    const axis = Math.round(((Math.atan2(from[1], from[0]) + Math.PI / 2) / (2 * Math.PI)) * n + n) % n;
    drag.current = { from, moved: false };
    web.grab = { axis, ring: Math.max(1, Math.min(RINGS, Math.round((far / R) * RINGS))), to: [0, 0] };
  };
  const pull = (e: React.PointerEvent) => {
    if (!calm) { const p = point(e); awake.current = performance.now(); speed.current = Math.hypot(p[0] - past_.current[0], p[1] - past_.current[1]); past_.current = p; aim(lens, p); wake(); }
    if (!drag.current || !web.grab) return;
    const [x, y] = point(e), to: Point = [x - drag.current.from[0], y - drag.current.from[1]];
    if (!drag.current.moved && Math.hypot(...to) < 5) return;
    if (!drag.current.moved) { drag.current.moved = true; svg.current!.setPointerCapture(e.pointerId); }
    web.grab.to = to; wake();
  };
  const release = () => { web.grab = null; wake(); };
  const leave = () => { lens.on = false; if (!calm) wake(); };
  const pick = (id: string) => { if (!drag.current?.moved) open(id); };

  const source = () => {
    const copy = svg.current!.cloneNode(true) as SVGSVGElement;
    copy.querySelectorAll(".wave, .pulse").forEach((x) => x.remove());
    copy.setAttribute("xmlns", "http://www.w3.org/2000/svg"); copy.setAttribute("width", "1736"); copy.setAttribute("height", "1280"); copy.setAttribute("viewBox", "-380 -280 760 560");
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
  const mesh = Array.from({ length: RINGS }, (_, k) => thread(Array(n).fill(((k + 1) / RINGS) * 100)));
  const spokes = skills.map((_, i) => `M0 0${Array.from({ length: RINGS }, (_, k) => `L${onThread(web, i, ((k + 1) / RINGS) * 100, R).map((c) => c.toFixed(1)).join(" ")}`).join("")}`);
  const w = 760 / zoom, h = 560 / zoom;
  return <div className={full ? "fixed inset-0 z-40 flex flex-col bg-ground p-6" : "relative flex h-full flex-col"}>
    {controls && <div className="mb-3 flex flex-wrap items-center gap-2">
      {Object.entries(CATEGORY).map(([c, color]) => { const on = cats.includes(c); return <button key={c} type="button" aria-pressed={on} onClick={() => { setPicked([]); setCats(on ? cats.filter((x) => x !== c) : [...cats, c]); }} className={`chip flex items-center gap-1.5 rounded-full border px-3 py-1 ${on ? "border-ink/60 bg-raised" : "border-line text-mute"}`}><i className="h-2 w-2 rounded-full" style={{ background: color }} />{c}</button>; })}
      <select aria-label="Comparar com" className="!w-auto" value={days} onChange={(e) => setDays(+e.target.value)}><option value={0}>Sem comparação</option><option value={1}>Ontem</option><option value={7}>Há 7 dias</option><option value={30}>Há 30 dias</option><option value={90}>Há 90 dias</option></select>
      <details className="relative"><summary className="cursor-pointer rounded-md border border-line px-3 py-1.5">Competências{picked.length ? ` (${picked.length})` : ""}</summary><div className="absolute z-10 mt-1 max-h-72 w-64 overflow-auto rounded-md border border-line bg-raised p-3">{all.map((s) => <label key={s.id} className="flex items-center gap-2 py-0.5"><input type="checkbox" checked={picked.includes(s.id)} onChange={(e) => { setCats([]); setPicked(e.target.checked ? [...picked, s.id] : picked.filter((x) => x !== s.id)); }} />{s.name}</label>)}<p className="mt-2 text-[13px] text-mute">Escolha ao menos três.</p></div></details>
      <span className="ml-auto flex gap-1"><Button kind="ghost" onClick={() => setTable(!table)}>{table ? "Ver gráfico" : "Ver tabela"}</Button>{(["png", "svg", "pdf"] as const).map((f) => <Button key={f} kind="ghost" disabled={busy || table} onClick={() => exportAs(f)}>{f.toUpperCase()}</Button>)}</span>
    </div>}
    {table ? <div className="overflow-auto"><table className="w-full"><thead><tr><th>Competência</th><th>Demonstrado</th><th>Possível até</th><th>Confiança</th><th>Evidências</th><th>Última atividade</th></tr></thead><tbody>{skills.map((s) => <tr key={s.id}><td><button type="button" className="text-link hover:underline" onClick={() => open(s.id)}>{s.name}</button></td><td>{s.score === null ? "Ainda não avaliado" : num(s.score)}</td><td>{s.upper === null ? "" : num(s.upper)}</td><td>{Math.round(s.confidence * 100)}%</td><td>{s.evidence_count}</td><td>{when(s.last)}</td></tr>)}</tbody></table></div>
      : <div className="relative min-h-0 flex-1" onWheel={(e) => { if (e.ctrlKey || controls) setZoom((z) => Math.max(1, Math.min(3, z - e.deltaY / 600))); }}>
        <svg ref={svg} viewBox={`${-w / 2} ${-h / 2} ${w} ${h}`} className={`h-full max-h-full w-full select-none overflow-visible ${calm ? "" : "cursor-grab active:cursor-grabbing"}`} onPointerDown={hold} onPointerMove={pull} onPointerUp={release} onPointerCancel={release} onPointerLeave={leave} role="group" aria-label="Radar de competências, de 0 a 100">
          <defs><radialGradient id="fill"><stop offset="0" stopColor="#2563EB" stopOpacity=".25" /><stop offset="1" stopColor="#00E5FF" stopOpacity=".38" /></radialGradient><filter id="glow" x="-1" y="-1" width="3" height="3"><feGaussianBlur stdDeviation="3" /></filter>{lens.s > 0 && <radialGradient id="lens" gradientUnits="userSpaceOnUse" cx={lens.x} cy={lens.y} r={REACH}><stop offset="0" stopColor="#00E5FF" stopOpacity={0.95 * lens.s} /><stop offset=".45" stopColor="#3B82F6" stopOpacity={0.6 * lens.s} /><stop offset="1" stopColor="#2563EB" stopOpacity="0" /></radialGradient>}</defs>
          <g fill="none" stroke="#4d668f" opacity={focus === null ? 1 : 0.65}>
            {mesh.map((d, k) => <path key={k} d={d} strokeWidth={k % 2 ? 1 : 0.7} strokeOpacity={k % 2 ? 0.85 : 0.4} />)}
            {skills.map((s, i) => <path key={s.id} d={spokes[i]} strokeOpacity={0.7} />)}
          </g>
          {wave.id > 0 && !calm && [0, 1].map((k) => <circle key={`${wave.id}${k}`} className="wave" cx={wave.at[0]} cy={wave.at[1]} r={R * 0.7} style={{ animationDelay: `${k * 0.13}s` }} fill="none" stroke={k ? "#3B82F6" : "#00E5FF"} strokeWidth={2} />)}
          {lens.s > 0 && <path d={mesh.join("") + spokes.join("")} fill="none" stroke="url(#lens)" strokeWidth={1.4 + 1.2 * lens.s} />}
          {[25, 50, 75, 100].map((v) => { const [x, y] = onThread(web, 0, v, R); return <text key={v} x={x + 4} y={y + 11} fontSize={9} fill="#93a1b5">{v}</text>; })}
          <path d={thread(upper)} fill="#2563EB" fillOpacity={0.05} stroke="#2563EB" strokeOpacity={0.4} strokeDasharray="2 4" />
          {past && <path d={thread(old)} fill="none" stroke="#FFB020" strokeWidth={1.5} strokeDasharray="6 4" />}
          <path d={thread(values)} fill="url(#fill)" stroke="#00E5FF" strokeWidth={2} strokeLinejoin="round" />
          {skills.map((s, i) => {
            const [px, py] = onThread(web, i, values[i], R), [ex, ey] = onThread(web, i, 100, R), [hx, hy] = polar(i, n, R), [ox, oy] = polar(i, n, 16);
            const far = 1 + near(lens, rest(web, i, 100, R), REACH * 0.8) * 1.2, lx = ex + ox * far, ly = ey + oy * far, size = near(lens, rest(web, i, 100, R), REACH * 0.8), left = hx < -8, mid = Math.abs(hx) <= 8, on = focus === i, color = CATEGORY[s.category];
            return <g key={s.id} tabIndex={0} role="button" aria-label={`${s.name}: ${s.score === null ? "ainda não avaliado" : num(s.score)}`} opacity={focus === null || on ? 1 : 0.55 + 0.45 * Math.min(1, size * 3)} className="cursor-pointer outline-none" onMouseEnter={() => { setHover(i); if (!web.grab) touch(i, Math.min(3.2, 1 + speed.current * 0.09)); }} onMouseLeave={() => setHover(null)} onFocus={() => setHover(i)} onBlur={() => setHover(null)} onClick={() => pick(s.id)} onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); open(s.id); } }}>
              <path d={`M0 0L${polar(i - 0.5, n, R + 8).join(" ")}L${polar(i + 0.5, n, R + 8).join(" ")}Z`} fill="#00E5FF" fillOpacity={0} />
              {on && <><path d={spokes[i]} fill="none" stroke="#00E5FF" strokeOpacity={0.45} strokeWidth={1.5} /><path d={spokes[i]} className="pulse" pathLength={100} fill="none" stroke="#CFFAFF" strokeWidth={2.5} strokeLinecap="round" /></>}
              {s.score !== null && <><circle cx={px} cy={py} r={8} fill="#00E5FF" opacity={on ? 0.8 : 0.4} filter="url(#glow)" /><circle cx={px} cy={py} r={4.5 + (on ? 2 : 0) + near(lens, [px, py], REACH) * 6} fill="#00E5FF" stroke="#05070A" strokeWidth={2} /></>}
              {size > 0.02 && <circle cx={ex} cy={ey} r={6 + size * 34} fill={color} opacity={size * 0.28} />}
              <circle cx={ex} cy={ey} r={(on ? 6 : 5) + size * 15} fill={s.score === null ? "#0B1018" : color} stroke={color} strokeWidth={1.5} />
              <text x={inside(lx, s.name.length * (11 + size * 12) * 0.62, w / 2 + 18, mid ? 0 : left ? -1 : 1)} y={ly + (mid ? (hy < 0 ? -2 : 8) : 4)} textAnchor={mid ? "middle" : left ? "end" : "start"} fontSize={11 + size * 12} fontWeight={on ? 600 : 400} fill={s.score === null ? "#93a1b5" : "#F1F5F9"}>{s.name}</text>
            </g>;
          })}
        </svg>
        {tip && <div key={tip.id} role="tooltip" className="pop pointer-events-none absolute top-2 left-2 w-60 rounded-md border border-line bg-raised/95 p-3 text-[13px]">
          <b className="text-sm">{tip.name}</b>
          {tip.score === null ? <p>Ainda não avaliado. {tip.missing ? `Faltam ${tip.missing} evidências.` : "Falta variedade de evidências."}</p> : <><p>{num(tip.score)} demonstrados, até {num(tip.upper!)} possíveis</p><p className="text-mute">{tip.evidence_count} evidências, {Math.round(tip.confidence * 100)}% de confiança</p>{past && <p className="text-mute">Antes: {old[focus!] ? num(old[focus!]) : "não avaliado"}</p>}</>}
        </div>}
        <div className="absolute right-0 bottom-0 flex gap-1"><Button kind="ghost" aria-label="Afastar" onClick={() => setZoom((z) => Math.max(1, z - 0.25))}><Minus size={15} /></Button><Button kind="ghost" aria-label="Aproximar" onClick={() => setZoom((z) => Math.min(3, z + 0.25))}><Plus size={15} /></Button><Button kind="ghost" aria-label={full ? "Sair da tela cheia" : "Tela cheia"} onClick={() => setFull(!full)}>{full ? <Minimize2 size={15} /> : <Maximize2 size={15} />}</Button></div>
      </div>}
    {!table && <div className="flex flex-wrap justify-center gap-x-5 gap-y-1 pt-2 text-[13px] text-mute"><span><i className="mr-1.5 inline-block h-0.5 w-4 bg-neon align-middle" />Demonstrado</span><span><i className="mr-1.5 inline-block w-4 border-t border-dashed border-electric align-middle" />Possível, sem evidência ainda</span>{past && <span><i className="mr-1.5 inline-block w-4 border-t-2 border-dashed border-warn align-middle" />Período anterior</span>}</div>}
  </div>;
}
