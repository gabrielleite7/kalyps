import { useState } from "react";
import { Button, Empty, Field, Loading, Page, Panel, Pre, Problem, Records, Severity } from "../components/ui";
import { api } from "../lib/api";
import { useAction, useApi, useStore } from "../lib/store";

const Findings = ({ rows }: { rows: any[] }) => { const { catalog } = useStore(); return <ul className="divide-y divide-line">{rows.map((f, i) => <li key={i} className="py-3"><p><Severity v={f.severity} /><b className="ml-3 font-medium">{f.title}</b><span className="ml-3 font-mono text-[13px] text-mute">{f.file}:{f.line}</span></p>{f.message && <p className="font-mono text-[13px] text-mute">{f.message}</p>}<p>{f.why} {f.fix}</p><p className="text-mute">Conceito: {catalog?.concepts[f.concept]}. Fonte: {f.tool}.</p></li>)}</ul>; };

const TASKS = { explicar: "Explicar", erros: "Encontrar erros", refatorar: "Refatorar", testes: "Escrever testes", documentar: "Documentar", desempenho: "Analisar desempenho", exercicio: "Criar exercício" };
export function CodeMentor() {
  const [code, setCode] = useState("");
  const [language, setLang] = useState("python");
  const [task, setTask] = useState("explicar");
  const [res, setRes] = useState<any>(null);
  const { busy, run } = useAction();
  return <Page wide title="Code Mentor" text="Cole um trecho para aprender com ele. O código não é executado.">
    <div className="grid gap-6 xl:grid-cols-2"><form className="space-y-3" onSubmit={(e) => { e.preventDefault(); void run(async () => setRes(await api("POST", "/code", { code, language, task }))); }}>
      <div className="flex gap-2"><select aria-label="Linguagem" value={language} onChange={(e) => setLang(e.target.value)}>{["python", "bash", "go", "rust", "c", "sql", "javascript", "typescript"].map((l) => <option key={l}>{l}</option>)}</select><select aria-label="Tarefa" value={task} onChange={(e) => setTask(e.target.value)}>{Object.entries(TASKS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select><Button kind="main" type="submit" disabled={busy || !code.trim()}>{busy ? "Analisando…" : "Analisar"}</Button></div>
      <textarea aria-label="Código" required rows={24} spellCheck={false} className="font-mono text-[13px]" value={code} onChange={(e) => setCode(e.target.value)} /></form>
      <div className="space-y-4">{!res ? <Empty>A análise aparece aqui.</Empty> : <>{res.ai_error ? <p className="rounded-md border border-line px-4 py-3">{res.ai_error} Abaixo está a análise local{language !== "python" && ", que para esta linguagem só procura segredos expostos"}.</p> : <Pre>{res.text}</Pre>}<Panel title="Análise local">{res.findings.length ? <Findings rows={res.findings} /> : <p className="text-mute">Nenhum problema encontrado pelas regras locais.</p>}</Panel></>}</div></div>
  </Page>;
}

export function Forge() {
  const { catalog, go } = useStore();
  const [f, setF] = useState({ name: "", template: "logs", parent: "", git: true, venv: false });
  const [res, setRes] = useState<any>(null);
  const { busy, run } = useAction();
  return <Page title="Tool Forge" text="Gera um projeto Python que já funciona, com testes, pronto para você evoluir."><div className="grid gap-8 lg:grid-cols-2">
    <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); void run(async () => setRes(await api("POST", "/forge", f)), "Projeto criado."); }}>
      <Field label="Nome" hint="Letras minúsculas, números e hífens."><input required pattern="[a-z][a-z0-9\-]{1,40}" value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} placeholder="analisador-ssh" /></Field>
      <Field label="Modelo" hint={catalog?.templates.find((t) => t.id === f.template)?.text}><select value={f.template} onChange={(e) => setF({ ...f, template: e.target.value })}>{catalog?.templates.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}</select></Field>
      <Field label="Pasta" hint="Vazio: Documentos/KALYPS/Projetos"><input value={f.parent} onChange={(e) => setF({ ...f, parent: e.target.value })} placeholder="~/Projetos" /></Field>
      <label className="flex items-center gap-2"><input type="checkbox" checked={f.git} onChange={(e) => setF({ ...f, git: e.target.checked })} />Iniciar repositório Git</label><label className="flex items-center gap-2"><input type="checkbox" checked={f.venv} onChange={(e) => setF({ ...f, venv: e.target.checked })} />Criar ambiente virtual</label>
      <Button kind="main" type="submit" disabled={busy}>{busy ? "Criando…" : "Criar projeto"}</Button></form>
    {res && <Panel title="Projeto criado"><p className="font-mono text-[13px] break-all select-all">{res.path}</p><ul className="mt-3 font-mono text-[13px] text-mute">{res.files.map((x: string) => <li key={x}>{x}</li>)}</ul>{res.notes.map((n: string) => <p key={n} className="mt-2">{n}</p>)}<Button className="mt-4" onClick={() => go("projetos")}>Ver projetos</Button></Panel>}</div></Page>;
}

export function Review() {
  const [path, setPath] = useState("");
  const [res, setRes] = useState<any>(null);
  const { busy, run } = useAction();
  return <Page title="Code Review" text="Regras próprias em português, mais as ferramentas que você tiver instaladas.">
    <form className="mb-6 flex max-w-2xl gap-2" onSubmit={(e) => { e.preventDefault(); void run(async () => setRes(await api("POST", "/code-review", { path }))); }}><input required aria-label="Caminho" placeholder="~/Documentos/KALYPS/Projetos/analisador-ssh" value={path} onChange={(e) => setPath(e.target.value)} /><Button kind="main" type="submit" disabled={busy}>{busy ? "Analisando…" : "Analisar"}</Button></form>
    {res && <><p className="mb-4">{res.total === 1 ? "1 resultado" : `${res.total} resultados`} em {res.files === 1 ? "1 arquivo" : `${res.files} arquivos`}.{res.total > res.findings.length && " Mostrando os 500 mais graves."}</p>{res.findings.length > 0 && <Panel><Findings rows={res.findings} /></Panel>}<Panel className="mt-6" title="Ferramentas"><ul>{Object.entries(res.tools).map(([k, v]) => <li key={k} className="flex justify-between py-1"><span>{k}</span><span className="text-mute">{v as string}</span></li>)}</ul></Panel></>}
  </Page>;
}

const Stats = ({ id }: { id: number }) => { const { data, error } = useApi(`/project-stats/${id}`); if (error) return <Problem text={error} />; if (!data) return <Loading />; return <p className="text-mute">{!data.exists ? "Pasta não encontrada." : `${Object.entries(data.lines).map(([k, v]) => `${v} linhas de ${k}`).join(", ") || "Sem código"} · ${data.commits} commits · ${data.tests ? "com testes" : "sem testes"}`}</p>; };
export const Projects = () => <Page title="Projetos" text="Seus projetos de desenvolvimento, com estatísticas lidas da pasta."><Records kind="projeto" noun="projeto" titleLabel="Nome" fields={[{ key: "description", label: "Descrição", type: "area" }, { key: "path", label: "Pasta" }, { key: "status", label: "Situação", type: "select", options: ["ideia", "em desenvolvimento", "concluido"], initial: "em desenvolvimento" }, { key: "skills", label: "Competências", type: "skills" }]} empty="Nenhum projeto. Crie um pela Tool Forge ou adicione um existente." render={(r) => <><b className="font-medium">{r.title}</b> <span className="text-mute">{r.data.status.replace("concluido", "concluído")}</span><p>{r.data.description}</p>{r.data.path && <><p className="font-mono text-[13px] text-mute">{r.data.path}</p><Stats id={r.id} /></>}</>} /></Page>;
