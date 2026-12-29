"""Critérios de aceitação do MVP com ZSH interativo e serviço reais."""

import os
import signal
import sqlite3
import threading
import time

import pytest
from live import Service, Zsh


@pytest.fixture
def svc(tmp_path):
    s = Service(tmp_path)
    s.start()
    yield s
    s.stop()


@pytest.fixture
def zsh(svc):
    shells = []

    def make(**kw):
        shells.append(Zsh(svc, **kw))
        return shells[-1]

    yield make
    for s in shells:
        s.close()


def test_no_session_records_nothing(svc, zsh):
    z = zsh()
    z.run("echo antes")
    svc.cli("sessao", "iniciar", "A")
    z.run("echo depois")
    assert [e["command"] for e in svc.events(1)] == ["echo depois"]


def test_real_commands(svc, zsh):
    svc.cli("sessao", "iniciar", "A")
    z = zsh()
    z.run("ls -la /etc/hostname")
    z.run("cat /nao/existe")
    assert "SAIDA=1" in z.run("cat /nao/existe2; echo SAIDA=$?")  # código preservado
    z.run("echo abc | grep xyz")
    z.run("printf 'a\\nb\\n' | sort | uniq -c")
    z.run("false | cat")
    z.run("comando_que_nao_existe_x")
    ev = svc.events(7)
    assert [e["exit_code"] for e in ev] == [0, 1, 0, 1, 0, 0, 127]
    assert [e["outcome"] for e in ev] == ["sucesso", "nao_encontrado", "sucesso", "sem_correspondencia", "sucesso", "sucesso", "dependencia"]
    assert ev[4]["tool"] in ("sort", "uniq")


def test_exit_code_visible_to_user_hooks(svc, zsh):
    svc.cli("sessao", "iniciar", "A")
    z = zsh(rc="precmd() { print -r -- \"HOOK=$?\" }")
    assert "HOOK=3" in z.run("(exit 3)")
    z.run("(exit 4)")
    assert "Q=4" in z.run("echo Q=$?")


def test_interrupted_and_multiline(svc, zsh):
    svc.cli("sessao", "iniciar", "A")
    z = zsh()
    z.raw("sleep 30\r")
    time.sleep(0.6)
    z.raw("\x03")
    z.wait("PRONTO>")
    z.run("for i in 1 2; do\recho linha$i\rdone")
    ev = svc.events(2)
    assert ev[0]["outcome"] == "interrompido" and ev[0]["exit_code"] == 130
    assert "\n" in ev[1]["command"] and ev[1]["outcome"] == "sucesso"


def test_fake_secrets_never_reach_disk(svc, zsh):
    svc.cli("sessao", "iniciar", "A")
    z = zsh()
    z.run("export API_TOKEN=segredoFalso111")
    z.run("true mysql -u root -psegredoFalso222")
    z.run("mysql_config_x -psegredo || curl -s -u eu:segredoFalso333 http://127.0.0.1:9/")
    z.run("kalyps run -- sh -c 'echo password=segredoFalso444 >&2; exit 1'")
    z.run(" echo segredoFalso555")
    svc.events(4)
    svc.stop()
    blob = b"".join(p.read_bytes() for d in ("data", "run") for p in (svc.base / d).rglob("*") if p.is_file()) + (svc.base / "log").read_bytes()
    assert b"segredoFalso" not in blob
    svc.start()


def test_run_wrapper_captures_stderr_and_keeps_code(svc, zsh):
    svc.cli("sessao", "iniciar", "A")
    z = zsh()
    out = z.run("kalyps run -- cat /nao/existe; echo COD=$?")
    assert "COD=1" in out and "/nao/existe" in out
    z.run("kalyps run -- cat /etc/shadow")
    ev = svc.events(2)
    assert ev[1]["command"] == "cat /etc/shadow" and ev[1]["outcome"] == "permissao" and ev[1]["output"]
    why = svc.cli("why")
    assert "Permissões" in why.stdout and "permissão" in why.stdout.lower()


def test_multiple_terminals(svc, zsh):
    svc.cli("sessao", "iniciar", "A")
    a, b = zsh(), zsh()
    ts = [threading.Thread(target=lambda z=z, n=n: [z.run(f"echo {n}{i}") for i in range(10)]) for z, n in ((a, "a"), (b, "b"))]
    [t.start() for t in ts]
    [t.join() for t in ts]
    ev = svc.events(20)
    assert len(ev) == 20 and len({e["shell"] for e in ev}) == 2


def test_backend_down_then_back(svc, zsh):
    svc.cli("sessao", "iniciar", "A")
    z = zsh()
    svc.stop(signal.SIGKILL)  # queda abrupta: o sinalizador continua existindo
    t = time.time()
    assert "ok1" in z.run("echo ok1")
    assert time.time() - t < 1
    svc.start()
    z.run("echo ok2")
    assert [e["command"] for e in svc.events(2)] == ["echo ok1", "echo ok2"]


def test_history_survives_restart(svc, zsh):
    svc.cli("sessao", "iniciar", "A")
    zsh().run("uname -r")
    svc.events(1)
    before = svc.api("GET", "/progress")
    svc.stop()
    svc.start()
    assert svc.events(1)[0]["command"] == "uname -r"
    assert svc.api("GET", "/progress")["days"] == before["days"]
    assert svc.api("GET", "/status")["session"]["title"] == "A"


def test_pause_resume_and_delete(svc, zsh):
    svc.cli("sessao", "iniciar", "A")
    z = zsh()
    z.run("echo um")
    svc.events(1)
    svc.cli("pause")
    z.run("echo dois")
    svc.cli("resume")
    z.run("echo tres")
    ev = svc.events(2)
    assert [e["command"] for e in ev] == ["echo um", "echo tres"]
    svc.api("POST", "/events/delete", {"ids": [ev[0]["id"]]})
    assert [e["command"] for e in svc.events(1)] == ["echo tres"]
    assert svc.api("GET", "/search?q=um") == []


def test_database_busy(svc, zsh):
    svc.cli("sessao", "iniciar", "A")
    z = zsh()
    con = sqlite3.connect(svc.base / "data/kalyps.db", isolation_level=None)
    con.execute("BEGIN IMMEDIATE")
    t = time.time()
    z.run("echo travado")
    assert time.time() - t < 1  # o terminal não espera o banco
    time.sleep(1.5)
    con.execute("ROLLBACK")
    con.close()
    assert [e["command"] for e in svc.events(1, 15)] == ["echo travado"]


def test_ignored_dirs_and_private_shell(svc, zsh, tmp_path):
    svc.cli("sessao", "iniciar", "A")
    secret = tmp_path / "home/.gnupg"
    secret.mkdir()
    z = zsh()
    z.run(f"cd {secret}")
    z.run("echo oculto")
    z.run("cd /")
    z.run("echo visivel")
    p = zsh(rc="KALYPS_PRIVATE=1")
    p.run("echo privado")
    cmds = [e["command"] for e in svc.events(3)]
    assert "echo visivel" in cmds and "echo oculto" not in cmds and "echo privado" not in cmds


def test_error_then_correction_updates_radar(svc, zsh):
    svc.cli("sessao", "iniciar", "A")
    z = zsh()
    z.run("sort --opcao-ruim /etc/hostname")
    for cmd in ("sort /etc/hostname", "sort -r /etc/hostname", "uname -r", "id -u", "stat /etc/hostname", "wc -l /etc/hostname"):
        z.run(cmd)
    ev = svc.events(7)
    assert ev[0]["outcome"] == "sintaxe" and ev[0]["resolved_by"] == ev[1]["id"]
    linux = next(x for x in svc.api("GET", "/radar")["skills"] if x["id"] == "linux")
    assert linux["score"] and linux["evidence_count"] >= 5
    detail = svc.api("GET", "/skills/linux")
    assert any("Corrigiu" in e["detail"] for e in detail["evidences"])


def test_ghost_text_own_renderer(svc, zsh):
    z = zsh()
    z.raw("nmap -sV -p")
    z.wait(" 22,80 127.0.0.1")
    z.raw("\t")
    time.sleep(0.2)
    z.raw("\x15true\r")  # Ctrl+U: nada foi executado ao aceitar
    z.wait("PRONTO>")
    z.raw("grep -n 'Fai")
    z.wait("led password' auth.log")
    z.raw("\x1b")
    time.sleep(0.5)
    z.raw("\x15")
    z.run("echo fim")


@pytest.mark.skipif(not os.path.exists("/usr/share/zsh-autosuggestions/zsh-autosuggestions.zsh"), reason="plugin ausente")
def test_ghost_text_with_autosuggestions(svc, zsh):
    z = zsh(rc=". /usr/share/zsh-autosuggestions/zsh-autosuggestions.zsh")
    assert "history kalyps" in z.run("echo $ZSH_AUTOSUGGEST_STRATEGY")
    z.raw("systemctl --fai")
    z.wait("led")
    z.raw("\x15")
    z.run("echo fim")


def test_respects_other_plugin_owning_keys(svc, zsh):
    z = zsh(rc="_TIA_LOADED=1; ajuda() { echo OUTRA }")
    assert "expand-or-complete" in z.run("bindkey '^I'")
    assert "OUTRA" in z.run("ajuda nmap")


def test_zsh_block_install_and_removal(svc):
    rc = svc.base / "home/.zshrc"
    original = "# meu arquivo\nalias x='y'\n"
    rc.write_text(original)
    svc.cli("setup", "--zsh", "--sem-servico")
    svc.cli("setup", "--zsh", "--sem-servico")
    assert rc.read_text().count("kalyps.zsh") == 2 and rc.read_text().count(">>> kalyps") == 1
    svc.cli("uninstall", "--sim")
    assert rc.read_text() == original
    assert (svc.base / "data/kalyps.db").exists()


def test_backup_restore(svc, zsh):
    svc.cli("sessao", "iniciar", "A")
    zsh().run("uname -a")
    svc.events(1)
    path = svc.api("POST", "/backup", {})["path"]
    svc.api("POST", "/data/wipe", {"confirm": "APAGAR", "everything": True})
    assert svc.events(0) == []
    r = svc.cli("restore", path)
    assert r.returncode == 0, r.stderr
    assert svc.events(1)[0]["command"] == "uname -a"


def test_cli_starts_and_stops_service(svc):
    svc.stop()
    assert "Serviço iniciado" in svc.cli("start").stdout
    assert "já está em execução" in svc.cli("start").stdout
    assert "Serviço encerrado" in svc.cli("stop").stdout
    assert "não está em execução" in svc.cli("stop").stdout


def test_loads_silently_when_ajuda_is_an_alias(svc, zsh):
    """O terminal-ai define um alias 'ajuda'; o ZSH o expande já na leitura do arquivo."""
    z = zsh(rc="_TIA_LOADED=1\nfunction ajuda { print -r -- outro-plugin }\nalias ajuda='noglob ajuda'")
    assert "parse error" not in z.out and "defining function" not in z.out
    assert "outro-plugin" in z.run("ajuda")
    assert "fim-ok" in z.run("(( $+functions[_kalyps_ask] )) && print fim-ok")
