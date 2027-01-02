# Instruções para agentes deste repositório

Antes de alterar o projeto, leia [`MEMORIA_DO_PROJETO.md`](MEMORIA_DO_PROJETO.md) e as instruções da tarefa. A memória aponta os documentos de referência e o estado atual; confirme sempre o estado real do Git e do código, pois a memória pode ficar desatualizada.

## Regras de colaboração

- Responda em português, salvo pedido diferente.
- Não faça commit, merge, rebase ou push sem autorização explícita.
- Antes de cada commit ou push, confira se as linhas novas expõem dados sensíveis e informe o resultado. Hashes de pacotes ficam no `CHANGELOG`, não no README.
- Não implemente código sem solicitação explícita; quando solicitado, conclua a tarefa e informe arquivos alterados e validações feitas.
- Preserve a privacidade: não adicione caminhos pessoais, nomes, localização, segredos, dados reais ou informações da máquina ao código, testes e documentação versionada.
- Prefira soluções pequenas e claras. Mantenha funções com até 50 linhas; divida-as quando necessário.
- Evite ambiguidade no código: use nomes e APIs que expressem uma intenção semântica única, remova parâmetros redundantes ou concorrentes e centralize valores/estilos repetidos em tokens ou objetos compartilhados. Encapsule comportamento compartilhado quando isso reduzir divergência, sem criar abstrações além do necessário.
- Documente APIs públicas e funções sensíveis com docstrings que expliquem finalidade, entradas/saídas, erros e garantias relevantes. Comente invariantes criptográficas ou de persistência não óbvias; evite comentários linha a linha que apenas repetem o código.
- Crie testes automatizados focados para funcionalidades e regressões plausíveis. Evite casos duplicados que só aumentem a suíte sem cobrir uma falha distinta. Durante o desenvolvimento, rode o menor conjunto relevante; rode a suíte completa antes de integração/build de versão e em mudanças transversais, de persistência ou de segurança.
- Toda mudança de UI deve incluir um modo reproduzível de experimentá-la pela janela real, com instruções curtas e resultados esperados; testes unitários isolados não substituem esse roteiro manual. Atualize o script raiz `testar_ui.command`, que roda os testes focados da UI e inicia o app num perfil de teste que rejeita cofres fora da pasta sintética.
- Sempre que o usuário pedir, atualize a janela de novidades do app (link da versão, no canto superior direito). O texto vem do [`CHANGELOG.md`](CHANGELOG.md): escreva em linguagem simples, na seção da versão atual e antes de `### Detalhes técnicos`; hashes, commits e resultados de build ficam depois desse título. Confira a janela pela fonte. O `.app` só recebe o texto novo numa nova build, que também depende de autorização. Ao preparar uma versão sem novidades escritas, lembre o usuário, pois a build será recusada.
- Não altere a interface durante o trabalho do cofre criptográfico, salvo solicitação explícita de integração.

## Duas versões no mesmo repositório

- A `main` contém as duas versões: a 1.x, em Python (`src/`, `tests/`, `scripts/`), estável e só com correções, e a 2.0, em Swift (`prototipo-swift/`), que recebe os recursos novos.
- Use branches curtas, `python/nome-da-mudança` ou `swift/nome-da-mudança`, e integre-as na `main`. Não mantenha uma branch permanente por versão.
- Comece os commits com o escopo: `fix(python): …`, `feat(swift): …`. Não misture as duas versões no mesmo commit, salvo documentação comum.
- Marque cada versão publicada com uma tag no commit do pacote: `v1.4.8`, `v2.0.0-beta.1`, `v2.0.0`.
- Toda versão nova abre todos os cofres antigos. Mudanças no cofre de qualquer versão exigem `prototipo-swift/scripts/verificar_compatibilidade.py`.
- Ao criar, mudar ou retirar um recurso da versão em Swift, atualize também `prototipo-swift/RECURSOS.md`, que o app mostra no link da versão.
- As novidades da versão em Swift ficam em `prototipo-swift/CHANGELOG.md`, com as mesmas regras de escrita do `CHANGELOG.md` da 1.x.
- Na versão em Swift, o roteiro de testes da interface é `prototipo-swift/testar_ui.command`, e a criptografia fica só em `prototipo-swift/Sources/Cofre`.

## Privacidade durante testes e diagnósticos

Tudo o que um comando exibe, inclusive imagens, entra na conversa com o agente e pode ficar no histórico dela.

- Capture somente a janela de teste, pelo identificador dela (`screencapture -l`). Nunca capture a tela inteira nem uma região: outro aplicativo, ou o Caderno em uso com notas reais, pode estar na frente.
- Antes de abrir janelas de teste ou capturar imagens, avise o usuário e espere a confirmação. Peça que feche aplicativos sensíveis e não digite durante o ensaio, pois a janela pode tomar o foco do teclado.
- Não liste nem leia pastas pessoais, relatórios do sistema, contas ou credenciais sem explicar antes o motivo e o que será exibido. Restrinja a saída ao necessário.
- Se algo pessoal for exposto, pare, informe imediatamente o que foi visto e onde pode ter ficado gravado, e não repita o conteúdo.

## Segurança do cofre

- Não invente primitivas criptográficas. Siga a decisão vigente em [`Decisao_de_arquitetura_cofre.md`](Decisao_de_arquitetura_cofre.md).
- Fixtures devem ser sintéticas. Nunca grave senha, chave, plaintext de usuário ou cofre real no repositório.
- Preserve a separação entre `src/caderno/vault/` e UI: o pacote do cofre não depende de Tkinter nem de `caderno.ui`.
- Trate claims de segurança e testes ignorados como limitações explícitas; não declare criptografia validada sem executar os testes com o backend real.
