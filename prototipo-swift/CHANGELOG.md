# Changelog do Caderno 2.0 (Swift)

A versão em Python tem o [próprio changelog](../CHANGELOG.md). O link da versão, no aplicativo, mostra o texto de cada versão até "Detalhes técnicos".

## 2.0.0-beta.9 — percorrer as imagens da nota

- **Setas entre as imagens.** Com uma imagem ampliada, use → e ← para ver as outras da mesma nota. A barra mostra a posição, como "2 de 5", e tem botões para o mouse.
- **Esc fecha a imagem.** A tecla não funcionava na imagem ampliada, na janela da versão nem no Sobre. Agora fecha todas elas.

### Detalhes técnicos

- Causa do Esc: `onExitCommand` só atua com um elemento em foco, e essas folhas não têm nenhum. `closesOnEscape` usa um atalho preso à folha.
- `ImageGallery` guarda a posição e `ImageDialog` decodifica uma imagem por vez, fora da tela principal. A folha tem o tamanho da maior imagem da nota.

## 2.0.0-beta.8 — recursos à vista e janela Sobre

- **Recursos do Caderno.** Ao clicar na versão, no canto superior direito, você vê tudo o que o Caderno faz. As novidades de cada versão ficam na aba ao lado.
- **Sobre o Caderno.** Mostra o nome, a versão, o autor e o endereço do código no GitHub. Está no menu Caderno, na tela de entrada e na janela da versão.

### Detalhes técnicos

- A lista vem de `RECURSOS.md`, copiado para o pacote na montagem. Nome, autor e endereço ficam em `AppIdentity`.
- O endereço abre no navegador só quando clicado; o aplicativo continua sem permissão de rede.

## 2.0.0-beta.7 — colar texto volta a funcionar

- **Colar texto corrigido.** ⌘V no corpo da nota não colava nenhum texto. Agora cola o que foi copiado de páginas, arquivos e outros aplicativos, sem a formatação de origem e mantendo o Markdown.
- **Texto com imagem.** Quando a cópia traz as duas coisas, entra o texto. Para anexar a imagem, use "Colar imagem".

### Detalhes técnicos

- Causa: `NoteTextView` redefinia `readablePasteboardTypes`, e o `pasteAsPlainText` do sistema não encontrava o tipo antigo que procura; a colagem terminava sem erro. `BodyEditor.paste(from:)` agora lê e insere o texto diretamente.
- O defeito existia desde a `2.0.0-beta.1`. Os testes só colavam imagens; o ensaio de interação passou a cobrir seis origens de texto, seleção, desfazer e imagens, numa área de transferência privada.

## 2.0.0-beta.6 — notas em PDF

- **Salvar em PDF.** No botão de exportar ou no menu Nota, a opção "Salvar em PDF…" cria um arquivo A4 com o título, o texto formatado e as imagens da nota.
- **Nome e pasta prontos.** O arquivo já vem com o título da nota e a janela do macOS abre na pasta da sua base. Você pode mudar os dois.
- **Confirmação.** O Caderno avisa quando o PDF foi salvo e em que pasta.
- **Justificado, se você quiser.** O PDF segue a escolha feita no Modo Carta.
- **Atenção:** o PDF fica fora do cofre e não é protegido pela sua senha.

### Detalhes técnicos

- `NotePDF` desenha com TextKit e Quartz: texto selecionável, imagens de até 1.800 pixels. O núcleo só recebe os bytes prontos e não conhece a interface.
- Nenhuma permissão nova no App Sandbox; o acesso vem do seletor do sistema. O arquivo só pode ser lido pela sua conta.

## 2.0.0-beta.5 — cartas justificadas

- **Texto justificado no Modo Carta.** O botão "Justificar" alinha as duas margens enquanto você escreve e também na visualização. "Alinhar à esquerda" volta ao normal.
- **Só a aparência muda.** Os hífens no fim das linhas aparecem apenas na tela: não entram no texto, na cópia nem na exportação.
- **Escolha lembrada.** O Caderno guarda a preferência neste Mac, para todas as bases.
- **Barra mais limpa.** No Modo Carta, o título aparece só na página.

### Detalhes técnicos

- O alinhamento é um estilo de parágrafo do editor; `NoteEditor.body` e o formato CPV1 não mudam. A preferência é o arquivo vazio `carta-justificada`, na pasta de configuração.
- Títulos e blocos de código continuam à esquerda na visualização.

## 2.0.0-beta.4 — várias bases abertas

- **Mais de uma base ao mesmo tempo.** Com o Caderno aberto, clique com o botão direito no ícone dele no Dock e escolha "Abrir nova janela". Ela permite criar uma base ou abrir outra que já existe.
- **Janelas independentes.** Cada uma tem suas notas, sua busca e sua senha. Fechar uma janela fecha só a base dela; fechar a última encerra o Caderno.
- **Aviso de base já aberta.** A mesma base não abre em duas janelas: o Caderno avisa antes de pedir a senha.
- **Encerrar com segurança.** Ao sair, o Caderno pergunta sobre os rascunhos de todas as janelas antes de fechar qualquer base.

### Detalhes técnicos

- Um só processo, com um `Workspace` por janela. `OpenVaults` compara o arquivo (dispositivo e inode), e não o nome. Os menus consultam a janela ativa ao serem usados.
- Ao abrir, o Caderno continua oferecendo só a última base usada. O formato CPV1 não mudou.

## 2.0.0-beta.3 — imagens inteiras

- **Ampliação corrigida.** Ao clicar numa imagem, ela aparece inteira, ajustada à janela. Antes, só uma faixa era mostrada.
- **Miniaturas sem cortes.** O cartão mostra a imagem completa.
- **Colar recortes maiores.** Capturas que outros aplicativos copiam sem compressão não são mais recusadas só por isso.
- As imagens que já estavam nas suas notas não foram afetadas; o corte acontecia só na tela.

### Detalhes técnicos

- A folha da imagem tem tamanho fixo; com um mínimo flexível, ela encolhia. O ensaio de interação mede a folha em cinco proporções.
- TIFF copiado aceita até 64 MiB; o limite de 8 MiB vale para o PNG gerado. O formato CPV1 não mudou.

## 2.0.0-beta.2 — quanto cabe na sua base

- **Uso da base.** O canto inferior esquerdo mostra o espaço ocupado, como "12 de 100 MB". Pare o ponteiro ali para ver o valor exato.
- **Aviso antes de encher.** A partir de 90 MB, o indicador fica vermelho.

### Detalhes técnicos

- A soma vem de `Snapshot.contentSize`, a mesma que o cofre confere ao gravar. Considera só o que já foi salvo.

## 2.0.0-beta.1 — um Caderno feito para o Mac

- **Aplicativo nativo.** O Caderno foi refeito para o macOS e traz os recursos da versão 1.4.7.
- **Seus cofres continuam valendo.** As bases das versões anteriores abrem sem conversão e com a mesma senha.
- **Sem autorizar pastas.** Uma única janela do macOS escolhe ou cria a base.
- **Três colunas.** Coleções e etiquetas à esquerda, lista com prévia das notas no meio e a nota à direita.
- **Imagens lado a lado.** Arraste, cole ou clique para adicionar; o nome e o tamanho aparecem em cada uma.
- **Modo escuro.** Acompanha a aparência do sistema.
- **Mais rápido com muitas notas.** Você pode continuar escrevendo enquanto a nota é salva.
- **Atenção:** esta é uma versão de teste. Faça um backup antes de abrir uma base importante e não edite a mesma base nas duas versões do Caderno ao mesmo tempo.

### Detalhes técnicos

- Swift, SwiftUI e AppKit, com a libsodium 1.0.20 estática. Formato CPV1, sem mudanças.
- Camadas Interface → Nucleo → Cofre, verificadas por teste. App Sandbox com acesso só aos arquivos escolhidos.
- Base sintética de 5.000 notas e quase 100 MB: 0,56 s para abrir e 0,24 s para salvar.
- Aceite manual do usuário em 2027-01-02, no aplicativo montado como "1.4.7 · protótipo Swift".
