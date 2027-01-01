# Changelog

Registro das funcionalidades por versão do Caderno. As versões do aplicativo preservam o formato de cofre CPV1 v1; não houve migração do formato entre estas entregas.

O link da versão, no aplicativo, mostra o texto de cada versão até "Detalhes técnicos". Escreva essa parte em linguagem simples; o restante fica só neste arquivo.

## 1.4.7 — mais imagens

- **Sem limite de quantidade de imagens.** Antes, cada base aceitava no máximo 256. Agora vale só o espaço: 100 MB por base e 8 MiB por imagem.
- **Tamanho de cada imagem.** Na nota, o tamanho em kB aparece ao lado do nome, assim que a imagem é anexada ou colada.
- **Mais imagens à vista.** A lista de imagens da nota mostra até três por vez, conforme a altura da janela.
- **Aviso mais claro.** Se a base atingir o máximo de itens internos, que soma notas, etiquetas e imagens, o aplicativo explica a causa.
- **Atenção:** uma base com mais de 256 imagens não abre em versões anteriores à 1.4.7. As bases atuais continuam abrindo sem conversão.

### Detalhes técnicos

- O teto de anexos saiu de `vault/codec.py` e `vault/schema.py`. O formato CPV1 não mudou; o limite de 100.000 valores do documento continua protegendo a leitura.
- `CapacityExceededError("items")` identifica esse limite na gravação. Na leitura, o excesso continua sendo `InvalidVaultError`.
- Suíte completa: 419 testes aprovados. Probes empacotados de CPV1, troca de senha e backup/restauração aprovados, assim como o probe gráfico do App Sandbox. Argon2id no pacote (3 amostras): mediana de 0,308 s. ZIP íntegro e idêntico ao app montado, assinatura ad hoc válida, arm64 e nenhum caminho pessoal. Aceite manual da cópia instalada pendente.
- ZIP local: `build/v1.4.7/Caderno-1.4.7-arm64.zip`. SHA-256: `e6ec5ebad5a5a5fdd49f35c679af078b2ce395e353a542b8c55a02849b70fad3`. Fonte: `e1a0490be7c24b59d60c107e01fc49ed5025241068155b10776c40605a640e34`, commit `433c8d0`.

## 1.4.6 — pacote sem dados do computador

- **Mais privacidade ao compartilhar o aplicativo.** O pacote deixa de incluir o nome de usuário e as pastas do Mac em que foi montado. Suas bases, notas e senhas nunca fizeram parte dele.

### Detalhes técnicos

- Desde a 1.4.4, o `direct_url.json` do PyNaCl recompilado levava ao `.app` o caminho local da wheel. `scripts/package_privacy.py` retira esse registro antes da assinatura e interrompe a build se encontrar a pasta pessoal ou a do projeto no app, inclusive em ZIPs e nos módulos comprimidos do executável.
- Os ZIPs 1.4.4 e 1.4.5 não devem ser compartilhados.
- O README descreve os limites e a capacidade de cada base e deixa os hashes do pacote para este arquivo.
- Cofre, criptografia e interface não mudaram.
- Suíte completa: 406 testes aprovados. Probes empacotados de CPV1, troca de senha e backup/restauração aprovados. Argon2id no pacote (3 amostras): mediana de 0,303 s. ZIP íntegro e idêntico ao app montado, assinatura ad hoc válida, arm64 e nenhum caminho pessoal. Probe gráfico do App Sandbox aprovado. Aceite manual da cópia instalada pendente.
- ZIP local: `build/v1.4.6/Caderno-1.4.6-arm64.zip`. SHA-256: `ed8756bc15f244b7fa142673b7d0da77681d32a3e66bedd154c9c8d59f33b6fd`. Fonte: `76a321aae8b5d28bcce9d64f250c403b9204a26ee8ac27c909a9d8020d9e4889`, montada antes do commit desta versão.

## 1.4.5 — troca de senha

- **Alterar senha:** com a base aberta, use o botão **Alterar senha…** na barra lateral. O Caderno pede a senha atual e a nova, duas vezes. A base continua aberta na mesma nota.
- **Atenção às cópias:** backups e cópias antigas continuam abrindo com a senha anterior. Exporte um backup novo depois da troca.
- **Correção:** com muitas coleções, os botões da base não somem mais na janela pequena.

### Detalhes técnicos

- `VaultSession.change_password` passa a exigir a senha atual: deriva a chave com o salt da sessão e a compara em tempo constante antes de recriptografar com salt e chave novos. O formato CPV1 não mudou.
- `caderno.vault` exporta `AuthenticationError`.
- Suíte completa: 404 testes aprovados. Probes empacotados de CPV1, troca de senha e backup/restauração aprovados, assim como o probe gráfico do App Sandbox, que também troca a senha pela interface. Argon2id no pacote (3 amostras): mediana de 0,307 s. ZIP íntegro e idêntico ao app montado, assinatura ad hoc válida e executável arm64. Aceite manual da cópia instalada pendente.
- ZIP local: `build/v1.4.5/Caderno-1.4.5-arm64.zip`. SHA-256: `52b8cc216031b3ef6398add978014c4e39ef602e293b366c9f791d8d65870339`. Fonte: `42ee0b7ca450b0a4a51acc8c41e01d2c96da208cffc5ba75310a15378b04d11d`, commit `0cece30`.

## 1.4.4 — abertura mais rápida e menos memória

- **Abrir uma base** ficou de cinco a seis vezes mais rápido: uma base comum abre em menos de meio segundo depois da senha.
- **Salvar e trocar de nota** também ficaram mais rápidos em bases grandes, que agora usam menos memória.
- **A proteção da senha é a mesma**, e suas bases continuam compatíveis.
- **Novidades no aplicativo:** clique na versão, no canto superior direito, para ver o que mudou em cada uma.

### Detalhes técnicos

Medições únicas na mesma máquina arm64, com cofres sintéticos e a janela real:

| Cofre | Ação | 1.4.3 | 1.4.4 |
|---|---|---|---|
| 0,1 MB | Abrir | 2,19 s | 0,34 s |
| 9 MB | Abrir | 2,47 s | 0,44 s |
| 90 MB de texto | Abrir | 4,50 s | 0,86 s |
| 90 MB de texto | Trocar de nota | 0,32 s | 0,12 s |
| 90 MB de texto | Salvar | 2,54 s | 0,60 s |

- **PyNaCl recompilado com otimização** por `scripts/build_pynacl.command`: mesma versão 1.6.2, código-fonte oficial com hash fixado. O perfil Argon2id, a cifra e o formato CPV1 não mudaram, e as duas versões abrem os cofres uma da outra.
- **Menos cópias:** o cofre aberto guarda o documento já lido, em estrutura somente leitura, em vez de um segundo texto JSON relido a cada ação. Com 90 MB de texto, o pico de memória caiu de 718 para 576 MB. Em cofres pequenos a memória não muda: o pico vem dos 256 MiB exigidos pelo Argon2id.
- **Proteções:** um cofre de referência gravado pela 1.4.3 acusa mudanças acidentais de formato, e o empacotamento recusa a wheel lenta e registra a libsodium usada.
- **Janela de novidades:** o texto vem deste arquivo, filtrado por `release_notes.py`, e vai dentro do `.app`. A build para se a versão atual não tiver novidades.
- Suíte completa: 390 testes aprovados. Probes empacotados de CPV1, troca de senha e backup/restauração aprovados, assim como o probe gráfico do App Sandbox, que também abre a janela de novidades. Argon2id no pacote (3 amostras): mediana de 0,321 s. ZIP íntegro e idêntico ao app montado, assinatura ad hoc válida e executável arm64. Aceite manual da cópia instalada pendente.
- ZIP local: `build/v1.4.4/Caderno-1.4.4-arm64.zip`. SHA-256: `eb81d4256b419d6b3294fabfceefee921069fc6cabec817ed9fa7c149fb49680`. Fonte: `954efb0ac3d10009ac16e3bb2cd0da3e5ddab813a5cfb2be7a4996a9d807a889`, commit `e3001aa`.

## 1.4.3 — escrita contínua e refinamento visual

### Escrita

- **⌃⌘L** alterna o Modo Carta; fora da escrita expandida, expande já em Carta. Criar uma nota mantém o modo atual.
- Salvar atualiza a nota sem reconstruir o editor: modo expandido, Modo Carta, prévia, cursor, seleção, rolagem e histórico de desfazer são preservados.

### Melhorias estéticas

- **Entrada:** saem os contadores, sempre zerados sem uma base, e também busca, filtros, calendário e ordenação. Escolher base e Criar base ficam lado a lado, com a mesma largura, no centro do painel. Um texto abaixo explica por que o Caderno pede uma pasta.
- **Marca e topo:** a barra lateral diz "de pensamentos", como o nome do aplicativo. O texto fixo "Seu espaço / Todos os textos" foi retirado.
- **Respiro:** título, hashtags, corpo, prévia e lista de notas têm margem interna. No modo expandido, os controles se afastam das bordas da janela, e a folha Carta tem margem no topo e na base.
- **Imagens:** sem anexos, a área ocupa uma linha. Com anexos, a lista rolável tem até 60 px, para dar prioridade ao texto.
- **Lista de notas:** títulos longos terminam com reticências.
- **Alinhamento:** espaçamento uniforme entre os botões; as margens da janela diminuem para o conteúdo caber na largura mínima sem cortes.
- **Estados:** nota nova mostra "Nota ainda não salva" no lugar das datas; botões habilitados depois de abrir uma base deixam de ficar com o texto apagado.

### Correções

- Salvar, Descartar e Excluir ficam visíveis na janela mínima e em Visualizar; antes podiam sumir.
- ⌘Z logo após abrir uma nota não apaga mais o texto carregado.
- Ao sair da escrita expandida, o bloco de imagens volta à posição correta, abaixo dos metadados.

### Detalhes técnicos

- A numeração passa da 1.4.1 para a 1.4.3: a 1.4.2 existiu só como etapa de desenvolvimento e não teve commit nem pacote.
- O formato CPV1 não mudou; as bases existentes continuam compatíveis.
- Suíte completa: 376 testes aprovados. Probes empacotados de CPV1, troca de senha e backup/restauração aprovados, assim como o probe gráfico do App Sandbox. ZIP íntegro e idêntico ao app montado, assinatura ad hoc válida e executável arm64. Aceite manual da cópia instalada pendente.
- ZIP local: `build/v1.4.3/Caderno-1.4.3-arm64.zip`. SHA-256: `2e53924ef044ff4448f0c0badd73f0b42f5e11d9ed57b14e83c44d91ccefe4df`. Fonte: `d7f49e4318f364b987af7b1865cf68925ead078349ca889d54fe244817c50b3f`, commit `07c64b0`.

## 1.4.1 — editor em Modo Carta e ações de coleção

- No modo Expandir escrita, **Modo Carta** centraliza uma folha de largura fixa, com área de texto inspirada na largura do Word em zoom de 100%; **Largura ampla** restaura o campo fluido.
- A folha mantém a largura e o alinhamento central ao redimensionar ou maximizar a janela. O fundo e a página usam cores da paleta existente.
- O clique direito numa coleção oferece **Renomear** e **Nova nota nesta coleção**; Control-clique também abre o menu no Mac.

### Detalhes técnicos

- A versão preserva a compatibilidade com bases CPV1 v1.
- Suíte completa: 370 testes aprovados. Probes empacotados de CPV1, troca de senha e backup/restauração aprovados; ZIP íntegro, assinatura válida e executável arm64.
- A prova gráfica do App Sandbox passou no pacote sem alterações. O código -6 anterior ocorre quando o probe é iniciado dentro de outro sandbox; o executor agora detecta essa condição e informa que a prova não foi executada. A leitura de relatórios `.ips` também foi corrigida. Aceite manual da janela e da cópia instalada permanece pendente.
- ZIP local: `build/v1.4.1/Caderno-1.4.1-arm64.zip`. SHA-256: `9ea2c17f0e2463de69a830c5ca0089199ef3bc2e59fb54e9e21a335b8b09a56c`. Fonte: `c015a67b018fa9ea7f68cabff7206ee3e772e20e89b368832e9d250e25c98f5f`, commit `3472e9d`.

## 1.4 — validação no Mac (31/12/2026)

Versão dedicada à validação do aplicativo no Mac, sem recursos novos.

### Detalhes técnicos

- Corrige a montagem do probe do App Sandbox e a verificação de anexos reabertos.
- Probe empacotado passou no Mac, incluindo recusas de escrita fora do container, GUI Tk, CPV1 e integridade do alvo externo.
- Suíte completa: 366 testes aprovados. Probes empacotados de CPV1, troca de senha e backup/restauração aprovados.
- ZIP arm64 extraído e conferido. Aceite manual da cópia instalada em Aplicativos aprovado pelo usuário com dados sintéticos.

## 1.3 — colagem de imagens e atalhos (27/12/2026)

- Copiar uma imagem PNG/TIFF e colá-la na nota com o botão **Colar imagem** ou ⌘V/Ctrl+V; colar texto continua normal.
- Renomear imagens anexadas no editor. A extensão é preservada, e o nome novo é gravado ao salvar a nota.
- Atalhos ⌘J para ir ao corpo, ⌘F para buscar notas e ⌘K para localizar uma coleção por digitação, setas e Enter.

### Detalhes técnicos

- Mantém visualização ampliada e remoção confirmada de anexos, exportação Markdown, filtro por clique nas coleções e os controles de segurança CPV1.
- A build 1.3 anterior foi arquivada em `build/lixo/`; esta rebuild incorpora os atalhos adicionados depois daquele pacote. Suíte completa: 363 testes aprovados. Probes empacotados do cofre, assinatura e ZIP íntegro conferidos.
- Pacote instalável: `build/v1.3/Caderno-1.3-arm64.zip`. Em 27/12, o aceite gráfico ficou pendente.
- Em 31/12, o probe corrigido passou no App Sandbox e confirmou a reabertura dos anexos e a preservação do arquivo externo. O roteiro manual da v1.3 também passou com dados sintéticos, incluindo a autorização da pasta, a reabertura da nota e a restauração do backup.

## 1.2 — exportação e filtro por coleção

- Exportar a nota aberta para Markdown na pasta do cofre, com confirmação e sem substituir arquivos existentes.
- Filtrar notas ao clicar numa coleção da barra lateral; clicar nela de novo limpa o filtro. Cursores de mão nos controles clicáveis.

### Detalhes técnicos

- Versão de código; sem build independente arquivada.

## 1.1

- Abrir imagens anexadas numa janela de prévia ampliada.
- Confirmar antes de remover uma imagem da nota.

## 1.0

- Notas locais num único arquivo cifrado, protegido por senha.
- Criar, escolher, abrir e fechar cofres; editar e organizar notas por coleções e hashtags; favoritos, busca, filtros, ordenação e calendário.
- Editor e prévia Markdown, modo de foco e distribuição inicial para Mac com Apple Silicon.

### Detalhes técnicos

- Formato CPV1, com Argon2id e secretstream XChaCha20-Poly1305. Pacote arm64.
