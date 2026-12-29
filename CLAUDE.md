# KALYPS: guia para desenvolvimento

Leia [ARCHITECTURE.md](ARCHITECTURE.md) antes de mudar o fluxo de dados e [STATUS.md](STATUS.md) para o ponto de retomada.

## Comandos
- Serviço isolado: `KALYPS_DATA=/tmp/k KALYPS_RUNTIME=/tmp/k KALYPS_DOCS=/tmp/k KALYPS_PORT=47700 PYTHONPATH=backend python3 -m kalyps serve`
- Testes: `python3 -m pytest tests` e `npm --prefix apps/dashboard test`
- Interface: `npm --prefix apps/dashboard run build`
- Pacote: `packaging/build.sh`
- Desempenho: `python3 scripts/bench.py`

## Regras
- Textos em português do Brasil, com acentuação correta.
- Nada é gravado antes de `sanitize.py`. Todo novo padrão de segredo entra com teste.
- Nunca inventar nota, percentual ou dado. Sem evidência: "Ainda não avaliado".
- O KALYPS não executa sugestões, não refaz comandos no replay e não ataca alvos.
- O hook do ZSH precisa ficar abaixo de 10 ms no p95 e nunca pode travar o prompt.
- Alterações em `~/.zshrc` só pelo bloco marcado de `install.py`, com cópia prévia.
- Testes usam sempre `KALYPS_DATA` temporário, nunca os dados reais do usuário.
- `cargo build` precisa do recurso `custom-protocol` (padrão); sem ele o app procura o servidor de desenvolvimento.
- Mudou o banco? Nova revisão em `backend/kalyps/alembic/versions`.
