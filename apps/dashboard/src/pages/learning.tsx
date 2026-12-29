import * as d3 from "d3";
import { useEffect, useMemo, useRef, useState } from "react";
import { Button, Empty, Field, type FieldDef, Loading, Modal, Page, Panel, Problem, Quiz, Records } from "../components/ui";
import { api } from "../lib/api";
import { num, when } from "../lib/format";
import { Bar } from "../lib/motion";
import { useAction, useApi, useStore } from "../lib/store";

const MODE_TEXT: Record<string, string> = { professor: "Explica com exemplos e exercícios.", mentor: "Dá pistas e incentiva o raciocínio.", examinador: "Pergunta sem entregar a resposta.", silencioso: "Resume o que você praticou.", revisao: "Prioriza o que está sendo esquecido." };

export function Mentor() {
  const { settings, set, catalog, status } = useStore();
  const mode = settings?.mentor_mode ?? "mentor";
  const past = useApi<any[]>("/records/chat?limit=30");
  const [log, setLog] = useState<any[]>([]);
  const [text, setText] = useState("");
  const [quiz, setQuiz] = useState<any>(null);
  const { busy, run } = useAction();
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => { if (past.data) setLog([...past.data].sort((a, b) => a.id - b.id).map((r) => r.data)); }, [past.data]);
  useEffect(() => { end.current?.scrollIntoView({ block: "end" }); }, [log, quiz]);
  const free = mode === "silencioso" || mode === "revisao";
  const send = () => run(async () => {
    const q = text.trim();
    if (!q && !free && mode !== "examinador") return;
    if (q) setLog((l) => [...l, { role: "user", body: q }]);
    setText("");
    const r = await api("POST", "/mentor", { question: q, mode });
    setLog((l) => [...l, { role: "mentor", body: r.text, source: r.source }]);
    setQuiz(r.quiz);
  });
  return <div className="mx-auto flex h-full max-w-3xl flex-col px-6 py-6">
    <div className="mb-3 flex flex-wrap gap-1.5" role="radiogroup" aria-label="Modo do mentor">{Object.entries(catalog?.modes ?? {}).map(([k, v]) => <button key={k} type="button" role="radio" aria-checked={mode === k} onClick={() => run(() => set("mentor_mode", k))} className={`rounded-full border px-3 py-1 ${mode === k ? "border-electric bg-electric/20" : "border-line text-mute"}`}>{v}</button>)}</div>
    <p className="text-mute">{MODE_TEXT[mode]} {status?.ai ? "Usando IA, com dados sensíveis removidos antes do envio." : "Usando a base local. A IA está desligada."}</p>
    <div className="min-h-0 flex-1 space-y-4 overflow-auto py-5">{!log.length && <Empty>Pergunte sobre um conceito, uma ferramenta ou um erro. Por exemplo: o que é o handshake TCP?</Empty>}
      {log.map((m, i) => <div key={i} className={m.role === "user" ? "ml-auto w-fit max-w-[85%] rounded-lg bg-electric/25 px-4 py-2" : ""}><p className="whitespace-pre-wrap">{m.body}</p>{m.source && <p className="mt-1 text-[13px] text-mute">Fonte: {m.source}</p>}</div>)}
      {quiz && <Quiz key={quiz.id} item={quiz} onNext={() => setQuiz(null)} />}{busy && <p className="text-mute">Pensando…</p>}<div ref={end} /></div>
    <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); void send(); }}><input aria-label="Mensagem" value={text} onChange={(e) => setText(e.target.value)} placeholder={free ? "Neste modo a mensagem é opcional" : "Escreva sua pergunta"} /><Button kind="main" type="submit" disabled={busy}>Enviar</Button></form>
  </div>;
}

const MODULE: FieldDef[] = [{ key: "description", label: "Descrição", type: "area" }, { key: "objectives", label: "Objetivos", type: "area" }, { key: "prerequisites", label: "Pré-requisitos" }, { key: "tools", label: "Ferramentas relacionadas" }, { key: "skills", label: "Competências relacionadas", type: "skills" }, { key: "progress", label: "Progresso (%)", type: "number" }, { key: "exercises", label: "Exercícios", type: "area" }, { key: "assessments", label: "Avaliações", type: "area" }, { key: "notes", label: "Anotações", type: "area" }, { key: "reviewed_at", label: "Última revisão", type: "date" }];
export function Solyd() {
  const [open, setOpen] = useState(false);
  const [text, setText] = useState("");
  const [n, setN] = useState(0);
  const { busy, run } = useAction();
  const names = text.split("\n").map((x) => x.trim()).filter(Boolean);
  return <Page title="Solyd" text="Cadastre os módulos que você está estudando. O KALYPS não acessa a plataforma.">
    <Records key={n} kind="modulo" noun="módulo" titleLabel="Nome" fields={MODULE} empty="Nenhum módulo cadastrado." extra={<Button onClick={() => setOpen(true)}>Importar lista</Button>} render={(r) => <><div className="flex justify-between gap-3"><b className="font-medium">{r.title}</b><span>{r.data.progress}%</span></div><Bar className="my-2" v={r.data.progress} /><p className="text-mute">{r.data.description}</p>{r.data.reviewed_at && <p className="text-mute">Revisado em {r.data.reviewed_at.split("-").reverse().join("/")}</p>}</>} />
    {open && <Modal title="Importar módulos" onClose={() => setOpen(false)}><Field label="Um módulo por linha"><textarea rows={10} value={text} onChange={(e) => setText(e.target.value)} /></Field><div className="mt-4 flex justify-end"><Button kind="main" disabled={busy || !names.length} onClick={async () => { await run(async () => { for (const title of names) await api("POST", "/records/modulo", { title, data: {} }); }, `${names.length} módulos importados.`); setOpen(false); setText(""); setN(n + 1); }}>Importar {names.length || ""}</Button></div></Modal>}
  </Page>;
}

const STATUS: Record<string, [string, string]> = { dominada: ["Dominada (60 ou mais)", "#F1F5F9"], desenvolvimento: ["Em desenvolvimento", "#3B82F6"], nao_avaliada: ["Ainda não avaliada", "transparent"] };
export function Tree() {
  const { data, error, reload } = useApi("/tree", true);
  const { open, set } = useStore();
  const [hot, setHot] = useState("");
  const [track, setTrack] = useState("");
  const { run } = useAction();
  const layout = useMemo(() => {
    if (!data) return null;
    const depth = (id: string): number => Math.max(0, ...data.links.filter((l: any) => l.target === id).map((l: any) => depth(l.source) + 1));
    const cols = d3.group([...data.nodes].sort((a: any, b: any) => d3.ascending(a.category, b.category)), (n: any) => depth(n.id));
    const pos = new Map<string, [number, number]>();
    const tall = d3.max([...cols.values()], (c) => c.length)!;
    for (const [d, nodes] of cols) nodes.forEach((n: any, i) => pos.set(n.id, [90 + d * 190, ((i + 0.5) / nodes.length) * tall * 62 + 20]));
    return { pos, w: cols.size * 190 + 20, h: tall * 62 + 40 };
  }, [data]);
  if (error) return <Page title="Skill Tree"><Problem text={error} retry={reload} /></Page>;
  if (!data || !layout) return <Loading />;
  const link = d3.linkHorizontal<any, [number, number]>();
  const on = (id: string) => !track || data.tracks[track].includes(id);
  return <Page wide title="Skill Tree" text="Cada linha liga um pré-requisito à competência que depende dele." actions={<><select aria-label="Trilha" className="!w-auto" value={track} onChange={(e) => setTrack(e.target.value)}><option value="">Todas as trilhas</option>{Object.keys(data.tracks).map((t) => <option key={t}>{t}</option>)}</select>
    <select aria-label="Meta profissional" className="!w-auto" value={data.career} onChange={(e) => run(() => set("career", e.target.value), "Meta atualizada.").then(reload)}><option value="">Sem meta profissional</option>{Object.keys(data.careers).map((t) => <option key={t}>{t}</option>)}</select></>}>
    <div className="glow overflow-x-auto rounded-lg border border-line bg-surface/60"><svg viewBox={`0 0 ${layout.w} ${layout.h}`} className="w-full min-w-[900px]" style={{ maxHeight: "68vh" }}>
      {data.links.map((l: any) => <path key={l.source + l.target} d={link({ source: layout.pos.get(l.source)!, target: layout.pos.get(l.target)! })!} fill="none" pathLength={1} className="wire" stroke={hot && (l.source === hot || l.target === hot) ? "#00E5FF" : on(l.source) && on(l.target) ? "#3d5273" : "#172030"} strokeWidth={hot && (l.source === hot || l.target === hot) ? 2.5 : 1.5} />)}
      {data.nodes.map((n: any) => { const [x, y] = layout.pos.get(n.id)!; return <g key={n.id} transform={`translate(${x},${y})`} opacity={on(n.id) ? 1 : 0.25} role="button" tabIndex={0} aria-label={`${n.name}: ${STATUS[n.status][0]}`} className="leaf cursor-pointer" onMouseEnter={() => setHot(n.id)} onMouseLeave={() => setHot("")} onFocus={() => setHot(n.id)} onBlur={() => setHot("")} onClick={() => open(n.id)} onKeyDown={(e) => e.key === "Enter" && open(n.id)}><circle r={22} fill="transparent" /><circle className="knot" r={9} fill={STATUS[n.status][1] === "transparent" ? "#0B1018" : STATUS[n.status][1]} stroke={n.status === "nao_avaliada" ? "#5b6b82" : STATUS[n.status][1]} strokeWidth={2} strokeDasharray={n.status === "nao_avaliada" ? "3 3" : undefined} /><text y={25} textAnchor="middle" fontSize={12} fill={n.status === "nao_avaliada" ? "#93a1b5" : "#F1F5F9"} stroke="#0B1018" strokeWidth={4} paintOrder="stroke">{n.name}{n.score !== null ? ` ${Math.round(n.score)}` : ""}</text></g>; })}
    </svg></div>
    <div className="mt-2 flex flex-wrap gap-5 text-mute">{Object.entries(STATUS).map(([k, [t, c]]) => <span key={k} className="flex items-center gap-2"><i className="h-3 w-3 rounded-full border-2" style={{ background: c, borderColor: c === "transparent" ? "#5b6b82" : c, borderStyle: c === "transparent" ? "dashed" : "solid" }} />{t}</span>)}</div>
    {data.career && <Panel className="mt-6" title={`Trilha para ${data.career}`}>{data.path.length ? <ol className="divide-y divide-line">{data.path.map((p: any, i: number) => <li key={p.id} className="flex justify-between py-2"><button type="button" className="hover:text-link" onClick={() => open(p.id)}>{i + 1}. {p.name}</button><span className="text-mute">{p.score === null ? "não avaliada" : num(p.score)}{p.target ? `, meta ${p.target}` : ", pré-requisito"}</span></li>)}</ol> : <p>Você atingiu todos os níveis desta meta.</p>}</Panel>}
    <h2 className="mt-8 mb-2 text-lg font-semibold">Metas pessoais</h2>
    <Records kind="meta" noun="meta" titleLabel="Meta" fields={[{ key: "skill", label: "Competência", type: "skill" }, { key: "target", label: "Nível desejado", type: "number", initial: 50 }, { key: "deadline", label: "Prazo", type: "date" }, { key: "status", label: "Situação", type: "select", options: ["ativa", "concluida", "cancelada"] }]} empty="Nenhuma meta pessoal." render={(r) => { const s = data.nodes.find((n: any) => n.id === r.data.skill); return <><b className="font-medium">{r.title}</b><p className="text-mute">{s ? `${s.name}: ${s.score === null ? "não avaliada" : num(s.score)}, meta ${r.data.target}` : "Sem competência associada"}{r.data.deadline && `, até ${r.data.deadline.split("-").reverse().join("/")}`} ({r.data.status})</p></>; }} />
  </Page>;
}

export function Reviews() {
  const { data, error, reload } = useApi("/review?limit=20");
  const [i, setI] = useState(0);
  useEffect(() => setI(0), [data]);
  const item = data?.items[i];
  return <Page title="Revisões" text="Repetição espaçada com FSRS. A retenção só conta como evidência depois de pelo menos um dia.">
    {error ? <Problem text={error} retry={reload} /> : !data ? <Loading /> : <><p className="mb-6 text-mute">{data.due} vencidas, {data.new} novas{data.items.length > 0 && `, questão ${Math.min(i + 1, data.items.length)} de ${data.items.length}`}</p>
      {item ? <Quiz key={item.id} item={item} onNext={() => i + 1 < data.items.length ? setI(i + 1) : reload()} /> : <Empty action={<Button onClick={reload}>Atualizar</Button>}>Tudo revisado. Próxima revisão: {when(data.next_due)}.</Empty>}</>}
  </Page>;
}

export function Challenges() {
  const { data, error, reload } = useApi<any[]>("/challenges");
  const { busy, run } = useAction();
  const [msg, setMsg] = useState<Record<string, any>>({});
  const act = async (c: any, action: string) => { const r = await run(() => api("POST", `/attempts/${c.attempt.id}/${action}`)); if (r) { setMsg({ ...msg, [c.id]: r }); reload(); } };
  return <Page title="Desafios" text="Cada desafio usa dados novos em um laboratório sem rede e sem acesso aos seus arquivos. A validação é automática.">
    {error ? <Problem text={error} retry={reload} /> : !data ? <Loading /> : <ul className="glow divide-y divide-line rounded-lg border border-line bg-surface/80">{data.map((c) => { const m = msg[c.id]; return <li key={c.id} className="p-5"><div className="flex flex-wrap items-start justify-between gap-4"><div className="max-w-2xl"><h2 className="font-semibold">{c.title}{c.solved > 0 && <span className="ml-2 text-ok">✓ <span className="text-[13px] font-normal text-mute">resolvido {c.solved}x</span></span>}</h2><p className="text-mute">{c.category} · nível {c.level} de 3 · {c.skills.join(", ")}</p><p className="mt-1">{c.goal}</p></div>
      {!c.attempt ? <Button kind="main" disabled={busy} onClick={() => run(() => api("POST", `/challenges/${c.id}/start`)).then(() => { setMsg({ ...msg, [c.id]: null }); reload(); })}>{c.solved ? "Refazer" : "Iniciar"}</Button> : <div className="flex flex-wrap gap-2"><Button kind="main" disabled={busy} onClick={() => act(c, "check")}>Verificar</Button><Button disabled={busy || c.attempt.hints.length >= c.hints_total} onClick={() => act(c, "hint")}>Pista {c.attempt.hints.length}/{c.hints_total}</Button><Button disabled={busy} onClick={() => act(c, "reset")}>Reiniciar</Button><Button kind="ghost" disabled={busy} onClick={() => act(c, "quit")}>Desistir</Button></div>}</div>
      {c.attempt && <div className="mt-3 space-y-2"><p className="text-mute">Abra o laboratório no terminal:</p><code className="block rounded-md border border-line bg-ground px-3 py-2 font-mono text-neon select-all">kalyps desafios abrir {c.id}</code>{c.attempt.hints.map((h: string, i: number) => <p key={i}><span className="text-warn">Pista {i + 1}:</span> {h}</p>)}</div>}
      {m?.message && <p className="mt-3" role="status"><span className={m.ok ? "text-ok" : "text-warn"}>{m.ok ? "✓" : "✗"}</span> {m.message}</p>}{m?.attempt?.explain && <p className="mt-1 text-mute">{m.attempt.explain}</p>}</li>; })}</ul>}
  </Page>;
}

const METHOD = ["Li e entendi o escopo", "Registrei hipóteses antes de testar", "Enumerei antes de explorar", "Anotei comandos e resultados", "Validei cada achado", "Escrevi o que aprendi"];
const CTF: FieldDef[] = [{ key: "platform", label: "Plataforma", type: "select", options: ["TryHackMe", "Hack The Box", "PortSwigger Academy", "VulnHub", "PicoCTF", "OverTheWire", "Solyd", "Outro"] }, { key: "status", label: "Situação", type: "select", options: ["planejada", "em andamento", "concluida"] }, { key: "objectives", label: "Objetivos", type: "area" }, { key: "skills", label: "Competências praticadas", type: "skills" }, { key: "hypotheses", label: "Hipóteses", type: "area", hint: "O que você acha que vai encontrar, e por quê." }, { key: "evidence", label: "Evidências", type: "area" }, { key: "notes", label: "Anotações", type: "area" }, { key: "lessons", label: "Lições aprendidas", type: "area", hint: "Com evidências e lições escritas, a conclusão conta como resolução independente." }, { key: "used_writeup", label: "Usei um writeup", type: "check" }];
function Timer({ r, reload }: { r: any; reload: () => void }) {
  const [, tick] = useState(0);
  const { busy, run } = useAction();
  const on = r.data.timer_started;
  useEffect(() => { if (!on) return; const t = setInterval(() => tick((x) => x + 1), 1000); return () => clearInterval(t); }, [on]);
  const total = r.data.seconds + (on ? Date.now() / 1000 - on : 0);
  const toggle = () => run(() => api("PUT", `/record/${r.id}`, { data: on ? { timer_started: null, seconds: Math.round(total) } : { timer_started: Date.now() / 1000, status: "em andamento" } })).then(reload);
  return <span className="flex items-center gap-3"><span className="font-mono">{new Date(total * 1000).toISOString().slice(11, 19)}</span><Button disabled={busy || r.data.status === "concluida"} onClick={toggle}>{on ? "Parar" : "Cronometrar"}</Button></span>;
}
export function Ctf() {
  const { run } = useAction();
  const { set, settings, go } = useStore();
  return <Page title="CTF Coach" text="Acompanhe laboratórios autorizados. O foco é a sua metodologia, não a resposta.">
    <Records kind="atividade" noun="atividade" titleLabel="Nome do laboratório" fields={CTF} empty="Nenhuma atividade cadastrada." render={(r, reload) => <><div className="flex flex-wrap items-center justify-between gap-3"><span><b className="font-medium">{r.title}</b><span className="block text-mute">{r.data.platform}, {r.data.status.replace("concluida", "concluída")}</span></span><Timer r={r} reload={reload} /></div>
      {r.data.hypotheses && <p className="mt-2 whitespace-pre-wrap"><span className="text-mute">Hipóteses:</span> {r.data.hypotheses}</p>}
      <details className="mt-2"><summary className="cursor-pointer text-mute">Metodologia: {r.data.methodology.length} de {METHOD.length}</summary><div className="mt-2 space-y-1">{METHOD.map((m) => <label key={m} className="flex items-center gap-2"><input type="checkbox" checked={r.data.methodology.includes(m)} onChange={(e) => run(() => api("PUT", `/record/${r.id}`, { data: { methodology: e.target.checked ? [...r.data.methodology, m] : r.data.methodology.filter((x: string) => x !== m) } })).then(reload)} />{m}</label>)}</div></details>
      <button type="button" className="mt-2 text-link hover:underline" onClick={() => run(async () => { if (settings.mentor_mode !== "mentor") await set("mentor_mode", "mentor"); go("mentor"); })}>Pedir uma pista ao mentor</button></>} />
  </Page>;
}
