import { motion } from "framer-motion";
import { X } from "lucide-react";
import { useEffect } from "react";
import { api } from "../lib/api";
import { dur, num, when } from "../lib/format";
import { Count, useCalm } from "../lib/motion";
import { useAction, useApi, useStore } from "../lib/store";
import Line from "./Line";
import { Button, Loading, Problem } from "./ui";

export default function SkillPanel({ id }: { id: string }) {
  const { open, go } = useStore();
  const calm = useCalm();
  const { data: d, error, reload } = useApi(`/skills/${id}`, true);
  const { run } = useAction();
  useEffect(() => { const k = (e: KeyboardEvent) => e.key === "Escape" && open(null); addEventListener("keydown", k); return () => removeEventListener("keydown", k); }, [open]);
  const H = ({ children }: { children: string }) => <h3 className="mt-6 mb-2 font-semibold">{children}</h3>;
  return <motion.aside aria-label="Detalhes da competência" initial={calm ? false : { x: 120, opacity: 0 }} animate={{ x: 0, opacity: 1 }} exit={{ x: calm ? 0 : 120, opacity: 0 }} transition={{ type: "spring", stiffness: 320, damping: 32 }} className="fixed inset-y-0 right-0 z-50 w-full max-w-lg overflow-auto border-l border-line bg-surface p-6 shadow-2xl">
    <Button kind="ghost" className="absolute top-4 right-4" aria-label="Fechar" onClick={() => open(null)}><X size={16} /></Button>
    {error ? <Problem text={error} retry={reload} /> : !d ? <Loading /> : <div className="stagger">
      <p className="text-mute">{d.category}</p><h2 className="text-xl font-semibold">{d.name}</h2>
      {d.score === null ? <p className="mt-3">Ainda não avaliado. <span className="text-mute">{d.missing ? `Faltam ${d.missing} evidências distintas.` : "As evidências ainda cobrem poucos indicadores."}</span></p>
        : <p className="mt-3"><span className="text-3xl font-semibold"><Count v={d.score} /></span><span className="text-mute"> demonstrados. O valor real pode chegar a {num(d.upper)}.</span></p>}
      <p className="mt-1 text-mute">Confiança {Math.round(d.confidence * 100)}% · {dur(d.active_seconds)} de prática · última atividade {when(d.last)}{d.next_target ? ` · próxima meta ${d.next_target}` : ""}</p>
      <H>Como a nota é formada</H>
      <table className="w-full"><thead><tr><th>Indicador</th><th>Peso</th><th>Valor</th><th>Evidências</th></tr></thead><tbody>{d.indicators.map((i: any) => <tr key={i.id}><td>{i.label}</td><td>{num(i.weight)}%</td><td>{i.value === null ? <span className="text-mute">sem dados</span> : num(i.value)}</td><td>{i.evidences}</td></tr>)}</tbody></table>
      {d.history.filter((h: any) => h.score !== null).length > 1 && <><H>Evolução</H><Line height={170} max={100} series={[{ name: d.name, color: "#3B82F6", step: true, points: d.history.filter((h: any) => h.score !== null).map((h: any) => [h.ts, h.score]) }]} /></>}
      {d.errors.length > 0 && <><H>Erros recorrentes</H><ul>{d.errors.map((e: any) => <li key={e.tool + e.label}>{e.tool}: {e.label} <span className="text-mute">({e.count})</span></li>)}</ul></>}
      {d.tools.length > 0 && <><H>Ferramentas utilizadas</H><p className="font-mono text-[13px]">{d.tools.map((t: any) => `${t.tool} (${t.count})`).join("  ")}</p></>}
      <H>Conceitos</H>
      <p><span className="text-mute">Dominados:</span> {d.concepts.mastered.join(", ") || "nenhum confirmado"}</p><p><span className="text-mute">Pendentes:</span> {d.concepts.pending.join(", ") || "nenhum"}</p>
      <H>Praticar</H>
      <div className="flex flex-wrap gap-2">{d.exercises.map((e: any) => <Button key={e.id} onClick={() => go("desafios")}>{e.title}{e.solved && " ✓"}</Button>)}{d.questions > 0 && <Button onClick={() => go("revisoes")}>Responder questões</Button>}</div>
      {(d.prerequisites.length > 0 || d.related.length > 0) && <><H>Competências relacionadas</H><div className="flex flex-wrap gap-2">{[...d.prerequisites, ...d.related].map((r: any) => <Button key={r.id} kind="ghost" onClick={() => open(r.id)}>{r.name}</Button>)}</div></>}
      <H>Evidências utilizadas</H>
      {!d.evidences.length ? <p className="text-mute">Nenhuma ainda.</p> : <ul className="divide-y divide-line">{d.evidences.map((e: any) => <li key={e.id} className="flex items-start justify-between gap-3 py-2"><span>{e.detail}<span className="block text-mute">{e.indicator} · {when(e.ts)}</span></span><Button kind="ghost" title="Remove esta evidência e recalcula a nota" onClick={() => run(() => api("DELETE", `/evidences/${e.id}`), "Evidência contestada e nota recalculada.").then(reload)}>Contestar</Button></li>)}</ul>}
    </div>}
  </motion.aside>;
}
