# KALYPS

Aplicativo para Kali Linux que acompanha seus estudos de cibersegurança a partir do que você realmente pratica no terminal. Ele calcula um radar de 20 competências com base em evidências, explica erros, propõe 70 desafios isolados, do zero ao avançado, e organiza pentests, laboratórios e revisões. Tudo em português e com os dados no seu computador.

![Radar e recomendações](docs/dashboard.png)

*Tela com dados gerados em um ambiente de demonstração.*

## Instalar

Baixe o `.deb` em [Releases](https://github.com/gabrielleite7/kalyps/releases/latest) e, na pasta do download:

```bash
sudo apt install ./kalyps_*_amd64.deb
```

```bash
kalyps setup --zsh
```

O segundo comando registra o serviço do seu usuário e integra o ZSH, guardando uma cópia do `~/.zshrc`. Testado no Kali Linux; exige Python 3.12 ou mais novo.

A partir do código, com o pacote já compilado na pasta `build/` (veja a compilação adiante):

```bash
./install.sh
```

O instalador usa o `apt` (pede sua senha), registra o serviço do seu usuário e pergunta antes de tocar no `~/.zshrc`. Depois, abra **KALYPS** pelo menu de aplicativos.

Sem acesso root, só para o seu usuário:

```bash
./install.sh --user
```

Nesse modo o painel abre em uma janela do navegador, a menos que o WebKitGTK 4.1 já esteja instalado.

Para remover, preservando seus dados:

```bash
./install.sh --uninstall
```

## Primeiros passos

O KALYPS **não registra nada** até você iniciar uma sessão.

```bash
kalyps sessao iniciar "Permissões no Linux"
```

Use o ZSH normalmente. O radar se atualiza a cada comando. Para explicar o último erro:

```bash
kalyps why
```

Para registrar também a mensagem de erro de um comando:

```bash
kalyps run -- nmap -sV 127.0.0.1
```

Outros comandos: `kalyps ajuda nmap`, `kalyps revisar`, `kalyps desafios`, `kalyps radar`, `kalyps pause`, `kalyps doctor`. A lista completa está em `kalyps --help`.

## Como a nota funciona

A nota é o mínimo que suas evidências demonstram, não uma estimativa. Repetir o mesmo comando não aumenta nada. Com menos de cinco evidências distintas, a competência aparece como "Ainda não avaliado". Detalhes em [ARCHITECTURE.md](ARCHITECTURE.md).

## Privacidade

- Segredos são removidos antes de qualquer gravação.
- A API escuta só em `127.0.0.1` e exige token.
- A IA vem desligada. Ao ativar, a chave fica no keyring do sistema.
- Dados em `~/.local/share/kalyps`; relatórios e notas em `~/Documentos/KALYPS`.

O modelo de ameaças e os limites da redação estão em [SECURITY.md](SECURITY.md).

## Compilar

Requer Node 20+, Rust, Python 3.12+ e estes pacotes:

```bash
sudo apt install build-essential libwebkit2gtk-4.1-dev libayatana-appindicator3-dev librsvg2-dev python3-fastapi python3-uvicorn python3-websockets python3-httpx python3-sqlalchemy python3-alembic python3-keyring python3-pytest
```

```bash
packaging/build.sh
```

Testes:

```bash
python3 -m pytest tests
```

```bash
npm --prefix apps/dashboard test
```

## Documentos

[Arquitetura](ARCHITECTURE.md), [segurança](SECURITY.md), [estado atual e limitações](STATUS.md), [próximas etapas](ROADMAP.md).

Licença MIT.
