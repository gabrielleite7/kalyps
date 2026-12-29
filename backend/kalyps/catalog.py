"""Catálogo estático: competências, ferramentas e conceitos. São referências, não dados do usuário."""

from dataclasses import dataclass, field

# id -> (nome, categoria, nível, pré-requisitos)
SKILLS: dict[str, tuple[str, str, int, tuple[str, ...]]] = {
    "linux": ("Linux", "Fundamentos", 1, ()),
    "redes": ("Redes", "Fundamentos", 1, ()),
    "protocolos": ("Protocolos", "Fundamentos", 1, ("redes",)),
    "python": ("Python", "Programação", 1, ()),
    "bash": ("Bash", "Programação", 1, ("linux",)),
    "web": ("Segurança Web", "Ofensiva", 2, ("protocolos",)),
    "recon": ("Reconhecimento", "Ofensiva", 2, ("redes", "linux")),
    "enum": ("Enumeração", "Ofensiva", 2, ("recon",)),
    "vuln": ("Análise de Vulnerabilidades", "Ofensiva", 2, ("enum",)),
    "pentest": ("Pentest", "Ofensiva", 3, ("vuln", "web", "docs")),
    "ad": ("Active Directory", "Ofensiva", 3, ("enum", "protocolos")),
    "wireless": ("Segurança Wireless", "Ofensiva", 3, ("redes", "protocolos")),
    "blue": ("Blue Team", "Defensiva", 2, ("linux", "redes")),
    "soc": ("SOC e SIEM", "Defensiva", 2, ("blue", "protocolos")),
    "forense": ("Análise Forense", "Defensiva", 3, ("linux", "blue")),
    "engenharia": ("Engenharia de Segurança", "Engenharia", 3, ("linux", "redes", "blue")),
    "devsec": ("Desenvolvimento Seguro", "Engenharia", 2, ("python",)),
    "cloud": ("Cloud Security", "Engenharia", 3, ("engenharia", "devsec")),
    "docs": ("Documentação Técnica", "Transversal", 1, ()),
    "problemas": ("Resolução de Problemas", "Transversal", 1, ()),
}

TRACKS: dict[str, list[str]] = {
    "Linux": ["linux", "bash", "blue", "forense"],
    "Networking": ["redes", "protocolos", "recon", "wireless"],
    "Pentest": ["linux", "redes", "recon", "enum", "vuln", "pentest", "ad"],
    "Web Security": ["protocolos", "web", "vuln", "devsec"],
    "Blue Team": ["linux", "redes", "blue", "soc", "forense"],
    "SOC": ["redes", "protocolos", "blue", "soc", "docs"],
    "Python": ["python", "devsec", "problemas"],
    "Engenharia de Segurança": ["linux", "redes", "blue", "engenharia", "devsec"],
    "Cloud Security": ["redes", "engenharia", "cloud"],
    "DevSecOps": ["bash", "python", "devsec", "cloud"],
}

# Nível-alvo por competência para cada meta profissional.
CAREERS: dict[str, dict[str, int]] = {
    "Analista SOC N1": {"redes": 55, "protocolos": 55, "linux": 50, "blue": 55, "soc": 60, "docs": 50, "problemas": 50},
    "Analista de Segurança Júnior": {"linux": 55, "redes": 55, "protocolos": 50, "vuln": 50, "blue": 50, "web": 40, "docs": 50},
    "Pentester Júnior": {"linux": 60, "redes": 60, "protocolos": 55, "web": 60, "recon": 60, "enum": 60, "vuln": 55, "pentest": 50, "python": 45, "bash": 45, "docs": 55},
    "Desenvolvedor de ferramentas de segurança": {"python": 70, "bash": 55, "linux": 60, "protocolos": 60, "devsec": 65, "docs": 50, "problemas": 60},
    "Engenheiro de Segurança": {"linux": 70, "redes": 70, "blue": 65, "engenharia": 65, "devsec": 60, "cloud": 55, "python": 55, "docs": 60},
}

# ferramentas -> (competências, peso educacional). Navegação trivial tem peso quase nulo.
_TOOLS: list[tuple[str, str, float]] = [
    ("ls cd pwd clear exit echo history which whoami date cal true false", "linux", 0.1),
    ("cat less more head tail cp mv mkdir rmdir touch ln tree wc file stat", "linux", 0.35),
    ("rm chmod chown chgrp umask setfacl getfacl id groups useradd usermod userdel groupadd passwd su sudo visudo", "linux", 0.8),
    ("ps top htop kill pkill pgrep jobs nice renice lsof strace ltrace free df du mount umount lsblk fdisk dmesg uname", "linux", 0.8),
    ("systemctl service crontab at loginctl hostnamectl timedatectl", "linux", 1.0),
    ("apt apt-get apt-cache dpkg snap flatpak man info apropos tar gzip gunzip zip unzip 7z xz rsync", "linux", 0.5),
    ("grep egrep rg sed awk cut sort uniq tr xargs find locate tee diff comm paste jq", "linux bash", 0.9),
    ("bash sh zsh shellcheck test printf read export source", "bash", 0.8),
    ("ip ifconfig route arp ping traceroute tracepath mtr netstat ss nmcli iw ethtool", "redes", 0.8),
    ("tcpdump wireshark tshark ngrep termshark", "redes protocolos", 1.2),
    ("nc ncat netcat socat telnet", "redes protocolos", 1.0),
    ("dig nslookup host resolvectl", "protocolos redes", 0.9),
    ("curl wget http https httpie", "protocolos web", 0.7),
    ("ssh scp sftp ssh-keygen ssh-copy-id ftp", "protocolos linux", 0.7),
    ("openssl gpg certbot testssl testssl.sh sslscan sslyze", "protocolos engenharia", 1.0),
    ("python python3 ipython pip pip3 pipx poetry uv pytest mypy pdb", "python", 0.8),
    ("ruff bandit semgrep gitleaks pip-audit trivy trufflehog safety", "devsec", 1.2),
    ("git gh make", "devsec", 0.5),
    ("burpsuite zaproxy sqlmap nikto wfuzz ffuf gobuster dirb feroxbuster dirsearch wpscan whatweb wafw00f", "web enum", 1.1),
    ("whois theharvester recon-ng amass subfinder dnsrecon dnsenum fierce shodan masscan", "recon", 1.1),
    ("nmap", "recon enum", 1.2),
    ("enum4linux enum4linux-ng smbclient smbmap rpcclient snmpwalk snmpget nbtscan ldapsearch showmount", "enum", 1.1),
    ("searchsploit nuclei nessus openvas gvm-cli lynis vulners", "vuln", 1.1),
    ("msfconsole msfvenom metasploit hydra medusa john hashcat hashid", "pentest", 1.1),
    ("crackmapexec netexec nxc bloodhound bloodhound-python evil-winrm kinit klist kerbrute responder", "ad", 1.2),
    ("impacket-secretsdump impacket-psexec impacket-getuserspns impacket-getnpusers impacket-smbserver", "ad", 1.2),
    ("aircrack-ng airodump-ng airmon-ng aireplay-ng wifite reaver kismet hcxdumptool", "wireless", 1.2),
    ("journalctl last lastb who w ausearch auditctl aureport fail2ban-client", "blue linux", 1.0),
    ("iptables nft ufw firewall-cmd", "blue redes", 1.1),
    ("suricata zeek snort yara clamscan freshclam rkhunter chkrootkit sigma wazuh-control", "soc blue", 1.2),
    ("volatility volatility3 vol vol.py autopsy fls icat foremost scalpel binwalk exiftool strings xxd hexdump sha256sum md5sum", "forense", 1.1),
    ("docker podman docker-compose kubectl helm vagrant", "engenharia cloud", 0.9),
    ("aws az gcloud terraform prowler scoutsuite", "cloud", 1.1),
    ("ansible ansible-playbook", "engenharia", 1.0),
    ("pandoc asciinema markdownlint", "docs", 0.8),
    ("gdb objdump readelf nm radare2 r2 ghidra checksec", "vuln forense", 1.1),
    ("go gofmt cargo rustc gcc clang node npm npx sqlite3 psql mysql", "devsec", 0.5),
    ("vim nvim vi nano code emacs", "linux", 0.1),
]
TOOL_SKILLS: dict[str, tuple[list[str], float]] = {n: (s.split(), w) for names, s, w in _TOOLS for n in names.split()}

SUBCOMMAND_TOOLS = {
    "git", "docker", "podman", "systemctl", "apt", "apt-get", "ip", "kubectl", "openssl", "gh", "npm", "cargo", "go",
    "pip", "pip3", "nmcli", "aws", "az", "gcloud", "terraform", "ufw", "gobuster", "service", "uv", "poetry", "helm",
}


@dataclass
class ToolHelp:
    what: str
    when: str
    syntax: str
    flags: dict[str, str] = field(default_factory=dict)
    examples: list[tuple[str, str]] = field(default_factory=list)
    errors: list[tuple[str, str]] = field(default_factory=list)
    concepts: list[str] = field(default_factory=list)


HELP: dict[str, ToolHelp] = {
    "nmap": ToolHelp(
        "Descobre hosts ativos, portas abertas, serviços e versões em uma rede.",
        "No reconhecimento e na enumeração de alvos do seu laboratório ou com autorização por escrito.",
        "nmap [Scan Type(s)] [Options] {target specification}",
        {"-sn": "descobre hosts sem escanear portas", "-sT": "TCP connect: completa o handshake, não exige root",
         "-sS": "SYN scan: envia SYN e não completa o handshake; exige root", "-sU": "escaneia portas UDP; é lento",
         "-sV": "identifica serviço e versão nas portas abertas", "-sC": "executa os scripts NSE da categoria default",
         "-O": "tenta identificar o sistema operacional; exige root", "-p": "define as portas, ex.: -p 22,80 ou -p-",
         "-Pn": "pula a descoberta de host e trata todos como ativos", "-n": "não resolve DNS",
         "-T4": "modelo de temporização mais rápido, adequado a redes locais", "-oX": "salva em XML (importável no KALYPS)",
         "-oN": "salva em texto", "-v": "mostra mais detalhes", "--open": "lista só portas abertas", "--reason": "explica por que cada porta recebeu aquele estado"},
        [("nmap -sV -p 22,80 127.0.0.1", "identifica versões de SSH e HTTP na própria máquina"),
         ("nmap -sn 192.168.56.0/24", "lista hosts ativos em uma rede host-only de laboratório"),
         ("nmap -sV -oX resultado.xml 127.0.0.1", "gera XML para importar na Topologia")],
        [("requires root privileges", "-sS, -O e -sU precisam de sockets raw; use sudo ou troque por -sT."),
         ("Host seems down", "o host pode bloquear ICMP; repita com -Pn se souber que está ativo.")],
        ["portas", "tcp-handshake", "enumeracao-servicos"]),
    "grep": ToolHelp(
        "Filtra linhas de texto que casam com um padrão.", "Para procurar em logs, configurações e código.",
        "grep [OPTION]... PATTERNS [FILE]...",
        {"-i": "ignora maiúsculas e minúsculas", "-r": "busca recursivamente em diretórios", "-n": "mostra o número da linha",
         "-v": "inverte: mostra linhas que não casam", "-E": "expressões regulares estendidas", "-F": "trata o padrão como texto literal",
         "-o": "mostra só o trecho que casou", "-c": "conta as linhas que casaram", "-l": "lista só os nomes dos arquivos",
         "-A": "mostra N linhas depois", "-B": "mostra N linhas antes", "-C": "mostra N linhas de contexto", "-q": "não imprime; use o código de saída"},
        [("grep -n 'Failed password' auth.log", "localiza falhas de login com número da linha"),
         ("grep -oE '([0-9]{1,3}\\.){3}[0-9]{1,3}' acesso.log", "extrai endereços IPv4")],
        [("código de saída 1", "não é erro: significa que nenhuma linha casou."),
         ("código de saída 2", "erro real: arquivo inexistente, sem permissão ou expressão inválida.")],
        ["regex", "exit-codes"]),
    "ip": ToolHelp(
        "Mostra e configura interfaces, endereços, rotas e vizinhos.", "Para entender a rede da máquina; substitui ifconfig, route e arp.",
        "ip [ OPTIONS ] OBJECT { COMMAND | help }",
        {"-br": "saída resumida", "-4": "somente IPv4", "-6": "somente IPv6", "-j": "saída em JSON", "-s": "mostra estatísticas", "-c": "saída colorida"},
        [("ip -br a", "resumo de interfaces e endereços"), ("ip route", "tabela de rotas e gateway padrão"), ("ip neigh", "tabela ARP/NDP")],
        [("Operation not permitted", "alterar interfaces ou rotas exige privilégio administrativo; consultar não.")],
        ["enderecamento-ip", "roteamento", "arp"]),
    "ss": ToolHelp(
        "Lista sockets de rede e seus estados.", "Para ver o que está escutando ou conectado na máquina.", "ss [options] [ FILTER ]",
        {"-t": "sockets TCP", "-u": "sockets UDP", "-l": "somente os que estão escutando", "-n": "não resolve nomes de serviço", "-p": "mostra o processo dono", "-a": "todos os estados"},
        [("ss -tulpn", "serviços escutando em TCP e UDP com o processo")],
        [("coluna Process vazia", "processos de outros usuários só aparecem com sudo.")], ["portas", "tcp-handshake"]),
    "systemctl": ToolHelp(
        "Controla unidades e serviços do systemd.", "Para consultar, iniciar, parar ou habilitar serviços.", "systemctl [OPTIONS...] COMMAND [UNIT...]",
        {"--user": "atua no gerenciador de serviços do usuário", "--failed": "lista unidades que falharam", "--now": "com enable/disable, também inicia/para", "--type": "filtra por tipo, ex.: --type=service", "--no-pager": "não pagina a saída"},
        [("systemctl status ssh", "estado e últimas linhas de log do serviço"), ("systemctl --failed", "unidades com falha"), ("systemctl list-units --type=service", "serviços carregados")],
        [("código de saída 3 em status", "o serviço está inativo; é uma informação, não falha do comando."), ("Interactive authentication required", "alterar serviços do sistema exige sudo.")],
        ["servicos", "logs"]),
    "journalctl": ToolHelp(
        "Consulta os registros do systemd-journald.", "Para investigar falhas e eventos de segurança.", "journalctl [OPTIONS...] [MATCHES...]",
        {"-u": "filtra por unidade", "-f": "acompanha em tempo real", "-n": "número de linhas", "-p": "prioridade, ex.: -p err", "-b": "somente o boot atual", "-k": "somente mensagens do kernel", "--since": "a partir de uma data ou 'today'", "--until": "até uma data", "-o": "formato de saída, ex.: -o json", "-r": "mais recentes primeiro", "--no-pager": "não pagina a saída"},
        [("journalctl -u ssh --since today", "log do SSH de hoje"), ("journalctl -p err -b", "erros desde a inicialização")],
        [("No journal files were opened due to insufficient permissions", "entre nos grupos systemd-journal ou adm, ou use sudo.")], ["logs", "eventos-autenticacao"]),
    "docker": ToolHelp(
        "Cria e gerencia contêineres isolados.", "Para montar laboratórios descartáveis.", "docker [OPTIONS] COMMAND",
        {"--rm": "remove o contêiner ao sair", "-it": "terminal interativo", "-d": "executa em segundo plano", "-p": "publica porta host:contêiner", "-v": "monta volume", "--network": "define a rede; none isola totalmente", "--name": "nomeia o contêiner"},
        [("docker run --rm -it --network none debian bash", "shell descartável sem rede"), ("docker ps -a", "lista contêineres, inclusive parados")],
        [("permission denied ... docker.sock", "seu usuário não está no grupo docker; entrar nele equivale a root."), ("Cannot connect to the Docker daemon", "o serviço não está em execução.")],
        ["containers", "isolamento"]),
    "python": ToolHelp(
        "Interpretador da linguagem Python.", "Para automatizar tarefas e criar ferramentas.", "python3 [option] ... [-c cmd | -m mod | file | -] [arg] ...",
        {"-m": "executa um módulo, ex.: -m venv", "-c": "executa código da linha de comando", "-i": "entra no modo interativo após executar", "-V": "mostra a versão", "-I": "modo isolado: ignora variáveis e diretório atual", "-u": "saída sem buffer"},
        [("python3 -m venv .venv", "cria ambiente virtual"), ("python3 -m http.server 8000 --bind 127.0.0.1", "servidor HTTP local de teste")],
        [("externally-managed-environment", "o Kali protege o Python do sistema; crie um venv."), ("ModuleNotFoundError", "o pacote não está instalado no ambiente ativo.")], ["python-venv", "sockets"]),
    "wireshark": ToolHelp(
        "Analisador gráfico de protocolos.", "Para estudar capturas e entender o que trafega na rede.", "wireshark [ options ] ... [ <infile> ]",
        {"-r": "abre arquivo de captura", "-i": "interface de captura", "-k": "inicia a captura imediatamente", "-f": "filtro de captura (sintaxe BPF)", "-Y": "filtro de exibição"},
        [("wireshark -r captura.pcapng", "abre uma captura existente"), ("wireshark -r captura.pcapng -Y 'dns'", "exibe só DNS")],
        [("Couldn't run dumpcap", "seu usuário precisa estar no grupo wireshark; evite rodar a interface como root.")], ["captura-pacotes", "modelo-osi", "dns"]),
    "tcpdump": ToolHelp(
        "Captura e mostra pacotes no terminal.", "Para diagnósticos rápidos ou gravação de capturas.", "tcpdump [options] [expression]",
        {"-i": "interface de captura", "-n": "não resolve nomes", "-w": "grava em arquivo pcap", "-r": "lê de arquivo", "-c": "para após N pacotes", "-v": "mais detalhes", "-A": "mostra o conteúdo em ASCII", "-X": "mostra em hexadecimal e ASCII"},
        [("sudo tcpdump -i lo -n -c 20", "vinte pacotes da interface local"), ("tcpdump -n -r captura.pcap 'port 53'", "DNS de uma captura")],
        [("You don't have permission to capture", "capturar exige privilégio; ler arquivo com -r não.")], ["captura-pacotes", "bpf"]),
    "curl": ToolHelp(
        "Transfere dados por URL e inspeciona respostas HTTP.", "Para testar APIs e estudar cabeçalhos.", "curl [options...] <url>",
        {"-I": "busca só os cabeçalhos (HEAD)", "-v": "mostra a negociação completa", "-L": "segue redirecionamentos", "-H": "adiciona cabeçalho", "-X": "define o método", "-d": "envia dados no corpo (POST)", "-o": "salva em arquivo", "-s": "modo silencioso", "-k": "ignora erro de certificado; só em laboratório", "-f": "falha em respostas HTTP de erro"},
        [("curl -I http://127.0.0.1:8000", "cabeçalhos de um servidor local"), ("curl -v https://example.com -o /dev/null", "observa o handshake TLS")],
        [("código 6", "não resolveu o nome (DNS)."), ("código 7", "conexão recusada: porta fechada ou serviço parado."), ("código 60", "certificado não confiável.")], ["http", "tls", "dns"]),
    "dig": ToolHelp(
        "Consulta servidores DNS.", "Para estudar registros e diagnosticar resolução.", "dig [@server] [name] [type] [queryopt...]",
        {"+short": "só a resposta", "+trace": "segue a delegação desde a raiz", "-x": "consulta reversa", "+dnssec": "pede registros DNSSEC", "+noall +answer": "mostra só a seção de resposta"},
        [("dig example.com MX +short", "servidores de e-mail"), ("dig +trace example.com", "caminho completo da resolução")],
        [("status: NXDOMAIN", "o nome não existe."), ("connection timed out", "o servidor DNS não respondeu.")], ["dns"]),
    "chmod": ToolHelp(
        "Altera permissões de arquivos.", "Para aplicar o princípio do menor privilégio.", "chmod [OPTION]... MODE[,MODE]... FILE...",
        {"-R": "aplica recursivamente; cuidado com diretórios", "-v": "mostra cada alteração", "--reference": "copia as permissões de outro arquivo"},
        [("chmod 600 segredo.txt", "leitura e escrita só para o dono"), ("chmod u+x script.sh", "torna executável para o dono")],
        [("Operation not permitted", "só o dono do arquivo ou root altera permissões.")], ["permissoes", "menor-privilegio"]),
    "find": ToolHelp(
        "Procura arquivos por nome, tipo, tamanho, permissão ou data.", "Para auditoria e localização de arquivos.", "find [path...] [expression]",
        {"-name": "por nome, aceita curingas", "-type": "f arquivo, d diretório", "-perm": "por permissão, ex.: -perm -4000", "-mtime": "modificado há N dias", "-size": "por tamanho", "-exec": "executa comando para cada resultado", "-maxdepth": "limita a profundidade"},
        [("find . -type f -perm -o+w", "arquivos graváveis por qualquer usuário"), ("find /usr/bin -perm -4000 -type f", "binários SUID")],
        [("Permission denied", "alguns diretórios exigem privilégio; redirecione com 2>/dev/null se for esperado.")], ["permissoes", "suid"]),
    "ssh": ToolHelp(
        "Acesso remoto criptografado.", "Para administrar máquinas suas ou autorizadas.", "ssh [options] destination [command]",
        {"-p": "porta de destino", "-i": "chave privada", "-L": "túnel local", "-R": "túnel remoto", "-D": "proxy SOCKS", "-v": "depuração", "-N": "não executa comando remoto"},
        [("ssh -v usuario@192.168.56.10", "mostra a negociação"), ("ssh -L 8080:127.0.0.1:80 usuario@192.168.56.10", "acessa um serviço interno do laboratório")],
        [("Permission denied (publickey)", "o servidor não aceitou sua chave."), ("Connection refused", "nenhum serviço na porta."), ("UNPROTECTED PRIVATE KEY FILE", "aplique chmod 600 na chave.")], ["ssh", "criptografia-assimetrica"]),
    "awk": ToolHelp(
        "Processa texto por colunas e padrões.", "Para resumir logs e relatórios.", "awk [ -F fs ] [ -v var=value ] 'prog' [ file ... ]",
        {"-F": "separador de campos", "-v": "define variável", "-f": "lê o programa de um arquivo"},
        [("awk '{print $1}' acesso.log", "primeira coluna"), ("awk '{c[$1]++} END {for (i in c) print c[i], i}' acesso.log", "conta ocorrências por IP")],
        [("syntax error", "confira aspas simples e chaves.")], ["regex", "logs"]),
    "sed": ToolHelp(
        "Edita texto em fluxo.", "Para substituições e extração de linhas.", "sed [OPTION]... {script} [input-file]...",
        {"-i": "altera o arquivo no lugar; use -i.bak para manter cópia", "-n": "não imprime automaticamente", "-E": "regex estendida", "-e": "adiciona um script"},
        [("sed -n '10,20p' arquivo", "linhas 10 a 20"), ("sed 's/antigo/novo/g' arquivo", "substitui sem alterar o arquivo")],
        [("unterminated `s' command", "faltou o delimitador final.")], ["regex"]),
    "git": ToolHelp(
        "Controle de versões.", "Para registrar e compartilhar a evolução dos seus projetos.", "git [options] <command> [<args>]",
        {"-C": "executa em outro diretório", "--version": "mostra a versão"},
        [("git status", "estado do repositório"), ("git diff --staged", "revisa o que será registrado")],
        [("not a git repository", "o diretório não foi iniciado com git init."), ("código 128", "erro fatal do Git; leia a mensagem.")], ["versionamento"]),
    "openssl": ToolHelp(
        "Ferramentas de criptografia e TLS.", "Para inspecionar certificados e estudar TLS.", "openssl command [ options ... ] [ parameters ... ]",
        {"s_client": "cliente TLS de teste", "x509": "lê e gera certificados", "dgst": "calcula resumos", "-noout": "não imprime o certificado codificado", "-dates": "validade", "-subject": "titular", "-issuer": "emissor"},
        [("openssl x509 -in cert.pem -noout -subject -dates", "titular e validade")], [("unable to load certificate", "formato incorreto; verifique PEM ou DER.")], ["tls", "certificados"]),
    "tshark": ToolHelp(
        "Versão de terminal do Wireshark.", "Para filtrar e extrair campos de capturas.", "tshark [options] ...",
        {"-r": "lê arquivo", "-Y": "filtro de exibição", "-T": "formato, ex.: -T fields", "-e": "campo a extrair", "-i": "interface", "-c": "limita pacotes", "-z": "estatísticas"},
        [("tshark -r captura.pcap -Y dns -T fields -e dns.qry.name", "nomes consultados")], [("permission", "capturar exige o grupo wireshark.")], ["captura-pacotes", "dns"]),
}
HELP["python3"] = HELP["python"]


# id -> (título, tipo, competência, resumo, relacionados)
CONCEPTS: dict[str, tuple[str, str, str, str, tuple[str, ...]]] = {
    "permissoes": ("Permissões", "conceito", "linux", "Cada arquivo define leitura (4), escrita (2) e execução (1) para dono, grupo e outros. Em diretórios, x permite atravessar.", ("usuarios-grupos", "umask", "suid")),
    "usuarios-grupos": ("Usuários e grupos", "conceito", "linux", "O kernel decide acesso por UID e GID. O UID 0 (root) ignora a maioria das verificações.", ("menor-privilegio",)),
    "umask": ("umask", "conceito", "linux", "Máscara que remove permissões de arquivos novos: umask 027 gera arquivos 640.", ()),
    "suid": ("SUID e SGID", "conceito", "linux", "Bits que executam o programa com a identidade do dono ou do grupo; são ponto clássico de auditoria.", ("menor-privilegio",)),
    "menor-privilegio": ("Menor privilégio", "conceito", "engenharia", "Conceder apenas o acesso necessário, pelo tempo necessário, reduz o impacto de qualquer falha.", ("defesa-profundidade",)),
    "processos": ("Processos", "conceito", "linux", "Programa em execução, com PID, usuário, pai e descritores abertos. Sinais controlam seu ciclo de vida.", ("servicos",)),
    "servicos": ("Serviços e systemd", "conceito", "linux", "O systemd inicia, supervisiona e registra serviços por meio de unidades.", ("logs", "processos")),
    "exit-codes": ("Códigos de saída", "conceito", "bash", "0 indica sucesso. O significado dos demais depende da ferramenta: grep usa 1 para 'nada encontrado'.", ("pipelines",)),
    "pipelines": ("Pipelines", "conceito", "bash", "Conectam a saída de um comando à entrada do próximo. Sem pipefail, vale o código do último.", ("redirecionamento",)),
    "redirecionamento": ("Redirecionamento", "conceito", "bash", "> grava stdout, 2> grava stderr, 2>&1 une os dois.", ()),
    "quoting": ("Aspas e expansão", "conceito", "bash", "Aspas duplas evitam divisão de palavras, mas expandem variáveis. Aspas simples são literais.", ("injecao-comando",)),
    "regex": ("Expressões regulares", "conceito", "bash", "Linguagem de padrões de texto; base de filtros, detecções e validações.", ("logs",)),
    "path": ("Variável PATH", "conceito", "linux", "Lista de diretórios em que o shell procura executáveis, na ordem.", ("exit-codes",)),
    "modelo-osi": ("Modelo OSI", "conceito", "redes", "Divide a comunicação em sete camadas e ajuda a localizar em qual delas está um problema.", ("tcp-ip",)),
    "tcp-ip": ("TCP/IP", "protocolo", "redes", "Conjunto de protocolos da internet: enlace, internet, transporte e aplicação.", ("tcp-handshake", "enderecamento-ip", "dns", "udp")),
    "enderecamento-ip": ("Endereçamento e CIDR", "conceito", "redes", "O prefixo separa rede e host: /26 deixa 6 bits, ou 62 hosts utilizáveis.", ("roteamento",)),
    "roteamento": ("Roteamento", "conceito", "redes", "O pacote segue a rota de prefixo mais específico; na falta dela, o gateway padrão.", ()),
    "arp": ("ARP", "protocolo", "redes", "Associa IPv4 a MAC no enlace local. Não tem autenticação, o que permite envenenamento.", ("segmentacao",)),
    "portas": ("Portas e serviços", "conceito", "redes", "Identificam a aplicação em um host. Aberta responde, fechada recusa, filtrada não responde.", ("tcp-handshake", "enumeracao-servicos")),
    "segmentacao": ("Segmentação", "conceito", "engenharia", "Separar redes por função limita a movimentação lateral.", ("firewall", "defesa-profundidade")),
    "firewall": ("Firewall", "conceito", "blue", "Permite ou bloqueia tráfego por regras. Prefira negar por padrão.", ("segmentacao",)),
    "tcp-handshake": ("Handshake TCP", "protocolo", "protocolos", "SYN, SYN-ACK, ACK. Porta fechada responde RST.", ("sockets",)),
    "udp": ("UDP", "protocolo", "protocolos", "Sem conexão nem confirmação; usado por DNS, DHCP e voz.", ("dns",)),
    "dns": ("DNS", "protocolo", "protocolos", "Traduz nomes em registros: A, AAAA, MX, TXT, CNAME, NS. Resolução parte da raiz.", ("resolucao-nomes",)),
    "resolucao-nomes": ("Resolução de nomes", "conceito", "protocolos", "O sistema consulta /etc/hosts, cache e resolvedor conforme nsswitch.conf.", ()),
    "http": ("HTTP", "protocolo", "protocolos", "Protocolo de requisição e resposta, sem estado: método, cabeçalhos, corpo e código.", ("cookies", "tls")),
    "tls": ("TLS", "protocolo", "protocolos", "Fornece confidencialidade, integridade e autenticação do servidor por certificado.", ("certificados",)),
    "certificados": ("Certificados X.509", "conceito", "engenharia", "Ligam uma chave pública a uma identidade, assinada por uma autoridade.", ("criptografia-assimetrica",)),
    "criptografia-assimetrica": ("Criptografia assimétrica", "conceito", "engenharia", "Par de chaves: a pública cifra ou verifica, a privada decifra ou assina.", ()),
    "ssh": ("SSH", "protocolo", "protocolos", "Acesso remoto cifrado com autenticação por chave; desabilite root e senha.", ("criptografia-assimetrica", "menor-privilegio")),
    "captura-pacotes": ("Captura de pacotes", "conceito", "redes", "Filtro de captura decide o que gravar; filtro de exibição decide o que mostrar.", ("bpf", "tcp-ip")),
    "bpf": ("Filtros BPF", "conceito", "redes", "Sintaxe de filtro do tcpdump: 'tcp port 443 and host 10.0.0.5'.", ()),
    "python-venv": ("Ambientes virtuais", "conceito", "python", "Isolam dependências por projeto e protegem o Python do sistema.", ("cadeia-suprimentos",)),
    "sockets": ("Sockets", "conceito", "python", "Interface de programação para comunicação em rede: criar, conectar, enviar, receber.", ("tcp-ip",)),
    "excecoes": ("Exceções", "conceito", "python", "Tratam falhas esperadas. Capture o tipo específico; except vazio esconde defeitos.", ()),
    "tipos-python": ("Estruturas de dados", "conceito", "python", "Listas, dicionários, conjuntos e tuplas. Conjuntos e dicionários têm busca média constante.", ()),
    "sqli": ("SQL Injection", "conceito", "web", "Entrada concatenada em SQL altera a consulta. Corrija com consultas parametrizadas.", ("validacao-entrada", "sigma")),
    "xss": ("Cross-Site Scripting", "conceito", "web", "Entrada refletida sem codificação vira script no navegador da vítima. Codifique conforme o contexto.", ("csp", "cookies")),
    "csrf": ("CSRF", "conceito", "web", "Faz o navegador autenticado enviar requisição indesejada. Use token e SameSite.", ("cookies",)),
    "idor": ("Controle de acesso quebrado", "conceito", "web", "Trocar um identificador e acessar dado alheio. A autorização deve ser verificada no servidor.", ("menor-privilegio",)),
    "csp": ("Content Security Policy", "conceito", "web", "Cabeçalho que restringe de onde o navegador carrega e executa recursos.", ()),
    "cookies": ("Cookies e sessões", "conceito", "web", "HttpOnly impede leitura por script, Secure exige HTTPS, SameSite limita envio entre sites.", ()),
    "injecao-comando": ("Injeção de comandos", "conceito", "devsec", "Entrada passada ao shell é executada. Use lista de argumentos, sem shell.", ("validacao-entrada",)),
    "validacao-entrada": ("Validação de entrada", "conceito", "devsec", "Aceite somente o formato esperado e trate o resto como erro.", ()),
    "gestao-segredos": ("Gestão de segredos", "conceito", "devsec", "Segredos ficam em cofre ou keyring, nunca no código nem no Git.", ("versionamento",)),
    "versionamento": ("Controle de versões", "conceito", "devsec", "Histórico auditável do código. Um segredo registrado continua no histórico mesmo após apagado.", ()),
    "cadeia-suprimentos": ("Cadeia de suprimentos", "conceito", "devsec", "Dependências são código de terceiros: fixe versões e audite vulnerabilidades.", ("cve",)),
    "osint": ("Reconhecimento passivo", "conceito", "recon", "Coleta em fontes públicas sem tocar no alvo.", ("escopo", "dns")),
    "recon-ativo": ("Reconhecimento ativo", "conceito", "recon", "Interage com o alvo e gera registros; exige autorização.", ("portas", "escopo")),
    "enumeracao-servicos": ("Enumeração de serviços", "conceito", "enum", "Identifica versão, recursos e usuários de cada serviço exposto.", ("cve", "smb")),
    "smb": ("SMB", "protocolo", "enum", "Compartilhamento de arquivos do Windows; sessões nulas e permissões frouxas expõem dados.", ("kerberos",)),
    "cve": ("CVE e CWE", "conceito", "vuln", "CVE identifica uma vulnerabilidade específica; CWE classifica o tipo de fraqueza.", ("cvss",)),
    "cvss": ("CVSS, EPSS e KEV", "conceito", "vuln", "CVSS mede severidade, EPSS estima chance de exploração, KEV lista exploração confirmada.", ("gestao-risco",)),
    "falso-positivo": ("Falso positivo", "conceito", "vuln", "Resultado de scanner sem falha real. Todo achado precisa de validação manual.", ()),
    "escopo": ("Escopo e autorização", "conceito", "pentest", "Sem autorização por escrito e escopo definido, o teste é crime e não avaliação.", ("metodologia",)),
    "metodologia": ("Metodologia de pentest", "conceito", "pentest", "Preparação, reconhecimento, enumeração, análise, exploração controlada, relatório.", ("relatorio", "recon-ativo")),
    "kerberos": ("Kerberos", "protocolo", "ad", "Autenticação por tickets: o KDC emite TGT e depois tickets de serviço.", ("dominio-ad",)),
    "dominio-ad": ("Domínio e floresta", "conceito", "ad", "Domínio agrupa objetos; a floresta é a fronteira de segurança.", ("menor-privilegio",)),
    "wpa": ("WPA2 e WPA3", "protocolo", "wireless", "WPA2-PSK permite ataque offline ao handshake; WPA3 usa SAE e evita isso.", ("criptografia-assimetrica",)),
    "logs": ("Logs", "conceito", "blue", "Registro de eventos com data e origem. Centralize e proteja contra alteração.", ("correlacao", "eventos-autenticacao")),
    "eventos-autenticacao": ("Eventos de autenticação", "conceito", "blue", "Muitas falhas seguidas de um sucesso na mesma origem merecem investigação.", ("mitre",)),
    "defesa-profundidade": ("Defesa em profundidade", "conceito", "engenharia", "Camadas independentes de proteção: a falha de uma não compromete o todo.", ("firewall",)),
    "correlacao": ("Correlação de eventos", "conceito", "soc", "Relacionar registros de fontes diferentes revela o que um evento isolado não mostra.", ("sigma",)),
    "sigma": ("Regras Sigma", "conceito", "soc", "Formato aberto de detecção, convertido para a linguagem de cada SIEM.", ("mitre",)),
    "mitre": ("MITRE ATT&CK", "conceito", "soc", "Base de táticas (objetivo) e técnicas (como) observadas em ataques reais.", ()),
    "triagem": ("Triagem de alertas", "conceito", "soc", "Validar, contextualizar, priorizar e escalar. Registre o motivo da decisão.", ("falso-positivo", "cadeia-custodia")),
    "cadeia-custodia": ("Cadeia de custódia", "conceito", "forense", "Documenta quem coletou, quando e como. O hash prova que a evidência não mudou.", ("volatilidade",)),
    "volatilidade": ("Ordem de volatilidade", "conceito", "forense", "Colete primeiro o que some primeiro: memória, conexões, processos, disco.", ("processos",)),
    "containers": ("Contêineres", "conceito", "cloud", "Isolam processos com namespaces e cgroups, compartilhando o kernel do host.", ("isolamento",)),
    "isolamento": ("Isolamento", "conceito", "engenharia", "Limita o que um processo enxerga e altera. Base de laboratórios seguros.", ("menor-privilegio",)),
    "responsabilidade-compartilhada": ("Responsabilidade compartilhada", "conceito", "cloud", "O provedor protege a infraestrutura; dados, identidades e configuração são do cliente.", ("iam",)),
    "iam": ("Identidade na nuvem", "conceito", "cloud", "Papéis temporários com menor privilégio são melhores que chaves permanentes.", ("menor-privilegio",)),
    "gestao-risco": ("Gestão de risco", "conceito", "engenharia", "Risco combina probabilidade e impacto; pode ser tratado, aceito, transferido ou evitado.", ()),
    "relatorio": ("Relatório técnico", "conceito", "docs", "Resumo para gestão, evidências reproduzíveis e recomendação acionável para cada achado.", ("cvss",)),
    "depuracao": ("Método de depuração", "conceito", "problemas", "Reproduza, isole, formule hipótese, teste uma variável por vez e registre.", ("exit-codes", "logs")),
}
