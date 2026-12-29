import { motion } from "framer-motion";
import { X } from "lucide-react";
import { type ReactNode, useEffect, useRef, useState } from "react";
import { api } from "../lib/api";
import { NEUTRAL } from "../lib/format";
import { Burst, Decode, useCalm } from "../lib/motion";
import { useAction, useApi, useStore } from "../lib/store";

export function Button({ kind = "plain", className = "", ...p }: { kind?: "main" | "plain" | "ghost" | "danger" } & React.ButtonHTMLAttributes<HTMLButtonElement>) {
  const style = { main: "bg-electric text-white hover:bg-[#3b76f5]", plain: "border border-line bg-raised hover:border-[#34465f]", ghost: "text-mute hover:text-ink hover:bg-raised", danger: "border border-bad/50 text-bad hover:bg-bad/10" }[kind];
  return <button type="button" {...p} className={`inline-flex items-center justify-center gap-2 rounded-md px-3 py-1.5 font-medium whitespace-nowrap btn ${kind} ${style} ${className}`} />;
}
export function Page({ title, text, actions, children, wide }: { title: string; text?: string; actions?: ReactNode; children: ReactNode; wide?: boolean }) {
  return <div className={`page mx-auto px-6 py-6 lg:px-10 ${wide ? "max-w-[2200px]" : "max-w-6xl"}`}>
    <header className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div className="max-w-2xl"><h1 className="text-2xl font-semibold tracking-tight"><Decode text={title} /></h1>{text && <p className="mt-1 text-mute">{text}</p>}</div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </header>{children}</div>;
}
/** Conteúdo que entra quando a rolagem chega até ele. */
export function Reveal({ children, className = "" }: { children: ReactNode; className?: string }) {
  const calm = useCalm();
  return <motion.section initial={calm ? false : { opacity: 0, y: 44, scale: 0.97 }} whileInView={{ opacity: 1, y: 0, scale: 1 }} viewport={{ once: true, amount: 0.08 }} transition={{ type: "spring", stiffness: 150, damping: 20 }} className={className}>{children}</motion.section>;
}
export const Panel = ({ title, children, className = "", aside }: { title?: string; children: ReactNode; className?: string; aside?: ReactNode }) =>
  <Reveal className={`glow rounded-lg border border-line bg-surface/80 p-5 ${className}`}>{(title || aside) && <div className="mb-3 flex items-center justify-between gap-3"><h2 className="font-semibold">{title}</h2>{aside}</div>}{children}</Reveal>;
export const Empty = ({ children, action }: { children: ReactNode; action?: ReactNode }) => <div className="py-10 text-center text-mute"><p className="mx-auto max-w-md">{children}</p>{action && <div className="mt-4">{action}</div>}</div>;
export const Problem = ({ text, retry }: { text: string; retry?: () => void }) => <div role="alert" className="flex items-center justify-between gap-4 rounded-md border border-bad/40 bg-bad/5 px-4 py-3">{text}{retry && <Button onClick={retry}>Tentar de novo</Button>}</div>;
export const Loading = () => <p className="dots flex justify-center gap-2 py-12" role="status"><i /><i /><i /><span className="sr-only">Carregando…</span></p>;
export const Pre = ({ children }: { children: ReactNode }) => <pre className="overflow-auto rounded-md border border-line bg-ground p-4 font-mono text-[13px] whitespace-pre-wrap">{children}</pre>;
export const Field = ({ label, children, hint }: { label: string; children: ReactNode; hint?: string }) => <label className="block"><span className="mb-1 block text-mute">{label}</span>{children}{hint && <span className="mt-1 block text-[13px] text-mute">{hint}</span>}</label>;
export const Switch = ({ label, hint, value, onChange }: { label: string; hint?: string; value: boolean; onChange: (v: boolean) => void }) =>
  <label className="flex cursor-pointer items-start justify-between gap-6 border-b border-line py-3 last:border-0"><span><span className="font-medium">{label}</span>{hint && <span className="block max-w-xl text-mute">{hint}</span>}</span>
    <input type="checkbox" role="switch" checked={value} onChange={(e) => onChange(e.target.checked)} className="peer sr-only" />
    <span aria-hidden className="mt-0.5 h-5 w-9 shrink-0 rounded-full border border-line bg-raised p-0.5 transition-colors peer-checked:bg-electric peer-focus-visible:outline-2 peer-focus-visible:outline-neon"><span className={`block h-3.5 w-3.5 rounded-full bg-ink transition-transform ${value ? "translate-x-4" : ""}`} /></span></label>;

const SEV: Record<string, [string, string]> = { critica: ["▲", "text-bad"], alta: ["▲", "text-bad"], media: ["◆", "text-warn"], baixa: ["●", "text-mute"], informativa: ["●", "text-mute"] };
export const Severity = ({ v }: { v: string }) => <span className="whitespace-nowrap"><span aria-hidden className={`${SEV[v]?.[1]} mr-1.5 text-xs`}>{SEV[v]?.[0]}</span>{v.replace("critica", "crítica").replace("media", "média")}</span>;
export const OutcomeMark = ({ v }: { v: string }) => <span aria-hidden className={v === "sucesso" ? "text-ok" : NEUTRAL.includes(v) ? "text-mute" : "text-bad"}>{v === "sucesso" ? "✓" : NEUTRAL.includes(v) ? "–" : "✗"}</span>;

export function Modal({ title, onClose, children, wide }: { title: string; onClose: () => void; children: ReactNode; wide?: boolean }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => { ref.current?.showModal(); }, []);
  return <dialog ref={ref} onCancel={(e) => { e.preventDefault(); onClose(); }} className={`m-auto w-[calc(100%-2rem)] ${wide ? "max-w-4xl" : "max-w-xl"} rounded-xl border border-line bg-surface p-0 text-ink backdrop:bg-black/70`}>
    <div className="flex items-center justify-between border-b border-line px-5 py-3"><h2 className="text-base font-semibold">{title}</h2><Button kind="ghost" aria-label="Fechar" onClick={onClose}><X size={16} /></Button></div>
    <div className="max-h-[75vh] overflow-auto p-5">{children}</div></dialog>;
}

export type FieldDef = { key: string; label: string; type?: "text" | "area" | "select" | "skills" | "skill" | "number" | "check" | "date"; options?: string[]; initial?: unknown; hint?: string };
export function RecordForm({ kind, fields, record, parent, onDone, titleLabel = "Título" }: { kind: string; fields: FieldDef[]; record?: any; parent?: number; onDone: (r?: any) => void; titleLabel?: string }) {
  const catalog = useStore((s) => s.catalog);
  const { busy, run } = useAction();
  const [title, setTitle] = useState<string>(record?.title ?? "");
  const [data, setData] = useState<any>(() => Object.fromEntries(fields.map((f) => [f.key, record?.data[f.key] ?? f.initial ?? (f.type === "skills" ? [] : f.type === "check" ? false : f.type === "number" ? 0 : f.type === "select" ? f.options![0] : "")])));
  const set = (k: string, v: unknown) => setData((d: any) => ({ ...d, [k]: v }));
  return <form className="space-y-4" onSubmit={async (e) => { e.preventDefault(); const r = await run(() => record ? api("PUT", `/record/${record.id}`, { title, data }) : api("POST", `/records/${kind}`, { title, data, parent_id: parent }), "Salvo."); if (r) onDone(r); }}>
    <Field label={titleLabel}><input required autoFocus maxLength={300} value={title} onChange={(e) => setTitle(e.target.value)} /></Field>
    {fields.map((f) => f.type === "skills" ? <fieldset key={f.key}><legend className="mb-1 text-mute">{f.label}</legend><div className="flex flex-wrap gap-1.5">{catalog?.skills.map((s) => { const on = data[f.key].includes(s.id); return <button key={s.id} type="button" aria-pressed={on} onClick={() => set(f.key, on ? data[f.key].filter((x: string) => x !== s.id) : [...data[f.key], s.id])} className={`chip rounded-full border px-2.5 py-0.5 text-[13px] ${on ? "border-electric bg-electric/20" : "border-line text-mute"}`}>{s.name}</button>; })}</div></fieldset>
      : f.type === "check" ? <label key={f.key} className="flex items-center gap-2"><input type="checkbox" checked={data[f.key]} onChange={(e) => set(f.key, e.target.checked)} />{f.label}</label>
      : <Field key={f.key} label={f.label} hint={f.hint}>{f.type === "area" ? <textarea rows={4} value={data[f.key]} onChange={(e) => set(f.key, e.target.value)} />
        : f.type === "select" ? <select value={data[f.key]} onChange={(e) => set(f.key, e.target.value)}>{f.options!.map((o) => <option key={o}>{o}</option>)}</select>
        : f.type === "skill" ? <select value={data[f.key]} onChange={(e) => set(f.key, e.target.value)}><option value="">Nenhuma</option>{catalog?.skills.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</select>
        : <input type={f.type ?? "text"} min={f.type === "number" ? 0 : undefined} max={f.type === "number" ? 100 : undefined} value={data[f.key]} onChange={(e) => set(f.key, f.type === "number" ? Number(e.target.value) : e.target.value)} />}</Field>)}
    <div className="flex justify-end gap-2"><Button onClick={() => onDone()}>Cancelar</Button><Button kind="main" type="submit" disabled={busy}>Salvar</Button></div>
  </form>;
}

/** Lista com criação, edição e remoção de um tipo de registro. */
export function Records({ kind, noun, fields, empty, render, parent, extra, titleLabel }: { kind: string; noun: string; fields: FieldDef[]; empty: string; render: (r: any, reload: () => void) => ReactNode; parent?: number; extra?: ReactNode; titleLabel?: string }) {
  const { data, error, reload } = useApi<any[]>(`/records/${kind}${parent ? `?parent=${parent}` : ""}`);
  const [edit, setEdit] = useState<any>(null);
  const [gone, setGone] = useState<any>(null);
  const { run } = useAction();
  const add = <Button kind="main" onClick={() => setEdit({})}>Adicionar {noun}</Button>;
  return <>
    <div className="mb-3 flex flex-wrap justify-end gap-2">{extra}{data?.length ? add : null}</div>
    {error ? <Problem text={error} retry={reload} /> : !data ? <Loading /> : !data.length ? <Empty action={add}>{empty}</Empty>
      : <ul className="glow divide-y divide-line rounded-lg border border-line bg-surface/80">{data.map((r) => <li key={r.id} className="flex items-start justify-between gap-4 p-4"><div className="min-w-0 flex-1">{render(r, reload)}</div><div className="flex shrink-0 gap-1"><Button kind="ghost" onClick={() => setEdit(r)}>Editar</Button><Button kind="ghost" onClick={() => setGone(r)}>Excluir</Button></div></li>)}</ul>}
    {edit && <Modal title={edit.id ? "Editar" : `Adicionar ${noun}`} onClose={() => setEdit(null)}><RecordForm kind={kind} fields={fields} parent={parent} record={edit.id ? edit : undefined} titleLabel={titleLabel} onDone={(r) => { setEdit(null); if (r) reload(); }} /></Modal>}
    {gone && <Confirm title={`Excluir "${gone.title}"?`} text="O registro será apagado do banco local. Não é possível desfazer." action="Excluir" onClose={() => setGone(null)} onYes={async () => { await run(() => api("DELETE", `/record/${gone.id}`), "Excluído."); setGone(null); reload(); }} />}
  </>;
}
export function Confirm({ title, text, action, onYes, onClose }: { title: string; text: string; action: string; onYes: () => void; onClose: () => void }) {
  return <Modal title={title} onClose={onClose}><p className="text-mute">{text}</p><div className="mt-5 flex justify-end gap-2"><Button onClick={onClose}>Cancelar</Button><Button kind="danger" onClick={onYes}>{action}</Button></div></Modal>;
}

export function Quiz({ item, onNext }: { item: any; onNext: () => void }) {
  const [res, setRes] = useState<any>(null);
  const [picked, setPicked] = useState<number | null>(null);
  const [sure, setSure] = useState(true);
  const { busy, run } = useAction();
  const send = async (id: number | null) => { setPicked(id); setRes(await run(() => api("POST", "/review", { id: item.id, option: id, confident: sure })) ?? null); };
  return <div className="max-w-2xl">
    <p className="text-mute">{item.skill_name} · {item.concept_title}</p>
    <h2 className="mt-1 mb-4 text-lg font-medium">{item.question}</h2>
    <div key={item.id} className="stagger space-y-2">{item.options.map((o: any) => { const right = res && o.id === res.answer_id, wrong = res && o.id === picked && !right; return <button key={o.id} type="button" disabled={busy || !!res} onClick={() => send(o.id)} className={`row flex w-full justify-between rounded-md border px-4 py-2.5 text-left disabled:opacity-100 ${right ? "hit border-ok bg-ok/10" : wrong ? "miss border-bad bg-bad/10" : "border-line bg-surface hover:border-electric"}`}>{o.text}{right && <span>✓ correta</span>}{wrong && <span>✗ sua resposta</span>}</button>; })}</div>
    {!res ? <div className="mt-4 flex items-center justify-between"><label className="flex items-center gap-2 text-mute"><input type="checkbox" checked={!sure} onChange={(e) => setSure(!e.target.checked)} />Estou em dúvida</label><Button kind="ghost" disabled={busy} onClick={() => send(null)}>Não sei</Button></div>
      : <div className="rise mt-4" aria-live="polite">{res.correct && <Burst />}<p>{res.explanation}</p><p className="mt-1 text-mute">{res.concept}</p><p className="mt-1 text-mute">Próxima revisão: {new Date(res.due * 1000).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" })}</p><Button kind="main" className="mt-4" onClick={() => { setRes(null); setPicked(null); onNext(); }}>Continuar</Button></div>}
  </div>;
}
export const SaveButtons = ({ path, formats = ["md", "html", "pdf"] }: { path: string; formats?: string[] }) => { const { busy, run } = useAction(); return <>{formats.map((f) => <Button key={f} disabled={busy} onClick={() => run(() => api("GET", `${path}${path.includes("?") ? "&" : "?"}format=${f}`), (r: any) => `Salvo em ${r.path}`)}>Salvar {f.toUpperCase()}</Button>)}</>; };
