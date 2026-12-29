# Estado atual

Versão 1.0.0, 29/12/2026.

## Verificado

Tudo abaixo foi executado em Kali Linux, Python 3.14, KDE Plasma (Wayland), Intel i5-1135G7.

| Verificação | Resultado |
|---|---|
| Testes do backend e do ZSH | 140 aprovados |
| Testes do dashboard | 3 aprovados |
| 29 páginas do dashboard | abrem sem erro de console, em 1440 e, por amostragem, 900 px |
| Aplicativo Tauri em tela virtual (X11) | abre, inicia o serviço, impede segunda instância, Island abre e expande |
| Instalação por usuário | instalar, reinstalar e remover; `~/.zshrc` volta idêntico |
| Dependências do .deb | resolvidas pelo apt do Kali em simulação, sem remover pacotes |
| Convivência com o terminal-ai | TAB, sugestões e `ajuda` continuam com ele |
| NVD, CISA KEV, EPSS e ATT&CK | consultas reais com sucesso (ATT&CK 20.2) |

## Desempenho

Medido com `scripts/bench.py`:

| Medida | Resultado | Meta |
|---|---|---|
| Custo do hook por comando (p95) | 0,28 ms | 10 ms |
| Do Enter ao evento no WebSocket (p95) | 8 ms | 300 ms |
| Sugestão inline (p95) | 0,12 ms | 50 ms |
| Início do serviço | 0,9 s | 3 s |
| CPU do serviço ocioso | 0,13% | 1% |
| Memória do serviço | 112 MB | sem meta |

O tempo até o WebSocket não inclui o desenho na tela.

## Não verificado

- IA com provedor real: os testes usam um servidor simulado. Falta uma chave.
- Aplicativo nativo na sessão Wayland do KDE, com bandeja e notificações visíveis.
- `apt install` real do pacote, que exige senha de administrador.
- Outras distribuições e ambientes gráficos.

## Limitações

- O hook não vê a saída dos comandos. Sem `kalyps run`, a causa de muitos erros fica "não determinada".
- No Wayland, o compositor pode ignorar a posição da Island e o "sempre visível". Iniciar com `GDK_BACKEND=x11 kalyps-desktop` contorna.
- Descrições do ATT&CK e das CVEs são exibidas no original em inglês; a tradução de CVEs depende da IA.
- Não implementados: busca semântica (Qdrant), topologia em 3D, extensão do VS Code, marcação OSC 133, coleta de Wazuh, Suricata e Zeek.
- O Solyd não tem integração com a plataforma; os módulos são cadastrados ou importados em lista.
- Só ZSH e x86_64.

## Ponto de retomada

Próximo passo: primeira prioridade do [ROADMAP.md](ROADMAP.md).
