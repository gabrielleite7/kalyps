# Estado atual

Versão 1.0.4, 29/12/2026.

## Verificado

Tudo abaixo foi executado em Kali Linux, Python 3.14, KDE Plasma (Wayland), Intel i5-1135G7.

| Verificação | Resultado |
|---|---|
| Testes do backend e do ZSH | 244 aprovados; o de instalação por usuário é pulado quando o pacote do sistema está instalado |
| Testes do dashboard | 9 aprovados |
| Teia do radar | arrastar, soltar e clicar com mouse real no Chromium; um minuto após o último movimento do mouse, nenhum quadro é desenhado (0% de CPU no aplicativo nativo) |
| 29 páginas do dashboard | abrem sem erro de console, em 1440 e, por amostragem, 900 px |
| Trilha de 70 desafios | cada um resolvido por uma solução de referência e recusado sem resposta; três resolvidos pela tela |
| ATT&CK em português | as 706 técnicas da versão 20.2 têm nome traduzido e as 227 principais têm resumo |
| Aplicativo Tauri em tela virtual (X11) | abre, inicia o serviço, impede segunda instância, Island abre e expande |
| Instalação por usuário | instalar, reinstalar e remover; `~/.zshrc` volta idêntico |
| Pacote .deb | 1.0.0 instalado e atualizado para 1.0.1, 1.0.2 e 1.0.3 neste Kali; 1.0.4 só simulado no apt |
| Primeiro dia de um aluno iniciante | cerca de 50 comandos em ZSH real, um desafio resolvido e 20 telas usadas, em perfil isolado |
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
- Outras distribuições e ambientes gráficos.

## Limitações

- O hook não vê a saída dos comandos. Sem `kalyps run`, a causa de muitos erros fica "não determinada".
- No Wayland, o compositor pode ignorar a posição da Island e o "sempre visível". Iniciar com `GDK_BACKEND=x11 kalyps-desktop` contorna.
- A tradução do ATT&CK é do KALYPS, não oficial. Subtécnicas usam o resumo da técnica principal, e técnicas novas aparecem em inglês até serem traduzidas em `attack_pt.py`.
- Descrições de CVEs são exibidas em inglês; a tradução depende da IA.
- Não implementados: busca semântica (Qdrant), topologia em 3D, extensão do VS Code, marcação OSC 133, coleta de Wazuh, Suricata e Zeek.
- O Solyd não tem integração com a plataforma; os módulos são cadastrados ou importados em lista.
- Só ZSH e x86_64.

## Ponto de retomada

Próximo passo: primeira prioridade do [ROADMAP.md](ROADMAP.md).
