import math
import time
from pathlib import Path

import pytest

import lab_solutions
from kalyps import challenges as ch
from kalyps import db, learning, review, settings
from kalyps.classify import classify, confirmed, parse, responsible
from kalyps.db import Card, Event, Evidence, ScoreHistory, StudySession
from kalyps.scoring import add_evidence, compute, radar, refresh

W = settings.DEFAULTS["weights"]


def ev(ind, key, value=1.0, weight=1.0, ts=None):
    return Evidence(skill="linux", indicator=ind, key=key, value=value, weight=weight, ts=ts or time.time(), source="t", source_id=1, detail="")


def test_unrated_without_evidence():
    r = compute([], W)
    assert r["score"] is None and r["missing"] == 5
    assert compute([ev("pratica", f"k{i}") for i in range(4)], W)["score"] is None


def test_repetition_does_not_raise_score():
    base = [ev("pratica", f"k{i}") for i in range(6)]
    assert compute(base, W)["score"] == compute(base + [ev("pratica", "k0") for _ in range(500)], W)["score"]


def test_practice_alone_is_capped_by_weight():
    r = compute([ev("pratica", f"k{i}") for i in range(1000)], W)
    assert r["score"] <= 30 and r["upper"] > 90


def test_score_is_monotonic_and_bounded():
    rows = [ev(i, f"{i}{n}", weight=3) for i in ("pratica", "independencia", "conceito", "validado", "correcao", "retencao") for n in range(40)]
    rows += [ev("pratica", "k", ts=time.time() - d * 86400) for d in range(14)]
    assert 90 < compute(rows, W)["score"] <= 100


def test_wrong_answers_lower_concept_only():
    good = [ev("conceito", f"q{i}") for i in range(6)]
    bad = [ev("conceito", f"q{i}", 0.0) for i in range(6)]
    base = [ev("pratica", f"k{i}") for i in range(5)]
    assert compute(base + good, W)["score"] > compute(base + bad, W)["score"]


def test_history_only_on_change():
    with db.session() as s:
        for i in range(6):
            add_evidence(s, "linux", "pratica", 1, f"k{i}", "comando", i, "x")
        assert refresh(s, {"linux"}, "a")
        assert not refresh(s, {"linux"}, "b")
        assert s.query(ScoreHistory).count() == 1


@pytest.mark.parametrize(("command", "code", "want"), [
    ("grep x f", 1, "sem_correspondencia"), ("grep x f", 2, "sintaxe"), ("diff a b", 1, "sem_correspondencia"), ("curl http://x", 6, "conectividade"),
    ("sleep 9", 130, "interrompido"), ("./x", 126, "permissao"), ("nmpa h", 127, "sintaxe"), ("zzqqx", 127, "dependencia"), ("make", 2, "indefinido"),
    ("python3 a.py", 137, "ambiente"), ("systemctl status x", 3, "sem_correspondencia"),
])
def test_classification(command, code, want):
    assert classify(parse(command)[0], code)[0] == want


def test_pipeline_responsibility():
    segs = parse("cat x | grep y | sort")
    assert responsible(segs, 1, [0, 1, 0]).tool == "grep"
    assert [x.tool for x in confirmed(segs, 0, [1, 0, 0])] == ["grep", "sort"]
    assert [x.tool for x in confirmed(parse("a; b"), 0, [0])] == ["b"]
    assert confirmed(parse("a || b"), 0, [0]) == []


def test_fsrs_properties():
    s, d = review.next_state(None, None, 0, review.GOOD)
    assert s == pytest.approx(3.7145)
    assert review.retrievability(s, s) == pytest.approx(0.9)
    assert review.interval(s) == pytest.approx(s)
    s2, _ = review.next_state(s, d, s, review.GOOD)
    s3, d3 = review.next_state(s, d, s, review.AGAIN)
    easy, _ = review.next_state(s, d, s, review.EASY)
    assert easy > s2 > s > s3 and d3 > d and math.isfinite(s3)


def test_retention_needs_real_interval():
    with db.session() as s:
        review.answer(s, "lin1", 0)
        review.answer(s, "lin1", 0)
        assert s.query(Evidence).filter_by(indicator="retencao").count() == 0
        s.get(Card, "lin1").last_review -= 3 * 86400
        review.answer(s, "lin1", 0)
        assert s.query(Evidence).filter_by(indicator="retencao").count() == 1
        assert review.answer(s, "lin2", 2)["correct"] is False


# solução de referência de cada desafio, executada dentro do próprio isolamento
SOLUTIONS = {
    "permissoes": "chmod 600 chave.txt; chmod 644 publico.txt; chmod 750 backup.sh",
    "arquivos": "find dados -type f -name '*.log' -size +2000c -printf '%f\\n' > resposta.txt",
    "regex": "grep -oE '\\bINC-[0-9]{4}-[0-9]{4}\\b' chamados.txt | sort -u > resposta.txt",
    "logs": "grep 'Failed password' auth.log | grep -oE '([0-9]+\\.){3}[0-9]+' | sort | uniq -c | sort -rn | head -1 | awk '{print $2}' > resposta.txt",
    "cidr": "python3 -c \"import ipaddress as i;h=i.ip_interface(open('enunciado.txt').readline().split()[1]).network;print(h[0],h[-1],h.num_addresses-2)\" > resposta.txt",
    "dns": "awk '/^servidor7/{print $5}' zona.txt > resposta.txt",
    "http": "for a in HttpOnly Secure SameSite; do grep -q \"$a\" resposta_http.txt || echo $a; done > resposta.txt",
    "python": "printf 'import sys\\nfrom collections import Counter\\nc=Counter(l.split(\";\")[0] for l in sys.stdin.read().splitlines() if l.count(\";\")==1)\\nfor u,n in sorted(c.items(),key=lambda x:(-x[1],x[0])): print(u,n)\\n' > contador.py",
    "bash": "printf 'if [ -f \"$1\" ]; then echo arquivo; elif [ -d \"$1\" ]; then echo diretorio; else echo inexistente; exit 1; fi\\n' > verifica.sh",
    "sshd": "printf 'PermitRootLogin no\\nPasswordAuthentication no\\nPermitEmptyPasswords no\\nPubkeyAuthentication yes\\nX11Forwarding no\\nMaxAuthTries 3\\n' > sshd_config",
    "monitor": "awk '$4 ~ /^\\/tmp/{print $2}' processos.txt > resposta.txt",
    "incidente": "awk '/Accepted password/{print $6, $8}' linha_do_tempo.log > resposta.txt",
    "revisao": "grep -nE '\\{nome\\}|shell=True' app.py | cut -d: -f1 > resposta.txt",
}


SOLUTIONS |= lab_solutions.SOLUTIONS


@pytest.mark.parametrize("cid", list(ch.CHALLENGES))
def test_challenge_solvable_and_not_trivial(cid):
    import subprocess

    with db.session() as s:
        at = ch.start(s, cid)
        assert not ch.check(s, at.id)["ok"]
        r = subprocess.run(ch.sandbox(ch.lab_dir(at.id), ["bash", "-c", SOLUTIONS[cid]]), capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        out = ch.check(s, at.id)
        assert out["ok"], out["message"]
        assert "expected" not in out["attempt"] and not ch.lab_dir(at.id).exists()


def test_challenge_trail_covers_everything():
    from kalyps.catalog import SKILLS

    assert set(SOLUTIONS) == set(ch.CHALLENGES)
    by_cat = {c: [x.level for x in ch.CHALLENGES.values() if x.category == c] for c in ch.CATEGORIES}
    assert all(v and v[0] < 2 and v == sorted(v) and v[-1] >= 2 for v in by_cat.values())
    assert {s for x in ch.CHALLENGES.values() for s in x.skills} == set(SKILLS)


def test_lab_reads_stay_inside(tmp_path):
    from kalyps.labkit import lab_file

    lab, out = tmp_path / "lab", tmp_path / "fora"
    lab.mkdir()
    out.mkdir()
    (out / "s.txt").write_text("segredo")
    (lab / "pasta").symlink_to(out)
    assert lab_file(lab, "pasta/s.txt") == "" == lab_file(lab, "../fora/s.txt")


@pytest.mark.parametrize(("cid", "wrong"), [
    ("deteccao", "echo powershell > regra.txt"), ("deteccao", "echo '-enc' > regra.txt"),
    ("travessia", "sed -i 's/    return (BASE/    if \"..\" in nome: sys.exit(1)\\n    return (BASE/' servidor.py"),
    ("dependencias", "paste -d' ' <(sort dependencias.txt | tr -s '=' ' ') <(cut -d' ' -f2 corrigido_em.txt) | awk '($2\"\")<($3\"\"){print $1}' > resposta.txt"),
    ("menorpriv", "true"), ("bucket", "echo '{\"Statement\": []}' > politica.json"), ("bucket", "echo '[1]' > politica.json"), ("rodizio", "echo 'cp app.log app.log.1' > rotaciona.sh"),
])
def test_challenge_rejects_common_mistakes(cid, wrong):
    import subprocess

    with db.session() as s:
        at = ch.start(s, cid)
        subprocess.run(ch.sandbox(ch.lab_dir(at.id), ["bash", "-c", wrong]), capture_output=True, check=True)
        assert not ch.check(s, at.id)["ok"]


def test_sandbox_isolation(tmp_path):
    import subprocess

    script = f"exec 2>&1; ls {Path.home()}; touch /usr/x 2>&1; cat < /dev/tcp/1.1.1.1/53 2>&1; ls /sys/class/net 2>&1"
    out = subprocess.run(ch.sandbox(tmp_path, ["bash", "-c", script]), capture_output=True, text=True).stdout
    assert "Read-only" in out and "unreachable" in out.lower() and "Documents" not in out


def test_hints_reduce_independence_and_symlink_answer_rejected():
    with db.session() as s:
        at = ch.start(s, "monitor")
        d = ch.lab_dir(at.id)
        (d / "resposta.txt").symlink_to("/etc/hostname")
        assert "Grave" in ch.check(s, at.id)["message"]
        (d / "resposta.txt").unlink()
        ch.hint(s, at.id)
        (d / "resposta.txt").write_text(at.expected["answer"])
        ch.check(s, at.id)
        assert s.query(Evidence).filter_by(indicator="independencia", skill="soc").one().value == pytest.approx(2 / 3)


def test_recommendations_cite_data():
    with db.session() as s:
        assert learning.recommendations(s)[0]["kind"] == "inicio"
        ses = StudySession(title="a", context="estudo", started_at=time.time())
        s.add(ses)
        s.flush()
        for i in range(3):
            s.add(Event(session_id=ses.id, shell="a", ts=time.time() + i, duration_ms=1, exit_code=1, tool="chmod", shape="chmod", command="chmod x", cwd="~", skills=["linux"], outcome="permissao", confidence=1))
        s.flush()
        top = learning.recommendations(s)[0]
        assert top["kind"] == "erro" and "chmod" in top["why"]


def test_tree_path_respects_prerequisites_and_graph_links():
    with db.session() as s:
        settings.put(s, "career", "Pentester Júnior")
        path = [x["id"] for x in learning.tree(s)["path"]]
        assert path.index("redes") < path.index("recon") < path.index("enum") < path.index("vuln")
        g = learning.graph(s)
        ids = {n["id"] for n in g["nodes"]}
        assert all(x["source"] in ids and x["target"] in ids for x in g["links"])


def test_mentor_offline_modes():
    with db.session() as s:
        assert "Permissões" in learning.mentor(s, "como funcionam as permissões?", "professor")["text"]
        assert "hipótese" in learning.mentor(s, "o que é dns", "mentor")["text"]
        assert learning.mentor(s, "regex", "examinador")["quiz"]
        assert "Nenhum evento" in learning.mentor(s, "", "silencioso")["text"]
        assert len(radar(s)) == 20


@pytest.mark.parametrize("failed,later,fixed", [
    ("git status", "git --version", False), ("ls /root", "ls -Z", False), ("nmap --versao", "nmap --version", True),
    ("chmod 644 nota.txt", "chmod 600 nota.txt", True), ("tar -xvf pacote.tgz", "tar -czf outro.tgz pasta", False), ("gti status", "git status", True),
])
def test_only_a_retry_counts_as_correction(failed, later, fixed):
    from kalyps.observer import _retry

    tool = later.split()[0]
    assert _retry(Event(command=failed, tool=failed.split()[0]), Event(command=later, tool=tool), tool) is fixed
