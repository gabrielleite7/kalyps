# Arquitetura

```
ZSH (hook) ──socket Unix──▶ observer ─▶ sanitização ─▶ classificação ─▶ SQLite ─▶ pontuação
                                                                             │
CLI kalyps ───HTTP 127.0.0.1 + token──▶ API FastAPI ◀──HTTP e WebSocket──────┴─ dashboard (Tauri ou navegador)
```

Um único processo Python (`kalyps serve`), executado como serviço systemd do usuário, contém o observer e a API. O aplicativo Tauri só mostra a interface, a bandeja, a Island e as notificações.

## Pastas

| Pasta | Conteúdo |
|---|---|
| `backend/kalyps` | serviço, regras e CLI |
| `shell/zsh/kalyps.zsh` | integração com o terminal |
| `apps/dashboard` | interface React |
| `apps/desktop` | aplicativo Tauri 2 |
| `packaging` | pacote .deb |
| `tests`, `scripts/bench.py` | testes e medição de desempenho |

## Do comando ao radar

1. `preexec` guarda o comando em memória, só se existir o arquivo `observing`, que o serviço cria quando há sessão ativa.
2. `precmd` envia comando, código de saída, `pipestatus`, duração e pasta pelo socket. Se o serviço estiver fora do ar, até 50 registros esperam em memória.
3. `sanitize.py` remove segredos. O texto bruto nunca vai para o disco.
4. `classify.py` identifica ferramenta, "forma" do comando e categoria do resultado. Num pipeline, o erro é atribuído ao trecho que falhou.
5. `scoring.py` cria evidências e recalcula as competências afetadas.
6. O WebSocket avisa os painéis abertos.

O hook não enxerga a saída dos comandos. Por isso a causa de muitos erros aparece como "não determinada", com confiança baixa. `kalyps run -- comando` captura a mensagem.

## Pontuação

Sete indicadores com pesos padrão 25 (prática), 20 (independência), 15 (conceito), 15 (exercícios validados), 10 (correção de erros), 10 (retenção) e 5 (consistência), ajustáveis em Configurações.

- **Prática** conta formas distintas de uso, não repetições.
- **Correção** exige repetir a tentativa: o mesmo alvo ou um comando parecido. Usar a ferramenta para outra coisa não conta.
- **Retenção** só existe após pelo menos um dia entre revisões.
- Indicadores sem dados não viram zero escondido: eles formam a diferença entre a nota (o demonstrado) e o limite possível, a linha tracejada do radar.
- São necessárias cinco evidências distintas e 25% de cobertura para haver nota.
- Interrupções, buscas sem resultado e sessões de experimento não contam como erro.

## Decisões

| Decisão | Motivo |
|---|---|
| Um processo em vez de observer e API separados | menos memória e nenhuma sincronização entre processos |
| SQLite com WAL e FTS5, sem banco vetorial | cobre o volume de um usuário e dispensa outro serviço |
| Dependências Python do sistema no .deb | atualizações de segurança pelo apt e pacote de cerca de 4 MB |
| bubblewrap para desafios | isola rede e arquivos sem root nem Docker |
| Radar em SVG próprio, como teia elástica (`lib/web.ts`) | exportação e acessibilidade por eixo; a física guarda só o deslocamento, então em repouso a nota fica na posição exata e o laço de animação para |
| Desafios em `challenges.py` e `labs.py`, com base comum em `labkit.py` | cada desafio gera dados novos, tem corretor próprio, nível (0 a 3) e categoria |
| ATT&CK traduzido na leitura (`attack_pt.py`) | a lista baixada fica intacta, com o texto oficial sempre acessível |
| Animações em CSS (`index.css`) e lente do mouse em `lib/lens.ts`, usada pelo radar e pelo grafo | fundo, menu e botões reagem ao cursor em `lib/motion.tsx`; tudo termina sozinho e a tela para de desenhar até um minuto depois do último movimento do mouse; "Reduzir animações" desliga tudo |
| Ghost text local, sem IA | nenhuma tecla sai do computador |

## Convivência com o terminal

A integração usa só `add-zsh-hook` e widgets do ZLE. Com zsh-autosuggestions, o KALYPS entra como mais uma estratégia. Se o plugin terminal-ai estiver carregado, a tecla TAB, as sugestões e o comando `ajuda` continuam dele; use `kalyps ajuda`.
