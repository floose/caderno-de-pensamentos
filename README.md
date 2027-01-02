# Caderno de Pensamentos

> **Duas versões, o mesmo cofre**
>
> | | Caderno 1.x | Caderno 2.0 |
> |---|---|---|
> | Tecnologia | Python | Swift, nativo do macOS |
> | Situação | **Estável, recomendada** (1.4.7) | Em teste (2.0.0-beta.5); faça um backup antes de usar |
> | Código | [`src/`](src/caderno) | [`prototipo-swift/`](prototipo-swift/README.md) |
>
> As duas abrem os mesmos arquivos `.cpv`. Não edite a mesma base nas duas ao mesmo tempo. Este documento trata da versão 1.x; a 2.0 tem [seu próprio README](prototipo-swift/README.md).

Aplicativo offline para Mac com Apple Silicon (arm64). O alvo é macOS 14 ou posterior. Cada base reúne notas e imagens em um arquivo local `.cpv` de até 100 MB. Só em texto, isso equivale a cerca de 40 anos escrevendo 1.000 palavras por dia ([limites e estimativas](#limites-e-capacidade-de-cada-base)).

Clique na versão, no canto superior direito do aplicativo, para ver as novidades. Resumo das versões recentes:

- **1.4.7:** sem limite de quantidade de imagens; mostra o tamanho de cada uma e até três por vez.
- **1.4.6:** o pacote não leva mais os caminhos do computador em que foi montado.
- **1.4.5:** alteração da senha de uma base aberta.
- **1.4.4:** abre bases de cinco a seis vezes mais rápido, sem mudar o formato nem a proteção da senha ([detalhes](#desempenho-do-cofre)).
- **1.4.3:** preserva a tela ao salvar, adiciona um atalho para o Modo Carta e refina o visual.
- **1.4.1:** Modo Carta e ações de coleção pelo clique direito.
- **1.4:** visualização, colagem e renomeio de imagens, e exportação de notas para Markdown.

O [CHANGELOG](CHANGELOG.md) traz a lista completa.

## Instalar no Mac

1. Na raiz do projeto, localize `build/v1.4.7/Caderno-1.4.7-arm64.zip`. O Git ignora esse arquivo. Se você recebeu somente o código-fonte, siga a seção de empacotamento abaixo.
2. Encerre a versão anterior e faça um backup da base antes de atualizar. Extraia o ZIP e arraste **Caderno.app** para **Aplicativos**. Ao substituir o aplicativo, mantenha as bases e os backups em suas pastas de dados.
3. Abra **Caderno**. Em **Criar base**, selecione uma subpasta dedicada em **Documentos** e autorize o acesso pelo painel do macOS. Experimente primeiro com uma nota sintética. Salve, encerre e abra o aplicativo novamente para conferir a nota.

O aplicativo usa assinatura local ad hoc e App Sandbox. A assinatura ad hoc serve para uso local. A Apple não notarizou este pacote. Se o macOS bloquear a execução, confira a origem e a assinatura antes de prosseguir.

## Como a criptografia protege as bases

Cada base é um arquivo CPV1 cifrado. A senha, normalizada em Unicode, deriva uma chave com Argon2id v1.3, salt aleatório de 16 bytes, 256 MiB de memória e três passagens. O aplicativo não grava a senha nem a chave no disco.

O conteúdo, incluindo imagens anexadas, é cifrado em blocos autenticados por XChaCha20-Poly1305 secretstream. Ao abrir, o Caderno verifica a autenticação e a sequência completa até o marcador final antes de disponibilizar a base. Uma senha incorreta ou alterações no arquivo impedem a abertura. Backups mantêm uma cópia cifrada byte a byte e usam a senha vigente quando foram criados.

A proteção cobre dados armazenados. Enquanto uma base está aberta, o conteúdo é usado na memória do processo. O formato não impede apagar arquivos ou restaurar uma cópia antiga válida. Fechar a base libera as referências internas, mas não garante sobrescrita física da memória.

## Desempenho do cofre

A 1.4.4 reduz a espera ao abrir, salvar e trocar de nota. Medições únicas na mesma máquina arm64, com cofres sintéticos e a janela real:

| Cofre | Ação | 1.4.3 | 1.4.4 |
|---|---|---|---|
| 0,1 MB | Abrir | 2,19 s | 0,34 s |
| 9 MB | Abrir | 2,47 s | 0,44 s |
| 9 MB | Salvar | 0,32 s | 0,11 s |
| 90 MB de texto | Abrir | 4,50 s | 0,86 s |
| 90 MB de texto | Trocar de nota | 0,32 s | 0,12 s |
| 90 MB de texto | Salvar | 2,54 s | 0,60 s |

**O que mudou**

- **Criptografia compilada com otimização.** Quase toda a espera vinha do Argon2id, o cálculo que transforma a senha em chave. O PyNaCl 1.6.2 agora é recompilado com `-O3` a partir do código-fonte oficial, e a derivação caiu de cerca de 2,15 s para 0,32 s. A cifra também ficou mais rápida.
- **Documento lido uma vez.** O cofre aberto guarda o conteúdo já interpretado, em estrutura somente leitura. Antes, o texto inteiro era relido várias vezes a cada ação.
- **Menos cópias na memória.** Com 90 MB de texto, o pico caiu de 718 para 576 MB. Em bases pequenas nada muda: o pico, de cerca de 400 MB ao abrir, vem principalmente dos 256 MiB exigidos pelo Argon2id.

**O que não mudou**

- O perfil do Argon2id, a cifra e o formato CPV1 são os mesmos. As versões 1.4.3 e 1.4.4 abrem os cofres uma da outra.
- A otimização não reduz o custo definido para proteger a senha. Quem tenta adivinhá-la já podia usar uma implementação rápida; por isso, uma senha longa e única continua sendo a principal defesa.

Um cofre de referência gravado pela 1.4.3 faz parte dos testes e acusa qualquer quebra acidental de compatibilidade. O limite conhecido é a busca: com 90 MB de texto, cada tecla ainda leva cerca de 0,3 s.

## Usar o Caderno

**Criar base** e **Escolher base** começam em Documentos. Ao iniciar, o Caderno procura a última base. Para bases externas ao container, escolha outra vez a pasta que contém o arquivo e informe a senha. A permissão vale para a pasta selecionada e suas subpastas. Ao anexar uma imagem, selecione o arquivo individualmente.

Use **⌘N** para criar uma nota e **⌘S** para salvar. **⌘J** leva o foco ao texto; **⌘F** foca a busca de notas; **⌘K** abre a busca rápida de coleções. No corpo, **⌘B** alterna o negrito e **⌘I** alterna o itálico em Markdown. **⌃⌘E** (Control + Command + E) expande ou restaura a escrita, e **⌃⌘L** alterna o Modo Carta. **Escape** sai da escrita expandida. A contagem de palavras acompanha o rascunho. Clique numa miniatura de imagem anexada para abri-la em uma janela ampliada. Use **Renomear** ao lado da imagem; o Caderno preserva sua extensão e só grava o novo nome ao salvar a nota. Remover uma imagem pede confirmação. No calendário, o número vermelho ao lado do dia indica quantas notas foram criadas naquela data.

Clique numa coleção da barra lateral para filtrar a lista de notas; clique novamente nela para limpar esse filtro. Clique com o botão direito numa coleção para renomeá-la ou criar uma nota já associada a ela. No Mac, Control-clique também abre esse menu. Os filtros de busca, hashtag, favorita e calendário continuam combináveis. Controles ativos mostram o cursor de mão; itens desativados mantêm a seta.

Use **Expandir escrita** para ocultar a navegação e os metadados. Nesse modo, **Modo Carta** centraliza uma folha de largura fixa com área de escrita próxima à largura de texto do Word em zoom de 100%. A folha mantém a largura ao redimensionar ou usar tela cheia; a área visível acompanha a altura da janela. **Largura ampla** restaura o campo fluido. O atalho **⌃⌘L** alterna os dois e, fora da escrita expandida, abre direto em Carta. Salvar mantém o modo, o cursor e a rolagem.

Copie uma imagem no macOS e use **Colar imagem** ou **⌘V** no corpo da nota. A colagem de texto continua normal; uma imagem copiada aparece como anexo em rascunho até salvar a nota. Ao lado do nome de cada imagem aparece o espaço que ela ocupa, em kB. A lista mostra de uma a três imagens por vez, conforme a altura da janela; role para ver as demais.

**Exportar nota** cria um arquivo Markdown na pasta da base, com o conteúdo atual do editor. O aplicativo pede confirmação e nunca substitui um arquivo existente. O `.md` fica fora da proteção do cofre; guarde-o em uma localização apropriada.

**Alterar senha…**, na barra lateral, troca a senha da base aberta. O Caderno pede a senha atual, recriptografa o arquivo com uma chave nova e mantém a nota aberta. Backups e cópias antigas continuam abrindo com a senha anterior; exporte um backup novo depois da troca e, se a senha antiga foi exposta, apague as cópias que dependem dela.

Exporte um backup para outra localização e teste a restauração em um destino novo. Guarde a senha correspondente a cada cópia. A senha é necessária para recuperar o conteúdo. Evite editar a mesma base em duas versões do aplicativo.

### Limites e capacidade de cada base

Cada base tem quatro limites. Vale o que for atingido primeiro:

| Limite | Valor | O que conta |
|---|---|---|
| Conteúdo | 100 MB | Títulos, textos e imagens |
| Imagens | Até 8 MiB e 12 milhões de pixels cada, sem limite de quantidade | Cada imagem anexada |
| Itens internos | 100.000 | Cada nota usa 11, cada etiqueta 1 e cada imagem 6 |
| Estrutura | 10 MiB | Datas, identificadores, etiquetas e outros metadados |

Na prática:

- O aplicativo ainda não mostra quanto da base está em uso. Se um limite for ultrapassado, ele recusa o salvamento, preserva o arquivo anterior e mantém o rascunho no editor.
- Uma base com mais de 256 imagens só abre na versão 1.4.7 ou posterior. Versões antigas a recusam, sem danificá-la.
- O tamanho de cada imagem, em kB, aparece ao lado do nome na nota.
- Fotos de 4032 × 3024 pixels, comuns em celulares, passam do limite por pouco. Reduza-as antes de anexar.
- Prefira anexar o arquivo de uma foto a colá-la. A imagem colada é convertida para PNG e ocupou de 7 a 8 vezes mais que o JPEG nos testes.

**Por que 100 MB bastam para um caderno de texto**

As estimativas abaixo usam o codificador real do cofre e conteúdo sintético; fotos reais variam.

| Conteúdo | Quanto cabe em uma base |
|---|---|
| Só texto | 14 a 15 milhões de palavras, ou cerca de 190 livros de 75 mil palavras |
| Notas com 2 etiquetas | até 7.691 (9.090 sem etiquetas) |
| Capturas de tela simples (0,1 a 0,3 MB) | cerca de 330 a 1.000 |
| Fotos JPEG reduzidas (0,8 MB) | cerca de 125 |
| Fotos JPEG de 12 MP (3 MB) | cerca de 32 |
| Imagens de 8 MiB | 11 |

- **Texto:** a 1.000 palavras por dia, encher os 100 MB levaria cerca de 40 anos.
- **Uso misto:** 2.000 notas de 300 palavras ocupam cerca de 4 MB. Ainda cabem cerca de 950 capturas de 0,1 MB ou 320 de 0,3 MB.
- **Muitas notas curtas:** o número de notas acaba antes do espaço. Com 2 etiquetas em cada, uma nota por dia leva cerca de 21 anos para atingir o limite; cinco por dia, cerca de 4 anos.
- **Muitas fotos:** aqui os 100 MB pesam. Reduza as imagens ou divida o conteúdo em mais de uma base; cada uma tem seus próprios limites.

O teto também mantém o aplicativo ágil: cada salvamento regrava a base inteira, e bases maiores exigem mais tempo e memória.

## Testar e empacotar

Na raiz do projeto, com Python 3.13, Tkinter e ferramentas de desenvolvimento do macOS disponíveis, prepare o ambiente:

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
scripts/build_pynacl.command --install
PYTHONPATH=src .venv/bin/python -B -m pytest -q -ra
```

`build_pynacl.command` recompila o PyNaCl fixado em `requirements.txt` a partir do código-fonte oficial, com hash conferido. O script é necessário sempre que o `.venv` for recriado: a wheel oficial para macOS funciona e gera cofres compatíveis, mas calcula a chave cerca de seis vezes mais devagar em Apple Silicon, e o empacotamento a recusa. Para voltar a ela, use `.venv/bin/python -m pip install --force-reinstall --no-deps PyNaCl==1.6.2`.

Para abrir uma janela com dados sintéticos, execute `./testar_ui.command`. Os modos `--sessao` e `--integrado` executam os ensaios automáticos da interface. O roteiro para cada controle é exibido no Terminal.

Para reconstruir localmente, escolha um diretório de saída novo. O exemplo abaixo cria o pacote assinado, executa as provas e gera o ZIP com o aplicativo.

```sh
export CADERNO_BUILD_DIR=build/v1.4.7
scripts/build_macos_app.command
ditto -c -k --keepParent --norsrc "$CADERNO_BUILD_DIR/dist/Caderno.app" "$CADERNO_BUILD_DIR/Caderno-1.4.7-arm64.zip"
```

Para repetir somente as etapas sem GUI, use `scripts/build_macos_app.command --build-only`. O probe gráfico do App Sandbox e o roteiro da janela real são etapas separadas. Execute o probe pelo Terminal.app: dentro de outro sandbox, como o de alguns agentes de código, o macOS encerra o app ao iniciar. Nesse caso, o executor informa `NÃO EXECUTADO` e retorna o código 75. O roteiro do último pacote montado fica em `build/v1.4.7/Validar-no-Mac.txt`.

Os dois modos de sandbox usam `CADERNO_BUILD_DIR` quando definido e procuram o pacote em `build/v1.4.7` por padrão. Use `./testar_ui.command --sandbox-documentos` para criar um perfil temporário em Documentos. Autorize somente a subpasta indicada, salve uma nota sintética e encerre o app. O roteiro o reabre uma vez para conferir o acesso. O modo `--sandbox` usa uma pasta de teste em `build/`.

## Referências

O [plano do projeto](Plano_do_projeto.md) registra os critérios pendentes para uso com dados pessoais. A [decisão de arquitetura](Decisao_de_arquitetura_cofre.md) descreve o formato CPV1 e seus limites. A [memória do projeto](MEMORIA_DO_PROJETO.md) reúne o estado da entrega e a retomada do trabalho.
