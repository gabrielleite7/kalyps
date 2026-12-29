# Segurança

## O que é protegido

| Risco | Medida |
|---|---|
| Segredos digitados em comandos | redação antes de gravar: parâmetros de senha por ferramenta, variáveis, URLs com credenciais, cabeçalhos, tokens conhecidos, chaves privadas |
| Outro usuário da máquina | dados e token com permissão 0600, socket em pasta 0700 e verificação do UID de quem conecta |
| Site malicioso acessando a API local | token em todas as rotas, verificação do cabeçalho Host, CORS restrito e token do WebSocket fora da URL |
| Vazamento para a IA | desligada por padrão, contexto mínimo, nova redação antes do envio, limite diário de tokens |
| Instruções escondidas em logs ou arquivos | conteúdo observado é enviado à IA como dado não confiável, e a IA não tem ferramentas nem executa comandos |
| Desafios | bubblewrap sem rede, sem a pasta pessoal e com `/usr` somente leitura |
| Chaves de API | keyring do sistema, nunca em arquivo |

Não há captura de teclas. O comando só é lido depois do Enter e somente com sessão ativa. O KALYPS não executa ferramentas de ataque.

## Limites conhecidos

- A redação usa padrões. Um segredo em formato desconhecido, como uma senha passada como argumento comum de um script seu, pode ser gravado. Inicie o comando com espaço, use `kalyps pause` ou inclua a pasta na lista de ignorados.
- O banco não é criptografado. Use criptografia de disco se houver risco de acesso físico.
- Um programa malicioso executado com o seu usuário pode ler os seus dados, inclusive os do KALYPS.
- O Personal SOC é uma leitura pontual, não um IDS.

## Relatar um problema

Não publique detalhes em uma issue aberta. Use o relato privado em *Security > Report a vulnerability* no repositório.
