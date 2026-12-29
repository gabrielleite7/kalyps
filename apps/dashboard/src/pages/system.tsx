import { useEffect, useState } from "react";
import { Button, Confirm, Field, Loading, Modal, Page, Panel, Problem, Switch } from "../components/ui";
import { api, invoke, isTauri } from "../lib/api";
import { useAction, useApi, useStore } from "../lib/store";

const NAMES: Record<string, string> = { nvidia: "NVIDIA Nemotron", local: "Modelo local (llama.cpp)", custom: "Outro provedor compatível com OpenAI" };
function Provider({ id, p, cfg, reload }: { id: string; p: any; cfg: any; reload: () => void }) {
  const { set } = useStore();
  const [base, setBase] = useState(p.base), [model, setModel] = useState(p.model), [key, setKey] = useState("");
  const [models, setModels] = useState<string[]>([]);
  const { busy, run } = useAction();
  const save = () => run(async () => { await set("ai", { providers: { ...cfg.providers, [id]: { base, model } } }); if (key) { await api("PUT", `/ai/${id}/key`, { key }); setKey(""); } reload(); }, "Provedor salvo.");
  return <form className="space-y-3 border-t border-line pt-5" onSubmit={(e) => { e.preventDefault(); void save(); }}><h3 className="font-semibold">{NAMES[id]}</h3><div className="grid gap-3 md:grid-cols-2"><Field label="Endereço da API"><input value={base} onChange={(e) => setBase(e.target.value)} placeholder="https://" /></Field><Field label="Modelo"><input list={`m-${id}`} value={model} onChange={(e) => setModel(e.target.value)} /><datalist id={`m-${id}`}>{models.map((m) => <option key={m}>{m}</option>)}</datalist></Field></div>
    <Field label="Chave de API" hint={p.has_key ? "Há uma chave guardada no keyring do sistema. Preencha só para trocar." : "Será guardada no keyring do sistema, nunca em arquivo."}><input type="password" autoComplete="off" value={key} onChange={(e) => setKey(e.target.value)} /></Field>
    <div className="flex flex-wrap gap-2"><Button type="submit" disabled={busy}>Salvar</Button><Button kind="ghost" disabled={busy} onClick={() => run(async () => { const m = await api<string[]>("GET", `/ai/${id}/models`); setModels(m); return m; }, (m) => `${m.length} modelos disponíveis no campo Modelo.`)}>Listar modelos</Button>{p.has_key && <Button kind="ghost" disabled={busy} onClick={() => run(() => api("PUT", `/ai/${id}/key`, { key: "" }), "Chave removida.").then(reload)}>Remover chave</Button>}</div></form>;
}
export function Integrations() {
  const { data, error, reload } = useApi("/ai");
  const { settings, set, refresh } = useStore();
  const { busy, run } = useAction();
  const [limit, setLimit] = useState<number | null>(null);
  if (error) return <Page title="Integrações"><Problem text={error} retry={reload} /></Page>;
  if (!data || !settings) return <Loading />;
  const cfg = settings.ai;
  return <Page title="Integrações" text="O KALYPS funciona sem IA. Ao ativar, só o necessário para cada pergunta é enviado, com segredos removidos."><Panel title="Inteligência artificial"><Switch label="Usar IA" hint="Mentor, Code Mentor e tradução de CVEs. O ghost text e a ajuda continuam locais." value={cfg.enabled} onChange={(v) => run(async () => { await set("ai", { enabled: v }); await refresh(); reload(); })} />
    <div className="flex flex-wrap items-end gap-3 py-4"><Field label="Limite diário de tokens"><input type="number" min={0} step={1000} value={limit ?? cfg.daily_tokens} onChange={(e) => setLimit(+e.target.value)} onBlur={() => limit !== null && run(() => set("ai", { daily_tokens: limit }), "Limite salvo.")} /></Field><Field label="Provedor preferido"><select value={cfg.order[0]} onChange={(e) => run(() => set("ai", { order: [e.target.value, ...cfg.order.filter((x: string) => x !== e.target.value)] }), "Ordem salva.")}>{cfg.order.map((o: string) => <option key={o} value={o}>{NAMES[o]}</option>)}</select></Field><Button disabled={busy || !cfg.enabled} onClick={() => run(() => api("POST", "/ai/test"), (r: any) => `Conexão confirmada com ${r.model}.`)}>{busy ? "Testando…" : "Testar conexão"}</Button><p className="text-mute">{data.tokens_today.toLocaleString("pt-BR")} tokens usados hoje. Se um provedor falhar, o próximo é usado.</p></div>
    <div className="space-y-6">{cfg.order.map((id: string) => <Provider key={id} id={id} p={data.providers[id]} cfg={cfg} reload={reload} />)}</div></Panel></Page>;
}

export function Privacy() {
  const { settings, set, refresh, status } = useStore();
  const { busy, run } = useAction();
  const [dirs, setDirs] = useState<string | null>(null), [tools, setTools] = useState<string | null>(null), [days, setDays] = useState<number | null>(null);
  const [wipe, setWipe] = useState(false), [all, setAll] = useState(false), [word, setWord] = useState("");
  if (!settings) return <Loading />;
  const flag = (k: string, v: boolean) => run(async () => { await set(k, v); await refresh(); });
  const lines = (t: string) => t.split("\n").map((x) => x.trim()).filter(Boolean);
  return <Page title="Privacidade" text="Tudo fica neste computador. O registro só acontece dentro de uma sessão que você iniciou."><div className="space-y-6">
    <Panel><Switch label="Modo privado" hint="Suspende o registro de comandos, o histórico do mentor e a IA." value={settings.private} onChange={(v) => flag("private", v)} /><Switch label="Modo offline" hint="Bloqueia consultas à internet: NVD, ATT&CK e IA remota. Modelos locais continuam." value={settings.offline} onChange={(v) => flag("offline", v)} /></Panel>
    <Panel title="O que nunca registrar"><div className="grid gap-4 md:grid-cols-2"><Field label="Pastas ignoradas, uma por linha"><textarea rows={5} className="font-mono text-[13px]" value={dirs ?? settings.ignored_dirs.join("\n")} onChange={(e) => setDirs(e.target.value)} /></Field><Field label="Ferramentas ignoradas, uma por linha"><textarea rows={5} className="font-mono text-[13px]" value={tools ?? settings.ignored_tools.join("\n")} onChange={(e) => setTools(e.target.value)} /></Field></div><Button className="mt-3" disabled={busy || (dirs === null && tools === null)} onClick={() => run(async () => { if (dirs !== null) await set("ignored_dirs", lines(dirs)); if (tools !== null) await set("ignored_tools", lines(tools)); setDirs(null); setTools(null); }, "Lista salva.")}>Salvar</Button><p className="mt-3 text-mute">Para um terminal específico, abra-o com <code className="font-mono">KALYPS_PRIVATE=1 zsh</code>. Comandos iniciados com espaço também não são registrados.</p></Panel>
    <Panel title="Seus dados"><div className="flex flex-wrap items-end gap-3"><Field label="Apagar comandos após quantos dias (0 = manter)"><input type="number" min={0} value={days ?? settings.retention_days} onChange={(e) => setDays(+e.target.value)} /></Field><Button disabled={busy || days === null} onClick={() => run(async () => { await set("retention_days", days); setDays(null); }, "Retenção salva.")}>Salvar</Button></div>
      <div className="mt-5 flex flex-wrap gap-2"><Button disabled={busy} onClick={() => run(() => api("POST", "/data/export"), (r: any) => `Exportado para ${r.path}`)}>Exportar tudo em JSON</Button><Button disabled={busy} onClick={() => run(() => api("POST", "/backup", {}), (r: any) => `Backup em ${r.path}`)}>Fazer backup</Button><Button kind="danger" onClick={() => setWipe(true)}>Apagar histórico</Button></div><p className="mt-3 text-mute">{status?.events_total === 1 ? "1 comando registrado" : `${status?.events_total ?? 0} comandos registrados`}. Para restaurar um backup: <code className="font-mono">kalyps restore arquivo.tar.gz</code></p></Panel>
    {wipe && <Modal title="Apagar histórico" onClose={() => setWipe(false)}><form className="space-y-4" onSubmit={async (e) => { e.preventDefault(); if (await run(() => api("POST", "/data/wipe", { confirm: word, everything: all }), "Histórico apagado.")) { setWipe(false); setWord(""); await refresh(); } }}><p>Isto apaga sessões, comandos, evidências, notas de competência, revisões e tentativas de desafios. Não é possível desfazer. Backups já feitos não são afetados.</p><label className="flex items-center gap-2"><input type="checkbox" checked={all} onChange={(e) => setAll(e.target.checked)} />Apagar também anotações, módulos, projetos e avaliações</label><Field label="Digite APAGAR para confirmar"><input value={word} onChange={(e) => setWord(e.target.value)} /></Field><div className="flex justify-end"><Button kind="danger" type="submit" disabled={busy || word !== "APAGAR"}>Apagar</Button></div></form></Modal>}
  </div></Page>;
}

export function Config() {
  const { settings, set } = useStore();
  const { data: meta } = useApi("/radar");
  const { busy, run } = useAction();
  const [weights, setWeights] = useState<Record<string, number> | null>(null);
  const [auto, setAuto] = useState<boolean | null>(null);
  const [reset, setReset] = useState(false);
  useEffect(() => { if (isTauri) invoke<boolean>("autostart", { enable: null }).then(setAuto, () => setAuto(null)); }, []);
  if (!settings || !meta) return <Loading />;
  const w = weights ?? settings.weights, total = Object.values(w).reduce((a: number, b) => a + Number(b), 0) as number;
  const ui = (v: object) => run(() => set("ui", v));
  return <Page title="Configurações"><div className="space-y-6">
    <Panel title="Aplicativo"><Switch label="Reduzir animações" value={settings.ui.reduced_motion} onChange={(v) => ui({ reduced_motion: v })} />
      {isTauri ? <>{auto !== null && <Switch label="Abrir com o sistema" hint="Inicia na bandeja, sem abrir a janela." value={auto} onChange={(v) => run(async () => setAuto(await invoke<boolean>("autostart", { enable: v })))} />}<Switch label="KALYPS Island" hint="Pequena janela flutuante com o estado da sessão. No Wayland, a posição depende do seu ambiente gráfico; você pode arrastá-la." value={settings.ui.island} onChange={(v) => ui({ island: v })} />{settings.ui.island && <Field label="Posição"><select value={settings.ui.island_position} onChange={(e) => ui({ island_position: e.target.value })}><option value="superior-central">Superior central</option><option value="superior-direita">Superior direita</option><option value="lateral-direita">Lateral direita</option><option value="lateral-esquerda">Lateral esquerda</option></select></Field>}</> : <p className="pt-3 text-mute">Island, bandeja e início automático estão disponíveis no aplicativo desktop.</p>}</Panel>
    <Panel title="Pesos da avaliação" aside={<span className="text-mute">Soma {total}; os valores são normalizados</span>}><div className="grid gap-x-8 gap-y-2 md:grid-cols-2">{Object.entries(meta.indicators).map(([k, label]) => <label key={k} className="flex items-center justify-between gap-4"><span>{label as string}</span><input type="number" min={0} max={100} className="!w-20" value={w[k]} onChange={(e) => setWeights({ ...w, [k]: +e.target.value })} /></label>)}</div><div className="mt-4 flex gap-2"><Button kind="main" disabled={busy || !weights || !total} onClick={() => run(async () => { await set("weights", w); setWeights(null); }, "Pesos salvos e notas recalculadas.")}>Salvar pesos</Button><Button onClick={() => setReset(true)}>Restaurar padrão</Button></div></Panel></div>
    {reset && <Confirm title="Restaurar pesos padrão?" text="As notas serão recalculadas com 25, 20, 15, 15, 10, 10 e 5." action="Restaurar" onClose={() => setReset(false)} onYes={async () => { await run(() => set("weights", { pratica: 25, independencia: 20, conceito: 15, validado: 15, correcao: 10, retencao: 10, consistencia: 5 }), "Pesos restaurados."); setWeights(null); setReset(false); }} />}
  </Page>;
}

export function Doctor() {
  const { data, error, reload } = useApi<any[]>("/doctor");
  return <Page title="Diagnóstico" actions={<Button onClick={reload}>Verificar de novo</Button>}>{error ? <Problem text={error} retry={reload} /> : !data ? <Loading /> : <ul className="glow divide-y divide-line rounded-lg border border-line bg-surface/80">{data.map((c) => <li key={c.name} className="flex gap-4 p-4"><span className={c.ok ? "text-ok" : "text-bad"}>{c.ok ? "✓" : "✗"}</span><span><b className="font-medium">{c.name}</b><span className="block break-all text-mute">{c.detail}</span>{!c.ok && c.fix && <span className="block">{c.fix}</span>}</span></li>)}</ul>}</Page>;
}
