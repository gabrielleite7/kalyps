import * as d3 from "d3";
import { useEffect, useMemo, useRef, useState } from "react";
import ForceGraph from "../components/ForceGraph";
import { Button, Empty, Field, type FieldDef, Loading, Modal, Page, Panel, Pre, Problem, Records, SaveButtons, Severity } from "../components/ui";
import { api } from "../lib/api";
import { CATEGORY, day, when } from "../lib/format";
import { useAction, useApi, useStore } from "../lib/store";

function NmapImport({ parent, done }: { parent?: number; done: () => void }) {
  const file = useRef<HTMLInputElement>(null);
  const { busy, run } = useAction();
  return <><input ref={file} type="file" accept=".xml" className="hidden" aria-label="Arquivo XML do Nmap" onChange={async (e) => { const f = e.target.files?.[0]; e.target.value = ""; if (f && await run(async () => api("POST", "/nmap", { xml: await f.text(), parent_id: parent }), (r: any) => `${r.created} ativos novos, ${r.updated} atualizados.`)) done(); }} /><Button disabled={busy} onClick={() => file.current?.click()}>Importar XML do Nmap</Button></>;
}

const ENGAGEMENT: FieldDef[] = [{ key: "client", label: "Cliente ou laboratório" }, { key: "authorization", label: "Autorização", type: "area", hint: "Quem autorizou, quando e por qual documento." }, { key: "scope", label: "Escopo", type: "area" }, { key: "restrictions", label: "Restrições", type: "area" }, { key: "methodology", label: "Metodologia", type: "area" }, { key: "status", label: "Situação", type: "select", options: ["planejamento", "em andamento", "relatorio", "encerrado"] }, { key: "recommendations", label: "Recomendações gerais", type: "area" }];
const FINDING: FieldDef[] = [{ key: "severity", label: "Severidade", type: "select", options: ["informativa", "baixa", "media", "alta", "critica"], initial: "media" }, { key: "status", label: "Situação", type: "select", options: ["indício", "confirmado", "corrigido", "falso positivo"] }, { key: "asset", label: "Ativo afetado" }, { key: "cwe", label: "CWE" }, { key: "description", label: "Descrição", type: "area" }, { key: "evidence", label: "Evidência", type: "area" }, { key: "recommendation", label: "Recomendação", type: "area" }];
const ASSET: FieldDef[] = [{ key: "address", label: "Endereço IP" }, { key: "hostname", label: "Nome do host" }, { key: "kind", label: "Tipo" }, { key: "segment", label: "Segmento", hint: "Ex.: 192.168.56.0/24" }];
const Asset = ({ r }: { r: any }) => <><b className="font-medium">{r.title}</b> <span className="text-mute">{r.data.address !== r.title && r.data.address} {r.data.kind}</span><p className="font-mono text-[13px] text-mute">{r.data.services.map((s: any) => `${s.port}/${s.proto} ${s.name} ${s.version}`.trim()).join("  ")}</p></>;

export function Pentest() {
  const [open, setOpen] = useState<any>(null);
  const [n, setN] = useState(0);
  const [report, setReport] = useState("");
  const { run } = useAction();
  if (open) return <Page title={open.title} text={open.data.scope ? `Escopo: ${open.data.scope}` : "Escopo ainda não informado."} actions={<><Button onClick={() => { setOpen(null); setReport(""); }}>Voltar</Button><Button onClick={() => run(async () => setReport((await api("GET", `/engagement/${open.id}/report`)).markdown))}>Ver relatório</Button><SaveButtons path={`/engagement/${open.id}/report`} /></>}>
    {!open.data.authorization && <p className="mb-5 rounded-md border border-warn/40 px-4 py-3"><span className="text-warn">▲</span> Registre a autorização antes de testar qualquer ativo.</p>}
    {report && <div className="mb-6"><Pre>{report}</Pre></div>}
    <h2 className="text-lg font-semibold">Achados</h2><Records kind="achado" parent={open.id} noun="achado" fields={FINDING} empty="Nenhum achado registrado." render={(r) => <><b className="font-medium">{r.title}</b><p className="text-mute"><Severity v={r.data.severity} />, {r.data.status}{r.data.asset && `, ${r.data.asset}`}</p><p className="mt-1">{r.data.description}</p></>} />
    <h2 className="mt-8 text-lg font-semibold">Ativos</h2><Records key={n} kind="ativo" parent={open.id} noun="ativo" titleLabel="Nome" fields={ASSET} empty="Importe um XML do Nmap ou cadastre manualmente." extra={<NmapImport parent={open.id} done={() => setN(n + 1)} />} render={(r) => <Asset r={r} />} />
  </Page>;
  return <Page title="Pentest Workspace" text="Organize avaliações autorizadas. O KALYPS documenta e explica resultados; nunca executa testes por conta própria."><Records kind="avaliacao" noun="avaliação" titleLabel="Projeto" fields={ENGAGEMENT} empty="Nenhuma avaliação cadastrada." render={(r) => <button type="button" className="w-full text-left hover:text-link" onClick={() => setOpen(r)}><b className="font-medium">{r.title}</b><span className="block text-mute">{r.data.client || "Cliente não informado"}, {r.data.status.replace("relatorio", "relatório")}</span></button>} /></Page>;
}

export function Soc() {
  const { settings, set, catalog } = useStore();
  const { run } = useAction();
  const [hours, setHours] = useState(24);
  const { data, error, reload } = useApi(settings?.soc_enabled ? `/soc?hours=${hours}` : null);
  if (!settings?.soc_enabled) return <Page title="Personal SOC" text="Acompanhe a segurança deste computador."><Panel className="max-w-2xl"><p>Ao autorizar, o KALYPS lê, só quando você abre esta página: registros de autenticação do journald, portas em escuta, serviços com falha e configurações do SSH e do firewall. Nada é alterado nem enviado para fora.</p><Button kind="main" className="mt-4" onClick={() => run(() => set("soc_enabled", true))}>Autorizar leitura</Button></Panel></Page>;
  return <Page title="Personal SOC" text={data ? `Verificado em ${when(data.ts)}.` : undefined} actions={<><select aria-label="Período" className="!w-auto" value={hours} onChange={(e) => setHours(+e.target.value)}><option value={24}>24 horas</option><option value={168}>7 dias</option><option value={720}>30 dias</option></select><Button onClick={reload}>Verificar agora</Button><Button kind="ghost" onClick={() => run(() => set("soc_enabled", false))}>Desligar</Button></>}>
    {error ? <Problem text={error} retry={reload} /> : !data ? <Loading /> : <div className="space-y-6">
      {!data.alerts.length ? <Empty>Nenhum alerta no período.</Empty> : <ul className="glow divide-y divide-line rounded-lg border border-line bg-surface/80">{data.alerts.map((a: any, i: number) => <li key={i} className="p-4"><details><summary className="cursor-pointer"><Severity v={a.severity} /><b className="ml-3 font-medium">{a.title}</b><span className="ml-3 text-mute">{when(a.ts)}</span></summary><div className="mt-3 space-y-2 pl-5"><Pre>{a.evidence}</Pre><p><span className="text-mute">Possíveis causas:</span> {a.causes}</p><ul className="list-disc pl-5">{a.actions.map((x: string) => <li key={x}>{x}</li>)}</ul><p className="text-mute">Para estudar: {catalog?.concepts[a.concept]}</p></div></details></li>)}</ul>}
      <Panel title="Portas em escuta"><div className="overflow-x-auto"><table className="w-full"><thead><tr><th>Porta</th><th>Endereço</th><th>Processo</th><th>Alcance</th></tr></thead><tbody>{data.ports.map((p: any, i: number) => <tr key={i}><td>{p.port}/{p.proto}</td><td className="font-mono text-[13px]">{p.address}</td><td>{p.process ?? <span className="text-mute">de outro usuário</span>}</td><td>{p.exposed ? <><span className="text-warn">◆</span> rede</> : "só local"}</td></tr>)}</tbody></table></div></Panel>
      <Panel title="Eventos de autenticação">{data.events.length ? <ul className="max-h-72 overflow-auto font-mono text-[13px]">{data.events.map((e: any, i: number) => <li key={i}><span className="text-mute">{when(e.ts)} {e.source}</span> {e.text}</li>)}</ul> : <p className="text-mute">Nenhum evento no período.</p>}{data.failed_units.length > 0 && <p className="mt-3">Serviços com falha: {data.failed_units.join(", ")}</p>}</Panel>
      <Panel title="Integrações opcionais"><ul>{data.integrations.map((x: any) => <li key={x.name} className="flex justify-between py-1"><span>{x.name}</span><span className="text-mute">{x.installed ? "✓ instalado" : x.install}</span></li>)}</ul></Panel></div>}
  </Page>;
}

export function Purple() {
  const { catalog } = useStore();
  const [id, setId] = useState("forca-bruta");
  const [seed, setSeed] = useState(1);
  const sc = catalog?.scenarios.find((s) => s.id === id);
  const [rule, setRule] = useState("");
  const [res, setRes] = useState<any>(null);
  const { data, error } = useApi<any[]>(`/purple/${id}?seed=${seed}`);
  const { busy, run } = useAction();
  useEffect(() => { setRule(sc?.rule ?? ""); setRes(null); }, [sc]);
  const test = () => run(async () => setRes(await api("POST", `/purple/${id}`, { rule, seed })));
  return <Page wide title="Purple Team Lab" text="Escreva uma regra de detecção e veja o que ela acerta, erra e deixa passar. Todos os eventos são sintéticos." actions={<Button onClick={() => { setSeed(seed + 1); setRes(null); }}>Gerar outros dados</Button>}>
    <div className="grid gap-6 lg:grid-cols-[22rem_1fr]"><div className="space-y-4"><Field label="Cenário"><select value={id} onChange={(e) => setId(e.target.value)}>{catalog?.scenarios.map((s) => <option key={s.id} value={s.id}>{s.name} ({s.technique})</option>)}</select></Field>
      <Field label="Regra" hint="Campos: event, src_ip, user, path, status, image, process. Modificadores: |contains, |startswith, |endswith, |not. Use count e by para limiares."><textarea rows={7} className="font-mono text-[13px]" value={rule} onChange={(e) => setRule(e.target.value)} /></Field><Button kind="main" disabled={busy} onClick={test}>Testar regra</Button>
      {res && <Panel title="Resultado"><p>{res.true_positives} de {res.malicious} eventos maliciosos detectados</p><p>{res.false_positives} falsos positivos</p><p>{res.missed} não detectados</p><p className="mt-2 text-mute">{res.false_positives ? "Refine a condição para reduzir ruído: um alerta que toca sempre deixa de ser lido." : res.missed ? "Sem ruído, mas há atividade invisível para esta regra. Que outro campo ajudaria?" : "Detecção completa neste conjunto. Gere outros dados para confirmar."}</p></Panel>}</div>
      <div className="glow overflow-auto rounded-lg border border-line bg-surface/80 p-3 lg:max-h-[72vh]">{error ? <Problem text={error} /> : <table className="w-full font-mono text-[13px]"><tbody>{data?.map((e, i) => { const { ts, malicious, synthetic: _, ...f } = e; const hit = res?.matched.includes(i); return <tr key={i} className={hit ? "bg-electric/15" : ""}><td className="whitespace-nowrap text-mute">{new Date(ts * 1000).toISOString().slice(11, 19)}</td><td>{Object.entries(f).map(([k, v]) => `${k}=${v}`).join(" ")}</td><td className="whitespace-nowrap">{res && (hit ? malicious ? <span><b className="text-ok">✓</b> detectado</span> : <span><b className="text-warn">◆</b> falso positivo</span> : malicious ? <span><b className="text-bad">✗</b> passou</span> : "")}</td></tr>; })}</tbody></table>}</div></div>
  </Page>;
}

const LEVEL = ["Não estudada", "Li sobre", "Sei explicar", "Sei detectar"], HEAT = ["#0B1018", "#17386f", "#2358b0", "#4e93f5"];
export function Attack() {
  const { data, error, reload } = useApi("/attack");
  const [sel, setSel] = useState<any>(null);
  const [q, setQ] = useState("");
  const { busy, run } = useAction();
  const save = (t: any, d: any) => run(() => t.record ? api("PUT", `/record/${t.record}`, { data: d }) : api("POST", "/records/tecnica", { title: t.id, data: d }), "Salvo.").then(() => { setSel(null); reload(); });
  if (error) return <Page title="MITRE ATT&CK"><Problem text={error} retry={reload} /></Page>;
  if (!data) return <Loading />;
  if (!data.available) return <Page title="MITRE ATT&CK"><Empty action={<Button kind="main" disabled={busy} onClick={() => run(() => api("POST", "/attack/download"), (r: any) => `${r.techniques} técnicas importadas.`).then(reload)}>{busy ? "Baixando…" : "Baixar base oficial"}</Button>}>A base pública do ATT&CK ainda não está neste computador. O arquivo tem cerca de 45 MB e vem do repositório oficial do MITRE no GitHub.</Empty></Page>;
  const main = data.techniques.filter((t: any) => !t.sub), known = main.filter((t: any) => t.level || t.proven).length;
  const match = (t: any) => !q || `${t.id} ${t.name} ${t.original}`.toLowerCase().includes(q.toLowerCase());
  return <Page wide title="MITRE ATT&CK" text={`${known} de ${main.length} técnicas estudadas. Versão ${data.version || "atual"}, baixada em ${day(data.ts)}. Nomes e resumos traduzidos pelo KALYPS; o texto oficial é em inglês.`} actions={<><input aria-label="Filtrar técnicas" className="!w-56" placeholder="Filtrar técnicas" value={q} onChange={(e) => setQ(e.target.value)} /><Button disabled={busy} onClick={() => run(() => api("POST", "/attack/download"), "Base atualizada.").then(reload)}>Atualizar</Button></>}>
    <div className="mb-3 flex flex-wrap gap-4 text-mute">{LEVEL.map((l, i) => <span key={l} className="flex items-center gap-2"><i className="h-3 w-5 rounded-sm border border-line" style={{ background: HEAT[i] }} />{l}</span>)}<span>✓ comprovada por desafio</span></div>
    <div className="overflow-auto pb-3" style={{ maxHeight: "74vh" }}><div className="stagger flex gap-1.5">{data.tactics.map((tc: any) => { const list = main.filter((t: any) => t.tactics.includes(tc.short) && match(t)); return <div key={tc.id} className="w-40 shrink-0"><h2 title={tc.about} className="sticky top-0 z-10 bg-ground py-2 text-[13px] font-semibold">{tc.name}<span className="block font-normal text-mute">{list.length}</span></h2>{list.map((t: any) => <button key={t.id} type="button" onClick={() => setSel(t)} title={t.summary} className="tile mb-0.5 block w-full rounded-sm border border-line px-2 py-1 text-left text-[13px] leading-tight hover:border-neon" style={{ background: HEAT[t.level] }}>{t.name}{t.proven && " ✓"}</button>)}</div>; })}</div></div>
    {sel && <Modal wide title={`${sel.id} ${sel.name}`} onClose={() => setSel(null)}><Technique t={sel} save={save} subs={data.techniques.filter((t: any) => t.id.startsWith(sel.id + "."))} /></Modal>}
  </Page>;
}
function Technique({ t, save, subs }: { t: any; save: (t: any, d: any) => void; subs: any[] }) {
  const [level, setLevel] = useState(t.level);
  const [notes, setNotes] = useState(t.notes);
  return <div className="space-y-4">{t.name !== t.original && <p className="text-mute">Nome original: {t.original}</p>}{t.summary ? <><p className="text-base">{t.summary}</p><p><b className="font-medium">O que observar:</b> {t.watch}</p></> : <p className="text-mute">Esta técnica é nova e ainda não tem tradução.</p>}<p><b className="font-medium">Como se proteger:</b> {t.mitigations.join("; ") || "nenhuma catalogada"}</p>{t.data_sources.length > 0 && <p><b className="font-medium">Fontes de dados:</b> {t.data_sources.join("; ")}</p>}<p className="text-mute">Plataformas: {t.platforms.join(", ")}</p>{subs.length > 0 && <p className="text-mute">Subtécnicas: {subs.map((s) => s.name).join(", ")}</p>}{t.exercise.length > 0 && <p>Para praticar: <a className="text-link" href="#/desafios">{t.exercise.length > 1 ? "desafios" : "desafio"} {t.exercise.join(", ")}</a></p>}<details><summary className="cursor-pointer text-mute">Texto oficial do MITRE, em inglês</summary><div className="mt-2 space-y-2" lang="en"><p className="whitespace-pre-wrap">{t.description}</p>{t.detection && <p>{t.detection}</p>}</div></details><p className="font-mono text-[13px] text-mute select-all">{t.url}</p>
    <Field label="Seu conhecimento"><select value={level} onChange={(e) => setLevel(+e.target.value)}>{LEVEL.map((l, i) => <option key={l} value={i}>{l}</option>)}</select></Field><Field label="Anotações"><textarea rows={3} value={notes} onChange={(e) => setNotes(e.target.value)} /></Field><div className="flex justify-end"><Button kind="main" onClick={() => save(t, { level, notes })}>Salvar</Button></div></div>;
}

export function Vulns() {
  const saved = useApi<any[]>("/records/vuln");
  const [q, setQ] = useState("");
  const [v, setV] = useState<any>(null);
  const [pt, setPt] = useState("");
  const { status } = useStore();
  const { busy, run } = useAction();
  const load = (id: string, refresh = false) => run(async () => { setPt(""); setV(await api("GET", `/cve/${encodeURIComponent(id)}?refresh=${refresh}`)); saved.reload(); });
  return <Page title="Vulnerabilidades" text="Consulta direta à NVD, CISA KEV e EPSS. Os resultados ficam salvos para uso offline.">
    <form className="mb-6 flex max-w-md gap-2" onSubmit={(e) => { e.preventDefault(); void load(q.trim()); }}><input required aria-label="Identificador CVE" placeholder="CVE-2021-44228" value={q} onChange={(e) => setQ(e.target.value)} /><Button kind="main" type="submit" disabled={busy}>{busy ? "Consultando…" : "Consultar"}</Button></form>
    {v && <Panel className="mb-6" title={v.id} aside={<Button kind="ghost" disabled={busy} onClick={() => load(v.id, true)}>Atualizar</Button>}><div className="space-y-3">
      <p>{v.kev ? <><span className="text-bad">▲</span> Exploração confirmada pela CISA desde {v.kev.added.split("-").reverse().join("/")}.</> : "Não consta no catálogo de exploração confirmada da CISA."} {v.cvss?.score != null && `CVSS ${v.cvss.version}: ${v.cvss.score} (${v.cvss.severity}).`} {v.epss && `EPSS: ${(v.epss.score * 100).toFixed(1)}% de chance estimada de exploração em 30 dias.`}</p>
      {pt ? <p>{pt}</p> : <><p>{v.description}</p><p className="text-mute">Texto original em inglês. {status?.ai && <button type="button" className="text-link" onClick={() => run(async () => setPt((await api("POST", `/cve/${v.id}/translate`)).text))}>Traduzir com IA</button>}</p></>}
      <p><b className="font-medium">Produtos afetados:</b> {v.products.join("; ") || "não informados"}</p><p><b className="font-medium">Correção:</b> {v.kev?.action ?? (v.patch ? "Há correção ou aviso do fabricante nas referências." : "Nenhuma correção identificada nas referências.")}</p><p className="text-mute">{v.cwe.join(", ")} · publicada em {v.published?.slice(0, 10).split("-").reverse().join("/")} · consultada em {when(v.checked_at)}{v.warnings?.length ? ` · ${v.warnings.join(", ")}` : ""}</p>
      <p className="rounded-md border border-line px-3 py-2">Isto documenta a vulnerabilidade. Para saber se um ativo seu está exposto, confirme a versão e a configuração e registre como achado.</p>
      <ul className="font-mono text-[13px] break-all text-mute select-text">{v.references.slice(0, 8).map((r: any) => <li key={r.url}>{r.url}</li>)}</ul></div></Panel>}
    {saved.error ? <Problem text={saved.error} retry={saved.reload} /> : saved.data?.length ? <><h2 className="mb-2 font-semibold">Consultadas</h2><table className="w-full"><tbody>{saved.data.map((r) => <tr key={r.id}><td><button type="button" className="whitespace-nowrap text-link hover:underline" onClick={() => load(r.title)}>{r.title}</button></td><td>{r.data.data.cvss?.score ?? "sem nota"}</td><td>{r.data.data.kev ? "exploração confirmada" : ""}</td><td className="text-mute">{r.data.data.description.slice(0, 110)}…</td></tr>)}</tbody></table></> : !v && <Empty>Informe um identificador CVE para começar.</Empty>}
  </Page>;
}

export function Topology() {
  const { data, error, reload } = useApi<any[]>("/records/ativo?limit=2000");
  const [q, setQ] = useState("");
  const [until, setUntil] = useState(1);
  const [sel, setSel] = useState<any>(null);
  const range = useMemo(() => d3.extent(data ?? [], (r) => r.data.seen_at ?? r.created_at) as [number, number], [data]);
  const cut = range[0] + (range[1] - range[0]) * until;
  const g = useMemo(() => {
    const nodes: any[] = [], links: any[] = [], seg = new Set<string>();
    for (const r of data ?? []) {
      if ((r.data.seen_at ?? r.created_at) > cut + 1) continue;
      if (q && !JSON.stringify([r.title, r.data]).toLowerCase().includes(q.toLowerCase())) continue;
      const s = r.data.segment || "sem segmento";
      if (!seg.has(s)) { seg.add(s); nodes.push({ id: s, name: s, r: 16, color: CATEGORY.Fundamentos, kind: "Segmento" }); }
      nodes.push({ id: `a${r.id}`, name: r.title, r: 9, color: CATEGORY.Ofensiva, kind: "Dispositivo", record: r }); links.push({ source: s, target: `a${r.id}` });
      for (const v of r.data.services) { nodes.push({ id: `a${r.id}:${v.port}${v.proto}`, name: `${v.port} ${v.name}`, r: 5, color: CATEGORY["Programação"], kind: "Serviço", record: r }); links.push({ source: `a${r.id}`, target: `a${r.id}:${v.port}${v.proto}` }); }
    }
    return { nodes, links };
  }, [data, q, cut]);
  return <Page wide title="Topologia" text="Mapa dos ativos que você importou ou cadastrou." actions={<><input aria-label="Filtrar" className="!w-56" placeholder="IP, serviço ou versão" value={q} onChange={(e) => setQ(e.target.value)} /><NmapImport done={reload} /></>}>
    {error ? <Problem text={error} retry={reload} /> : !data ? <Loading /> : !data.length ? <Empty>Gere um XML em uma rede sua ou autorizada, por exemplo com <code>nmap -sV -oX rede.xml 192.168.56.0/24</code>, e importe aqui.</Empty> : <>
      <div className="glow h-[62vh] rounded-lg border border-line bg-surface/50"><ForceGraph nodes={g.nodes} links={g.links} onPick={(n) => setSel(n.record ?? null)} /></div>
      <div className="mt-3 flex flex-wrap items-center gap-5 text-mute">{[["Segmento", CATEGORY.Fundamentos], ["Dispositivo", CATEGORY.Ofensiva], ["Serviço", CATEGORY["Programação"]]].map(([t, c]) => <span key={t} className="flex items-center gap-2"><i className="h-3 w-3 rounded-full" style={{ background: c }} />{t}</span>)}{range[1] > range[0] && <label className="ml-auto flex items-center gap-3">Até {day(cut)}<input type="range" min={0} max={1} step={0.01} value={until} onChange={(e) => setUntil(+e.target.value)} className="!w-56" /></label>}</div>
      {sel && <Panel className="mt-4"><Asset r={sel} /><p className="mt-2 text-mute">Segmento {sel.data.segment}, visto em {when(sel.data.seen_at ?? sel.created_at)}</p></Panel>}</>}
  </Page>;
}
