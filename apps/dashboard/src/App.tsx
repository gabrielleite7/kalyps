import { AnimatePresence, motion, MotionConfig } from "framer-motion";
import * as I from "lucide-react";
import { type ComponentType, lazy, Suspense, useEffect, useState } from "react";
import SkillPanel from "./components/SkillPanel";
import { Button, Field, Loading, Modal, Pre } from "./components/ui";
import { api, invoke, isTauri } from "./lib/api";
import { cmds, dur } from "./lib/format";
import { Backdrop, followMouse, useCalm } from "./lib/motion";
import { useAction, useStore } from "./lib/store";

const from = (load: () => Promise<any>, name: string) => lazy(async () => ({ default: (await load())[name] as ComponentType }));
const over = () => import("./pages/overview"), learn = () => import("./pages/learning"), sec = () => import("./pages/security"), dev = () => import("./pages/dev"), know = () => import("./pages/knowledge"), sys = () => import("./pages/system");

const MENU: [string, [string, string, ComponentType<any>, ComponentType][]][] = [
  ["Visão geral", [["dashboard", "Dashboard", I.LayoutDashboard, from(over, "Dashboard")], ["radar", "Skill Radar", I.Radar, from(over, "RadarPage")], ["evolucao", "Evolução", I.TrendingUp, from(over, "Evolution")], ["atividade", "Atividade recente", I.SquareTerminal, from(over, "Activity")]]],
  ["Aprendizado", [["mentor", "Mentor", I.MessageCircle, from(learn, "Mentor")], ["solyd", "Solyd", I.GraduationCap, from(learn, "Solyd")], ["arvore", "Skill Tree", I.GitFork, from(learn, "Tree")], ["revisoes", "Revisões", I.Repeat, from(learn, "Reviews")], ["desafios", "Desafios", I.Swords, from(learn, "Challenges")], ["ctf", "CTF Coach", I.Flag, from(learn, "Ctf")]]],
  ["Segurança", [["pentest", "Pentest Workspace", I.Briefcase, from(sec, "Pentest")], ["soc", "Personal SOC", I.ShieldCheck, from(sec, "Soc")], ["purple", "Purple Team", I.FlaskConical, from(sec, "Purple")], ["attack", "MITRE ATT&CK", I.Grid3x3, from(sec, "Attack")], ["vulns", "Vulnerabilidades", I.Bug, from(sec, "Vulns")], ["topologia", "Topologia", I.Network, from(sec, "Topology")]]],
  ["Desenvolvimento", [["code", "Code Mentor", I.Code, from(dev, "CodeMentor")], ["forge", "Tool Forge", I.Hammer, from(dev, "Forge")], ["revisao", "Code Review", I.ScanSearch, from(dev, "Review")], ["projetos", "Projetos", I.FolderGit2, from(dev, "Projects")]]],
  ["Conhecimento", [["grafo", "Knowledge Graph", I.Waypoints, from(know, "Graph")], ["memoria", "Memória", I.Brain, from(know, "Memory")], ["replay", "Replay", I.History, from(know, "Replay")], ["notas", "Anotações", I.NotebookPen, from(know, "Notes")], ["portfolio", "Portfólio", I.FileText, from(know, "Portfolio")]]],
  ["Sistema", [["integracoes", "Integrações", I.Plug, from(sys, "Integrations")], ["privacidade", "Privacidade", I.Lock, from(sys, "Privacy")], ["config", "Configurações", I.Settings, from(sys, "Config")], ["diagnostico", "Diagnóstico", I.Stethoscope, from(sys, "Doctor")]]],
];
const PAGES = Object.fromEntries(MENU.flatMap(([, items]) => items.map((i) => [i[0], i[3]])));

export function SessionDialog({ onClose }: { onClose: () => void }) {
  const catalog = useStore((s) => s.catalog);
  const [title, setTitle] = useState("");
  const [context, setContext] = useState("estudo");
  const { busy, run } = useAction();
  return <Modal title="Iniciar sessão de estudo" onClose={onClose}><form className="space-y-4" onSubmit={async (e) => { e.preventDefault(); if (await run(() => api("POST", "/session", { title, context }), "Sessão iniciada.")) onClose(); }}>
    <Field label="O que você vai estudar?"><input autoFocus value={title} maxLength={200} onChange={(e) => setTitle(e.target.value)} placeholder="Permissões no Linux" /></Field>
    <Field label="Contexto" hint={context === "experimento" ? "Erros nesta sessão contam como experimento e não afetam a avaliação." : undefined}><select value={context} onChange={(e) => setContext(e.target.value)}>{Object.entries(catalog?.contexts ?? {}).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></Field>
    <p className="text-mute">Enquanto a sessão estiver ativa, os comandos dos seus terminais ZSH são sanitizados e gravados neste computador.</p>
    <div className="flex justify-end"><Button kind="main" type="submit" disabled={busy}>Iniciar sessão</Button></div></form></Modal>;
}

function Search({ onClose }: { onClose: () => void }) {
  const go = useStore((s) => s.go);
  const [q, setQ] = useState("");
  const [rows, setRows] = useState<any[]>([]);
  const [help, setHelp] = useState<any>(null);
  const tool = /^ajuda\s+(\S+)$/.exec(q.trim())?.[1];
  const { run } = useAction();
  useEffect(() => {
    setHelp(null);
    if (tool || q.trim().length < 2) { setRows([]); return; }
    const t = setTimeout(() => api("GET", `/search?q=${encodeURIComponent(q)}`).then(setRows, () => setRows([])), 180);
    return () => clearTimeout(t);
  }, [q, tool]);
  return <Modal title="Buscar" wide onClose={onClose}><form onSubmit={(e) => { e.preventDefault(); if (tool) void run(async () => setHelp(await api("GET", `/help/${encodeURIComponent(tool)}`))); }}>
    <input autoFocus value={q} onChange={(e) => setQ(e.target.value)} placeholder="Comando, anotação ou: ajuda nmap" aria-label="Buscar" /></form>
    {tool && !help && <p className="mt-3 text-mute">Enter para consultar a documentação instalada de <code>{tool}</code>.</p>}
    {help && <div className="mt-5 space-y-4"><div><h3 className="font-mono text-lg">{help.tool}</h3><p>{help.what}</p>{help.when && <p className="text-mute">{help.when}</p>}<p className="text-mute">Versão: {help.version ?? "não instalada"}</p></div>{help.syntax && <Pre>{help.syntax}</Pre>}
      {help.examples.map((e: any) => <div key={e.command}><code className="font-mono text-neon">{e.command}</code><p className="text-mute">{e.text}</p></div>)}
      <table className="w-full"><tbody>{help.flags.map((f: any) => <tr key={f.flag}><td className="font-mono whitespace-nowrap">{f.flag}</td><td>{f.text}{f.lang === "en" && <span className="ml-2 text-[13px] text-mute">(man page, em inglês)</span>}</td></tr>)}</tbody></table></div>}
    <ul className="mt-3 divide-y divide-line">{rows.map((r) => <li key={r.type + r.id}><button type="button" className="w-full py-2 text-left hover:text-link" onClick={() => { go(({ evento: "atividade", nota: "notas", modulo: "solyd", atividade: "ctf", projeto: "projetos", avaliacao: "pentest", achado: "pentest", ativo: "topologia", vuln: "vulns" } as Record<string, string>)[r.type] ?? "memoria"); onClose(); }}>{r.title}<span className="block truncate font-mono text-[13px] text-mute">{r.text}</span></button></li>)}</ul>
    {q.trim().length > 1 && !tool && !rows.length && <p className="mt-3 text-mute">Nada encontrado.</p>}</Modal>;
}

export default function App() {
  const s = useStore();
  const { page, status, settings, skill, toasts, up, bootError, last } = s;
  const [dialog, setDialog] = useState<"session" | "search" | null>(null);
  const [nav, setNav] = useState(false);
  const { busy, run } = useAction();
  const calm = useCalm();
  useEffect(() => s.boot(), [s.boot]);
  useEffect(followMouse, []);
  useEffect(() => { const k = (e: KeyboardEvent) => { if ((e.ctrlKey || e.metaKey) && e.key === "k") { e.preventDefault(); setDialog("search"); } }; addEventListener("keydown", k); return () => removeEventListener("keydown", k); }, []);
  useEffect(() => { document.body.classList.toggle("calm", Boolean(settings?.ui.reduced_motion)); }, [settings?.ui.reduced_motion]);
  useEffect(() => { if (isTauri && settings) invoke("island", { show: settings.ui.island, position: settings.ui.island_position }).catch((e) => s.say(`Island: ${e}`, true)); }, [settings?.ui.island, settings?.ui.island_position]);
  useEffect(() => { if (isTauri && document.hidden && last?.diagnosis?.review) void invoke("notify", { title: "KALYPS", body: last.diagnosis.review }); }, [last]);
  const View = PAGES[page] ?? PAGES.dashboard;
  const state = !up ? ["Serviço desconectado", "bg-bad"] : status?.observing ? ["Observando", "bg-neon"] : status?.private ? ["Modo privado", "bg-mute"] : status?.session ? ["Pausado", "bg-mute"] : ["Sem sessão", "bg-mute"];
  if (bootError && !status) return <main className="grid h-full place-items-center p-6"><div className="max-w-md text-center"><img src="/logo.svg" alt="" className="mx-auto h-20" /><h1 className="mt-5 text-xl font-semibold">Não foi possível conectar</h1><p className="mt-2 text-mute">{bootError}</p><Button kind="main" className="mt-5" onClick={() => location.reload()}>Tentar de novo</Button></div></main>;
  return <MotionConfig reducedMotion={calm ? "always" : "never"}><Backdrop /><div className="relative flex h-full">
    <motion.nav layoutScroll aria-label="Principal" className={`isolate ${nav ? "fixed inset-y-0 left-0 z-40 flex" : "hidden"} w-56 shrink-0 flex-col overflow-x-hidden overflow-y-auto border-r border-line bg-surface lg:flex lg:bg-surface/60`}>
      <div className="flex items-center gap-2.5 px-5 py-4"><img src="/logo.svg" alt="" className="logo h-8" /><span className="text-base font-semibold tracking-wide">KALYPS</span></div>
      {MENU.map(([group, items]) => <div key={group} className="px-3 pb-3"><p className="px-2 pb-1 text-[13px] text-mute">{group}</p>{items.map(([id, name, Icon]) => <a key={id} href={`#/${id}`} onClick={() => setNav(false)} aria-current={page === id ? "page" : undefined} className={`nav relative flex items-center gap-2.5 rounded-md px-2 py-1.5 ${page === id ? "text-ink" : "text-[#c3cddb] hover:bg-raised"}`}>{page === id && <motion.span layoutId="nav" aria-hidden transition={{ type: "spring", stiffness: 420, damping: 34 }} className="absolute inset-0 -z-10 rounded-md bg-electric/25 shadow-[inset_2px_0_0_var(--color-neon)]" />}<Icon size={16} strokeWidth={1.75} className={page === id ? "text-neon" : "text-mute"} />{name}</a>)}</div>)}
    </motion.nav>
    {nav && <button type="button" aria-label="Fechar menu" className="fixed inset-0 z-30 bg-black/60 lg:hidden" onClick={() => setNav(false)} />}
    <div className="flex min-w-0 flex-1 flex-col">
      <header className="relative flex items-center gap-3 border-b border-line px-4 py-2.5 lg:px-6">
        {last && !calm && <i key={last.event.id} aria-hidden className="sweep" />}
        <Button kind="ghost" className="lg:hidden" aria-label="Menu" onClick={() => setNav(true)}><I.Menu size={18} /></Button>
        <span className="flex items-center gap-2 whitespace-nowrap" role="status"><span className="relative h-2 w-2">{status?.observing && last && !calm && <i key={last.event.id} aria-hidden className="ping absolute inset-0 rounded-full bg-neon" />}<i className={`absolute inset-0 rounded-full transition-colors duration-500 ${state[1]}`} /></span>{state[0]}</span>
        {status?.session && <span className="hidden min-w-0 truncate text-mute md:block">{status.session.title} · {cmds(status.session.events)} · {dur(status.session.active_seconds)}</span>}
        <div className="ml-auto flex gap-2">
          <Button kind="ghost" onClick={() => setDialog("search")}><I.Search size={15} />Buscar<kbd className="hidden text-[13px] text-mute sm:inline">Ctrl K</kbd></Button>
          {status?.session ? <><Button disabled={busy} onClick={() => run(async () => { await s.set("paused", !status.paused); await s.refresh(); })}>{status.paused ? "Retomar" : "Pausar"}</Button><Button disabled={busy} onClick={() => run(() => api("DELETE", "/session"), "Sessão encerrada.")}>Encerrar sessão</Button></>
            : <Button kind="main" disabled={!status} onClick={() => setDialog("session")}>Iniciar sessão</Button>}
        </div>
      </header>
      <main className="min-h-0 flex-1 overflow-auto" key={page}>{status ? <Suspense fallback={<Loading />}><View /></Suspense> : <Loading />}</main>
    </div>
    <AnimatePresence>{skill && <SkillPanel key={skill} id={skill} />}</AnimatePresence>
    {dialog === "session" && <SessionDialog onClose={() => setDialog(null)} />}
    {dialog === "search" && <Search onClose={() => setDialog(null)} />}
    <div aria-live="polite" className="fixed right-5 bottom-5 z-[60] space-y-2"><AnimatePresence initial={false}>{toasts.map((t) => <motion.div layout key={t.id} initial={{ opacity: 0, x: 80, scale: 0.9 }} animate={{ opacity: 1, x: 0, scale: 1 }} exit={{ opacity: 0, x: 80 }} transition={{ type: "spring", stiffness: 380, damping: 28 }} className={`max-w-md rounded-md border bg-raised px-4 py-2.5 break-words shadow-xl ${t.bad ? "border-bad/60" : "border-line"}`}>{t.text}</motion.div>)}</AnimatePresence></div>
  </div></MotionConfig>;
}
