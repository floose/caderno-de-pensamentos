# Memória do projeto — Caderno de Pensamentos

Ponto de entrada para novas sessões. Guarda só o que vale hoje e não se descobre lendo o código. Atualizada em 2027-01-02.

## O que ler

| Para saber | Leia |
|---|---|
| Regras de trabalho, privacidade e Git | [`AGENTS.md`](AGENTS.md) |
| Uso, limites e empacotamento da 1.x | [`README.md`](README.md) |
| Partes, testes e montagem da 2.0 | [`prototipo-swift/README.md`](prototipo-swift/README.md) |
| O que mudou em cada versão, hashes e testes | [`CHANGELOG.md`](CHANGELOG.md) (1.x) e [`prototipo-swift/CHANGELOG.md`](prototipo-swift/CHANGELOG.md) (2.0) |
| Formato do cofre | [`Decisao_de_arquitetura_cofre.md`](Decisao_de_arquitetura_cofre.md) |

Os planos e relatórios da 1.0 foram apagados em 2027-01-02 por estarem superados. Continuam no histórico do Git, até o commit `53c2cea`.

## Situação

- **1.x, Python (`src/`):** estável na 1.4.7 e só com correções. Identidade verde.
- **2.0, Swift (`prototipo-swift/`):** em beta, recebe os recursos novos. Identidade azul. A pasta mantém o nome do protótipo, mas é a versão em desenvolvimento.
- As duas ficam na `main`, abrem os mesmos cofres e têm identificadores próprios, por isso convivem no mesmo Mac.
- A versão da 2.0 é definida em `prototipo-swift/Sources/Nucleo/LocalFiles.swift`.

## Ponto de parada (2027-01-02)

- A `2.0.0-beta.9` está publicada na `main`, com tag. O usuário começou o período de uso real; nenhum desenvolvimento está em andamento.
- Ao retomar, pergunte primeiro o que o uso mostrou. Defeitos relatados vêm antes de recursos novos. Confirme a versão instalada, pois um teste já falhou por estar numa cópia antiga.
- As últimas mudanças foram feitas direto na `main`, a pedido do usuário. Se isso vale sempre, no lugar das branches curtas do `AGENTS.md`, ainda não foi decidido.

## Decisões do usuário

- **Requisito eliminatório:** toda versão nova abre todos os cofres antigos.
- O cofre e a criptografia são independentes da interface.
- Uso pessoal em um Mac, código público no GitHub. Sem App Store, notarização ou venda.
- A criptografia atual (CPV1, Argon2id, XChaCha20-Poly1305) é suficiente. Só um defeito concreto justifica mudá-la.
- 100 MB por base, 8 MiB por imagem e nenhum teto de quantidade de imagens. As imagens são recortes de tela, até 10 a 20 por nota; resoluções muito grandes não são prioridade.
- Várias bases abertas: a opção fica só no menu do ícone no Dock. A janela nova não oferece a última base, e uma base já aberta gera aviso.
- Justificar no Modo Carta muda só a aparência. O PDF sai pelo seletor do macOS, com o título da nota como nome.
- O histórico do Git não será reescrito: e-mails e fuso horário dos commits são conhecidos.
- O clique na versão mostra os recursos e, em outra aba, as novidades. O autor exibido no Sobre é `floose`, por escolha do usuário; não use o nome completo.

## Armadilhas da 2.0 (Swift)

- Há só as ferramentas de linha de comando da Apple. Os testes rodam por `scripts/testar.command`; `swift test` direto não encontra o módulo `Testing`.
- O App Sandbox dá acesso aos arquivos escolhidos, e não às pastas.
- O campo de texto é o mesmo objeto em todos os modos de tela. Não o recrie: isso perde cursor, rolagem e desfazer.
- Redefinir `readablePasteboardTypes` faz o `pasteAsPlainText` do sistema não colar nada, sem erro. Colar passa por `BodyEditor.paste(from:)`; texto tem prioridade sobre imagem.
- Teste a área de transferência com `NSPasteboard.withUniqueName()`, nunca com a do usuário.
- Os menus valem para a janela ativa e a consultam ao serem usados. Não guarde um caderno dentro de um item de menu.
- `onExitCommand` só funciona com um elemento em foco. Em folhas sem campo de texto, use `closesOnEscape`.
- Folhas precisam de conteúdo com tamanho fixo; com um mínimo flexível, encolhem e cortam o conteúdo.
- A maior parte do tempo para abrir um cofre é a derivação da senha, proposital.
- `montar_app.command` recusa a montagem se o app já existir ou se a versão não tiver novidades escritas.

## Armadilhas da 1.x (Python)

- Depois de recriar o `.venv`, rode `scripts/build_pynacl.command --install`. A biblioteca oficial é lenta em Apple Silicon, e o empacotamento a recusa.
- `save_entry` atualiza o editor no lugar. Chamar `refresh_notes` ao salvar destrói cursor, desfazer e modo de escrita.
- `_fit_attachment_list` roda no redimensionamento e precisa tolerar a lista já destruída.
- Nas telas, ações são empacotadas antes do conteúdo para não sumirem na janela mínima.
- O probe gráfico do App Sandbox só vale fora de outro sandbox. O código 75 significa prova **não executada**, nunca aprovação.
- `tests/fixtures/cofre_referencia.cpv` foi gravado pela 1.4.3. Não o regrave para fazer um teste passar: a falha indica quebra de compatibilidade.

## Pendências

**Para a `2.0.0`:**
- duas a três semanas de uso real sem perda de texto;
- um backup exportado e restaurado pelo usuário;
- uma atualização do app instalado sem problemas;
- ensaio de disco cheio e de interrupção durante a gravação (adiado pelo usuário em 2027-01-02; não iniciar sem pedido);
- nenhum defeito grave aberto.

**Aceite manual:** o usuário aceitou todos os recursos da 2.0 até a `beta.9`. Falta só relatar a cópia instalada da 1.4.7.

**Limitações conhecidas:**
- Imagens acima de 12 milhões de pixels são recusadas nas duas versões.
- Na 1.x, criar base ou backup em exFAT falha, e falta de memória ou erro de leitura na abertura aparece como senha incorreta. A 2.0 não foi testada em exFAT.
- Na 1.x, a busca percorre todas as notas a cada tecla.

## Validação

- Durante o desenvolvimento, rode o menor conjunto de testes que cobre a mudança. Rode tudo antes de integrar, montar uma versão ou mexer em persistência e segurança.
- Os comandos estão nos READMEs. Suíte completa da 1.x: `PYTHONPATH=src .venv/bin/python -B -m pytest -q -ra`.
- Registre o que foi executado e o que não foi. Montar o pacote não equivale a testar a janela.

## Como manter este arquivo

- Registre decisões, armadilhas e pendências. Resultados de testes e hashes vão para o `CHANGELOG`.
- Ao concluir uma pendência, apague-a daqui; o Git guarda o histórico.
- Não crie relatórios ou planos datados na raiz.
- Se passar de cerca de 8 KB, está na hora de outra limpeza.
