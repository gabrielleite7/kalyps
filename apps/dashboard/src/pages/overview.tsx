import { useState } from "react";
import { SessionDialog } from "../App";
import Line from "../components/Line";
import Radar from "../components/Radar";
import { Button, Confirm, Empty, Loading, Modal, OutcomeMark, Page, Panel, Problem, SaveButtons } from "../components/ui";
import { api } from "../lib/api";
import { CATEGORY, dur, num, when } from "../lib/format";
import { useAction, useApi, useStore } from "../lib/store";

export function Dashboard() {
  const { radar, go, open, status } = useStore();
  const [dialog, setDialog] = useState(false);
  const recs = useApi<any[]>("/recommendations", true);
  const prog = useApi("/progress?days=30", true);
  const rated = radar.filter((s) => s.score !== null);
  const weak = [...rated].sort((a, b) => a.score! - b.score!).slice(0, 4);
  const list = recs.data ?? recs.stale;
  const next = list?.[0];
  const moves = ((prog.data ?? prog.stale)?.series ?? []).map((s: any) => ({ id: s.id, name: s.name, now: s.points.at(-1)[1], first: s.points.length < 2, diff: s.points.at(-1)[1] - s.points[0][1] })).sort((a: any, b: any) => b.diff - a.diff).slice(0, 5);
  const act = (r: any) => r.action === "sessao" ? setDialog(true) : go(r.action);
  return <div className="grid min-h-full gap-6 p-5 xl:grid-cols-[minmax(0,1.7fr)_minmax(20rem,1fr)] lg:p-7">
    <section aria-label="Cyber Skill Radar" className="flex h-[70vh] min-h-[420px] flex-col xl:h-[calc(100vh-7rem)]"><Radar />
      {!rated.length && <p className="pt-3 text-center text-mute">{status?.events_total ? "As primeiras competências aparecem após cinco evidências distintas." : "O radar cresce com a sua prática real. Inicie uma sessão e use o terminal normalmente."}</p>}</section>
    <div className="space-y-7 self-center">
      <section><h2 className="text-mute">Próxima atividade</h2>{recs.error ? <Problem text={recs.error} retry={recs.reload} /> : next ? <div className="mt-1"><p className="text-xl font-semibold">{next.title}</p><p className="mt-1 text-mute">{next.why}</p><Button kind="main" className="mt-3" onClick={() => act(next)}>Começar</Button></div> : <Loading />}</section>
      {list && list.length > 1 && <section><h2 className="mb-1 font-semibold">Depois</h2><ul className="divide-y divide-line">{list.slice(1, 4).map((r) => <li key={r.title}><button type="button" className="w-full py-2.5 text-left hover:text-link" onClick={() => act(r)}>{r.title}<span className="block text-mute">{r.why}</span></button></li>)}</ul></section>}
      {weak.length > 0 && <section><h2 className="mb-2 font-semibold">Pontos de melhoria</h2>{weak.map((s) => <button key={s.id} type="button" onClick={() => open(s.id)} className="grid w-full grid-cols-[10rem_1fr_2.5rem] items-center gap-3 py-1.5 text-left hover:text-link"><span className="truncate">{s.name}</span><span className="h-1.5 rounded-full bg-raised"><span className="block h-full rounded-full bg-[#3B82F6]" style={{ width: `${s.score}%` }} /></span><span className="text-right tabular-nums">{num(s.score!)}</span></button>)}</section>}
      {moves.length > 0 && <section><h2 className="mb-2 font-semibold">Evolução em 30 dias</h2>{moves.map((m: any) => <button key={m.id} type="button" onClick={() => open(m.id)} className="flex w-full justify-between py-1 hover:text-link"><span>{m.name}</span><span className="tabular-nums">{m.first ? <span className="text-mute">primeira avaliação</span> : <>{m.diff > 0 ? "+" : ""}{num(m.diff)}</>} <span className="text-mute">({num(m.now)})</span></span></button>)}</section>}
    </div>
    {dialog && <SessionDialog onClose={() => setDialog(false)} />}
  </div>;
}

export const RadarPage = () => <Page wide title="Cyber Skill Radar" text="A nota é o mínimo que suas evidências demonstram. A linha tracejada azul mostra até onde ela pode chegar quando houver mais dados."><div className="h-[calc(100vh-14rem)] min-h-[460px]"><Radar controls /></div></Page>;

export function Evolution() {
  const [days, setDays] = useState(90);
  const { data, error, reload } = useApi(`/progress?days=${days}`, true);
  const { catalog } = useStore();
  const [chosen, setChosen] = useState<string[]>([]);
  const series = data?.series ?? [];
  const active = chosen.length ? series.filter((s: any) => chosen.includes(s.id)) : series.slice(0, 4);
  const palette = Object.values(CATEGORY);
  const color = (id: string) => palette[series.findIndex((s: any) => s.id === id) % palette.length];
  return <Page title="Evolução" text={data ? `${dur(data.active_seconds)} de prática registrada no total.` : undefined} actions={<><select aria-label="Período" className="!w-auto" value={days} onChange={(e) => setDays(+e.target.value)}><option value={7}>7 dias</option><option value={30}>30 dias</option><option value={90}>90 dias</option><option value={365}>1 ano</option></select><SaveButtons path={`/report?days=${days}`} /></>}>
    {error ? <Problem text={error} retry={reload} /> : !data ? <Loading /> : !data.days.length && !series.length ? <Empty>Ainda não há prática registrada neste período.</Empty> : <div className="space-y-6">
      <Panel title="Competências">{series.length ? <><div className="mb-3 flex flex-wrap gap-1.5">{catalog?.skills.filter((k) => series.some((s: any) => s.id === k.id)).map((k) => { const on = active.some((s: any) => s.id === k.id); return <button key={k.id} type="button" aria-pressed={on} disabled={!on && active.length >= 6} onClick={() => { const cur = active.map((s: any) => s.id); setChosen(on ? cur.filter((x: string) => x !== k.id) : [...cur, k.id]); }} className={`rounded-full border px-2.5 py-0.5 ${on ? "border-ink/50" : "border-line text-mute"}`}>{k.name}</button>; })}</div><Line max={100} series={active.map((s: any) => ({ name: s.name, color: color(s.id), points: s.points, step: true }))} /></> : <p className="text-mute">Nenhuma competência atingiu o mínimo de evidências.</p>}</Panel>
      <Panel title="Comandos por dia"><Line height={200} days={data.days.map((d: any) => d.day.slice(5).split("-").reverse().join("/"))} series={[{ name: "Comandos", color: "#3B82F6", points: data.days.map((d: any) => [new Date(`${d.day}T12:00`).getTime() / 1000, d.commands]) }, { name: "A corrigir", color: "#D95926", points: data.days.map((d: any) => [new Date(`${d.day}T12:00`).getTime() / 1000, d.errors]) }]} /></Panel></div>}
  </Page>;
}

export function Activity() {
  const [page, setPage] = useState(0);
  const [errors, setErrors] = useState(false);
  const { data, stale, error, reload } = useApi(`/events?limit=50&offset=${page * 50}&errors=${errors}`, true);
  const [why, setWhy] = useState<any>(null);
  const [marked, setMarked] = useState<number[]>([]);
  const [ask, setAsk] = useState(false);
  const { run } = useAction();
  const d = data ?? stale;
  return <Page wide title="Atividade recente" text="Comandos já sanitizados. Corrija uma classificação errada ou apague o que não quiser manter." actions={<><label className="flex items-center gap-2"><input type="checkbox" checked={errors} onChange={(e) => { setErrors(e.target.checked); setPage(0); }} />Só erros</label>{marked.length > 0 && <Button kind="danger" onClick={() => setAsk(true)}>Apagar {marked.length}</Button>}</>}>
    {error ? <Problem text={error} retry={reload} /> : !d ? <Loading /> : !d.items.length ? <Empty>{errors ? "Nenhum erro registrado." : "Nenhum comando registrado. Inicie uma sessão e use o terminal."}</Empty> : <>
      <div className="overflow-x-auto"><table className="w-full"><thead><tr><th /><th>Quando</th><th>Comando</th><th>Resultado</th><th>Duração</th><th>Saída</th><th /></tr></thead><tbody>{d.items.map((e: any) => <tr key={e.id}>
        <td><input type="checkbox" aria-label={`Selecionar ${e.command}`} checked={marked.includes(e.id)} onChange={(x) => setMarked(x.target.checked ? [...marked, e.id] : marked.filter((i) => i !== e.id))} /></td><td className="whitespace-nowrap text-mute">{when(e.ts)}</td><td className="min-w-60 max-w-xl font-mono text-[13px] break-all whitespace-pre-wrap">{e.command}</td>
        <td className="whitespace-nowrap"><OutcomeMark v={e.outcome} /> <select aria-label="Classificação" className="!w-auto !border-transparent !bg-transparent !p-0" value={e.outcome} onChange={(x) => run(() => api("PATCH", `/events/${e.id}`, { outcome: x.target.value }), "Classificação revisada.").then(reload)}>{Object.entries(d.outcomes).map(([k, v]) => <option key={k} value={k} className="bg-raised">{v as string}</option>)}</select>{e.reviewed ? <span className="text-mute"> revisado</span> : e.confidence < 0.6 && <span className="text-mute"> {Math.round(e.confidence * 100)}%</span>}</td>
        <td className="whitespace-nowrap">{e.duration_ms < 1000 ? `${e.duration_ms} ms` : dur(e.duration_ms / 1000)}</td><td>{e.exit_code}</td><td><Button kind="ghost" onClick={() => run(async () => setWhy(await api("GET", `/events/${e.id}/why`)))}>Explicar</Button></td></tr>)}</tbody></table></div>
      <div className="mt-4 flex items-center justify-between text-mute"><span>{d.total} registros</span><span className="flex gap-2"><Button disabled={!page} onClick={() => setPage(page - 1)}>Anterior</Button><Button disabled={(page + 1) * 50 >= d.total} onClick={() => setPage(page + 1)}>Próxima</Button></span></div></>}
    {why && <Modal title={why.category_label} onClose={() => setWhy(null)}><div className="space-y-3"><code className="block font-mono text-[13px] break-all">{why.command}</code>{why.original && <p>{why.original}{why.translation && <span className="block text-mute">{why.translation}</span>}</p>}<p><b className="font-medium">Causa provável:</b> {why.cause}</p><p>{why.explanation}</p><ul className="list-disc pl-5">{why.fixes.map((f: string) => <li key={f}>{f}</li>)}</ul><p className="text-mute">Conceito: {why.concept_title} · ocorrências anteriores: {why.occurrences} · confiança {Math.round(why.confidence * 100)}%</p>{why.review && <p className="text-warn">{why.review}</p>}</div></Modal>}
    {ask && <Confirm title="Apagar registros?" text="Os comandos e as evidências derivadas deles serão removidos e as notas recalculadas. Não é possível desfazer." action="Apagar" onClose={() => setAsk(false)} onYes={async () => { await run(() => api("POST", "/events/delete", { ids: marked }), (r) => `${r.deleted} registros apagados.`); setMarked([]); setAsk(false); await useStore.getState().refresh(); }} />}
  </Page>;
}
