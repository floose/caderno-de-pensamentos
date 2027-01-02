# Changelog do Caderno 2.0 (Swift)

A versão em Python tem o [próprio changelog](../CHANGELOG.md). O link da versão, no aplicativo, mostra o texto de cada versão até "Detalhes técnicos".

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
