"""Instala e remove o KALYPS em uma pasta pessoal descartável, sem tocar no usuário real."""

import os
import subprocess

import pytest
from live import ROOT, free_port


@pytest.mark.skipif(not (ROOT / "apps/dashboard/dist/index.html").exists(), reason="dashboard não compilado")
@pytest.mark.skipif(os.path.exists("/usr/bin/kalyps"), reason="o modo por usuário não convive com o pacote do sistema")
def test_user_install_is_reversible(tmp_path):
    run = tmp_path / "run"
    run.mkdir(mode=0o700)
    rc = tmp_path / ".zshrc"
    rc.write_text('alias ll="ls -la"\nPS1="ok> "\n')
    before = rc.read_bytes()
    env = {k: v for k, v in os.environ.items() if not k.startswith(("KALYPS", "XDG_", "DBUS", "ZDOTDIR"))}
    env |= {"HOME": str(tmp_path), "XDG_RUNTIME_DIR": str(run), "KALYPS_PORT": str(free_port()), "PATH": f"{tmp_path}/.local/bin:{os.environ['PATH']}"}

    def sh(*args):
        r = subprocess.run(args, cwd=ROOT, env=env, capture_output=True, text=True, timeout=120)
        assert r.returncode == 0, r.stdout + r.stderr
        return r.stdout

    try:
        for _ in range(2):  # instalar de novo por cima não duplica nada
            sh("./install.sh", "--user", "--sim")
        assert rc.read_text().count(">>> kalyps >>>") == 1 and rc.read_text().startswith(before.decode())
        assert "sem sessão" in sh("kalyps", "status")
        assert "kalyps dashboard" in (tmp_path / ".local/share/applications/kalyps.desktop").read_text()
    finally:
        sh("./install.sh", "--uninstall", "--sim")
    assert rc.read_bytes() == before
    assert not (tmp_path / ".local/bin/kalyps").exists() and not (tmp_path / ".local/share/kalyps/app").exists()
    assert (tmp_path / ".local/share/kalyps/kalyps.db").exists()  # os dados ficam
