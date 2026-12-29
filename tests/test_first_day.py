"""Casos encontrados ao simular o primeiro dia de um aluno iniciante."""

import subprocess
import sys

import pytest
from fastapi.testclient import TestClient

from kalyps import db, learning, paths, records, sessions
from kalyps.classify import classify, parse
from kalyps.diagnose import diagnose_text
from kalyps.observer import process
from kalyps.scoring import radar


@pytest.mark.parametrize(("command", "code", "want"), [
    ("cat nota.txt", 1, "nao_encontrado"), ("cat fechado.txt", 1, "permissao"), ("mkdir aula", 1, "ja_existe"), ("mkdir x/y", 1, "nao_encontrado"),
    ("chmod 999 notas.txt", 1, "sintaxe"), ("chmod +y notas.txt", 1, "sintaxe"), ("chmod 600 sumiu.txt", 1, "nao_encontrado"), ("touch /proc/x", 1, "permissao"),
    ("git status", 128, "nao_encontrado"), ("apt install x", 100, "permissao"), ("sudo apt install x", 100, "indefinido"), ("cat 'a*'", 1, "nao_encontrado"),
    ("cp sumiu.txt b", 1, "nao_encontrado"), ("ls sumiu", 2, "nao_encontrado"),
])
def test_beginner_errors_get_the_real_cause(tmp_path, command, code, want):
    (tmp_path / "aula").mkdir()
    (tmp_path / "notas.txt").touch()
    (tmp_path / "fechado.txt").touch(mode=0o000)
    assert classify(parse(command)[0], code, cwd=str(tmp_path))[0] == want


@pytest.mark.parametrize("mode", ["600", "0755", "u+x", "a-w", "u=rw,go=r", "g=u", "+x"])
def test_valid_modes_are_not_syntax_errors(tmp_path, mode):
    (tmp_path / "f").touch()
    assert classify(parse(f"chmod {mode} f")[0], 1, cwd=str(tmp_path))[0] != "sintaxe"


@pytest.mark.parametrize(("question", "want"), [
    ("o que é permissão no Linux?", "permissoes"), ("o que é permissão de arquivo?", "permissoes"), ("como funcionam as permissões?", "permissoes"),
    ("o que é uma porta TCP?", "portas"), ("o que é dns", "dns"), ("handshake tcp", "tcp-handshake"), ("para que serve o chmod?", "permissoes"), ("o que é um processo", "processos"),
])
def test_mentor_understands_simple_questions(question, want):
    assert learning._find_concepts(question)[0] == want


def test_mentor_admits_what_it_does_not_know():
    with db.session() as s:
        assert "Não encontrei" in learning.mentor(s, "como faço um bolo de cenoura", "professor")["text"]
        assert "nenhum" not in learning.mentor(s, "umask", "mentor")["text"]


def test_mentor_talks_about_the_last_error(tmp_path):
    (tmp_path / "f").touch()
    with db.session() as s:
        sessions.start(s, "aula", "estudo")
    process("a", 1e9, 1, 1, [1], str(tmp_path), "chmod 999 f")
    with db.session() as s:
        text = learning.mentor(s, "não entendi o erro do chmod", "professor")["text"]
        assert "chmod 999 f" in text and "modo de permissão inválido" in text and "Conceito: Permissões" in text
        assert "chmod 999 f" in learning.mentor(s, "não entendi o erro do chmod", "mentor")["text"]


def test_pasted_typo_points_to_the_missing_command():
    for text in ("bash: nmpa: command not found", "zsh: command not found: nmpa"):
        d = diagnose_text(text)
        assert d.tool == "nmpa" and "bash" not in " ".join(d.fixes)


def test_modules_keep_course_order_and_search_is_readable():
    with db.session() as s:
        rows = [records.create(s, "modulo", t, {}) for t in ("Linux", "Redes", "Python")]
        records.update(s, rows[0].id, None, {"progress": 50})
        assert [r.title for r in records.listing(s, "modulo")] == ["Linux", "Redes", "Python"]
        records.create(s, "nota", "Permissões", {"body": "chmod 600 deixa só o dono ler"})
        s.flush()
        assert records.search(s, "chmod")[0]["text"].startswith("chmod 600 deixa")


def test_first_recommendations_are_for_beginners():
    with db.session() as s:
        sessions.start(s, "aula", "estudo")
    for i, c in enumerate(("git init", "git status", "npm init", "go version")):
        process("a", 1e9 + i, 1, 0, [0], "/tmp", c)
    with db.session() as s:
        assert "devsec" in {x["id"] for x in radar(s) if x["evidence_count"]}
        assert not any("Olho no código" in r["title"] for r in learning.recommendations(s, limit=20))


def test_cli_speaks_portuguese():
    def run(*a):
        return subprocess.run([sys.executable, "-m", "kalyps", *a], capture_output=True, text=True, env={"PYTHONPATH": str(paths.Path(__file__).parent.parent / "backend"), "PATH": "/usr/bin", "NO_COLOR": "1"})

    assert "Você quis dizer 'kalyps radar'?" in run("radr").stderr
    assert "usage" not in run("--help").stdout and "uso:" in run("--help").stdout


def test_help_covers_first_commands():
    from kalyps.api.app import create_app

    with TestClient(create_app(), base_url=f"http://127.0.0.1:{paths.port()}", headers={"Authorization": f"Bearer {paths.token()}"}) as client:
        for tool in ("ls", "cd", "cat", "mkdir", "cp", "mv", "rm", "sudo", "ping"):
            assert client.get(f"/api/help/{tool}").json()["what_lang"] == "pt"
