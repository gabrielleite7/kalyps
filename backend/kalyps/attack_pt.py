"""MITRE ATT&CK em português: tradução e resumos próprios do KALYPS, não oficiais.

Cada linha de TECHNIQUES: id|nome|o que é|o que observar|subtécnicas (número nome; ...).
"""

from typing import Any

TACTICS = {
    "TA0043": ("Reconhecimento", "Reunir informações para planejar o ataque."), "TA0042": ("Desenvolvimento de recursos", "Preparar infraestrutura, contas e ferramentas."),
    "TA0001": ("Acesso inicial", "Entrar no ambiente."), "TA0002": ("Execução", "Rodar código malicioso."), "TA0003": ("Persistência", "Manter o acesso depois de reinícios e trocas de senha."),
    "TA0004": ("Escalonamento de privilégios", "Obter permissões mais altas."), "TA0005": ("Furtividade", "Passar despercebido."), "TA0112": ("Enfraquecimento das defesas", "Desligar ou sabotar proteções."),
    "TA0006": ("Acesso a credenciais", "Roubar nomes de conta e senhas."), "TA0007": ("Descoberta", "Entender o ambiente por dentro."), "TA0008": ("Movimento lateral", "Passar de uma máquina para outra."),
    "TA0009": ("Coleta", "Juntar os dados de interesse."), "TA0011": ("Comando e controle", "Comunicar-se com as máquinas comprometidas."), "TA0010": ("Exfiltração", "Levar os dados para fora."), "TA0040": ("Impacto", "Interromper, alterar ou destruir."),
}

PLATFORMS = {"Containers": "Contêineres", "Identity Provider": "Provedor de identidade", "Network Devices": "Equipamentos de rede", "Office Suite": "Pacote de escritório", "PRE": "Antes do comprometimento"}

MITIGATIONS = {
    "Account Use Policies": "Políticas de uso de contas", "Active Directory Configuration": "Configuração do Active Directory", "Antivirus/Antimalware": "Antivírus e antimalware", "Application Developer Guidance": "Orientação a desenvolvedores",
    "Application Isolation and Sandboxing": "Isolamento de aplicações e sandbox", "Audit": "Auditoria", "Behavior Prevention on Endpoint": "Bloqueio de comportamento no endpoint", "Boot Integrity": "Integridade da inicialização", "Code Signing": "Assinatura de código",
    "Credential Access Protection": "Proteção de credenciais", "Data Backup": "Backup de dados", "Data Loss Prevention": "Prevenção contra perda de dados", "Disable or Remove Feature or Program": "Desativar ou remover recurso ou programa", "Do Not Mitigate": "Não mitigar",
    "Encrypt Sensitive Information": "Cifrar informações sensíveis", "Environment Variable Permissions": "Permissões de variáveis de ambiente", "Execution Prevention": "Prevenção de execução", "Exploit Protection": "Proteção contra exploração", "Filter Network Traffic": "Filtrar tráfego de rede",
    "Limit Access to Resource Over Network": "Limitar acesso a recursos pela rede", "Limit Hardware Installation": "Limitar instalação de hardware", "Limit Software Installation": "Limitar instalação de software", "Multi-factor Authentication": "Autenticação multifator", "Network Intrusion Prevention": "Prevenção de intrusão na rede",
    "Network Segmentation": "Segmentação de rede", "Operating System Configuration": "Configuração do sistema operacional", "Out-of-Band Communications Channel": "Canal de comunicação alternativo", "Password Policies": "Políticas de senha", "Pre-compromise": "Antes do comprometimento",
    "Privileged Account Management": "Gestão de contas privilegiadas", "Privileged Process Integrity": "Integridade de processos privilegiados", "Remote Data Storage": "Armazenamento remoto de dados", "Restrict File and Directory Permissions": "Restringir permissões de arquivos e pastas", "Restrict Library Loading": "Restringir carregamento de bibliotecas",
    "Restrict Registry Permissions": "Restringir permissões do Registro", "Restrict Web-Based Content": "Restringir conteúdo web", "SSL/TLS Inspection": "Inspeção de SSL/TLS", "Software Configuration": "Configuração de software", "Threat Intelligence Program": "Programa de inteligência de ameaças", "Update Software": "Atualizar software",
    "User Account Control": "Controle de Conta de Usuário (UAC)", "User Account Management": "Gestão de contas de usuário", "User Training": "Treinamento de usuários", "Vulnerability Scanning": "Varredura de vulnerabilidades",
}

TECHNIQUES = """
T1001|Ofuscação de dados|Esconde o conteúdo do canal de comando e controle para dificultar a leitura e a detecção.|Tráfego com tamanho ou conteúdo incompatível com o protocolo.|001 Dados inúteis; 002 Esteganografia; 003 Imitação de protocolo ou serviço
T1003|Extração de credenciais do sistema|Retira senhas, hashes e tíquetes da memória, do Registro ou de arquivos do sistema.|Acesso incomum à memória do LSASS, ao NTDS.dit ou a /etc/shadow.|001 Memória do LSASS; 002 Banco de contas (SAM); 003 NTDS; 004 Segredos do LSA; 005 Credenciais de domínio em cache; 006 DCSync; 007 Sistema de arquivos /proc; 008 /etc/passwd e /etc/shadow
T1005|Dados do sistema local|Procura e copia arquivos de interesse da própria máquina comprometida.|Leitura de muitos arquivos por um processo que não costuma fazê-lo.
T1006|Acesso direto ao volume|Lê o disco diretamente, contornando as permissões e o monitoramento do sistema de arquivos.|Processos abrindo volumes ou discos brutos.
T1007|Descoberta de serviços do sistema|Lista os serviços registrados para conhecer defesas e oportunidades.|Consultas de serviços em sequência com outros comandos de descoberta.
T1008|Canais de reserva|Usa um canal alternativo quando o principal é bloqueado.|A mesma máquina trocando de destino logo após um bloqueio.
T1010|Descoberta de janelas abertas|Lista as janelas abertas para saber o que a pessoa está usando.|Programas incomuns enumerando janelas.
T1011|Exfiltração por outro meio de rede|Envia dados por um meio diferente do canal de controle, como Wi-Fi, celular ou Bluetooth.|Novas interfaces ou conexões sem fio ativas em máquinas cabeadas.|001 Exfiltração por Bluetooth
T1012|Consulta ao Registro|Lê o Registro do Windows para conhecer configuração, programas e segurança.|Leituras de chaves sensíveis por processos incomuns.
T1014|Rootkit|Modifica o sistema para esconder processos, arquivos e conexões.|Diferença entre o que o sistema informa e uma análise externa.
T1016|Descoberta da configuração de rede|Obtém endereços, rotas, DNS e adaptadores da máquina.|Sequência de comandos como ipconfig, ip e route.|001 Descoberta de conexão com a internet; 002 Descoberta de redes Wi-Fi
T1018|Descoberta de sistemas remotos|Procura outras máquinas na rede para possível movimento lateral.|Uma estação contatando muitos endereços internos.
T1020|Exfiltração automatizada|Envia os dados coletados de forma automática, sem ação manual.|Envios periódicos e regulares para fora.|001 Duplicação de tráfego
T1021|Serviços remotos|Usa contas válidas para entrar em outras máquinas por serviços de acesso remoto.|Logins remotos entre máquinas que não costumam conversar.|001 Área de Trabalho Remota (RDP); 002 SMB e compartilhamentos administrativos do Windows; 003 Modelo de objetos distribuído (DCOM); 004 SSH; 005 VNC; 006 Gerenciamento Remoto do Windows (WinRM); 007 Serviços de nuvem; 008 Conexão direta a VM na nuvem
T1025|Dados de mídia removível|Coleta arquivos de pen drives e outros discos conectados.|Leitura em massa logo após conectar um dispositivo.
T1027|Arquivos ou informações ofuscados|Cifra, comprime ou embaralha arquivos e comandos para escapar da análise.|Scripts com texto codificado longo e arquivos de alta entropia.|001 Enchimento do binário; 002 Empacotamento de software; 003 Esteganografia; 004 Compilação após a entrega; 005 Remoção de indicadores das ferramentas; 006 Contrabando em HTML; 007 Resolução dinâmica de API; 008 Payloads sem símbolos; 009 Payloads embutidos; 010 Ofuscação de comandos; 011 Armazenamento sem arquivo; 012 Contrabando em ícone LNK; 013 Arquivo cifrado ou codificado; 014 Código polimórfico; 015 Compressão; 016 Inserção de código inútil; 017 Contrabando em SVG; 018 Unicode invisível
T1029|Transferência agendada|Envia dados em horários definidos para se misturar ao tráfego normal.|Envios sempre no mesmo horário para destino pouco conhecido.
T1030|Limite de tamanho de transferência|Divide os dados em partes pequenas para não disparar alertas de volume.|Muitos envios de tamanho igual para o mesmo destino.
T1033|Descoberta do usuário do sistema|Identifica quem usa a máquina ou está conectado.|whoami, w ou similares executados por processos inesperados.
T1036|Disfarce|Dá a programas, contas ou arquivos a aparência de algo legítimo.|Nome conhecido em pasta errada, ou assinatura que não confere.|001 Assinatura de código inválida; 002 Inversão da direita para a esquerda; 003 Renomear utilitários legítimos; 004 Disfarce de tarefa ou serviço; 005 Imitar nome ou local de recurso legítimo; 006 Espaço após o nome do arquivo; 007 Extensão dupla; 008 Disfarce do tipo de arquivo; 009 Quebra da árvore de processos; 010 Disfarce do nome da conta; 011 Sobrescrever argumentos do processo; 012 Impressão digital do navegador
T1037|Scripts de inicialização ou logon|Usa scripts executados na inicialização ou no login para manter acesso.|Alterações em scripts de logon, rc.local e similares.|001 Script de logon (Windows); 002 Gancho de login; 003 Script de logon de rede; 004 Scripts RC; 005 Itens de inicialização
T1039|Dados de unidade de rede compartilhada|Coleta arquivos de compartilhamentos acessíveis pela máquina.|Um usuário lendo muito mais arquivos do servidor que o habitual.
T1040|Captura de tráfego de rede|Escuta a rede para obter credenciais e informações em trânsito.|Interface em modo promíscuo e ferramentas de captura inesperadas.
T1041|Exfiltração pelo canal de comando e controle|Envia os dados roubados pelo mesmo canal usado para dar ordens.|Mais dados saindo do que entrando em conexões de longa duração.
T1046|Descoberta de serviços de rede|Varre portas para saber quais serviços as máquinas oferecem.|Uma origem tocando muitas portas ou muitos hosts em pouco tempo.
T1047|Windows Management Instrumentation (WMI)|Usa o WMI para executar comandos e obter informações, local ou remotamente.|Processos criados por WmiPrvSE e uso remoto de WMI.
T1048|Exfiltração por protocolo alternativo|Envia dados por um protocolo diferente do canal de controle, como FTP, DNS ou e-mail.|Volume anormal em protocolos que quase não são usados.|001 Protocolo com cifra simétrica fora do C2; 002 Protocolo com cifra assimétrica fora do C2; 003 Protocolo sem cifra fora do C2
T1049|Descoberta de conexões de rede|Lista as conexões abertas para mapear relações entre sistemas.|netstat ou ss em sequência com outros comandos de descoberta.
T1052|Exfiltração por meio físico|Leva os dados em um dispositivo físico, como um pen drive.|Cópia de grande volume para mídia removível.|001 Exfiltração por USB
T1053|Tarefa agendada|Usa agendadores do sistema para executar código em horários ou eventos.|Tarefas novas criadas por usuários ou programas incomuns.|002 At; 003 Cron; 005 Tarefa Agendada do Windows; 006 Timers do systemd; 007 Tarefa de orquestração de contêineres
T1055|Injeção em processos|Executa código dentro de outro processo para se esconder ou ganhar privilégios.|Um processo escrevendo na memória de outro ou criando threads nele.|001 Injeção de DLL; 002 Injeção de executável portátil; 003 Sequestro de execução de thread; 004 Chamada de procedimento assíncrona; 005 Armazenamento local de thread; 008 Chamadas de sistema ptrace; 009 Memória via /proc; 011 Injeção em memória extra de janela; 012 Esvaziamento de processo; 013 Process Doppelgänging; 014 Sequestro de VDSO; 015 ListPlanting
T1056|Captura de entrada|Registra o que a pessoa digita ou informa em telas para obter credenciais.|Programas instalando ganchos de teclado ou telas de login falsas.|001 Registro de teclas; 002 Captura por interface gráfica falsa; 003 Captura em portal web; 004 Interceptação de API de credenciais
T1057|Descoberta de processos|Lista os processos em execução para entender o sistema e suas defesas.|ps ou tasklist executados por programas inesperados.
T1059|Interpretador de comandos e scripts|Usa shells e linguagens de script para executar comandos.|Interpretadores iniciados por programas de escritório ou servidores web, e comandos codificados.|001 PowerShell; 002 AppleScript; 003 Prompt de comando do Windows; 004 Shell Unix; 005 Visual Basic; 006 Python; 007 JavaScript; 008 CLI de equipamento de rede; 009 API de nuvem; 010 AutoHotKey e AutoIT; 011 Lua; 012 CLI de hipervisor; 013 CLI ou API de contêineres
T1068|Exploração para escalar privilégios|Explora uma falha de software para obter permissões mais altas.|Processo comum que passa a rodar como administrador, ou travamentos suspeitos.
T1069|Descoberta de grupos de permissões|Descobre grupos e seus membros para saber quem tem privilégio.|Consultas em série a grupos administrativos.|001 Grupos locais; 002 Grupos de domínio; 003 Grupos na nuvem
T1070|Remoção de indicadores|Apaga ou altera vestígios da própria atividade.|Arquivos e históricos apagados logo após atividade suspeita.|003 Limpar histórico de comandos; 004 Exclusão de arquivos; 005 Remover conexão a compartilhamento; 006 Alterar datas de arquivos; 007 Limpar histórico e configurações de rede; 008 Limpar dados da caixa de e-mail; 009 Limpar persistência; 010 Mover o malware de lugar
T1071|Protocolo de camada de aplicação|Comunica-se por protocolos comuns, como HTTP e DNS, para se misturar ao tráfego legítimo.|Contatos em intervalos regulares com destinos raros.|001 Protocolos web; 002 Protocolos de transferência de arquivos; 003 Protocolos de e-mail; 004 DNS; 005 Protocolos de publicação e assinatura
T1072|Ferramentas de distribuição de software|Abusa de sistemas de gestão e distribuição já instalados para executar código em muitas máquinas.|Pacotes ou tarefas publicados fora do processo normal.
T1074|Preparação de dados|Reúne os dados em um só lugar antes de exfiltrar.|Arquivos compactados grandes surgindo em pastas temporárias.|001 Preparação local; 002 Preparação remota
T1078|Contas válidas|Usa credenciais legítimas para entrar, permanecer ou subir privilégios.|Login em horário, local ou máquina fora do padrão da pessoa.|001 Contas padrão; 002 Contas de domínio; 003 Contas locais; 004 Contas de nuvem
T1080|Contaminação de conteúdo compartilhado|Coloca código malicioso em pastas compartilhadas para atingir outros usuários.|Executáveis ou atalhos novos em pastas de equipe.
T1082|Descoberta de informações do sistema|Obtém versão, atualizações e arquitetura do sistema.|systeminfo ou uname dentro de uma sequência de descoberta.
T1083|Descoberta de arquivos e pastas|Percorre pastas em busca de arquivos de interesse.|Varredura ampla do disco por um só processo.
T1087|Descoberta de contas|Lista contas locais, de domínio, de e-mail ou de nuvem.|Consultas em massa ao diretório de usuários.|001 Contas locais; 002 Contas de domínio; 003 Contas de e-mail; 004 Contas de nuvem
T1090|Proxy|Usa intermediários para esconder o destino real do tráfego.|Estações encaminhando tráfego de outras, ou uso de redes anônimas.|001 Proxy interno; 002 Proxy externo; 003 Proxy com múltiplos saltos; 004 Domain fronting
T1091|Replicação por mídia removível|Espalha-se por pen drives, inclusive para redes isoladas.|Execução de programas a partir de dispositivos USB.
T1092|Comunicação por mídia removível|Usa mídia removível para levar comandos entre máquinas sem rede em comum.|Arquivos ocultos repetidos nos mesmos dispositivos USB.
T1095|Protocolo fora da camada de aplicação|Usa protocolos como ICMP, UDP ou TCP bruto para comunicação.|Pacotes ICMP com muitos dados ou em grande quantidade.
T1098|Manipulação de contas|Altera contas, chaves ou permissões para manter ou ampliar o acesso.|Novas chaves, papéis ou membros em grupos privilegiados.|001 Credenciais adicionais na nuvem; 002 Delegação adicional de e-mail; 003 Papéis adicionais na nuvem; 004 Chaves autorizadas do SSH; 005 Registro de dispositivo; 006 Papéis adicionais no cluster de contêineres; 007 Grupos locais ou de domínio adicionais
T1102|Serviço web|Usa sites legítimos, como redes sociais e armazenamento, para comunicação.|Programas que não são navegadores acessando esses serviços.|001 Ponto de encontro oculto; 002 Comunicação bidirecional; 003 Comunicação em um só sentido
T1104|Canais em múltiplos estágios|Usa canais diferentes para cada etapa do ataque.|Contato curto com um destino seguido de sessão longa com outro.
T1105|Transferência de ferramentas para o ambiente|Baixa ferramentas de fora para a máquina comprometida.|curl, certutil e similares baixando executáveis.
T1106|API nativa|Chama diretamente funções do sistema operacional para executar ações.|Uso incomum de chamadas de baixo nível por programas simples.
T1110|Força bruta|Testa senhas repetidamente até acertar.|Muitas falhas de login seguidas de um sucesso.|001 Adivinhação de senhas; 002 Quebra de hashes; 003 Pulverização de senhas; 004 Reuso de credenciais vazadas
T1111|Interceptação de autenticação multifator|Captura códigos ou tokens do segundo fator.|Uso do código em origem diferente da habitual.
T1112|Modificação do Registro|Altera o Registro do Windows para configurar, esconder ou persistir.|Mudanças em chaves de segurança e inicialização.
T1113|Captura de tela|Tira imagens da tela para coletar informações.|Processos sem interface usando funções de captura.
T1114|Coleta de e-mail|Obtém mensagens de arquivos locais, servidores ou regras de encaminhamento.|Regras de encaminhamento novas e leitura em massa de caixas.|001 Coleta local; 002 Coleta remota; 003 Regra de encaminhamento
T1115|Dados da área de transferência|Lê o que a pessoa copiou, como senhas e carteiras digitais.|Programas em segundo plano lendo a área de transferência com frequência.
T1119|Coleta automatizada|Usa scripts para juntar dados por tipo, local ou intervalo.|Cópias sistemáticas de arquivos por extensão.
T1120|Descoberta de periféricos|Lista dispositivos conectados, como câmeras, impressoras e leitores.|Consultas repetidas a dispositivos por programas incomuns.
T1123|Captura de áudio|Usa o microfone para gravar conversas.|Processo inesperado acessando o microfone.
T1124|Descoberta da hora do sistema|Consulta hora e fuso, para agendar ações ou inferir a localização.|Consultas de hora junto de outras ações de descoberta.
T1125|Captura de vídeo|Usa a câmera para obter imagens ou vídeo.|Processo inesperado acessando a câmera.
T1127|Execução por utilitários de desenvolvimento confiáveis|Usa ferramentas de desenvolvimento assinadas para executar código malicioso.|MSBuild e similares rodando em máquinas de quem não desenvolve.|001 MSBuild; 002 ClickOnce; 003 JamPlus
T1129|Módulos compartilhados|Carrega bibliotecas maliciosas por meio de funções do sistema.|Bibliotecas não assinadas carregadas de pastas de usuário.
T1132|Codificação de dados|Codifica a comunicação, por exemplo em Base64, para dificultar a leitura.|Longos trechos codificados em cabeçalhos ou parâmetros.|001 Codificação padrão; 002 Codificação fora do padrão
T1133|Serviços remotos externos|Entra por serviços expostos, como VPN e portais de acesso remoto.|Acessos externos de países ou horários incomuns.
T1134|Manipulação de tokens de acesso|Usa ou altera tokens do Windows para agir como outro usuário.|Processos com identidade diferente da do processo pai.|001 Personificação ou roubo de token; 002 Criar processo com token; 003 Criar e personificar token; 004 Falsificação do processo pai; 005 Injeção de SID-History
T1135|Descoberta de compartilhamentos de rede|Procura pastas compartilhadas na rede.|Uma máquina listando compartilhamentos de muitas outras.
T1136|Criação de conta|Cria uma conta para manter o acesso.|Contas novas fora do processo de RH ou de TI.|001 Conta local; 002 Conta de domínio; 003 Conta de nuvem
T1137|Inicialização de aplicativos Office|Usa modelos, suplementos e regras do Office para executar código ao abrir.|Mudanças em modelos padrão, suplementos e regras do Outlook.|001 Macros em modelos; 002 Office Test; 003 Formulários do Outlook; 004 Página inicial do Outlook; 005 Regras do Outlook; 006 Suplementos
T1140|Desofuscar ou decodificar arquivos|Decodifica, na máquina da vítima, o que chegou escondido.|certutil ou base64 decodificando arquivos seguidos de execução.
T1176|Extensões de software|Abusa de extensões de navegador ou de editor de código para persistir.|Extensões instaladas fora da loja ou com permissões excessivas.|001 Extensões de navegador; 002 Extensões de IDE
T1185|Sequestro de sessão do navegador|Usa o navegador já autenticado da vítima para agir em nome dela.|Processos injetando código no navegador.
T1187|Autenticação forçada|Induz a máquina a se autenticar em um servidor do atacante para capturar o hash.|Conexões SMB para fora da rede.
T1189|Comprometimento ao navegar|Compromete a pessoa quando ela visita um site preparado ou invadido.|Navegador iniciando processos inesperados.
T1190|Exploração de aplicação exposta|Explora falha em um serviço acessível pela internet, como site, VPN ou banco de dados.|Erros e requisições anormais seguidos de processos filhos do servidor web.
T1195|Comprometimento da cadeia de suprimentos|Adultera um produto ou dependência antes de chegar à vítima.|Atualizações ou pacotes com comportamento ou hash inesperado.|001 Dependências e ferramentas de desenvolvimento; 002 Cadeia de software; 003 Cadeia de hardware
T1197|Tarefas do BITS|Usa o serviço de transferência em segundo plano do Windows para baixar ou persistir.|Tarefas do BITS com destinos desconhecidos.
T1199|Relação de confiança|Entra por um fornecedor ou parceiro que já tem acesso.|Contas de terceiros acessando fora do escopo contratado.
T1200|Adição de hardware|Conecta um dispositivo físico à rede ou ao computador para obter acesso.|Dispositivos novos na rede ou no USB.
T1201|Descoberta da política de senhas|Consulta as regras de senha para planejar tentativas sem bloqueio.|Consulta à política seguida de falhas de login espaçadas.
T1202|Execução indireta de comandos|Usa utilitários do sistema para executar comandos sem chamar o shell diretamente.|forfiles, pcalua e similares criando processos.
T1203|Exploração para execução no cliente|Explora falha em programas da pessoa, como navegador e leitor de documentos.|Leitor de documento travando ou iniciando processos.
T1204|Execução pelo usuário|Depende de a própria pessoa abrir um link, um arquivo ou colar um comando.|Programas iniciados a partir de downloads ou de anexos.|001 Link malicioso; 002 Arquivo malicioso; 003 Imagem maliciosa; 004 Copiar e colar malicioso; 005 Biblioteca maliciosa
T1205|Sinalização por tráfego|Só ativa um acesso oculto ao receber uma sequência especial de pacotes.|Sequências de conexões recusadas antes de uma porta abrir.|001 Batida em portas; 002 Filtros de socket
T1207|Controlador de domínio falso|Registra temporariamente um controlador falso para alterar dados do Active Directory.|Replicação vinda de máquina que não é controlador.
T1210|Exploração de serviços remotos|Explora falhas em serviços internos para passar a outras máquinas.|Travamento de serviço seguido de novo processo ou sessão.
T1211|Exploração para furtividade|Explora falhas para esconder a atividade ou impedir o registro dela.|Falhas ou lacunas em ferramentas de registro.
T1212|Exploração para obter credenciais|Explora falhas em sistemas de autenticação para obter credenciais.|Tíquetes ou tokens emitidos sem login correspondente.
T1213|Dados de repositórios de informação|Coleta dados de wikis, repositórios de código, bancos e chats internos.|Uma conta baixando ou lendo muito acima do comum.|001 Confluence; 002 SharePoint; 003 Repositórios de código; 004 Sistemas de CRM; 005 Aplicativos de mensagens; 006 Bancos de dados
T1216|Execução por scripts do sistema|Usa scripts assinados da Microsoft para executar código.|Scripts do sistema com parâmetros apontando para fora.|001 PubPrn; 002 SyncAppvPublishingServer
T1217|Descoberta de informações do navegador|Lê favoritos, histórico e dados do navegador para conhecer a pessoa e a rede.|Leitura do perfil do navegador por outro programa.
T1218|Execução por binários do sistema|Usa programas legítimos e assinados do sistema para executar código malicioso.|rundll32, mshta e regsvr32 com parâmetros ou destinos estranhos.|001 Arquivo HTML compilado; 002 Painel de Controle; 003 CMSTP; 004 InstallUtil; 005 Mshta; 007 Msiexec; 008 Odbcconf; 009 Regsvcs e Regasm; 010 Regsvr32; 011 Rundll32; 012 Verclsid; 013 Mavinject; 014 MMC; 015 Aplicativos Electron
T1219|Ferramentas de acesso remoto|Usa programas legítimos de suporte remoto para controlar máquinas.|Ferramenta de acesso remoto que a empresa não adota.|001 Túnel de IDE; 002 Software de área de trabalho remota; 003 Hardware de acesso remoto
T1220|Processamento de script XSL|Esconde código em arquivos XSL processados por ferramentas confiáveis.|msxsl ou wmic carregando arquivos XSL externos.
T1221|Injeção de modelo|Faz um documento carregar um modelo malicioso externo ao abrir.|Aplicativo de escritório buscando modelos na internet.
T1222|Modificação de permissões de arquivos e pastas|Altera permissões para acessar ou proteger arquivos.|chmod, icacls ou takeown em massa.|001 Permissões do Windows; 002 Permissões de Linux e Mac
T1480|Restrições de execução|Só executa o código se encontrar condições do alvo pretendido.|Programas que verificam domínio, idioma ou chave e encerram.|001 Chave ligada ao ambiente; 002 Exclusão mútua
T1482|Descoberta de confianças de domínio|Mapeia relações de confiança entre domínios do Windows.|nltest e consultas de confiança por usuários comuns.
T1484|Modificação de política de domínio ou locatário|Altera políticas centrais para ganhar poder ou persistir em todo o ambiente.|Mudança em GPO ou em confiança de federação fora de janela.|001 Modificação de política de grupo; 002 Modificação de confiança
T1485|Destruição de dados|Apaga ou sobrescreve dados para torná-los irrecuperáveis.|Exclusões em massa em pouco tempo.|001 Exclusão por regra de ciclo de vida
T1486|Dados cifrados para impacto|Cifra arquivos para interromper a operação e, em geral, cobrar resgate.|Muitos arquivos alterados e renomeados rapidamente.
T1489|Parada de serviços|Encerra serviços essenciais para causar interrupção ou liberar arquivos.|Vários serviços parados em sequência.
T1490|Impedir a recuperação do sistema|Apaga cópias de sombra, backups e opções de recuperação.|vssadmin, wbadmin ou bcdedit apagando ou desligando recursos.
T1491|Desfiguração|Altera conteúdo visível, interno ou público, para intimidar ou passar mensagem.|Mudança inesperada em páginas e telas.|001 Desfiguração interna; 002 Desfiguração externa
T1495|Corrupção de firmware|Danifica o firmware para impedir que o equipamento inicie.|Gravação de firmware fora de manutenção.
T1496|Sequestro de recursos|Usa máquinas ou serviços da vítima para ganho próprio, como mineração.|CPU, rede ou conta de nuvem acima do normal.|001 Processamento; 002 Largura de banda; 003 Fraude por envio de SMS; 004 Serviços de nuvem
T1497|Evasão de virtualização e sandbox|Detecta ambiente de análise e muda de comportamento.|Programas que consultam sinais de máquina virtual e param.|001 Verificações do sistema; 002 Verificações de atividade do usuário; 003 Verificações baseadas em tempo
T1498|Negação de serviço na rede|Esgota a banda da rede para derrubar o serviço.|Pico súbito de tráfego de muitas origens.|001 Inundação direta; 002 Reflexão e amplificação
T1499|Negação de serviço no endpoint|Esgota ou trava o próprio sistema ou aplicação.|Conexões e erros crescendo sem aumento real de uso.|001 Esgotamento do sistema operacional; 002 Esgotamento do serviço; 003 Esgotamento da aplicação; 004 Exploração da aplicação ou do sistema
T1505|Componente de software de servidor|Instala extensões ou módulos em servidores para manter acesso.|Arquivos novos em pastas web e servidor web abrindo shell.|001 Procedimentos armazenados SQL; 002 Agente de transporte; 003 Web shell; 004 Componentes do IIS; 005 DLL dos Serviços de Terminal; 006 Pacotes de instalação do vSphere
T1518|Descoberta de software|Lista programas instalados e versões.|Consulta de programas junto de outras descobertas.|001 Descoberta de software de segurança; 002 Descoberta de software de backup
T1525|Implante em imagem interna|Insere código em imagens de contêiner ou de máquina usadas pela organização.|Imagens alteradas sem passar pela esteira.
T1526|Descoberta de serviços de nuvem|Lista os serviços de nuvem ativos na conta.|Chamadas de listagem em série em muitos serviços.
T1528|Roubo de token de acesso de aplicação|Obtém tokens que permitem acessar serviços em nome de alguém.|Consentimento a aplicativos desconhecidos e tokens usados de origem nova.
T1529|Desligamento ou reinício do sistema|Desliga ou reinicia máquinas para interromper o acesso.|Reinícios simultâneos em muitas máquinas.
T1530|Dados de armazenamento em nuvem|Acessa objetos em armazenamento de nuvem mal protegido.|Leituras anônimas ou em massa de buckets.
T1531|Remoção de acesso a contas|Exclui, bloqueia ou troca senhas para impedir o acesso legítimo.|Muitas trocas de senha ou bloqueios em sequência.
T1534|Phishing interno|Usa uma conta já comprometida para enganar colegas.|Conta interna enviando links a muitas pessoas de uma vez.
T1535|Regiões de nuvem não utilizadas|Cria recursos em regiões que ninguém monitora.|Qualquer recurso em região fora do padrão da empresa.
T1537|Transferência de dados para conta de nuvem|Move dados para outra conta no mesmo provedor, evitando sair pela internet.|Cópias ou compartilhamento com contas externas.
T1538|Painel do serviço de nuvem|Usa o painel web da nuvem para obter informações do ambiente.|Login no painel por identidade que só usava API.
T1539|Roubo de cookie de sessão web|Copia cookies para entrar sem senha nem segundo fator.|A mesma sessão em navegadores ou locais diferentes.
T1542|Inicialização anterior ao sistema|Altera firmware ou carregador de inicialização para persistir abaixo do sistema.|Falha de verificação da inicialização segura.|001 Firmware do sistema; 002 Firmware de componente; 003 Bootkit; 004 ROMMONkit; 005 Inicialização por TFTP
T1543|Criar ou modificar processo do sistema|Cria ou altera serviços para executar código de forma persistente.|Serviços novos com executável em pasta incomum.|001 Launch Agent; 002 Serviço do systemd; 003 Serviço do Windows; 004 Launch Daemon; 005 Serviço de contêiner
T1546|Execução disparada por evento|Liga código a um evento do sistema, como abrir um terminal ou um tipo de arquivo.|Mudança em associações, perfis de shell e assinaturas de eventos.|001 Associação padrão de arquivos; 002 Protetor de tela; 003 Assinatura de eventos WMI; 004 Configuração do shell Unix; 005 Trap; 006 Adição de LC_LOAD_DYLIB; 007 DLL auxiliar do Netsh; 008 Recursos de acessibilidade; 009 DLLs AppCert; 010 DLLs AppInit; 011 Compatibilidade de aplicações (shim); 012 Opções de execução de imagem (IFEO); 013 Perfil do PowerShell; 014 Emond; 015 Sequestro de COM; 016 Pacotes de instalação; 017 Regras do udev; 018 Ganchos de inicialização do Python
T1547|Execução automática na inicialização ou logon|Configura o sistema para iniciar o código a cada inicialização ou login.|Entradas novas em chaves Run, pasta Inicializar e módulos do kernel.|001 Chaves Run do Registro e pasta Inicializar; 002 Pacote de autenticação; 003 Provedores de hora; 004 DLL auxiliar do Winlogon; 005 Provedor de suporte de segurança; 006 Módulos e extensões do kernel; 007 Aplicativos reabertos; 008 Driver do LSASS; 009 Modificação de atalho; 010 Monitores de porta; 012 Processadores de impressão; 013 Entradas de autostart XDG; 014 Active Setup; 015 Itens de login
T1548|Abuso do mecanismo de elevação|Contorna ou abusa dos controles que concedem privilégio, como sudo e UAC.|Binários SUID novos e elevação sem confirmação.|001 Setuid e setgid; 002 Contornar o UAC; 003 Sudo e cache do sudo; 004 Execução elevada com solicitação; 005 Acesso elevado temporário na nuvem; 006 Manipulação do TCC
T1550|Uso de material alternativo de autenticação|Autentica com hash, tíquete, token ou cookie roubado, sem a senha.|Autenticação NTLM ou sessão sem o login que deveria precedê-la.|001 Token de acesso de aplicação; 002 Pass the Hash; 003 Pass the Ticket; 004 Cookie de sessão web
T1552|Credenciais desprotegidas|Encontra senhas e chaves guardadas sem proteção em arquivos, histórico ou serviços.|Buscas por palavras como password e leitura de chaves privadas.|001 Credenciais em arquivos; 002 Credenciais no Registro; 003 Histórico do shell; 004 Chaves privadas; 005 API de metadados da nuvem; 006 Preferências de política de grupo; 007 API de contêineres; 008 Mensagens de chat
T1553|Subversão de controles de confiança|Contorna verificações de assinatura e de origem de programas.|Certificados raiz novos e arquivos baixados sem marca de origem.|001 Contornar o Gatekeeper; 002 Assinatura de código; 003 Sequestro de SIP e provedor de confiança; 004 Instalar certificado raiz; 005 Contornar a marca da web; 006 Modificar a política de assinatura
T1554|Comprometimento de binário do host|Substitui ou altera programas legítimos para manter acesso.|Hash de programa do sistema diferente do pacote oficial.
T1555|Credenciais de cofres de senhas|Extrai senhas de navegadores, chaveiros e gerenciadores.|Leitura dos arquivos do cofre por outro programa.|001 Keychain; 002 Memória do securityd; 003 Navegadores web; 004 Gerenciador de Credenciais do Windows; 005 Gerenciadores de senhas; 006 Cofres de segredos na nuvem
T1556|Modificação do processo de autenticação|Altera o mecanismo de login para capturar senhas ou aceitar o atacante.|Mudanças em módulos PAM, filtros de senha e políticas de acesso.|001 Autenticação no controlador de domínio; 002 DLL de filtro de senha; 003 Módulos PAM; 004 Autenticação de equipamento de rede; 005 Cifra reversível; 006 Autenticação multifator; 007 Identidade híbrida; 008 DLL de provedor de rede; 009 Políticas de acesso condicional
T1557|Adversário no meio|Coloca-se entre duas partes para ler ou alterar a comunicação.|Respostas ARP, DHCP ou de nomes vindas de máquinas erradas.|001 Envenenamento de resolução de nomes e retransmissão SMB; 002 Envenenamento de cache ARP; 003 Falsificação de DHCP; 004 Gêmeo malvado (Evil Twin)
T1558|Roubo ou falsificação de tíquetes Kerberos|Rouba, quebra ou forja tíquetes para acessar serviços do domínio.|Muitos pedidos de tíquete com cifra fraca por uma só conta.|001 Golden Ticket; 002 Silver Ticket; 003 Kerberoasting; 004 AS-REP Roasting; 005 Arquivos ccache
T1559|Comunicação entre processos|Abusa de mecanismos de comunicação entre programas para executar código.|Programas de escritório iniciando outros por DDE ou COM.|001 Component Object Model (COM); 002 Troca dinâmica de dados (DDE); 003 Serviços XPC
T1560|Compactação dos dados coletados|Comprime ou cifra os dados antes de enviá-los.|Compactadores com senha rodando em servidores.|001 Por utilitário; 002 Por biblioteca; 003 Por método próprio
T1561|Limpeza de disco|Apaga ou corrompe o conteúdo ou a estrutura do disco.|Escrita direta no início do disco.|001 Conteúdo do disco; 002 Estrutura do disco
T1563|Sequestro de sessão de serviço remoto|Assume uma sessão remota já aberta por outra pessoa.|Uso de agente SSH ou sessão RDP por outro usuário.|001 Sequestro de SSH; 002 Sequestro de RDP
T1564|Ocultação de artefatos|Esconde arquivos, usuários, janelas ou máquinas virtuais.|Arquivos e contas que só aparecem com opções especiais.|001 Arquivos e pastas ocultos; 002 Usuários ocultos; 003 Janela oculta; 004 Atributos de arquivo NTFS; 005 Sistema de arquivos oculto; 006 Executar em máquina virtual; 007 VBA stomping; 008 Regras para ocultar e-mails; 009 Resource fork; 010 Falsificação de argumentos do processo; 011 Ignorar interrupções; 012 Exclusões de arquivo ou caminho; 013 Montagens bind; 014 Atributos estendidos
T1565|Manipulação de dados|Altera dados para influenciar decisões ou esconder ações.|Divergência entre registros, somas de verificação e cópias.|001 Dados armazenados; 002 Dados em trânsito; 003 Dados em execução
T1566|Phishing|Envia mensagens enganosas para obter acesso ao ambiente.|Remetente novo com anexo ou link e tom de urgência.|001 Anexo direcionado; 002 Link direcionado; 003 Por serviço de terceiros; 004 Por voz
T1567|Exfiltração por serviço web|Envia dados a serviços legítimos, como repositórios e nuvem pessoal.|Upload volumoso para serviços não usados pela equipe.|001 Para repositório de código; 002 Para armazenamento em nuvem; 003 Para sites de texto; 004 Por webhook
T1568|Resolução dinâmica|Muda domínios e endereços de controle automaticamente.|Muitas consultas a domínios aleatórios ou inexistentes.|001 Fast flux; 002 Algoritmos de geração de domínios; 003 Cálculo a partir do DNS
T1569|Serviços do sistema|Usa o gerenciador de serviços para executar comandos.|Serviços de vida curta criados remotamente.|001 Launchctl; 002 Execução de serviço; 003 Systemctl
T1570|Transferência lateral de ferramentas|Copia ferramentas entre máquinas já comprometidas.|Executáveis copiados por compartilhamentos administrativos.
T1571|Porta não padrão|Usa um protocolo em porta incomum para escapar de filtros.|HTTP ou TLS em portas inesperadas.
T1572|Tunelamento de protocolo|Encapsula a comunicação dentro de outro protocolo, como SSH ou DNS.|Sessões SSH longas para fora e consultas DNS muito extensas.
T1573|Canal cifrado|Cifra a comunicação de controle além do que o protocolo oferece.|TLS com certificados raros ou autoassinados.|001 Criptografia simétrica; 002 Criptografia assimétrica
T1574|Sequestro do fluxo de execução|Faz um programa legítimo carregar código do atacante.|Biblioteca carregada de pasta gravável por usuários.|001 DLL; 004 Sequestro de dylib; 005 Permissão fraca em arquivo do instalador; 006 Sequestro do ligador dinâmico; 007 Interceptação pela variável PATH; 008 Interceptação pela ordem de busca; 009 Caminho sem aspas; 010 Permissão fraca em arquivo de serviço; 011 Permissão fraca no Registro de serviços; 012 COR_PROFILER; 013 KernelCallbackTable; 014 AppDomainManager
T1578|Modificação da infraestrutura de computação em nuvem|Cria, altera ou apaga instâncias e cópias para agir ou evitar controles.|Snapshots e instâncias criados por identidade incomum.|001 Criar snapshot; 002 Criar instância; 003 Excluir instância; 004 Reverter instância; 005 Alterar configurações de computação
T1580|Descoberta da infraestrutura de nuvem|Lista máquinas, discos, redes e bancos da conta de nuvem.|Muitas chamadas Describe e List em sequência.
T1583|Aquisição de infraestrutura|Compra ou aluga domínios, servidores e serviços para o ataque.|Domínios recém-registrados parecidos com o da organização.|001 Domínios; 002 Servidor DNS; 003 Servidor virtual privado; 004 Servidor; 005 Botnet; 006 Serviços web; 007 Serverless; 008 Anúncios maliciosos
T1584|Comprometimento de infraestrutura|Invade infraestrutura de terceiros para usá-la contra outros alvos.|Mudanças inesperadas em DNS e servidores próprios.|001 Domínios; 002 Servidor DNS; 003 Servidor virtual privado; 004 Servidor; 005 Botnet; 006 Serviços web; 007 Serverless; 008 Equipamentos de rede
T1585|Criação de contas de apoio|Cria perfis falsos em redes, e-mail ou nuvem para sustentar o ataque.|Perfis recentes que se dizem da organização.|001 Redes sociais; 002 E-mail; 003 Nuvem
T1586|Comprometimento de contas de apoio|Toma contas reais de outras pessoas para dar credibilidade ao ataque.|Contato conhecido com comportamento diferente.|001 Redes sociais; 002 E-mail; 003 Nuvem
T1587|Desenvolvimento de capacidades|Cria o próprio malware, certificados ou exploits.|Em geral ocorre fora da sua visão; acompanhe inteligência de ameaças.|001 Malware; 002 Certificados de assinatura de código; 003 Certificados digitais; 004 Exploits
T1588|Obtenção de capacidades|Compra, baixa ou rouba ferramentas, certificados e exploits prontos.|Em geral ocorre fora da sua visão; acompanhe inteligência de ameaças.|001 Malware; 002 Ferramenta; 003 Certificados de assinatura de código; 004 Certificados digitais; 005 Exploits; 006 Vulnerabilidades; 007 Inteligência artificial
T1589|Coleta de identidades da vítima|Reúne nomes, e-mails e credenciais vazadas de pessoas do alvo.|Contas da organização em vazamentos públicos.|001 Credenciais; 002 Endereços de e-mail; 003 Nomes de funcionários
T1590|Coleta de informações da rede da vítima|Reúne domínios, DNS, endereços e topologia do alvo.|Consultas incomuns ao seu DNS público.|001 Propriedades do domínio; 002 DNS; 003 Dependências de confiança da rede; 004 Topologia; 005 Endereços IP; 006 Equipamentos de segurança
T1591|Coleta de informações da organização|Reúne endereços, parceiros, horários e funções do alvo.|Excesso de detalhes internos em vagas e páginas públicas.|001 Locais físicos; 002 Relações comerciais; 003 Ritmo de trabalho; 004 Funções
T1592|Coleta de informações dos hosts da vítima|Reúne dados sobre hardware, software e configuração usados pelo alvo.|Páginas que coletam dados do navegador dos visitantes.|001 Hardware; 002 Software; 003 Firmware; 004 Configuração do cliente
T1593|Busca em sites e domínios abertos|Procura informações do alvo em redes sociais, buscadores e código público.|Segredos e dados internos em repositórios públicos.|001 Redes sociais; 002 Buscadores; 003 Repositórios de código
T1594|Busca em sites da própria vítima|Examina os sites do alvo em busca de contatos, tecnologias e arquivos.|Um visitante percorrendo todo o site de forma sistemática.
T1595|Varredura ativa|Sonda diretamente os sistemas do alvo pela rede.|Muitas conexões ou caminhos inexistentes de uma só origem.|001 Varredura de blocos de IP; 002 Varredura de vulnerabilidades; 003 Varredura com lista de palavras
T1596|Busca em bases técnicas abertas|Consulta DNS passivo, WHOIS, certificados e bases de varredura.|Não gera tráfego em seus sistemas; revise o que está exposto nessas bases.|001 DNS e DNS passivo; 002 WHOIS; 003 Certificados digitais; 004 CDNs; 005 Bases de varredura
T1597|Busca em fontes fechadas|Obtém dados do alvo em fontes pagas ou privadas.|Difícil de observar; monitore a venda de dados da organização.|001 Fornecedores de inteligência; 002 Compra de dados técnicos
T1598|Phishing para obter informações|Engana pessoas para obter dados ou credenciais, sem instalar nada.|Mensagens pedindo dados, códigos ou login.|001 Por serviço de terceiros; 002 Anexo direcionado; 003 Link direcionado; 004 Por voz
T1599|Travessia de fronteira de rede|Compromete equipamentos de borda para ligar redes que deveriam estar separadas.|Tráfego entre segmentos que a política proíbe.|001 Travessia de NAT
T1600|Enfraquecimento da criptografia|Reduz a força da cifra em equipamentos de rede.|Configuração de cifra alterada para opções mais fracas.|001 Reduzir o espaço de chaves; 002 Desativar hardware criptográfico
T1601|Modificação da imagem do sistema|Altera o sistema de equipamentos de rede.|Hash ou versão da imagem diferente do esperado.|001 Alterar a imagem; 002 Voltar a uma versão antiga
T1602|Dados de repositório de configuração|Obtém configurações de equipamentos, por exemplo via SNMP.|Leituras SNMP ou cópias de configuração de origem incomum.|001 SNMP (leitura da MIB); 002 Cópia da configuração do equipamento
T1606|Falsificação de credenciais web|Forja cookies ou tokens válidos para acessar aplicações.|Sessão ou token sem registro de emissão.|001 Cookies web; 002 Tokens SAML
T1608|Preparação de recursos|Publica malware, páginas e certificados antes de usá-los.|Páginas que imitam a organização em domínios novos.|001 Hospedar malware; 002 Hospedar ferramenta; 003 Instalar certificado digital; 004 Alvo para comprometimento ao navegar; 005 Destino de link; 006 Envenenamento de buscadores; 007 Envenenamento de resultados de IA
T1609|Comando de administração de contêiner|Executa comandos em contêineres por meio das ferramentas de administração.|docker exec ou kubectl exec por identidades incomuns.
T1610|Implantação de contêiner|Cria um contêiner para executar código ou contornar defesas.|Contêineres com imagem desconhecida ou privilégio excessivo.
T1611|Escape para o host|Sai do contêiner ou da máquina virtual e alcança o hospedeiro.|Contêiner privilegiado montando o disco do host.
T1612|Construção de imagem no host|Monta a imagem maliciosa na própria máquina, sem baixar algo já conhecido.|docker build em servidores de produção.
T1613|Descoberta de contêineres e recursos|Lista contêineres, pods, nós e serviços do cluster.|Listagens amplas à API do cluster por conta de serviço.
T1614|Descoberta da localização do sistema|Descobre país ou região da máquina.|Consultas a serviços de geolocalização por IP.|001 Descoberta do idioma do sistema
T1615|Descoberta de políticas de grupo|Lê políticas de grupo para achar caminhos de privilégio.|gpresult e leitura ampla do SYSVOL.
T1619|Descoberta de objetos em nuvem|Lista arquivos em armazenamento de nuvem.|Listagem de muitos buckets por uma identidade.
T1620|Carregamento reflexivo de código|Carrega código direto na memória, sem gravar em disco.|Memória executável sem arquivo correspondente.
T1621|Geração de pedidos de multifator|Bombardeia a pessoa com pedidos de aprovação até ela aceitar.|Muitos pedidos de segundo fator recusados em sequência.
T1622|Evasão de depurador|Detecta que está sendo depurado e muda de comportamento.|Programa que consulta a presença de depurador e encerra.
T1647|Modificação de arquivo plist|Altera arquivos plist do macOS para mudar a execução de programas.|Mudança em Info.plist de aplicativos.
T1648|Execução serverless|Usa funções e automações de nuvem para executar código.|Funções novas com permissões amplas.
T1649|Roubo ou falsificação de certificados de autenticação|Obtém certificados que permitem autenticar como outra identidade.|Certificados emitidos para nome diferente de quem pediu.
T1650|Compra de acesso|Adquire de terceiros um acesso já existente ao alvo.|Difícil de observar; monitore anúncios de acesso à organização.
T1651|Comando de administração em nuvem|Executa comandos em máquinas por serviços de gestão da nuvem.|Execução remota pela nuvem fora do processo normal.
T1652|Descoberta de drivers de dispositivo|Lista drivers para achar defesas ou falhas.|driverquery ou lsmod por programas incomuns.
T1653|Configurações de energia|Impede a máquina de hibernar, reiniciar ou desligar para manter o acesso.|powercfg e mudanças em suspensão sem justificativa.
T1654|Enumeração de logs|Lê registros do sistema e de segurança para obter informações úteis.|Exportação de logs por contas que não os administram.
T1657|Roubo financeiro|Obtém dinheiro por extorsão, fraude ou transferência indevida.|Mudança de dados bancários e pedidos urgentes de pagamento.
T1659|Injeção de conteúdo|Insere conteúdo malicioso no tráfego legítimo da vítima.|Redirecionamentos ou downloads inesperados em conexões sem cifra.
T1665|Ocultação de infraestrutura|Esconde servidores de controle de analistas e varreduras.|Destino que responde diferente conforme quem acessa.
T1666|Modificação da hierarquia de recursos na nuvem|Move ou cria contas e assinaturas para escapar das políticas.|Contas saindo da organização ou criadas sem pedido.
T1667|Bombardeio de e-mail|Inunda a caixa de entrada para esconder mensagens importantes ou atrapalhar o trabalho.|Centenas de inscrições e confirmações em minutos.
T1668|Controle exclusivo|Corrige falhas ou remove concorrentes para ser o único a manter o acesso.|Correções ou serviços desligados sem que a equipe tenha agido.
T1669|Redes Wi-Fi|Entra no ambiente conectando-se a redes sem fio abertas ou com credenciais válidas.|Dispositivos desconhecidos associados à rede sem fio.
T1671|Integração de aplicativos em nuvem|Usa integrações OAuth em serviços de nuvem para manter o acesso.|Aplicativos novos com consentimento amplo.
T1673|Descoberta de máquinas virtuais|Lista as máquinas virtuais de um host ou hipervisor.|esxcli ou vim-cmd listando máquinas fora de manutenção.
T1674|Injeção de entrada|Simula teclas ou cliques para agir como se fosse a pessoa.|Teclado USB novo digitando em velocidade irreal.
T1675|Comando de administração do ESXi|Executa comandos nas máquinas virtuais a partir do host ESXi.|Processos filhos do VMware Tools sem ação da equipe.
T1677|Execução em pipeline envenenado|Altera a esteira de CI/CD para executar código malicioso na construção.|Mudança nos arquivos da esteira vinda de colaborador externo.
T1678|Atraso na execução|Espera antes de agir para escapar de análises curtas.|Processos com longas esperas antes da atividade.
T1679|Exclusão seletiva|Poupa certos arquivos ou pastas para manter o sistema funcionando e evitar alarme.|Cifragem em massa que pula arquivos do sistema.
T1680|Descoberta de armazenamento local|Lista discos e volumes, com tamanho e espaço livre.|Consulta a volumes junto de outras descobertas.
T1681|Busca em dados de fornecedores de inteligência|Lê relatórios sobre si e sobre outros grupos para adaptar o ataque.|Não gera sinal em seus sistemas; presuma que indicadores públicos serão trocados.
T1682|Consulta a serviços públicos de IA|Usa IA pública para resumir e analisar informações do alvo.|Não gera sinal em seus sistemas; reduza a exposição pública.
T1683|Geração de conteúdo|Cria textos, imagens, áudio ou vídeo para enganar e dar credibilidade.|Material convincente de origem que não se confirma.|001 Conteúdo escrito; 002 Conteúdo audiovisual
T1684|Engenharia social|Manipula pessoas para liberar acesso, aprovar mudanças ou revelar dados.|Pedido urgente que foge do processo e evita confirmação.|001 Personificação; 002 Falsificação de e-mail
T1685|Desativar ou modificar ferramentas|Desliga ou altera antivírus, EDR, registros e outras proteções.|Agente de segurança que para de enviar dados.|001 Log de eventos do Windows; 002 Logs de nuvem; 003 Interface falsa da ferramenta; 004 Auditoria do Linux; 005 Limpar logs de eventos do Windows; 006 Limpar logs de Linux ou Mac; 007 Prejudicar defesas autônomas
T1686|Desativar ou modificar o firewall|Altera regras ou desliga o firewall para liberar tráfego.|Regras novas permissivas ou serviço de firewall parado.|001 Firewall de nuvem; 002 Firewall de equipamento de rede; 003 Firewall do Windows
T1687|Exploração para enfraquecer defesas|Explora falhas em produtos de segurança para prejudicá-los.|Travamento de ferramenta de segurança seguido de atividade nova.
T1688|Inicialização em modo seguro|Reinicia o Windows em modo seguro, em que muitas defesas não carregam.|bcdedit configurando safeboot.
T1689|Ataque de rebaixamento|Força o uso de versão ou protocolo antigo e menos seguro.|PowerShell 2 ou versões antigas de TLS em uso.
T1690|Impedir o registro do histórico de comandos|Desliga ou desvia o histórico para esconder o que foi executado.|HISTFILE apagado ou HISTCONTROL alterado.
T1696|Evasão de controles contra automação|Contorna CAPTCHAs e outras verificações que separam pessoas de robôs.|Muitos cadastros concluídos em ritmo regular.|001 Automatizar a solução de CAPTCHA; 002 Evitar o CAPTCHA
T1697|Roubo de senhas específicas de aplicativo|Obtém senhas de aplicativo, que dispensam o segundo fator.|Senha de aplicativo criada sem pedido da pessoa.
T1698|Injeção indireta de prompt|Esconde instruções em conteúdo que uma IA vai ler, como páginas e e-mails.|Assistente agindo por ordem contida em documento externo.
T1699|Injeção direta de prompt|Envia instruções maliciosas direto a uma IA para burlar suas regras.|Pedidos que tentam ignorar instruções anteriores.
T1700|Exfiltração por IA|Induz agentes de IA da organização a enviar dados para fora.|Agente acessando ou enviando dados fora da tarefa.
"""


def _load() -> tuple[dict[str, str], dict[str, tuple[str, str]]]:
    names, notes = {}, {}
    for line in TECHNIQUES.strip().splitlines():
        tid, name, what, watch, *subs = line.split("|")
        names[tid], notes[tid] = name, (what, watch)
        for sub in subs[0].split("; ") if subs else []:
            num, title = sub.split(" ", 1)
            names[f"{tid}.{num}"] = title
    return names, notes


NAMES, NOTES = _load()


def translate(data: dict[str, Any]) -> None:
    """Acrescenta o português sem perder o original. O que não tem tradução continua em inglês, com `pt` falso."""
    for t in data["tactics"]:
        t["original"] = t["name"]
        t["name"], t["about"] = TACTICS.get(t["id"], (t["name"], ""))
    for t in data["techniques"]:
        t["original"], t["pt"] = t["name"], t["id"] in NAMES
        t["name"] = NAMES.get(t["id"], t["name"])
        t["summary"], t["watch"] = NOTES.get(t["id"].split(".")[0], ("", ""))
        t["mitigations"] = [MITIGATIONS.get(m, m) for m in t["mitigations"]]
        t["platforms"] = [PLATFORMS.get(p, p) for p in t["platforms"]]
