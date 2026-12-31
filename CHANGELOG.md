# Changelog

## 1.4.1 — editor em Modo Carta e ações de coleção

- No modo Expandir escrita, **Modo Carta** centraliza uma folha de largura fixa, com área de texto inspirada na largura do Word em zoom de 100%; **Largura ampla** restaura o campo fluido.
- A folha mantém a largura e o alinhamento central ao redimensionar ou maximizar a janela. O fundo e a página usam cores da paleta existente.
- O clique direito numa coleção oferece **Renomear** e **Nova nota nesta coleção**; Control-clique também abre o menu no Mac.
- A versão preserva a compatibilidade com bases CPV1 v1.
- Suíte completa: 370 testes aprovados. Probes empacotados de CPV1, troca de senha e backup/restauração aprovados; ZIP íntegro, assinatura válida e executável arm64.
- A prova gráfica do App Sandbox passou no pacote sem alterações. O código -6 anterior ocorre quando o probe é iniciado dentro de outro sandbox; o executor agora detecta essa condição e informa que a prova não foi executada. A leitura de relatórios `.ips` também foi corrigida. Aceite manual da janela e da cópia instalada permanece pendente.
- ZIP local: `build/v1.4.1/Caderno-1.4.1-arm64.zip`. SHA-256: `9ea2c17f0e2463de69a830c5ca0089199ef3bc2e59fb54e9e21a335b8b09a56c`. Fonte: `c015a67b018fa9ea7f68cabff7206ee3e772e20e89b368832e9d250e25c98f5f`, commit `3472e9d`.

## 1.4 — sandbox e validação local (31/12/2026)

- Corrige a montagem do probe do App Sandbox e a verificação de anexos reabertos.
- Probe empacotado passou no Mac, incluindo recusas de escrita fora do container, GUI Tk, CPV1 e integridade do alvo externo.
- Suíte completa: 366 testes aprovados. Probes empacotados de CPV1, troca de senha e backup/restauração aprovados.
- ZIP arm64 extraído e conferido. Aceite manual da cópia instalada em Aplicativos aprovado pelo usuário com dados sintéticos.

Registro das funcionalidades por versão do Caderno. As versões do aplicativo preservam o formato de cofre CPV1 v1; não houve migração do formato entre estas entregas.

## 1.3 — rebuild arm64 (27/12/2026)

- Colar imagem PNG/TIFF do clipboard pelo botão **Colar imagem** ou ⌘V/Ctrl+V; paste de texto permanece normal.
- Renomear imagens anexadas no editor. A extensão acompanha o MIME detectado, e o nome novo é persistido junto com o snapshot cifrado ao salvar.
- Atalhos ⌘J para ir ao corpo, ⌘F para buscar notas e ⌘K para localizar uma coleção por digitação, setas e Enter.
- Mantém visualização ampliada e remoção confirmada de anexos, exportação Markdown, filtro por clique nas coleções e os controles de segurança CPV1.
- A build 1.3 anterior foi arquivada em `build/lixo/`; esta rebuild incorpora os atalhos adicionados depois daquele pacote. Suíte completa: 363 testes aprovados. Probes empacotados do cofre, assinatura e ZIP íntegro conferidos.
- Pacote instalável: `build/v1.3/Caderno-1.3-arm64.zip`. Em 27/12, o aceite gráfico ficou pendente.
- Em 31/12, o probe corrigido passou no App Sandbox e confirmou a reabertura dos anexos e a preservação do arquivo externo. O roteiro manual da v1.3 também passou com dados sintéticos, incluindo a autorização da pasta, a reabertura da nota e a restauração do backup.

## 1.2 — versão de código; sem build independente arquivada

- Exportar a nota aberta para Markdown na pasta do cofre, com confirmação e sem substituir arquivos existentes.
- Filtrar notas ao clicar numa coleção da barra lateral; clicar nela de novo limpa o filtro. Cursores de mão nos controles clicáveis.

## 1.1

- Abrir imagens anexadas numa janela de prévia ampliada.
- Confirmar antes de remover uma imagem da nota.

## 1.0

- Notas locais num arquivo CPV1 cifrado, com Argon2id e secretstream XChaCha20-Poly1305.
- Criar, escolher, abrir e fechar cofres; editar e organizar notas por coleções e hashtags; favoritos, busca, filtros, ordenação e calendário.
- Editor e prévia Markdown, modo de foco e distribuição inicial arm64 para macOS.
