"""Linha de comando do KALYPS."""

import argparse
import difflib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from typing import Any

from . import __version__, paths
from .client import ApiError, Offline, call
from .text import count

_TTY = sys.stdout.isatty() and not os.environ.get("NO_COLOR")


def c(text: Any, color: str) -> str:
    code = {"cyan": "38;5;45", "blue": "38;5;33", "green": "38;5;42", "yellow": "38;5;214", "red": "38;5;203", "dim": "2", "bold": "1"}[color]
    return f"\x1b[{code}m{text}\x1b[0m" if _TTY else str(text)


def head(text: str) -> None:
    print(f"{c('[KALYPS]', 'cyan')} {c(text, 'bold')}")


def when(ts: float | None) -> str:
    return time.strftime("%d/%m %H:%M", time.localtime(ts)) if ts else "nunca"


def dur(seconds: float) -> str:
    m = int(seconds) // 60
    return f"{m // 60}h{m % 60:02d}" if m >= 60 else f"{m} min"


def bar(value: float | None, width: int = 24) -> str:
    if value is None:
        return c("·" * width, "dim")
    n = round(value / 100 * width)
    return c("█" * n, "cyan") + c("░" * (width - n), "dim")


def ask(question: str) -> str:
    try:
        return input(question).strip()
    except (EOFError, KeyboardInterrupt):
        print()
        return ""


def cmd_status(_: Any = None) -> None:
    s = call("GET", "/status")
    label = c("observando", "cyan") if s["observing"] else c("modo privado", "yellow") if s["private"] else c("pausado", "yellow") if s["paused"] else c("sem sessão", "dim")
    head(f"versão {s['version']}")
    print(f"  Monitoramento  {label}")
    if ses := s["session"]:
        print(f"  Sessão         {ses['title']} ({s['contexts'][ses['context']]}), {count(ses['events'], 'comando', 'comandos')}, {dur(ses['active_seconds'])} de prática")
    print(f"  IA             {'ativa' if s['ai'] else 'desligada'}")
    print(f"  Registros      {count(s['events_total'], 'comando', 'comandos')}")
    if s["dropped"] or s["failed"]:
        print(c(f"  Atenção: {s['dropped']} eventos descartados e {s['failed']} com falha. Rode 'kalyps doctor'.", "yellow"))
    if not ses:
        print(c("\n  Comece com: kalyps sessao iniciar \"Permissões no Linux\"", "dim"))


def cmd_start(_: Any) -> None:
    from .install import start_service

    head(start_service())


def cmd_stop(_: Any) -> None:
    from .install import stop_service

    head(stop_service())


def cmd_pause(_: Any) -> None:
    call("PUT", "/settings/paused", {"value": True})
    head("Monitoramento pausado. Nada será registrado até 'kalyps resume'.")


def cmd_resume(_: Any) -> None:
    call("PUT", "/settings/paused", {"value": False})
    s = call("GET", "/status")
    head("Monitoramento retomado." if s["observing"] else "Pausa desfeita. Inicie uma sessão com 'kalyps sessao iniciar'.")


def cmd_dashboard(a: Any) -> None:
    from .install import start_service

    start_service()
    exe = shutil.which("kalyps-desktop")
    if exe and not a.browser:
        try:
            p = subprocess.Popen([exe], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            time.sleep(1.2)
            if p.poll() in (None, 0):
                head("Aplicativo aberto.")
                return
        except OSError:
            pass
        print(c("O aplicativo desktop não iniciou; abrindo no navegador.", "yellow"))
    # página intermediária privada: o token não aparece na lista de processos
    page = paths.runtime() / "abrir.html"
    url = f"http://127.0.0.1:{paths.port()}/#token={paths.token()}"
    paths.write_private(page, f'<!doctype html><meta charset="utf-8"><title>KALYPS</title><script>location.replace({json.dumps(url)})</script>')
    browser = None if a.browser else next(filter(None, map(shutil.which, ("chromium", "google-chrome", "brave-browser"))), None)
    if browser:  # janela própria, sem abas, quando o aplicativo nativo não está instalado
        subprocess.Popen([browser, f"--app={page.as_uri()}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        head("KALYPS aberto em janela própria.")
        return
    if not shutil.which("xdg-open"):
        head(f"Abra {page} no navegador.")
        return
    subprocess.Popen(["xdg-open", str(page)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    head("Dashboard aberto no navegador.")


def cmd_radar(_: Any) -> None:
    r = call("GET", "/radar")
    head("Cyber Skill Radar")
    category = ""
    for x in sorted(r["skills"], key=lambda x: x["category"]):
        if x["category"] != category:
            category = x["category"]
            print(f"\n  {c(category, 'blue')}")
        note = f"{x['score']:5.1f}  {c(str(round(x['confidence'] * 100)) + '% de confiança', 'dim')}" if x["score"] is not None else c(f"Ainda não avaliado ({'falta' if x['missing'] == 1 else 'faltam'} {count(x['missing'], 'evidência', 'evidências')})" if x["missing"] else "Ainda não avaliado", "dim")
        print(f"    {x['name']:<30}{bar(x['score'])} {note}")


def cmd_progress(_: Any) -> None:
    p = call("GET", "/progress?days=30")
    head(f"Últimos 30 dias, {dur(p['active_seconds'])} de prática no total")
    for s in p["series"]:
        first, last = s["points"][0][1], s["points"][-1][1]
        print(f"  {s['name']:<30}{bar(last)} {last:5.1f}  {c('primeira avaliação', 'dim') if len(s['points']) < 2 else c(f'{last - first:+.1f}', 'green' if last >= first else 'yellow')}")
    if not p["series"]:
        print("  Ainda não há competências avaliadas.")
    print()
    for r in call("GET", "/recommendations"):
        print(f"  {c('→', 'cyan')} {r['title']}\n    {c(r['why'], 'dim')}")


def show_diagnosis(d: dict[str, Any]) -> None:
    neutral = d["category"] in ("sucesso", "sem_correspondencia", "interrompido", "experimento")
    head("Resultado analisado" if neutral else "Erro identificado")
    print()
    rows = [("Comando", d["command"]), ("Categoria", d["category_label"]), ("Código de saída", d["exit_code"]), ("Mensagem", d["original"]), ("Tradução", d["translation"]),
            ("Causa provável", d["cause"]), ("Explicação", d["explanation"]), ("Conceito recomendado", d["concept_title"]), ("Ocorrências anteriores", d["occurrences"] or None), ("Confiança", f"{d['confidence']:.0%}")]
    for k, v in rows:
        if v is not None and v != "":
            print(f"  {c(k + ':', 'dim')} {v}")
    for f in d["fixes"]:
        print(f"  {c('→', 'cyan')} {f}")
    if d["review"]:
        print(f"\n  {c(d['review'], 'yellow')}")


def cmd_why(a: Any) -> None:
    if not sys.stdin.isatty() and not a.id:
        text = sys.stdin.read(20000)
        if text.strip():
            show_diagnosis(call("POST", "/why", {"text": text}))
            return
    show_diagnosis(call("GET", f"/events/{a.id}/why" if a.id else "/why"))


def cmd_errors(a: Any) -> None:
    rows = call("GET", f"/errors?days={a.dias}")
    head(f"Erros recorrentes, últimos {a.dias} dias")
    for e in rows:
        print(f"  {e['count']:>4}x {e['tool']:<16}{e['category_label']:<33}{c(e['concept_title'], 'dim')}  {c(count(e['resolved'], 'corrigido', 'corrigidos'), 'green')}  #{e['event_id']}")
    print("  Nenhum erro registrado." if not rows else c("\n  Detalhes: kalyps why <número>", "dim"))


def cmd_review(a: Any) -> None:
    q = call("GET", f"/review?limit={a.n}")
    head(f"{count(q['due'], 'revisão vencida', 'revisões vencidas')}, {count(q['new'], 'pergunta nova', 'perguntas novas')}")
    if not q["items"]:
        print(f"  Próxima revisão: {when(q['next_due'])}")
    for i, x in enumerate(q["items"], 1):
        print(f"\n{c(f'{i}.', 'cyan')} {x['question']}  {c(x['skill_name'], 'dim')}")
        for letter, o in zip("abcd", x["options"], strict=False):
            print(f"   {letter}) {o['text']}")
        got = ask("   Resposta (a-d, ? = não sei, Enter = sair): ").lower()
        if not got:
            break
        idx = "abcd".find(got[0])
        r = call("POST", "/review", {"id": x["id"], "option": x["options"][idx]["id"] if 0 <= idx < len(x["options"]) else None})
        print(f"   {c('Correto.', 'green') if r['correct'] else c('Resposta: ' + r['answer'], 'yellow')} {r['explanation']}\n   {c('Próxima revisão: ' + when(r['due']), 'dim')}")


def cmd_challenges(a: Any) -> None:
    if a.acao == "listar":
        rows = call("GET", "/challenges")
        head(f"Desafios em ambiente isolado: {sum(x['solved'] > 0 for x in rows)} de {len(rows)} resolvidos")
        last = ""
        for x in rows:
            if x["category"] != last:
                last = x["category"]
                print(f"\n  {c(last, 'bold')}  {c(x['about'], 'dim')}")
            state = c("em andamento", "yellow") if x["attempt"] else c(f"resolvido {x['solved']}x", "green") if x["solved"] else ""
            print(f"    {x['id']:<14}{x['level_name']:<15}{x['title']:<30}{state}")
        print(c("\n  kalyps desafios abrir <id>", "dim"))
        return
    if not a.id:
        raise ApiError("Informe o identificador do desafio.")
    if a.acao == "abrir":
        at = call("POST", f"/challenges/{a.id}/start")
    else:
        found = next((x for x in call("GET", "/challenges") if x["id"] == a.id), None)
        if not found or not found["attempt"]:
            raise ApiError("Esse desafio não está em andamento. Use 'kalyps desafios abrir <id>'.")
        at = found["attempt"]
        r = call("POST", f"/attempts/{at['id']}/{ {'verificar': 'check', 'pista': 'hint', 'reiniciar': 'reset', 'desistir': 'quit'}[a.acao]}")
        if a.acao == "verificar":
            print(c("✓ ", "green") + r["message"] if r["ok"] else c("✗ ", "yellow") + r["message"])
            if r["ok"]:
                print(f"\n{r['attempt']['explain']}")
        elif a.acao == "pista":
            for i, h in enumerate(r["attempt"]["hints"], 1):
                print(f"  {i}/{r['attempt']['hints_total']} {h}")
        else:
            head("Laboratório recriado." if a.acao == "reiniciar" else f"Tentativa encerrada. {r['attempt']['explain']}")
        return
    from .challenges import sandbox

    head(at["title"])
    print(f"\n  {at['goal']}\n\n  Ambiente isolado, sem rede. Digite 'exit' para sair e depois: kalyps desafios verificar {a.id}\n")
    argv = sandbox(__import__("pathlib").Path(at["dir"]), ["bash", "--norc", "-i"], interactive=True)
    try:
        subprocess.run(argv)
    except FileNotFoundError:
        raise ApiError("bubblewrap não está instalado: sudo apt install bubblewrap") from None


def cmd_mentor(a: Any) -> None:
    mode = a.modo or call("GET", "/settings")["mentor_mode"]
    question = " ".join(a.pergunta)

    def one(q: str) -> None:
        r = call("POST", "/mentor", {"question": q, "mode": mode})
        print(f"\n{r['text']}\n{c('Fonte: ' + r['source'], 'dim')}")
        if x := r["quiz"]:
            print(f"\n{x['question']}")
            for letter, o in zip("abcd", x["options"], strict=False):
                print(f"   {letter}) {o['text']}")
            idx = "abcd".find((ask("   Resposta: ").lower() or "?")[0])
            v = call("POST", "/review", {"id": x["id"], "option": x["options"][idx]["id"] if 0 <= idx < 4 else None})
            print(f"   {c('Correto.', 'green') if v['correct'] else c('Ainda não.', 'yellow')} {v['explanation']}")

    if question or mode in ("silencioso", "revisao"):
        one(question)
        return
    head(f"Mentor em modo {mode}. Enter vazio encerra.")
    while q := ask(c("\nvocê › ", "cyan")):
        one(q)


def cmd_help(a: Any) -> None:
    from .helpdoc import lookup

    try:
        h = lookup(a.ferramenta)
    except (ValueError, LookupError) as exc:
        raise ApiError(str(exc.args[0])) from None
    head(h["tool"])
    english = c("  [texto original em inglês]", "dim")
    print(f"\n{h['what'] or 'Sem descrição na documentação instalada.'}{english if h['what_lang'] == 'en' else ''}")
    if h["when"]:
        print(f"{c('Quando usar:', 'blue')} {h['when']}")
    print(f"{c('Versão:', 'blue')} {h['version'] or 'não instalada'}")
    if h["syntax"]:
        print(f"\n{c('Sintaxe', 'blue')}\n  {h['syntax']}")
    flags = h["flags"] if a.tudo else [f for f in h["flags"] if f["source"] == "base local"] or h["flags"][:20]
    if flags:
        print(f"\n{c('Parâmetros', 'blue')}")
        width = shutil.get_terminal_size().columns
        for f in flags:
            text = f"  {f['flag']:<18}"
            print(c(text, "cyan") + f["text"][: max(30, width - len(text) - 1)])
        if len(h["flags"]) > len(flags):
            print(c(f"  … mais {len(h['flags']) - len(flags)} na documentação: kalyps ajuda {h['tool']} --tudo", "dim"))
        if any(f["lang"] == "en" for f in flags):
            print(c("  Descrições em inglês vêm da man page instalada, sem tradução automática.", "dim"))
    for title, rows in (("Exemplos", [(e["command"], e["text"]) for e in h["examples"]]), ("Erros comuns", [(e["error"], e["text"]) for e in h["errors"]]), ("Conceitos", [(x["title"], x["text"]) for x in h["concepts"]])):
        if rows:
            print(f"\n{c(title, 'blue')}")
            for k, v in rows:
                print(f"  {c(k, 'cyan')}\n    {v}")
    if h["references"]:
        print(f"\n{c('Referências:', 'blue')} {', '.join(h['references'])}")


def cmd_report(a: Any) -> None:
    r = call("GET", f"/report?days={a.dias}" + (f"&format={a.formato}" if a.formato else ""))
    print(r["markdown"] if "markdown" in r else f"Salvo em {r['path']}")


def cmd_memory(a: Any) -> None:
    if a.obsidian:
        r = call("POST", "/obsidian")
        head(f"{r['written']} notas gravadas em {r['path']}" + (f"; {r['skipped']} preservadas por terem edição sua" if r["skipped"] else ""))
        return
    text = " ".join(a.busca)
    if a.anotar:
        call("POST", "/records/nota", {"title": a.anotar, "data": {"body": text}})
        head("Anotação salva.")
        return
    if not text:
        for r in call("GET", "/records/nota")[:20]:
            print(f"  #{r['id']:<5}{when(r['updated_at'])}  {r['title']}")
        print(c("  Buscar: kalyps memoria <termos>   Anotar: kalyps memoria --anotar \"título\" texto", "dim"))
        return
    from urllib.parse import quote

    rows = call("GET", f"/search?q={quote(text)}")
    for r in rows:
        print(f"  {c(r['type'], 'blue'):<20} {r['title']}  {c(r['text'][:100], 'dim')}")
    if not rows:
        print("  Nada encontrado.")


def cmd_tools(_: Any) -> None:
    p = call("GET", "/events?limit=500")
    count: dict[str, list[int]] = {}
    for e in p["items"]:
        row = count.setdefault(e["tool"], [0, 0])
        row[0] += 1
        row[1] += e["outcome"] == "sucesso"
    head("Ferramentas nos últimos 500 comandos")
    for t, (n, ok) in sorted(count.items(), key=lambda x: -x[1][0])[:30]:
        print(f"  {t:<20}{n:>5} usos  {ok:>5} com sucesso")


def cmd_projects(a: Any) -> None:
    if a.criar:
        r = call("POST", "/forge", {"name": a.criar, "template": a.modelo, "venv": a.venv})
        head(f"Projeto criado em {r['path']}")
        for n in r["notes"]:
            print(f"  {n}")
        return
    for r in call("GET", "/records/projeto"):
        print(f"  {r['title']:<28}{r['data']['status']:<20}{c(r['data']['path'], 'dim')}")
    print(c("\n  Modelos: " + ", ".join(t["id"] for t in call("GET", "/catalog")["templates"]), "dim"))


def cmd_goals(a: Any) -> None:
    if a.carreira is not None:
        careers = call("GET", "/tree")["careers"]
        match = next((k for k in careers if k.lower() == a.carreira.lower()), None)
        if a.carreira and not match:
            raise ApiError("Opções: " + "; ".join(careers))
        call("PUT", "/settings/career", {"value": match or ""})
    t = call("GET", "/tree")
    head(f"Meta: {t['career'] or 'não definida'}")
    for i, x in enumerate(t["path"], 1):
        now = "não avaliada" if x["score"] is None else f"{x['score']:.0f}"
        print(f"  {i:>2}. {x['name']:<30}{now}{f' → {x["target"]}' if x['target'] else ' (pré-requisito)'}")
    if not t["career"]:
        print("  Opções: " + "; ".join(t["careers"]) + c("\n  kalyps metas --carreira \"Analista SOC N1\"", "dim"))


def cmd_session(a: Any) -> None:
    if a.acao == "iniciar":
        r = call("POST", "/session", {"title": " ".join(a.titulo), "context": a.contexto})
        head(f"Sessão iniciada: {r['title']}. Os comandos deste ZSH passam a ser registrados, já sanitizados.")
        if not os.environ.get("KALYPS_SID"):
            print(c("  Este terminal ainda não carregou a integração. Rode 'kalyps setup --zsh' e abra um novo terminal.", "yellow"))
    elif a.acao == "encerrar":
        r = call("DELETE", "/session")
        head(f"Sessão encerrada: {count(r['events'], 'comando', 'comandos')}, {dur(r['active_seconds'])} de prática.")
    else:
        for r in call("GET", "/sessions?limit=20"):
            print(f"  #{r['id']:<5}{when(r['started_at'])}  {count(r['events'], 'comando', 'comandos'):>13}  {dur(r['active_seconds']):>7}  {r['title']}{c('  ativa', 'cyan') if not r['ended_at'] else ''}")


def cmd_replay(a: Any) -> None:
    sid = a.sessao or next((x["id"] for x in call("GET", "/sessions?limit=1")), None)
    if sid is None:
        raise ApiError("Nenhuma sessão registrada.")
    r = call("GET", f"/sessions/{sid}/replay")
    head(f"{r['session']['title']} (somente visualização; nada é executado)")
    for e in r["events"]:
        mark = c("✓", "green") if e["outcome"] == "sucesso" else c("·", "dim") if e["outcome"] in ("sem_correspondencia", "interrompido", "experimento") else c("✗", "red")
        fix = c(f"  corrigido em {e['resolution_seconds']}s", "green") if e["resolution_seconds"] is not None else ""
        print(f"  {time.strftime('%H:%M:%S', time.localtime(e['ts']))} {mark} {e['command']}{fix}")


def cmd_config(a: Any) -> None:
    if not a.chave:
        print(json.dumps(call("GET", "/settings"), ensure_ascii=False, indent=2))
        return
    if a.valor is None:
        print(json.dumps(call("GET", "/settings").get(a.chave), ensure_ascii=False, indent=2))
        return
    try:
        value = json.loads(a.valor)
    except ValueError:
        value = a.valor
    r = call("PUT", f"/settings/{a.chave}", {"value": value})
    head(f"{a.chave} = {json.dumps(r['value'], ensure_ascii=False)}")


def cmd_doctor(_: Any) -> int:
    try:
        rows = call("GET", "/doctor")
        up = True
    except Offline as exc:
        from .doctor import checks

        rows, up = checks(), False
        print(c(str(exc), "yellow"))
    bad = 0 if up else 1
    for r in rows:
        bad += not r["ok"]
        print(f"  {c('✓', 'green') if r['ok'] else c('✗', 'red')} {r['name']:<28}{r['detail']}")
        if not r["ok"] and r["fix"]:
            print(f"      {c(r['fix'], 'dim')}")
    return 1 if bad else 0


def cmd_backup(a: Any) -> None:
    head(f"Backup salvo em {call('POST', '/backup', {'path': os.path.abspath(a.destino) if a.destino else ''})['path']}")


def cmd_restore(a: Any) -> None:
    r = call("POST", "/restore", {"path": os.path.abspath(a.arquivo)})
    head(f"Backup restaurado. O estado anterior ficou em {r['previous']}")


def cmd_setup(a: Any) -> None:
    from .install import setup

    for line in setup(a.zsh, not a.sem_servico):
        print(f"  {c('✓', 'green')} {line}")
    if a.zsh:
        print("  Abra um novo terminal para carregar a integração. O registro só começa com 'kalyps sessao iniciar'.")


def cmd_uninstall(a: Any) -> None:
    from .install import uninstall

    if a.apagar_dados and not a.sim and ask("Isso apaga todo o histórico e os backups locais. Digite APAGAR para confirmar: ") != "APAGAR":
        head("Nada foi alterado.")
        return
    if not a.apagar_dados and not a.sim and ask("Remover a integração e o serviço, preservando seus dados? [s/N] ").lower() != "s":
        head("Nada foi alterado.")
        return
    for line in uninstall(a.apagar_dados):
        print(f"  {line}")


def cmd_run(a: Any) -> int:
    """Executa um comando repassando tudo e guardando a saída de erro sanitizada na sessão ativa."""
    argv = a.comando[1:] if a.comando[:1] == ["--"] else a.comando
    if not argv:
        raise ApiError("Uso: kalyps run -- <comando>")
    if not paths.observing_flag().exists():
        os.execvp(argv[0], argv)
    if not os.environ.get("KALYPS_SID"):
        print("kalyps run: este terminal não tem a integração do KALYPS; o resultado não será registrado.", file=sys.stderr)
    kept = bytearray()
    try:
        p = subprocess.Popen(argv, stderr=subprocess.PIPE)
    except FileNotFoundError:
        print(f"kalyps run: comando não encontrado: {argv[0]}", file=sys.stderr)
        return 127
    except PermissionError:
        print(f"kalyps run: permissão negada: {argv[0]}", file=sys.stderr)
        return 126
    assert p.stderr is not None
    while True:
        try:
            chunk = os.read(p.stderr.fileno(), 8192)
        except KeyboardInterrupt:
            continue  # o filho recebeu o mesmo Ctrl+C
        if not chunk:
            break
        sys.stderr.buffer.write(chunk)
        sys.stderr.buffer.flush()
        kept = (kept + chunk)[-16000:]
    while True:
        try:
            code = p.wait()
            break
        except KeyboardInterrupt:
            continue
    if (sid := os.environ.get("KALYPS_SID")) and kept:
        import socket

        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
                s.settimeout(0.5)
                s.connect(str(paths.socket_file()))
                text = kept.decode("utf-8", "replace").replace("\x1e", " ").replace("\x1f", " ")
                s.sendall(f"O\x1f{sid}\x1f{text}\x1e".encode())
        except OSError:
            pass  # o serviço caiu; o resultado do comando não muda
    return 128 - code if code < 0 else code


def cmd_serve(_: Any) -> None:
    from .api.app import serve

    serve()


_ARGPARSE_PT = {"usage: ": "uso: ", "positional arguments": "argumentos", "options": "opções", "show this help message and exit": "mostra esta ajuda", "show program's version number and exit": "mostra a versão"}


class Parser(argparse.ArgumentParser):
    def error(self, message: str) -> Any:
        if m := re.match(r"argument comando: invalid choice: '([^']*)'", message):
            near = difflib.get_close_matches(m[1], [k for a in self._actions if isinstance(a, argparse._SubParsersAction) for k in a.choices], 1, 0.6)
            text = f"Comando desconhecido: {m[1]}." + (f" Você quis dizer 'kalyps {near[0]}'?" if near else "")
        elif m := re.match(r"argument (\S+): invalid choice: '([^']*)' \(choose from (.*)\)", message):
            text = f"Valor inválido para {m[1]}: {m[2]}. Opções: {m[3]}"
        elif m := re.match(r"the following arguments are required: (.*)", message):
            text = f"Falta informar: {m[1]}."
        else:
            text = message
        print(f"{c('[KALYPS]', 'cyan')} {text}\n  Veja: {self.prog} --help", file=sys.stderr)
        raise SystemExit(2)


def parser() -> argparse.ArgumentParser:
    argparse._ = lambda text: _ARGPARSE_PT.get(text, text)  # type: ignore[attr-defined]  # a biblioteca não traz tradução
    p = Parser(prog="kalyps", description="KALYPS: aprendizado de cibersegurança a partir da sua prática real.")
    p.add_argument("--version", action="version", version=f"KALYPS {__version__}")
    sub = p.add_subparsers(dest="cmd", metavar="comando")

    def add(name: str, fn: Any, text: str) -> argparse.ArgumentParser:
        x = sub.add_parser(name, help=text, description=text)
        x.set_defaults(fn=fn)
        return x

    add("start", cmd_start, "inicia o serviço local")
    add("stop", cmd_stop, "encerra o serviço local")
    add("status", cmd_status, "mostra o estado atual")
    add("pause", cmd_pause, "pausa o monitoramento")
    add("resume", cmd_resume, "retoma o monitoramento")
    add("dashboard", cmd_dashboard, "abre o aplicativo").add_argument("--browser", action="store_true", help="usa o navegador")
    add("radar", cmd_radar, "mostra as competências")
    x = add("sessao", cmd_session, "inicia, encerra ou lista sessões de estudo")
    x.add_argument("acao", nargs="?", choices=["listar", "iniciar", "encerrar"], default="listar")
    x.add_argument("titulo", nargs="*")
    x.add_argument("--contexto", default="estudo", choices=["estudo", "laboratorio", "ctf", "desenvolvimento", "experimento"])
    x = add("mentor", cmd_mentor, "conversa com o mentor")
    x.add_argument("--modo", choices=["professor", "mentor", "examinador", "silencioso", "revisao"])
    x.add_argument("pergunta", nargs="*")
    add("why", cmd_why, "explica o último erro (ou uma mensagem recebida por pipe)").add_argument("id", nargs="?", type=int)
    add("erros", cmd_errors, "lista erros recorrentes").add_argument("--dias", type=int, default=30)
    add("revisar", cmd_review, "revisão espaçada").add_argument("-n", type=int, default=10)
    x = add("desafios", cmd_challenges, "exercícios isolados com validação")
    x.add_argument("acao", nargs="?", choices=["listar", "abrir", "verificar", "pista", "reiniciar", "desistir"], default="listar")
    x.add_argument("id", nargs="?")
    add("progresso", cmd_progress, "evolução e recomendações")
    x = add("relatorio", cmd_report, "relatório de estudo")
    x.add_argument("--dias", type=int, default=7)
    x.add_argument("--formato", choices=["md", "html", "pdf"])
    x = add("memoria", cmd_memory, "busca e cria anotações")
    x.add_argument("busca", nargs="*")
    x.add_argument("--anotar", metavar="TITULO")
    x.add_argument("--obsidian", action="store_true", help="exporta para a pasta compatível com Obsidian")
    add("ferramentas", cmd_tools, "ferramentas usadas")
    x = add("projetos", cmd_projects, "lista ou cria projetos")
    x.add_argument("--criar", metavar="NOME")
    x.add_argument("--modelo", default="logs")
    x.add_argument("--venv", action="store_true")
    add("metas", cmd_goals, "meta profissional e trilha").add_argument("--carreira")
    add("replay", cmd_replay, "linha do tempo de uma sessão").add_argument("sessao", nargs="?", type=int)
    x = add("config", cmd_config, "lê ou altera configurações")
    x.add_argument("chave", nargs="?")
    x.add_argument("valor", nargs="?")
    add("doctor", cmd_doctor, "diagnóstico da instalação")
    add("backup", cmd_backup, "salva uma cópia dos dados").add_argument("destino", nargs="?")
    add("restore", cmd_restore, "restaura um backup").add_argument("arquivo")
    x = add("ajuda", cmd_help, "explica uma ferramenta")
    x.add_argument("ferramenta")
    x.add_argument("--tudo", action="store_true", help="mostra todos os parâmetros documentados")
    x = add("setup", cmd_setup, "configura serviço e integração do usuário")
    x.add_argument("--zsh", action="store_true", help="adiciona a integração ao ~/.zshrc, com cópia de segurança")
    x.add_argument("--sem-servico", action="store_true")
    x = add("uninstall", cmd_uninstall, "remove a integração e o serviço")
    x.add_argument("--apagar-dados", action="store_true")
    x.add_argument("--sim", action="store_true", help="não pede confirmação")
    add("run", cmd_run, "executa registrando a mensagem de erro").add_argument("comando", nargs=argparse.REMAINDER)
    add("serve", cmd_serve, "executa o serviço em primeiro plano")
    return p


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        return (args.fn(args) if args.cmd else cmd_status()) or 0
    except ApiError as exc:
        print(f"{c('[KALYPS]', 'cyan')} {exc}", file=sys.stderr)
        return 3 if isinstance(exc, Offline) else 1
    except (RuntimeError, OSError) as exc:
        print(f"{c('[KALYPS]', 'cyan')} {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
    except BrokenPipeError:
        os.dup2(os.open(os.devnull, os.O_WRONLY), 1)
        return 0
