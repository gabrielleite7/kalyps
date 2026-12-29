import { useEffect, useState } from "react";
import { api, invoke } from "./lib/api";
import { cmds, dur, NEUTRAL } from "./lib/format";
import { useStore } from "./lib/store";

export default function Island() {
  const { boot, status, last, up, radar, settings } = useStore();
  const [open, setOpen] = useState(false);
  const [flash, setFlash] = useState<string | null>(null);
  const [tips, setTips] = useState<any[]>([]);
  useEffect(() => boot(), [boot]);
  useEffect(() => { document.body.classList.toggle("calm", Boolean(settings?.ui.reduced_motion)); }, [settings?.ui.reduced_motion]);
  useEffect(() => {
    if (!last) return;
    setFlash(NEUTRAL.includes(last.event.outcome) ? "ok" : "erro");
    const t = setTimeout(() => setFlash(null), 3500);
    return () => clearTimeout(t);
  }, [last]);
  useEffect(() => {
    void import("@tauri-apps/api/window").then(({ getCurrentWindow, LogicalSize }) => getCurrentWindow().setSize(new LogicalSize(340, open ? 230 : 52)));
    if (!open) return;
    api("GET", "/recommendations").then(setTips, () => setTips([]));
    const t = setTimeout(() => setOpen(false), 12000);  // recolhe sozinha
    return () => clearTimeout(t);
  }, [open]);
  const [color, text] = !up ? ["#93a1b5", "serviço parado"] : flash === "erro" ? ["#FF4757", last.diagnosis?.category_label ?? "erro"] : flash === "ok" ? ["#00E676", `${last.event.tool} registrado`]
    : status?.observing ? ["#00E5FF", "observando"] : ["#93a1b5", status?.session ? "pausado" : "sem sessão"];
  const skill = last && radar.find((s) => last.event.skills.includes(s.id));
  const act = (m: string, p: string, b?: unknown) => api(m, p, b).catch(() => undefined);
  return <div className="flex h-screen flex-col overflow-hidden rounded-2xl border border-line bg-ground/95">
    <div data-tauri-drag-region className="flex h-[50px] shrink-0 items-center gap-3 px-4">
      <span className="relative h-2.5 w-2.5">{flash && <i key={last.event.id} aria-hidden className="ping absolute inset-0 rounded-full" style={{ background: color }} />}<i className="absolute inset-0 rounded-full transition-colors duration-300" style={{ background: color, boxShadow: `0 0 10px ${color}` }} /></span>
      <button type="button" className="min-w-0 flex-1 truncate text-left" aria-expanded={open} onClick={() => setOpen(!open)}><span key={text} className="rise inline-block">{text}</span>{status?.session && <span className="text-mute"> · {dur(status.session.active_seconds)}</span>}</button>
      <button type="button" className="text-mute hover:text-ink" onClick={() => invoke("open_main")}>Abrir</button>
      <button type="button" aria-label="Ocultar" className="text-mute hover:text-ink" onClick={() => invoke("island", { show: false, position: "" })}>×</button>
    </div>
    {open && <div className="stagger min-h-0 flex-1 space-y-2 overflow-auto border-t border-line px-4 py-3">
      <p>{status?.session ? `${status.session.title}, ${cmds(status.session.events)}` : "Nenhuma sessão ativa."}</p>
      {skill && <p className="text-mute">Em prática: {skill.name}{skill.score !== null && `, ${skill.score.toFixed(0)}/100`}</p>}
      {tips[0] && <p><span className="text-warn">◆</span> {tips[0].title}<span className="block text-mute">{tips[0].why}</span></p>}
      <p className="text-mute">IA {status?.ai ? "ativa" : "desligada"}</p>
      {status?.session && <button type="button" className="text-link" onClick={() => act("PUT", "/settings/paused", { value: !status.paused })}>{status.paused ? "Retomar" : "Pausar"} monitoramento</button>}
    </div>}
  </div>;
}
