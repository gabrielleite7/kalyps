import { useEffect, useMemo, useState } from "react";
import ForceGraph, { type GNode } from "../components/ForceGraph";
import { Button, Confirm, Empty, Loading, OutcomeMark, Page, Panel, Pre, Problem, Records, SaveButtons } from "../components/ui";
import { api } from "../lib/api";
import { CATEGORY, day, dur, num, when } from "../lib/format";
import { useAction, useApi, useStore } from "../lib/store";

export function Graph() {
  const { settings, set, catalog } = useStore();
  const all = useApi("/graph", true);
  const [back, setBack] = useState(0);
  const [kind, setKind] = useState("");
  const [cat, setCat] = useState("");
  const [mine, setMine] = useState(false);
  const [q, setQ] = useState("");
  const [sel, setSel] = useState<GNode | null>(null);
  const { run } = useAction();
  const src = all.data ?? all.stale;
  const first = useMemo(() => Math.min(Date.now() / 1000, ...(src?.nodes ?? []).map((n: any) => n.first ?? Infinity)), [src]);
  const cut = Date.now() / 1000 - (Date.now() / 1000 - first) * back;
  const bySize = settings?.ui.graph_size ?? "evidencias";
  const g = useMemo(() => {
    if (!src) return { nodes: [], links: [] };
    const degree = new Map<string, number>();
    for (const l of src.links) { degree.set(l.source, (degree.get(l.source) ?? 0) + 1); degree.set(l.target, (degree.get(l.target) ?? 0) + 1); }
    const nodes = src.nodes.filter((n: any) => (!kind || n.kind === kind) && (!cat || n.category === cat) && (!mine || n.evidences > 0) && (!n.first || !back || n.first <= cut))
      .map((n: any) => ({ ...n, dim: !n.evidences, color: CATEGORY[n.category], r: 5 + Math.min(12, bySize === "relevancia" ? (degree.get(n.id) ?? 0) * 1.1 : Math.log2(1 + n.evidences) * 2.4) }));
    const ids = new Set(nodes.map((n: any) => n.id));
    return { nodes, links: src.links.filter((l: any) => ids.has(l.source) && ids.has(l.target)) };
  }, [src, kind, cat, mine, bySize, back, cut]);
  if (all.error) return <Page title="Knowledge Graph"><Problem text={all.error} retry={all.reload} /></Page>;
  if (!src) return <Loading />;
  const kinds = [...new Set(src.nodes.map((n: any) => n.kind))] as string[];
  return <Page wide title="Knowledge Graph" text="Nós preenchidos têm evidência sua. Nós vazados são conceitos de referência que você ainda não demonstrou." actions={<><input aria-label="Pesquisar" className="!w-44" placeholder="Pesquisar" value={q} onChange={(e) => setQ(e.target.value)} /><select aria-label="Tipo" className="!w-auto" value={kind} onChange={(e) => setKind(e.target.value)}><option value="">Todos os tipos</option>{kinds.map((k) => <option key={k}>{k}</option>)}</select><select aria-label="Categoria" className="!w-auto" value={cat} onChange={(e) => setCat(e.target.value)}><option value="">Todas as categorias</option>{Object.keys(CATEGORY).map((k) => <option key={k}>{k}</option>)}</select><select aria-label="Tamanho dos nós" className="!w-auto" value={bySize} onChange={(e) => run(() => set("ui", { graph_size: e.target.value }))}><option value="evidencias">Tamanho por evidências</option><option value="relevancia">Tamanho por conexões</option></select></>}>
    <div className="glow relative h-[66vh] rounded-lg border border-line bg-surface/50"><ForceGraph nodes={g.nodes} links={g.links} find={q} onPick={setSel} />{sel && <div className="absolute top-3 left-3 w-72 rounded-md border border-line bg-raised p-4"><button type="button" aria-label="Fechar" className="float-right text-mute" onClick={() => setSel(null)}>×</button><b className="font-semibold">{sel.name}</b><p className="text-mute">{sel.kind}, {catalog?.skills.find((s) => s.id === sel.skill)?.name}</p>{sel.text && <p className="mt-2">{sel.text}</p>}<p className="mt-2 text-mute">{sel.evidences ? `${sel.evidences} evidências desde ${day(sel.first)}` : "Sem evidência sua ainda"}</p></div>}</div>
    <div className="mt-3 flex flex-wrap items-center gap-5 text-mute">{Object.entries(CATEGORY).map(([k, c]) => <span key={k} className="flex items-center gap-2"><i className="h-3 w-3 rounded-full" style={{ background: c }} />{k}</span>)}<label className="flex items-center gap-2"><input type="checkbox" checked={mine} onChange={(e) => setMine(e.target.checked)} />Só com evidência</label><label className="ml-auto flex items-center gap-3">{back ? `Até ${day(cut)}` : "Hoje"}<input type="range" min={0} max={1} step={0.02} value={1 - back} onChange={(e) => setBack(1 - +e.target.value)} className="!w-48" /></label></div>
  </Page>;
}

export function Memory() {
  const { go, status } = useStore();
  const [q, setQ] = useState("");
  const [rows, setRows] = useState<any[] | null>(null);
  const errors = useApi<any[]>("/errors?days=365");
  const { busy, run } = useAction();
  return <Page title="Memória" text="Tudo o que o KALYPS guardou sobre o seu aprendizado, pesquisável neste computador." actions={<Button disabled={busy} onClick={() => run(() => api("POST", "/obsidian"), (r: any) => `${r.written} notas gravadas em ${r.path}${r.skipped ? `; ${r.skipped} preservadas porque você as editou` : ""}`)}>Exportar para Obsidian</Button>}>
    <form className="mb-6 flex max-w-xl gap-2" onSubmit={(e) => { e.preventDefault(); void run(async () => setRows(await api("GET", `/search?q=${encodeURIComponent(q)}`))); }}><input required aria-label="Buscar na memória" placeholder="Buscar comandos, notas e projetos" value={q} onChange={(e) => setQ(e.target.value)} /><Button kind="main" type="submit" disabled={busy}>Buscar</Button></form>
    {rows && (rows.length ? <Panel className="mb-6"><ul className="divide-y divide-line">{rows.map((r) => <li key={r.type + r.id} className="py-2"><span className="text-mute">{r.type}, {when(r.ts)}</span><p>{r.title}</p><p className="font-mono text-[13px] break-all text-mute">{r.text}</p></li>)}</ul></Panel> : <Empty>Nada encontrado para "{q}".</Empty>)}
    <Panel title="Dificuldades recorrentes no último ano">{errors.error ? <Problem text={errors.error} /> : !errors.data ? <Loading /> : !errors.data.length ? <p className="text-mute">Nenhuma registrada.</p> : <table className="w-full"><thead><tr><th>Ferramenta</th><th>Tipo</th><th>Vezes</th><th>Corrigidas</th><th>Conceito</th><th>Última vez</th></tr></thead><tbody>{errors.data.map((e) => <tr key={e.tool + e.category}><td className="font-mono">{e.tool}</td><td>{e.category_label}</td><td>{e.count}</td><td>{e.resolved}</td><td>{e.concept_title}</td><td className="text-mute">{when(e.last)}</td></tr>)}</tbody></table>}</Panel>
    <p className="mt-5 text-mute">Pasta de notas: <span className="font-mono text-[13px]">{status?.docs}</span>. Para apagar dados ou definir retenção, abra <button type="button" className="text-link" onClick={() => go("privacidade")}>Privacidade</button>.</p>
  </Page>;
}

export function Replay() {
  const list = useApi<any[]>("/sessions?limit=200", true);
  const [id, setId] = useState<number | null>(null);
  const sid = id ?? list.data?.[0]?.id ?? null;
  const { data: d, error } = useApi(sid ? `/sessions/${sid}/replay` : null);
  const [pos, setPos] = useState(0);
  const [play, setPlay] = useState(false);
  const [speed, setSpeed] = useState(1);
  const [gone, setGone] = useState(false);
  const { run } = useAction();
  const items = useMemo(() => d ? [...d.events.map((e: any) => ({ ...e, type: "evento" })), ...d.notes.map((n: any) => ({ ts: n.created_at, type: "nota", ...n })), ...d.scores.map((s: any) => ({ ...s, type: "nota-skill" }))].sort((a, b) => a.ts - b.ts) : [], [d]);
  useEffect(() => { setPos(items.length); setPlay(false); }, [items]);
  useEffect(() => { if (!play) return; if (pos >= items.length) { setPlay(false); return; } const gap = pos ? (items[pos].ts - items[pos - 1].ts) * 1000 : 0; const t = setTimeout(() => setPos(pos + 1), Math.max(120, Math.min(1500, gap)) / speed); return () => clearTimeout(t); }, [play, pos, items, speed]);
  if (list.error) return <Page title="Replay"><Problem text={list.error} retry={list.reload} /></Page>;
  if (!list.data) return <Loading />;
  if (!list.data.length) return <Page title="Replay"><Empty>Nenhuma sessão registrada.</Empty></Page>;
  return <Page title="Replay" text="Revê a sessão como ela aconteceu. Os comandos nunca são executados de novo." actions={<><select aria-label="Sessão" className="!w-72" value={sid ?? ""} onChange={(e) => setId(+e.target.value)}>{list.data.map((s) => <option key={s.id} value={s.id}>{when(s.started_at)} {s.title} ({s.events})</option>)}</select><Button kind="ghost" onClick={() => setGone(true)}>Apagar sessão</Button></>}>
    {error ? <Problem text={error} /> : !d ? <Loading /> : !items.length ? <Empty>Esta sessão não tem eventos.</Empty> : <>
      <div className="mb-4 flex items-center gap-3"><Button kind="main" onClick={() => { if (!play && pos >= items.length) setPos(0); setPlay(!play); }}>{play ? "Pausar" : "Reproduzir"}</Button><input aria-label="Posição" type="range" min={0} max={items.length} value={pos} onChange={(e) => { setPlay(false); setPos(+e.target.value); }} /><select aria-label="Velocidade" className="!w-auto" value={speed} onChange={(e) => setSpeed(+e.target.value)}><option value={1}>1x</option><option value={2}>2x</option><option value={5}>5x</option></select><span className="whitespace-nowrap text-mute">{dur(d.session.active_seconds)} de prática</span></div>
      <ol className="border-l border-line">{items.slice(0, pos).map((e: any, i: number) => <li key={`${e.type}${e.id ?? i}`} className="relative py-1.5 pl-5"><i className="absolute top-3.5 -left-[4px] h-[7px] w-[7px] rounded-full bg-[#34465f]" /><span className="mr-3 text-[13px] text-mute tabular-nums">{new Date(e.ts * 1000).toLocaleTimeString("pt-BR")}</span>
        {e.type === "evento" ? <><OutcomeMark v={e.outcome} /> <code className="font-mono text-[13px] break-all">{e.command}</code>{e.resolution_seconds !== null && <span className="ml-2 text-mute">corrigido em {dur(e.resolution_seconds)}</span>}{e.output && <pre className="mt-1 font-mono text-[13px] whitespace-pre-wrap text-mute">{e.output.slice(0, 600)}</pre>}</> : e.type === "nota" ? <>Anotação: {e.title}</> : <>{e.skill}: {e.score === null ? "sem avaliação" : num(e.score)} <span className="text-mute">({e.reason})</span></>}</li>)}</ol></>}
    {gone && <Confirm title="Apagar esta sessão?" text="Todos os comandos dela e as evidências derivadas serão removidos. Não é possível desfazer." action="Apagar" onClose={() => setGone(false)} onYes={async () => { await run(() => api("DELETE", `/sessions/${sid}`), "Sessão apagada."); setGone(false); setId(null); list.reload(); }} />}
  </Page>;
}

export const Notes = () => <Page title="Anotações" text="Escreva em Markdown. Use [[Nome do conceito]] para ligar a nota ao Knowledge Graph."><Records kind="nota" noun="anotação" fields={[{ key: "body", label: "Texto", type: "area" }, { key: "folder", label: "Pasta", type: "select", options: ["Linux", "Networking", "Pentest", "Blue-Team", "Python", "Ferramentas", "Laboratorios", "Erros", "Projetos", "Relatorios", "Revisoes"] }, { key: "skill", label: "Competência", type: "skill" }, { key: "tags", label: "Etiquetas", hint: "Separadas por vírgula." }]} empty="Nenhuma anotação." render={(r) => <><b className="font-medium">{r.title}</b><p className="line-clamp-4 whitespace-pre-wrap">{r.data.body}</p><p className="text-mute">{r.data.folder}, {when(r.updated_at)}{r.data.tags && `, ${r.data.tags}`}</p></>} /></Page>;

export function Portfolio() {
  const { data, error, reload } = useApi("/portfolio");
  return <Page title="Portfólio" text="Gerado só com o que está registrado. Os arquivos ficam neste computador; nada é publicado." actions={<SaveButtons path="/portfolio" formats={["md", "html", "pdf", "json"]} />}>{error ? <Problem text={error} retry={reload} /> : !data ? <Loading /> : <Pre>{data.markdown}</Pre>}</Page>;
}
