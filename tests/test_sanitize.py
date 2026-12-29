import pytest

from kalyps.sanitize import MASK, redact_command, redact_output

# (comando, segredo fictício que não pode sobreviver)
SECRETS = [
    ("mysql -u root -pS3cret db", "S3cret"), ("curl -u admin:hunter2 http://x", "hunter2"),
    ("curl -H 'Authorization: Bearer abc.def.ghi12' x", "abc.def"), ("curl -H 'Cookie: sid=zz9' x", "zz9"),
    ("curl -H 'X-Api-Key: k123' x", "k123"), ("curl -uadmin:hunter2 http://x", "hunter2"),
    ("export API_KEY=abcd9", "abcd9"), ("MYSQL_PWD=abc9 mysql", "abc9"), ("echo hunter2 | sudo -S ls", "hunter2"),
    ("echo 'a b c9' | docker login --password-stdin", "c9"), ("sshpass -p 'x y9' ssh a@b", "y9"),
    ("git clone https://u:tok9@github.com/a", "tok9"), ("hydra -l admin -p pass1 ssh://h", "pass1"),
    ("docker login -u me -p s3cr", "s3cr"), ("psql postgres://u:p4ss@h/db", "p4ss"),
    ("openssl rsa -passin pass:abc9", "abc9"), ("impacket-psexec dom/user:Pa55@10.0.0.1", "Pa55"),
    ('login --password="a b9" --user x', "b9"), ("""python3 -c 'token="zzz9"'""", "zzz9"),
    ("nxc smb h -u a -H aad3b435b51404eeaad3b435b51404ee:31d6cfe0d16ae931b73c59d7e0c089c0", "31d6cfe0"),
    ("xfreerdp /u:a /p:Segredo9 /v:h", "Segredo9"), ("nmcli dev wifi connect Casa password Senha99", "Senha99"),
    ("echo ghp_abcdefghijklmnopqrstuvwxyz0123456789", "ghp_"), ("cat <<< segredo99", "segredo99"),
    ("aws configure set aws_secret_access_key wJalr99", "wJalr99"), ("tool --senha abc99", "abc99"),
    ("evil-winrm -i h -u a -p 'P@ss 9'", "P@ss"), ("export NVIDIA=nvapi-abcdefghijklmnopqrstuv", "nvapi-abc"),
    ("curl 'http://x/?token=abc99&b=1'", "abc99"), ("printf '%s' s3nha99 | gpg --batch --passphrase-fd 0 -c f", "s3nha99"),
]


@pytest.mark.parametrize(("command", "secret"), SECRETS)
def test_secret_removed(command, secret):
    out = redact_command(command)
    assert secret not in out
    assert MASK in out


@pytest.mark.parametrize("command", [
    "nmap -p 22 h", "ssh -p 2222 h", "cat passwd", "ls /etc/passwd", "grep password file.txt", "docker run -p 80:80 nginx",
    "mkdir -p a/b", "cd $PWD", "git commit -m 'corrige login'", "sha256sum a.txt", "tar -xzf a.tgz",
])
def test_harmless_untouched(command):
    assert redact_command(command) == command


def test_private_key_and_ansi_in_output():
    text = "\x1b[31mok\x1b[0m\n-----BEGIN OPENSSH PRIVATE KEY-----\nAAAA\n-----END OPENSSH PRIVATE KEY-----\nfim"
    out = redact_output(text)
    assert "AAAA" not in out and "\x1b" not in out and out.endswith("fim")


def test_truncated_private_key():
    assert "BBBB" not in redact_output("-----BEGIN RSA PRIVATE KEY-----\nBBBB")
