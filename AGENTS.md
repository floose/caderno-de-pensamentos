# Instruções para agentes deste repositório

Antes de alterar o projeto, leia [`MEMORIA_DO_PROJETO.md`](MEMORIA_DO_PROJETO.md) e as instruções da tarefa. A memória aponta os documentos de referência e o estado atual; confirme sempre o estado real do Git e do código, pois a memória pode ficar desatualizada.

## Regras de colaboração

- Responda em português, salvo pedido diferente.
- Não faça commit, merge, rebase ou push sem autorização explícita.
- Não implemente código sem solicitação explícita; quando solicitado, conclua a tarefa e informe arquivos alterados e validações feitas.
- Preserve a privacidade: não adicione caminhos pessoais, nomes, localização, segredos, dados reais ou informações da máquina ao código, testes e documentação versionada.
- Prefira soluções pequenas e claras. Mantenha funções com até 50 linhas; divida-as quando necessário.
- Evite ambiguidade no código: use nomes e APIs que expressem uma intenção semântica única, remova parâmetros redundantes ou concorrentes e centralize valores/estilos repetidos em tokens ou objetos compartilhados. Encapsule comportamento compartilhado quando isso reduzir divergência, sem criar abstrações além do necessário.
- Documente APIs públicas e funções sensíveis com docstrings que expliquem finalidade, entradas/saídas, erros e garantias relevantes. Comente invariantes criptográficas ou de persistência não óbvias; evite comentários linha a linha que apenas repetem o código.
- Crie testes automatizados focados para funcionalidades e regressões plausíveis. Evite casos duplicados que só aumentem a suíte sem cobrir uma falha distinta. Durante o desenvolvimento, rode o menor conjunto relevante; rode a suíte completa antes de integração/build de versão e em mudanças transversais, de persistência ou de segurança.
- Toda mudança de UI deve incluir um modo reproduzível de experimentá-la pela janela real, com instruções curtas e resultados esperados; testes unitários isolados não substituem esse roteiro manual. Atualize o script raiz `testar_ui.command`, que roda os testes focados da UI e inicia o app num perfil de teste que rejeita cofres fora da pasta sintética.
- Sempre que o usuário pedir, atualize a janela de novidades do app (link da versão, no canto superior direito). O texto vem do [`CHANGELOG.md`](CHANGELOG.md): escreva em linguagem simples, na seção da versão atual e antes de `### Detalhes técnicos`; hashes, commits e resultados de build ficam depois desse título. Confira a janela pela fonte. O `.app` só recebe o texto novo numa nova build, que também depende de autorização. Ao preparar uma versão sem novidades escritas, lembre o usuário, pois a build será recusada.
- Não altere a interface durante o trabalho do cofre criptográfico, salvo solicitação explícita de integração.

## Segurança do cofre

- Não invente primitivas criptográficas. Siga a decisão vigente em [`Decisao_de_arquitetura_cofre.md`](Decisao_de_arquitetura_cofre.md) e o plano/revisão em [`Plano_de_desenvolvimento_criptografia.md`](Plano_de_desenvolvimento_criptografia.md).
- Fixtures devem ser sintéticas. Nunca grave senha, chave, plaintext de usuário ou cofre real no repositório.
- Preserve a separação entre `src/caderno/vault/` e UI: o pacote do cofre não depende de Tkinter nem de `caderno.ui`.
- Trate claims de segurança e testes ignorados como limitações explícitas; não declare criptografia validada sem executar os testes com o backend real.
