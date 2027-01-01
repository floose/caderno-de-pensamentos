# Plano do projeto — Caderno de Pensamentos

## Objetivo

Construir um caderno de conhecimento offline para Macs Apple Silicon (`arm64`), distribuído como um aplicativo `.app` que aparece no Finder e pode ser aberto sem instalar Python ou dependências. Os textos e anexos ficam em um arquivo de base de dados criptografado, escolhido e aberto pelo aplicativo.

**Escopo de publicação definido em 2026-12-23:** uso pessoal e publicação do código no GitHub, sem finalidade comercial ou intenção de colocar o programa na App Store. A validação deve ser proporcional a esse uso em um Mac. Manter a assinatura necessária para comprovar o App Sandbox local. Publicação na loja, notarização e distribuição ampla estão fora do escopo atual. A publicação deverá excluir cofres reais, credenciais, caminhos pessoais, imagens particulares e logs que identifiquem a máquina.

## Versão 1.0 para instalação local

Consulte o [guia de instalação e validação](README.md) e a [memória da versão](MEMORIA_DO_PROJETO.md). O usuário confirmou o funcionamento da seleção em Documentos na build anterior. Repetir o ciclo completo na cópia instalada da 1.0. Os relatórios de dezembro identificam builds históricas. Os binários e logs anteriores foram arquivados em `../Lixo/` e os caminhos locais desses relatórios registram a disposição original.

## TODO — integridade de segurança e impacto no macOS

**Atualização de 2026-12-24.** A candidata `mvp-sandbox-20261224` contém o App Sandbox no executável principal. Suíte final de 318 casos aprovada. O [relatório de integração](RELATORIO_MVP_SANDBOX_2026-12-24.md) distingue os ensaios do bundle principal, das provas separadas e da fonte. A candidata visual anterior tinha 294 testes. A operação em um único Mac continua condicionada aos critérios abaixo antes de usar dados particulares.

**Decisão de fechamento do MVP:** manter o CPV1 e a política de senha vigente. Concentrar a implementação na integração do App Sandbox, preservar a rotina de robustez e realizar uma auditoria técnica do código criptográfico gerado com IA por dois agentes, um auditor técnico e um cético. Somente achados concretos da auditoria justificam novas correções criptográficas. Ajustes estéticos da UI e demais melhorias opcionais ficam para depois do MVP. A revisão preliminar de 2026-12-23 aprovou 20 testes criptográficos, cinco de liberação de sessão e o ensaio adicional de renovação do cabeçalho secretstream em 20 salvamentos.

### Requisito de integridade

Caderno de Pensamentos, bibliotecas nativas carregadas e subprocessos devem preservar arquivos e bibliotecas nativos do macOS, configurações do sistema, arquivos de outros aplicativos e o próprio bundle durante a execução. Leituras e carregamento de bibliotecas necessários ao funcionamento são permitidos. A proteção abrange criação, gravação, truncamento, exclusão, substituição, links, permissões e atributos. Restringir as escritas aos cofres e destinos de backup/restauração explicitamente autorizados, às preferências próprias e aos temporários/locks privados necessários. Imagens importadas são fontes de leitura. Manter a execução offline e sem privilégios administrativos, sem Full Disk Access ou exceções amplas de acesso ao sistema.

### Critérios de aprovação obrigatórios

| Critério | Condição de aprovação |
|---|---|
| Memory leaks | Nenhum vazamento detectado ou crescimento persistente de memória nos cenários definidos, após aquecimento e fechamento de cofres. Liberação de referências, widgets, imagens, descritores e processos próprios. Medir a tendência e o pico, com limites calibrados pelas medições e pelos recursos do Mac. A aprovação é restrita à cobertura dos ensaios, sem alegação absoluta de ausência de vazamentos. |
| App Sandbox | Contenção efetiva imposta pelo macOS, incluindo bibliotecas nativas e subprocessos. Zero modificações indevidas e zero tentativas inesperadas de escrita fora dos destinos autorizados. As tentativas deliberadas realizadas pelos testes devem ser recusadas e os arquivos sintéticos devem conservar sua integridade. |
| Auditoria criptográfica | Dois pareceres independentes sobre a implementação CPV1 em relação à especificação, aos contratos das bibliotecas e aos testes com backend real. Achados críticos/altos confirmados devem ser resolvidos e revalidados. Documentar limitações e demais achados com prioridade proporcional ao uso pessoal. |

### Sequência de implementação e validação

1. **Prova de conceito do App Sandbox**

   - [x] Preparar a prova de conceito separada, executar como usuário comum com SIP ativo e confirmar o sandbox efetivo pelo container, assinatura e recusas do macOS.
   - [x] Primeira prova de conceito executada em 2026-12-23. Bundle separado `CadernoSandboxProbe.app` assinado ad hoc com entitlement único, assinatura profunda validada, SIP ativo e home do container confirmado. Smoke empacotado Tk/Pillow/CPV1 aprovado e janela encerrada. Uma abertura nativa para escrita em alvo sintético externo foi recusada com `EPERM`; os bytes e permissões do alvo permaneceram iguais. Seis testes dos controles da prova aprovados. Roteiro reproduzível na memória. Integração ao bundle principal concluída em 2026-12-24. Conferência visual no Monitor de Atividade pendente.

2. **Comprovar o bloqueio de modificações indevidas**

   - [x] Testar recusas no próprio processo sandboxed, incluindo chamadas nativas de abertura/gravação, truncamento, rename, unlink, mudança de permissões e atributos, escapes por links e caminhos relativos. Usar alvos sintéticos fora do container, comparar bytes/hashes, modos e atributos antes/depois e exigir recusa pelo macOS e preservação integral. Validar também operações legítimas. Nunca usar arquivos nativos reais como alvos de escrita dos ensaios.

3. **Integrar todas as funcionalidades à contenção e auditar I/O**

   - [x] Assinar a candidata principal com App Sandbox e escrita em arquivos selecionados. O painel nativo autoriza uma pasta para cofres e backups, com escopo limitado no navegador Tk. O salvamento atômico usa temporário no mesmo diretório. A autorização da pasta externa é renovada por painel na reabertura. Importar imagens pelo painel de arquivo individual. Preservar o fluxo sintético da fonte.
   - [ ] Verificar fisicamente a concessão de acesso no painel nativo do pacote principal e a reabertura após reiniciar. Roteiro reproduzível em `./testar_ui.command --sandbox` e no relatório.

   - [x] Documentar as principais rotas de I/O, os destinos permitidos e o alcance dos testes. Conferir os entitlements, o container da prova, as autorizações em código e a preservação da persistência atômica. O rastreio dinâmico completo permanece na tarefa de monitoramento abaixo.
   - [x] Integrar o painel nativo para autorização de pasta e seleção de arquivo de imagem isolado. Solicitar a pasta novamente ao reiniciar a base externa. Manter a transação e os temporários restritos ao mesmo diretório autorizado, com o CPV1 independente do mecanismo de autorização. Bookmarks persistentes ficam adiados.
   - [ ] Monitorar I/O do processo principal e auxiliares com ferramenta do macOS, como `fs_usage`, desde a inicialização até o encerramento. Classificar leitura, tentativas recusadas, modificações e destinos resolvidos, inclusive `dir_fd` e chamadas nativas. Registrar eventos com atribuição, verificar cobertura e possíveis perdas, preservar logs locais sanitizados. Investigar toda operação inesperada. A autorização do observador de testes é independente dos privilégios do Caderno.

4. **Testar vazamentos de memória e robustez**

   - [x] Completar 100 ciclos de abertura, edição, imagens, preview, gravação e fechamento em processo único. Tamanhos úteis de 1, 10, 50 e 100 MB. Foram executadas duas baterias e um diagnóstico de 20 ciclos adicionais com pausas, sempre com dados sintéticos.
   - [x] Inspecionar alocações Python e nativas com `tracemalloc`, `leaks`, `vmmap` e `sample`. A contagem de comandos e imagens permaneceu constante na bateria final. Atribuição parcial dos blocos nativos a Tk e CoreText registrada no relatório.
   - [ ] Concluir a decisão sobre os resíduos detectados por `leaks`. Em repouso foram registrados 17.952 bytes nos ciclos 1, 10 e 20. A estabilidade nesses pontos sustenta um parecer limitado aos ensaios e ainda deixa em aberto o critério estrito do projeto.
   - [ ] Realizar ensaio prolongado de até 8 h, com períodos de atividade e repouso. Medir memória, CPU, I/O, temporários e processos residuais. Calibrar os limites de execução pelas medições do MVP e recursos disponíveis, sem esgotar RAM ou disco do Mac. Simular falta de espaço em área/volume sintético limitado, falhas de persistência e interrupções apenas dos processos próprios. Conferir preservação, reabertura e limpeza. Fechar todas as janelas de teste.

5. **Reexecutar regressões e validar o pacote de uso pessoal**

   - [x] Candidata sandboxed conferida com manifesto, assinatura do pacote, 318 regressões aprovadas com PyNaCl, provas de contenção e GUI, pins Python consultados na OSV, ZIP extraído idêntico e inicialização do executável distribuído. Limites e aviso do Pillow no relatório.

   - [ ] Concluir o aceite físico do bundle principal pelo painel nativo e verificar instalação limpa, registrando as limitações do Mac atual sem VM. Revisar a cobertura das bibliotecas nativas e acompanhar o aviso moderado do Pillow.

6. **Auditoria criptográfica por dois agentes**

   - [x] Aplicar a auditoria prevista em [`Plano_de_desenvolvimento_criptografia.md`](Plano_de_desenvolvimento_criptografia.md#auditoria-criptográfica-para-fechamento-do-mvp) sobre a mesma versão do código, com análise independente de um auditor técnico e um agente cético. Reutilizar os testes existentes e acrescentar regressões quando um achado concreto justificar.

7. **Fechamento do MVP**

   - [x] Consolidar o relatório dos dois agentes e as evidências de memória, contenção, regressões e validação da distribuição em [`RELATORIO_MVP_SANDBOX_2026-12-24.md`](RELATORIO_MVP_SANDBOX_2026-12-24.md).
   - [ ] Decidir a liberação após revalidar o painel externo, a contenção de I/O, os resíduos de memória e os demais critérios físicos. Continuar trabalhos recuperáveis, registrar falhas e pedir uma decisão ao usuário se surgir um problema grave. Retomar os ajustes estéticos posteriormente.

Fontes técnicas para a próxima etapa: [App Sandbox](https://developer.apple.com/documentation/security/protecting-user-data-with-app-sandbox), [acesso a arquivos no App Sandbox](https://developer.apple.com/documentation/security/accessing-files-from-the-macos-app-sandbox), [System Integrity Protection](https://support.apple.com/en-us/102149), [monitoramento de I/O](https://developer.apple.com/library/archive/documentation/Performance/Conceptual/power_efficiency_guidelines_osx/MinimizingIO.html) e [análise de memória](https://developer.apple.com/videos/play/wwdc2024/10173/). Conferir a cobertura demonstrada e as condições de aceite restantes no relatório atual.

## Resultado histórico da auditoria — 2026-11-04

Baseline `47fa106`, revisão desenvolvedor/cético em GPT 6.1 Sol High. A suíte passou com **209 testes, sem skips/xfails**, mas o parecer daquele checkpoint foi **reprovado para dados particulares**: foi reproduzido salvamento bem-sucedido de um cofre que não reabre por divergência de limites totais, além de alocação MathText anterior à guarda de pixels. O smoke fonte atingiu timeout com diálogos aninhados; o filtro isolado preservou o rascunho. Relatório histórico arquivado e recuperável por `git show f3be2c0:REVISAO_SOL_HIGH.md`.

**Atualização CPV1 — 2026-11-08:** a correção autorizada do limite de escrita/leitura foi aplicada nos limites documentados e aprovada pelo cético. O candidato passou 245 testes; os arquivos aplicados à fonte são idênticos e suas 36 regressões de capacidade passaram novamente na fonte principal. Detalhes em [`Plano_de_desenvolvimento_criptografia.md`](Plano_de_desenvolvimento_criptografia.md). Naquele checkpoint, MathText, eventos Tk e validação do `.app` permaneciam pendentes; a retirada de MathText foi posteriormente autorizada; o parecer global para uso particular permanece reprovado.

## Decisões já tomadas

- [x] Priorizar uma base criptografada em arquivo, em vez de depender do armazenamento do navegador.
- [x] Restringir a primeira versão do aplicativo ao macOS.
- [x] Entregar o programa como aplicativo `.app` visível no Finder, sem exigir instalação de Python.
- [x] Usar Python como linguagem principal do programa.
- [x] Usar Tkinter como toolkit da interface gráfica.
- [x] Definir Apple Silicon (`arm64`) como arquitetura da primeira versão; Intel fica fora do escopo inicial.
- [x] Definir macOS 14 Sonoma como versão mínima da primeira versão.
- [x] Definir o uso pessoal e a publicação do código no GitHub, sem lançamento na App Store.
- [x] Não fazer commits sem autorização.

## Decisões pendentes

- [x] Escolher o toolkit da interface gráfica: Tkinter.
- [x] Selecionar o formato CPV1 e a biblioteca PyNaCl/libsodium; ver [`Decisao_de_arquitetura_cofre.md`](Decisao_de_arquitetura_cofre.md).
- [x] Medir Argon2id no runtime Python e no `.app` arm64 atual; avaliação em Macs mais lentos continua pendente.
- [x] Definir a distribuição inicial para uso próprio/testes e publicação do código no GitHub. Assinatura Developer ID e notarização ficam fora do escopo atual; a assinatura local necessária ao App Sandbox será validada no pacote.
- [x] Definir macOS 14 Sonoma como versão mínima do sistema.
- [x] Verificar que Tkinter, `_tkinter`, Tcl e Tk estão disponíveis no runtime Python.org usado pelo projeto.
- [x] Confirmar que o executável e as dependências nativas principais da build atual são `arm64`; validação em uma máquina limpa continua pendente.

## Etapas do projeto

### 1. Fechar requisitos e arquitetura

- [x] Ler o contexto inicial e inspecionar o protótipo web anterior, arquivado fora do checkout em 2026-12-23.
- [x] Escolher macOS e aplicativo `.app` como primeiro alvo.
- [x] Definir a versão mínima como macOS 14 Sonoma.
- [x] Produzir e validar a build arm64 anterior do empacotamento `.app` com probes sintéticos de backend e UI; o usuário confirmou o aceite físico com perfil e cofre sintéticos. O aceite físico não cobre as mudanças posteriores. A build candidata de 2026-12-22 passou no smoke empacotado, incluindo o calendário.
- [x] Usar um runtime Python com Tcl/Tk 8.6 incluído; não depender do Tcl/Tk antigo fornecido pelo sistema.
- [x] Fazer um protótipo curto da interface Tkinter antes de migrar as funções.
- [x] Definir o fluxo de abertura e seleção de bases descrito abaixo.
- [x] Compactar e abrir uma prova do `.app` em outro local no Mac atual; a nova build arm64 passou no smoke empacotado. Naquele marco, interação física e instalação limpa ainda estavam pendentes; o aceite físico da build anterior foi concluído depois e está registrado abaixo.

#### Fluxo de abertura e seleção de bases

- **Criar base** e **Escolher base** começam em Documentos, independentemente da última pasta. O perfil sintético tem prioridade. O pacote usa o painel nativo para autorizar uma pasta e limita o seletor à pasta escolhida. Ao reiniciar, a última base externa exige nova autorização da pasta de origem.
- Ao iniciar, informar qual foi a última base acessada e tentar localizar o arquivo salvo como último caminho utilizado.
- Se o arquivo existir, pedir a senha e tentar desbloqueá-lo. Nunca guardar a senha nem a chave nas preferências ou no aplicativo.
- Guardar somente o caminho da última base nas preferências locais do usuário, fora do pacote do aplicativo e da base criptografada.
- Se a base não for encontrada (por exemplo, se foi movida ou está em um pendrive desconectado), informar que ela não foi localizada e permitir escolher uma base existente em uma janela de arquivos ou criar uma nova.
- Senha incorreta, arquivo inválido ou falha de integridade devem produzir mensagens claras sem substituir nem modificar a base.
- Para criar uma base, pedir nome, local do arquivo, senha e confirmação; atualizar o caminho da última base somente após criação bem-sucedida.
- Após abrir ou criar uma base com sucesso, atualizar o caminho da última base. A pessoa pode escolher outra base a qualquer momento pelo aplicativo.

### 2. Projetar o arquivo criptografado

- [x] Definir formato versionado, KDF, cifra autenticada, serialização e limites iniciais — ver [`Decisao_de_arquitetura_cofre.md`](Decisao_de_arquitetura_cofre.md).
- [x] Implementar um núcleo de cofre isolado da interface — protótipo em `src/caderno/vault/`.
- [x] Exercitar o backend PyNaCl real com fixtures sintéticas, inclusive um milhão de palavras e imagens.
- [x] Testar corrupção, salvamento/reabertura e troca de senha pelo backend criptográfico real com fixtures sintéticas; medir Argon2id no runtime Mac atual. Resultados e limites em [`Plano_de_desenvolvimento_criptografia.md`](Plano_de_desenvolvimento_criptografia.md).
- [x] Validar automaticamente o ciclo integrado de cofre pela UI Tk empacotada e medir Argon2id no runtime PyInstaller. O probe usa o modal de senha real e gera Enter no campo; o `.app` principal também iniciou em perfil sintético. Naquele marco, interação física e instalação limpa continuavam pendentes; o aceite físico da build anterior foi concluído posteriormente. A instalação limpa continua sendo gate antes de uso com dados pessoais.
- [x] Integrar o cofre com texto, coleções, hashtags, favoritos, datas, anexos por arquivo e backup/restauração na UI. O calendário passou no ensaio Tk da fonte e no runtime empacotado de 2026-12-22.
- [x] Definir backup v1 como cópia CPV1 byte a byte e restauração autenticada para um arquivo novo, sem sobrescrita; migração de versões continua pendente.
- [ ] Comunicar claramente que uma senha perdida não permite recuperar o conteúdo.

### 3. Implementar o núcleo do aplicativo

- [x] Criar a estrutura Python e separar interface, domínio, criptografia e persistência.
- [x] Implementar criar/abrir cofre e desbloquear com senha.
- [x] Implementar a lembrança do caminho da última base e os fluxos de base localizada, ausente, movida, inválida e criação de nova base; os probes empacotados atuais passaram nos caminhos sintéticos cobertos.
- [x] Implementar salvamento explícito no arquivo aberto, com rascunhos locais, proteção ao fechar/trocar e tratamento de falhas.
- [x] Implementar exportação byte a byte de CPV1 e restauração autenticada para arquivo novo, sem sobrescrita. A UI resolve rascunhos, pede a senha do backup e ativa a cópia restaurada somente após sucesso.
- [x] Implementar no núcleo a alteração de senha por recriptografia, sem gravar conteúdo em claro; `VaultSession.change_password` e os testes reais de senha nova/antiga estão concluídos. A interface para solicitar e confirmar a nova senha ainda não foi implementada.

### 4. Migrar as funções do caderno

- [x] Implementar criação, leitura e edição de notas.
- [x] Implementar exclusão de notas com confirmação explícita, resolução anterior de rascunhos (salvar/descartar/cancelar) e remoção dos anexos referenciados no mesmo snapshot cifrado. Falhas de salvamento preservam a nota; a UI esclarece que o Caderno não pode desfazer a ação.
- [x] Implementar rascunhos e organização por coleção e hashtag.
- [x] Implementar busca por título, conteúdo, coleção e hashtags; a consulta é temporária, combina todos os termos e preserva o rascunho enquanto filtra.
- [x] Implementar filtros temporários por coleção e hashtag, combináveis com a busca.
- [x] Filtrar notas ao clicar numa coleção da barra lateral, realçar a coleção ativa e limpar o filtro ao clicar nela de novo; manter o rascunho e os demais filtros. Mostrar o cursor de mão nos controles ativos, nas coleções e nas miniaturas que abrem imagens.
- [x] Implementar opções de ordenação por data de edição, criação e título, em ambos os sentidos.
- [x] Implementar favoritos persistentes no editor, protegidos por salvar/descartar/cancelar, e filtro combinável com coleção, hashtag e busca.
- [x] Implementar modo de foco que expande a escrita na janela atual e restaura a navegação sem perder o rascunho.
- [x] Aplicar margens laterais na cor do editor ao editor e à barra de rolagem, sem linha de contorno, no modo expandido; restaurar o contorno ao sair e dar suporte a Enter do teclado numérico. Testes unitários e probe Tk real cobrem os estados.
- [x] Exibir datas de criação e última modificação no editor e proteger botões contra compressão horizontal com largura mínima e quebra de nomes longos de coleção.
- [x] Adicionar ⌘N para criar nota na coleção selecionada, ⌃⌘E para alternar o modo de foco, o atalho no rótulo do botão, Enter no campo de senha e horário às datas do editor.
- [x] Implementar editor e visualização Markdown com blocos de código; preservar o corpo armazenado sem alterar o schema. HTML ativo não é executado, links não navegam e imagens externas não são carregadas. Fórmulas permanecem literais, inclusive seus delimitadores. MathText e renderização/listagem de funções matemáticas foram retirados do MVP por decisão do usuário; não há rasterização nem cache de expressões.
- [x] Atualizar a identidade visual com o ícone fornecido pelo usuário, no cabeçalho e no Dock, e retirar a navegação lateral estática. Preferências futuras ficam adiadas; favoritos, ordenação, coleções e ações do cofre continuam disponíveis pelos controles reais. A atualização visual de 2026-12-23 passou 294 testes e os ensaios Tk fonte/empacotado; ícone, extração do ZIP e inicialização do pacote foram conferidos. O pacote separado `mvp-icon-20261223` preserva o MVP anterior, com evidências em `build/auditoria/mvp-icon-20261223/`.
- [x] Criar a variante transparente da marca, por decisão do usuário, com alpha preservado no recurso PNG e no ICNS do Dock. A candidata vigente `mvp-transparent-20261223` passou 294 testes, ensaios Tk fonte/empacotado e extração/inicialização do ZIP, com evidências em `build/auditoria/mvp-transparent-20261223/`. A verificação física pelo usuário continua pendente.
- [x] Implementar inclusão e remoção de imagens PNG, JPEG, GIF e WebP por arquivo, como rascunho e salvamento no mesmo snapshot cifrado da nota. A UI rejeita links simbólicos, arquivos especiais, formato inválido, arquivos acima de 8 MiB e imagens acima de 12 MP; miniaturas ficam apenas em memória. O smoke Tk empacotado verificou seleção, miniatura e persistência sintéticas em 2026-11-02.
- [ ] Aceite manual pendente no app empacotado e pela janela real: colar PNG/TIFF por `NSPasteboard`; confirmar ⌘V/Ctrl+V, colagem de texto intacta, modo expandido, limites e inclusão somente após salvar. A suíte focada (214 testes) e o build-only arm64 com probes empacotados passaram em 2026-12-27.
- [ ] Aceite manual do renomeio de imagem: confirmar que PNG/JPEG/GIF/WebP mantêm extensão e visualização, que uma extensão incompatível é recusada, e que o novo nome só persiste após salvar e reabrir. A persistência usa `filename`/`media_type` existentes no descritor CPV1 e mantém ID e bytes; sem migração de schema.
- [x] Concluir a validação automatizada do calendário baseado na data local de criação na fonte e no smoke PyInstaller. Os ensaios de 2026-12-22 retornaram do fluxo modal e preservaram o rascunho.
- [ ] Revisar acessibilidade e mensagens de erro no aceite físico. O fechamento automatizado por janela, menu Aqua e atalho com as três escolhas de rascunho passou nos dois runtimes.

### 5. Testar e proteger os dados

- [x] Criar testes automatizados do núcleo para criptografia, schema, persistência, senha e integridade do arquivo; resultados atuais e lacunas estão em [`Plano_de_desenvolvimento_criptografia.md`](Plano_de_desenvolvimento_criptografia.md).
- [x] Cobrir criação, edição, salvamento, reabertura e senha incorreta/correta pela `CadernoApp` em probe Tk empacotado; o probe gera Enter no campo real de senha.
- [x] Cobrir seleção, validação, rascunho, salvamento/reabertura e preservação dos anexos de outras notas em testes; exercitar o seletor real e persistência no smoke Tk empacotado.
- [ ] Exercitar anexos com interação física no bundle principal.
- [x] Validar o calendário no smoke Tk empacotado: seleção, limpeza e cancelamento retornaram ao loop, com janela fechada, grab liberado, filtro combinado e rascunho preservado em 2026-12-22. O aceite físico permanece pendente.
- [x] Criar testes de regressão para backup/restauração: integridade, ausência de plaintext, senhas antigas, destino existente, cancelamentos, conflitos, symlinks, FIFO, falha de gravação e ativação na UI. Migração continua pendente.
- [x] Testar no núcleo falha pré-replace, retry e erro simulado de `fsync` do diretório.
- [x] Cobrir exclusão de nota e anexos, escolhas para rascunho pendente, cancelamento, persistência/reabertura e falha de salvamento; o smoke Tk empacotado também percorre a confirmação real.
- [ ] Testar no `.app` falta de espaço, encerramento inesperado e recuperação após falha.
- [ ] Confirmar que nenhum texto ou imagem em claro é gravado fora do cofre.
- [x] Testar backup e restauração com fixture sintética pela API, callbacks e janela Tk empacotada.
- [x] Testar troca de senha real no backend com fixture sintética.
- [x] Testar na fonte a inicialização com a última base presente, ausente ou movida, escolha manual, senha incorreta e cancelamento; a criação de base passou no integrado fonte/empacotado. O probe de 2026-12-22 confirmou que as preferências persistem somente o caminho. A auditoria global de gravações e o aceite físico da inicialização empacotada permanecem pendentes.

### 6. Empacotar e validar no macOS

- [x] Gerar uma prova local do `.app` independente do Python instalado na máquina, com PyInstaller em modo `onedir` e `--windowed`; isso ainda não conclui a validação de distribuição.
- [x] Compactar a prova do `.app` em ZIP, extrair em outra pasta e abrir o executável sem instalador no Mac atual. Essa validação foi de uma build anterior; repetir após reconstruir o app principal com o código atual continua pendente.
- [ ] Avaliar `--onefile --windowed` somente se um executável único for requisito literal após prototipagem; verificar o custo de extração e inicialização.
- [ ] Testar em uma instalação limpa do macOS dentro das versões suportadas.
- [x] Validar a prova inicial em Apple Silicon no Mac atual. macOS 14, versões antigas e outros Macs ficam adiados para distribuição; instalação limpa permanece pendente e é gate antes de usar dados pessoais.
- [ ] Verificar abertura por duplo clique no Finder e acesso aos arquivos escolhidos.
- [x] Medir tamanho da prova inicial (~27 MB no `.app`, ~13 MB no ZIP) e corrigir problemas encontrados. Uma build anterior à integração Markdown/MathText ocupava ~33 MB; a build histórica com renderização matemática ocupava ~73 MB. A candidata `mvp-20261222` tem ZIP de 20.846.888 bytes, com extração conferida. Aceite físico e instalação limpa continuam pendentes.
- [x] Decidir sobre assinatura Developer ID e notarização Apple. Adiadas para uma eventual distribuição futura. A assinatura local com App Sandbox permanece no TODO de integridade.
- [ ] Preparar instruções de uso, cópia de segurança e atualização do aplicativo.

#### Organização local dos artefatos — 2026-11-04

`build/` ocupa ~589 MB; ~380 MB estão separados em `build/LIXO/macos-arm64/`, sem exclusão nem liberação de espaço. Foram movidos diretórios executáveis duplicados, smoke antigo, probes e intermediários `work-*`. O app principal (`dist/Caderno.app`) e o smoke atual (`ui-smoke-dist/CadernoUISmoke.app`) permanecem nos caminhos usuais, com ~73 MB cada. O script de build regenera os probes e intermediários. Todo esse conteúdo é ignorado pelo Git.

#### Opções simples de empacotamento

1. **Recomendação inicial — `.app` PyInstaller `onedir` em ZIP:** coleta o runtime Python e as dependências no pacote `.app`; o ZIP facilita copiar o aplicativo sem instalador. O `.app` é internamente um pacote (diretório especial), embora apareça como um item no Finder. É a opção mais simples para inspecionar e depurar.
2. **`.app` em imagem de disco (`.dmg`):** entrega visual familiar no macOS, mas acrescenta criação e validação; não é necessária para uso próprio/testes.
3. **Executável único com `--onefile --windowed`:** produz um `.app` que extrai componentes temporários ao iniciar. PyInstaller considera essa combinação possível, mas não recomendada para macOS pelo custo de extração e limitações de assinatura com sandbox. Manter como alternativa somente se os testes mostrarem vantagem para uso em pendrive.

Produzir o pacote em um Mac arm64, validar as arquiteturas das dependências e testar a abertura após extrair o ZIP em outro local. A distribuição inicial é para uso próprio/testes, sem assinatura Developer ID ou notarização.

#### Histórico das provas do `.app` arm64

Os registros abaixo descrevem checkpoints anteriores. O estado vigente está em “Acompanhamento” e na memória; resultados históricos não validam automaticamente a UI atual.

- Build reproduzível em [`scripts/build_macos_app.command`](scripts/build_macos_app.command), com entry point em [`scripts/packaged_entry.py`](scripts/packaged_entry.py); artefatos ficam em `build/macos-arm64/`, ignorado pelo Git.
- PyInstaller não encontrou sozinho as importações tardias do cofre. A build precisa coletar `nacl` e `cffi`; sem isso, faltaram primeiro `_sodium.abi3.so` e depois `_cffi_backend`.
- Empacotar `src/caderno/__main__.py` como script isolado perdeu o contexto do pacote e falhou com `No module named 'ui'`. O entry point dedicado chama `caderno.__main__.main()`.
- No macOS 26.6.2 arm64, Python 3.13.7 e PyInstaller 6.22.3, o `.app` de prova foi gerado com cerca de 27 MB. O executável, `_sodium`, `_cffi_backend` e `_tkinter` são arm64; Tcl/Tk foi incluído. A janela inicial do app abriu pelo LaunchServices.
- [`scripts/package_vault_smoke.py`](scripts/package_vault_smoke.py), compilado como executável auxiliar com as mesmas coletas, criou, abriu, editou, salvou e reabriu um cofre sintético com backend real. Isso valida a coleta nativa e o ciclo CPV1 nesse runtime empacotado, mas ainda não exercita esse ciclo através da UI do próprio `.app`.
- [`scripts/package_ui_smoke.py`](scripts/package_ui_smoke.py) roda `CadernoApp`, `PathDialog` e widgets Tk reais em um app auxiliar PyInstaller: exercita cancelar e submeter caminhos sintéticos ao criar e reabrir uma base, salva notas favoritas e não favoritas, aplica o filtro pelo modal real e confirma conteúdo/coleção/hashtags/favorito após reabrir. O build chama o probe via LaunchServices e falha se o marcador de sucesso não for gravado. A janela principal do `.app` foi aberta visível em perfil sintético; o probe automatiza callbacks e métodos de diálogo no runtime empacotado, não cliques ou digitação física na janela principal.
- Um aceite separado da UI do código-fonte passou em janela Tk real com cofre CPV1 sintético: criação de coleção pelo callback, edição de nota, `⌘S` gerado no campo de hashtags, `Escape` com Cancelar e Descartar, e fechamento/reabertura com coleção e hashtags preservadas. A janela reportou estado normal e visível. O nome da coleção foi fornecido pelo harness ao diálogo; a interação física com o diálogo não foi validada. O usuário confirmou também o ciclo físico pelo bundle `.app` arm64 com perfil sintético em 2026-10-31; esse aceite precede as mudanças atuais de compactação e fechamento.
- O `.app` foi compactado em ZIP (~13 MB), extraído em outra pasta temporária e seu executável arm64 foi iniciado no Mac atual; a janela bloqueada ficou visível e normal. O executável declara `minos 11.0`, mas isso não valida essa versão nem macOS 14.
- A pedido do usuário, não faremos downgrade nem testaremos sistemas antigos nesta etapa; o alvo planejado macOS 14 permanece documentado, mas sua validação, duplo clique no Finder e compatibilidade em outros Macs ficam adiados até a distribuição ser relevante. A instalação limpa continua pendente e precisa passar antes de dados pessoais. O smoke Tk fonte agora aciona o botão Fechar base e o modal real; falta repetir o aceite físico na fonte corrigida e na nova build `.app`.
- A revisão cética reproduziu defeitos de UI que foram corrigidos com regressões: o seletor recebe `⌘S`/`Escape`; rótulos permanecem únicos mesmo com colisões entre sufixos gerados e nomes literais; tentativas de criar nomes duplicados mostram alerta e não persistem outra coleção.
- Alertas de erro/aviso/informação e a entrada de nome de coleção usam `Toplevel` próprios do app, com estilo compartilhado e confirmação/cancelamento por teclado. Senha e alterações pendentes também usam modais próprios. A suíte cobre tema, modalidade e atalhos; o usuário confirmou a aparência do alerta de duplicidade. O novo modal de texto deve ser conferido pela janela real via `testar_ui.command`.
- Os seletores de abrir/criar base e coleção agora são janelas do próprio app, sem `filedialog` ou `ttk`; a navegação permite filtrar `.cpv` e respeita a raiz do perfil sintético. As preferências selecionam o diretório convencional de cada plataforma, com override para testes.
- Validação registrada em 2026-11-01: a suíte completa passou com 157 testes, sem skips (108 focados de UI e 49 do cofre). O smoke Tk real da fonte invoca Fechar base e conduz o modal real para Cancelar, Descartar e Salvar; cobre a saída do modo expandido e a troca entre cofres. Isso reproduziu uma `TclError` ao fechar depois do modo expandido; corrigiu-se a ordem de remontagem dos painéis. O smoke também encontrou coleção residual de outro cofre marcada como alteração em um editor novo; a troca de sessão agora a limpa. `git diff --check` e compilação sintática passaram. A build PyInstaller arm64 anterior passou no probe CPV1 e no smoke Tk empacotado com `PathDialog` real, favoritos e persistência, mas ainda não contém as correções atuais. Argon2id no runtime empacotado: 3 amostras, mediana 2,1689 s; RSS máximo de 311.033.856 B inclui o runtime e não isola a KDF. O usuário confirmou o ciclo físico do bundle anterior em perfil sintético; a confirmação manual da fonte atualizada e a nova build continuam pendentes. A instalação limpa permanece pendente.

### Processo de desenvolvimento da UI e das funcionalidades

**Régua proporcional de testes:** durante uma mudança, executar primeiro o conjunto focado na regra alterada e regressões prováveis, sem repetir a suíte completa em cada ajuste. Rodar a suíte completa antes de integração ou build de versão e para mudanças transversais, de persistência, segurança ou contratos compartilhados. Consolidar testes redundantes quando não protegem cenários de falha diferentes; preservar cobertura forte do cofre, integridade de dados e fluxos de salvar/anexar/remover. Toda mudança de UI mantém roteiro curto na janela real e perfil sintético em `testar_ui.command`; registrar separadamente testes, probes/build e aceite manual.

**Estratégia escolhida: fatias verticais por fluxo.** Cada entrega completa uma tarefa de ponta a ponta — interface, estado da aplicação e chamada ao cofre — para obter feedback de integração cedo. Foram consideradas duas alternativas: construir todas as telas com dados falsos antes de conectá-las, o que pode afastar o comportamento da API real; ou implementar o domínio de todas as funções antes da UI, o que atrasa o feedback de uso. Ambas podem servir a protótipos curtos, mas não serão o fluxo principal.

**Branch de trabalho:** `feature/ui-vault-integration`, criada a partir de `feature/vault-encryption`. A `main` permanece preservada durante a implementação. A integração com a `main` será feita em etapas revisáveis, após autorização explícita.

**Dados de desenvolvimento:** usar somente fixtures sintéticas versionadas, como `tests/fixtures/cofre_exemplo.json` e `tests/fixtures/pixel.png`. Não usar as imagens locais ignoradas de `tests/fixtures/imagens/` na UI, pois podem conter material privado. O contrato previsto é usar a fachada `caderno.vault`. Há uma divergência no código atual: `_validate_image_attachment` importa `MAX_AGGREGATE`, `MAX_ATTACHMENT` e `MAX_ATTACHMENTS` de `caderno.vault.codec`. Rever a exposição desses limites pela API pública quando o desenvolvimento for retomado.

**Ordem das fatias:**

1. Criar, selecionar, abrir e fechar base; tratar base ausente, senha incorreta e arquivo inválido; guardar apenas o último caminho.
2. [x] Listar, criar, editar e excluir notas; salvar, fechar e reabrir sem perder conteúdo. Exclusão associada a anexos e confirmação de rascunhos foi coberta por testes.
3. [x] Organizar notas em coleções e hashtags; suportar rascunhos, favoritos persistentes, modo de foco e exibição de datas e horários.
4. [x] Buscar, filtrar e ordenar notas; editor e visualização Markdown também foram implementados.
5. [x] Anexar e visualizar imagens pela UI. Calendário implementado no código; smoke empacotado ainda não validado após a mudança para callbacks.
6. [x] Completar backup/restauração v1; a troca de senha na interface entrou na 1.4.5; seguem pendentes acessibilidade e aceite físico do fechamento do aplicativo.

**Ponto de retomada — 2026-12-22:** a candidata `mvp-20261222` foi reconstruída e passou nos ensaios automatizados de sessão, integração Tk fonte/empacotado, capacidade e inicialização. O relatório [`RELATORIO_MVP_2026-12-22.md`](RELATORIO_MVP_2026-12-22.md) registra o pacote, as validações, ocorrências corrigidas e critérios restantes. Uso com dados particulares continua condicionado ao aceite global.

### Sequência para MVP com dados reais

Consenso com o cético em 2026-11-08, atualizado pelo requisito do usuário em 2026-11-14: uso individual, offline, em um Mac, arquivo local e CPV1 com até 100 MB úteis de textos e imagens, sem contar estrutura. O alerta e os limites estão em [`Plano_de_desenvolvimento_criptografia.md`](Plano_de_desenvolvimento_criptografia.md). Preservar texto, organização, busca, imagens e backup; validar todos os fluxos oferecidos.

1. **Limpar sessão — implementado, PASS gráfico inicial:** liberar anexos, miniaturas, rótulos, widgets e dados do editor ao fechar ou efetivar troca de base. Cancelar troca mantém a sessão ativa e seu rascunho. Não há promessa de zeroização física da memória. Repetir o aceite na build final após as correções desta entrega.
2. **Estabilizar Tk:** testar navegação/calendário, salvar/descartar/cancelar, erros de capacidade/gravação e fechamento por janela, menu e `⌘Q`. Usar estado real, testes que detectem perda de texto e roteiro na janela em `testar_ui.command`.
3. **Validar recuperação:** provocar falhas de I/O e encerramento abrupto com cifra real. Deve restar versão anterior ou nova autenticável; criação pode ficar ausente antes de publicar. Resíduos devem ser cifrados, privados e nunca ativados automaticamente; o ensaio não comprova resistência a corte físico de energia.
4. **Auditar gravações e dependências:** percorrer os fluxos com marcadores sintéticos e conferir destinos gerados, versões e bibliotecas nativas. Não gravar conteúdo em claro fora do cofre nem persistir senha/chave; o caminho da última base é um metadado permitido. Imagens originais e conteúdo copiado explicitamente não são protegidos pelo CPV1.
5. **Validar a entrega:** suíte completa/revisão cética, build identificável e comprovação da correção no pacote, smoke do `.app`, ZIP/extração e abertura real fora do checkout. Cumprir instalação limpa sem dependências de desenvolvimento; conta nova, sozinha, não testa ausência de Python global.
6. **Iniciar piloto:** somente após aceite, com dados reais recuperáveis, volume pequeno e backup cifrado restaurado em destino novo. Explicar limites, senha perdida e senhas de backups antigos.

**Escopo decidido pelo usuário:** MathText e renderização/listagem de funções matemáticas ficam fora do MVP. Fórmulas existentes continuam literais e a fonte permanece intacta no cofre. Renderizador, cache de expressões e dependências exclusivos foram removidos; Markdown comum, código e anexos de imagens continuam no escopo.

**Critério de liberação:** todos os fluxos oferecidos validados e nenhuma falha conhecida sem mitigação que comprometa confidencialidade, integridade, recuperação ou fechamento seguro nesse escopo. Capacidade acima de 100 MB úteis, nova arquitetura, sincronização, backup automático, colagem e distribuição ampla ficam para depois.

### Validação histórica da limpeza e do escopo — 2026-11-20

- **268 testes passaram em 320,01 s**, sem skips/xfails, com PyNaCl real. Regressões cobrem fechamento, troca efetiva, cancelamento, falha de autenticação e fórmulas literais em texto/código, incluindo comandos antes rasterizados. Também foi corrigido o pareamento de crases que expunha marcadores internos no preview.
- Importação fresca e preview passaram com imports de Matplotlib/NumPy/pyparsing proibidos. A build isolada `session-mvp` foi inspecionada: seis módulos equivalentes à fonte e ausência das bibliotecas matemáticas retiradas. NumPy foi excluído explicitamente por ser uma referência opcional de tipos no Pillow. Relatórios em `build/auditoria/session-mvp-pytest.xml` e `session-build-verification.json` no mesmo diretório.
- O roteiro Tk está em `./testar_ui.command --sessao`. Suas fixtures passaram schema e decodificação; a execução gráfica foi interrompida antes de produzir PASS e continua pendente. O roteiro automatiza entradas/decisões, mantendo widgets reais; não valida digitação física ou o calendário. Não encerrar o aceite da sessão nem liberar dados particulares com base apenas nesta suíte/inspeção.

### Execução histórica dos próximos passos — 2026-12-04

- A suíte passou 285 testes em 437,14 s, sem skips/xfails e com PyNaCl real. O ajuste posterior do isolamento da auditoria passou 101 testes focados. O relatório final `build/auditoria/events-final-pytest.xml`, recuperado na retomada, registra 287 testes, zero falhas, erros ou skips, em 444,88 s.
- O hash recusa arquivo acima do teto antes de lê-lo e limita a leitura se crescer após `fstat`. O preview preserva textos que coincidiam com marcadores internos. Selecionar novamente a nota ativa não pede descarte nem recria o editor; pedidos reentrantes de confirmação/saída não abrem outro modal.
- Recuperação: `tests/test_vault_recovery.py` exercita falhas de frame, fsync, replace e durabilidade, com reabertura real. `scripts/recovery_probe.py` executa seis interrupções por SIGKILL em subprocessos sintéticos, antes/depois da publicação e durante a cifra. As versões visíveis autenticaram; resíduos eram privados e não continham os marcadores de texto/imagem/senha selecionados. Não simula corte de energia.
- A reconstrução final e os probes sem GUI passaram. A inspeção registrou 11 módulos correspondentes à fonte, 87 binários com arm64, pins e referências nativas; a extração do ZIP foi aprovada com 365 arquivos regulares, symlinks preservados e assinatura ad hoc verificada. Arquivos `events-build*` e `events-extraction.json` em `build/auditoria/` guardam as evidências locais. Repetir inspeção e extração quando o pacote for reconstruído.
- `./testar_ui.command --integrado` foi preparado para calendário, navegação, nove combinações de fechamento por janela/menu/evento Tk de `⌘Q` com Salvar/Descartar/Cancelar e auditoria Python de gravações. Esperado: nenhum rascunho perdido, nenhum modal inesperado, reabertura correta e relatórios PASS. Ainda requer execução gráfica final. Eventos sintéticos não substituem teclado/menu físicos.
- A auditoria usa cwd e temporários isolados e marcadores selecionados. O hook Python não rastreia I/O nativo nem resolve dir_fd; não é prova de ausência de todo plaintext. O teste em instalação limpa, a interação física e a revisão independente continuam pendentes.
- Antes de qualquer piloto, conferir restauração de backup novo, preservar dados recuperáveis e comunicar: senha perdida não permite recuperação; backups antigos continuam usando a senha vigente em sua criação. Não iniciar dados reais enquanto houver gates pendentes.

### Consolidação da retomada — 2026-12-22 (histórico)

A inspeção anterior à execução noturna confirmou a árvore local, a coleta de 287 casos da suíte anterior e a identidade do código usado na build de 4 de dezembro. As evidências e a proposta anterior de divisão de commits foram preservadas na versão arquivada do plano. A consolidação autorizada de 2026-12-23 reúne as mudanças correspondentes à árvore completa validada pelo MVP.

### Execução noturna autorizada — 2026-12-22

O relatório [`RELATORIO_MVP_2026-12-22.md`](RELATORIO_MVP_2026-12-22.md) registra a candidata `mvp-20261222`, os comandos, as evidências dos ensaios e os limites restantes. A suíte final passou **292 testes em 411,35 s**, sem falhas, erros ou skips, com cinco regressões adicionais de streams malformados e concorrência entre processos. Os ensaios Tk de sessão, integrado fonte/empacotado, inicialização da fonte e alerta de capacidade nos dois runtimes foram aprovados. A auditoria Python encontrou zero gravações observadas fora dos perfis e zero ocorrências dos marcadores selecionados nos arquivos inspecionados. A inspeção de I/O nativo e a auditoria de vulnerabilidades ainda são pendentes.

O problema de build com diretório relativo foi corrigido e a reconstrução aprovada. O `.app` arm64 e o ZIP estão em `build/macos-arm64/mvp-20261222/`. A identidade da fonte, os 11 módulos, os 87 binários nativos e a assinatura ad hoc foram conferidos. A extração fora do checkout preservou 365 arquivos regulares, symlinks e permissões. O executável principal extraído iniciou e foi encerrado automaticamente no perfil sintético. A interação física, instalação limpa e revisão independente permanecem necessárias para a liberação particular.

O launcher oficial `./testar_ui.command --integrado` passou 172 testes focados, além do ensaio gráfico e da auditoria Python. Os probes empacotados de volume de 100 MB úteis de texto e imagens passaram, incluindo a recusa de um byte excedente. A recompilação do probe auxiliar de imagens incluiu a fixture PNG sintética que faltava na primeira tentativa. Todas as janelas de teste foram encerradas.

Em 2026-12-23, o usuário autorizou consolidar a árvore validada em um checkpoint único do MVP, incluindo o relatório, os testes e o TODO de integridade do sistema. Os artefatos regeneráveis, o protótipo antigo e a revisão histórica foram arquivados em `../Lixo/caderno-de-pensamentos-2026-12-23/`. O pacote, os probes e os relatórios locais foram preservados.

A suíte completa foi reexecutada após a organização e passou 292 casos em 405,85 s, sem falhas, erros ou skips, com backend real. A identidade da fonte e o hash do ZIP foram conferidos. Essa verificação prepara a consolidação do MVP, enquanto a rotina de integridade permanece pendente.

### Ponto único para testar a UI (macOS)

Na raiz do projeto, dê duplo clique em [`testar_ui.command`](testar_ui.command). O script roda primeiro os testes automatizados focados em UI, preferências, contraste e medidas de tipografia/layout; se passarem, abre a janela real. Também pode ser iniciado com `./testar_ui.command` no terminal. Se falhar durante a preparação ou nos testes, o Terminal permanece aberto e mostra a mensagem.

O script usa o Python de `.venv` e mantém um perfil de teste sintético em `/private/tmp`, separado das preferências normais; ele cria e protege a própria subpasta do aplicativo com permissão `0700`, sem alterar a permissão da pasta indicada pelo ambiente. Define `CADERNO_CONFIG_DIR` para isolar preferências e `CADERNO_UI_TEST_PROFILE` para ativar a restrição de criar/abrir cofres dentro do perfil. O perfil persiste entre execuções para testar a lembrança da última base; os diálogos começam nessa pasta e a UI rejeita caminhos externos enquanto esse modo estiver ativo. Essa é uma proteção contra seleção acidental de arquivos reais, não uma sandbox contra hard links criados deliberadamente. Na primeira execução, escolha **Criar base**, salve `teste.cpv` na pasta sugerida e digite/confirme uma senha. Os botões principais devem ter texto escuro sobre verde-claro. Depois de abrir o cofre, **Fechar base** e **Escolher outra base** devem aparecer com texto escuro sobre um fundo neutro claro, inclusive ao passar o ponteiro. Confirme que os textos permanecem inteiros ao redimensionar a janela até o mínimo de 1000 × 620; confira título, busca, navegação e botões. **Novo texto** deve estar legível e desativado sem cofre; depois de abrir, deve ficar ativo. Use `Tab` para percorrer os botões e conferir o indicador de foco.

Para o ensaio focado na janela real, execute `./testar_ui.command --sessao`: o script valida fechar/trocar após imagens, preview e modo expandido, preservação do rascunho ao cancelar, liberação de miniaturas/rótulos, destruição dos widgets antigos e fonte Markdown ao salvar/reabrir. Usa cofres temporários próprios e encerra automaticamente, imprimindo o JSON do resultado. Para conferir visualmente, no modo normal escreva `**negrito**`, `$x_i*x_j$` e um bloco `$$...$$`; Visualizar deve formatar o negrito e mostrar as fórmulas literais. Editar e reabrir devem manter a fonte.

Nos prompts de senha, confira o campo mascarado e os botões **Cancelar** e de ação (**Continuar**, **Confirmar** ou **Abrir base**), com o mesmo tema da janela principal. **Enter** confirma e **Escape** cancela.

Com uma base de teste aberta, use o **+** ao lado de **Coleções** para criar uma coleção. O campo de nome e os alertas devem seguir o tema do Caderno; **Enter/Criar** confirma e **Escape** cancela a entrada. Tente criar outra coleção com o mesmo nome, também variando maiúsculas/minúsculas: deve aparecer um alerta próprio com o nome existente, sem criar a coleção. Use **Novo texto**, preencha título e corpo, escolha a coleção no seletor e digite hashtags separadas por vírgula (por exemplo, `#ideia, #projeto`). Teste **⌘S** e **Escape** enquanto o seletor está focado. Salve pelo botão ou com **⌘S**. Altere o conteúdo ou os metadados e tente fechar a base: o diálogo oferece **Salvar**, **Descartar** e **Cancelar**; cancelar mantém o rascunho, descartar restaura a versão persistida e salvar grava a nota e seus metadados. Feche e reabra a base sintética e confirme que coleção e hashtags continuam na nota. O título é obrigatório; hashtags acima de 256 caracteres devem ser rejeitadas sem perder o rascunho.

Use **Fechar base**, tente abrir com uma senha incorreta e confirme que aparece um erro genérico e a base continua fechada. Repita com a senha correta. Feche o app e dê duplo clique no script outra vez: ele deve encontrar a última base e pedir a senha. Para um arquivo inválido, crie um arquivo de texto na pasta de teste e selecione-o pelo filtro **Todos os arquivos**; a mensagem de erro deve aparecer sem fechar a janela. O diretório usado é exibido no Terminal; não contém dados pessoais e pode ser removido pelo Finder após fechar o aplicativo.

Toda nova tela ou teste de UI deve ser conectado a este ponto único. Os ensaios integrados da fonte e da build candidata `mvp-20261222` passaram em 2026-12-22, com calendário, anexos, backup/restauração e fechamento seguro. A extração do ZIP foi conferida e o executável extraído iniciou em perfil sintético. Interação física e instalação limpa continuam pendentes.

#### Aceite da versão 1.0 no macOS

1. Execute `./testar_ui.command --sandbox-documentos`. Cancele a primeira autorização. A janela deve continuar disponível. Autorize a subpasta sintética indicada, crie uma base, salve uma nota e feche o aplicativo.
2. Na segunda abertura, autorize a mesma pasta e confira a nota. Verifique senha incorreta, abertura com a senha correta, inclusão de imagem, cópia e restauração em novo destino. Confirme a recusa de outra pasta pelo perfil de teste.
3. Repita o ciclo em uma instalação limpa com dados sintéticos. Registre separadamente a versão, o resultado e qualquer falha. O aceite de I/O nativo e memória segue os critérios acima.

### Medição repetível da listagem do seletor

Para medir a resposta do navegador em diretórios grandes sem criar limites frágeis na suíte automatizada, execute `PYTHONPATH=src .venv/bin/python scripts/benchmark_path_dialog.py --entries 100 1000 5000 --samples 5`. O script cria arquivos `.cpv` vazios em diretórios temporários, mede a primeira atualização e as repetições de `_refresh_items` mais `update_idletasks`, e imprime JSON com o ambiente, mediana e faixa. A criação das fixtures fica fora do tempo medido; não há critérios de aprovação por milissegundos.

Uma amostra em macOS 26.6.2 arm64, Python 3.13.7 e Tk 8.6 mediu primeiras atualizações de 2,0 ms, 19,0 ms e 74,6 ms para 100, 1.000 e 5.000 arquivos; as medianas das cinco repetições foram 1,4 ms, 16,8 ms e 65,2 ms. É uma referência de uma máquina e de cache aquecido após a primeira leitura, não uma garantia para discos lentos, pastas remotas ou outras máquinas. Rode novamente no ambiente que deseja comparar.

A prova mínima do `.app` arm64, com Tkinter e PyNaCl, foi realizada em paralelo às primeiras fatias e revelou problemas de empacotamento já corrigidos. O `.app` integrado precisa passar o ciclo de criar, abrir, salvar, reabrir e trocar senha antes do uso com dados pessoais.

**Processo de revisão utilizado nas fatias:**

Este processo registra as fatias históricas da UI. A prioridade vigente é o fechamento do MVP com App Sandbox e a auditoria de dois agentes. O desenvolvimento visual será retomado após esse marco, mediante solicitação do usuário.

- O agente de design descreve o fluxo, estados vazios/carregando/erro, protótipo visual e critérios de aceite.
- Os testes automatizados cobrem a regra ou fluxo e falhas distintas relevantes com fixtures sintéticas; evitar duplicação só para aumentar a contagem.
- O agente implementador conecta a tela à fachada pública e executa os testes da fatia.
- O agente cético tenta encontrar inconsistências e lacunas; a fatia só termina quando achados críticos/altos forem resolvidos e os critérios de aceite passarem.

**Gate de dados reais:** não usar dados pessoais até o `.app` arm64 e o fluxo integrado serem validados, erros de abertura serem genéricos, backup/restauração e falhas de persistência terem testes, e a UI não guardar senha/chave nem gravar conteúdo em claro fora do cofre.

## Acompanhamento

- **Estado atual:** primeira versão restrita a Apple Silicon (`arm64`), macOS 14 Sonoma ou posterior, Tkinter e distribuição inicial para uso próprio/testes.
- **Estado da UI:** criar, escolher, abrir e fechar base estão implementados. Notas podem ser listadas, criadas, editadas e excluídas com rascunho local, salvamento explícito e confirmação da exclusão; ⌘N cria nota na coleção atual, ⌃⌘E alterna o modo de foco e Enter no teclado numérico cria uma quebra de linha no editor. Markdown é visualizado localmente sem alterar a fonte; o preview trata código e preserva fórmulas como texto literal, bloqueia HTML ativo, não navega links e impõe limites ao conteúdo derivado. Exportação e restauração CPV1 estão integradas: a cópia não sobrescreve, restauração cria e ativa um arquivo novo, pede a senha do backup e preserva a base atual em falhas. A UI inclui imagens raster por arquivo e por clipboard como rascunhos, remove anexos dentro do mesmo snapshot cifrado e preserva anexos de outras notas. O calendário é filtro callback-based por data local de criação; coleções, hashtags e favoritos são editáveis e persistidos. A candidata usa o painel nativo para obter autorização de pasta. Aceites manuais da janela real, clipboard e instalação limpa permanecem pendentes.
- **Estado do cofre:** CPV1 integrado e auditado por dois agentes. A suíte da 1.0 passou em 327 casos com backend real. Acompanhamento em [`Plano_de_desenvolvimento_criptografia.md`](Plano_de_desenvolvimento_criptografia.md).
- **Próximo marco:** validar a instalação local da 1.0 e registrar os aceites pendentes de memória, I/O e instalação limpa. Preservar a compatibilidade CPV1.
- **Atualizado em:** 2026-12-26.
