# Memória do projeto — Caderno de Pensamentos

Mapa curto para iniciar novas sessões. Antes de agir, leia `AGENTS.md`, as instruções da tarefa e confirme Git/código; os registros abaixo não substituem essa conferência.

## Produto e regras

Aplicativo offline para macOS Apple Silicon, em Python/Tkinter, empacotado como `.app`. Texto e imagens ficam em um cofre CPV1 criptografado. **Uso com dados particulares reprovado pela auditoria; validação global pendente.**

- Responder em português. Não fazer commit, merge, rebase ou push sem autorização explícita.
- A correção autorizada do núcleo CPV1 foi concluída. A sequência do MVP abaixo foi discutida com o cético; registrar o plano não inicia novas implementações.
- Preservar alterações locais e usar somente dados sintéticos. Não versionar dados pessoais, segredos ou caminhos específicos da máquina.
- Manter `src/caderno/vault/` independente da UI e seguir a arquitetura criptográfica vigente.
- Mudanças de UI exigem testes e roteiro reproduzível na janela real, atualizado em `testar_ui.command`.

## Referências

- [`AGENTS.md`](AGENTS.md): regras obrigatórias de colaboração, implementação e segurança.
- [`Plano_do_projeto.md`](Plano_do_projeto.md): funcionalidades, histórico, aceite da UI e empacotamento.
- [`Decisao_de_arquitetura_cofre.md`](Decisao_de_arquitetura_cofre.md): formato CPV1, limites e contratos vigentes.
- [`Plano_de_desenvolvimento_criptografia.md`](Plano_de_desenvolvimento_criptografia.md): testes, medições e gates do cofre.
- [`REVISAO_SOL_HIGH.md`](REVISAO_SOL_HIGH.md): achados e evidências da auditoria de 2026-11-04.

Detalhes e históricos pertencem a esses documentos; evitar duplicá-los aqui.

## Estado de retomada — atualizado em 2026-11-14

- Branch de trabalho: `feature/ui-vault-integration`; baseline da auditoria: `47fa106`. Auditoria, correção CPV1 e planejamento do MVP são marcos separados no histórico. Consulte `git status` e `git log` para o estado atual. Manter `erros_em_printscreens/` e outros materiais privados fora do versionamento e não abri-los sem necessidade.
- A UI integra notas, coleções, hashtags, favoritos, busca/filtros, modo expandido, Markdown/MathText, imagens e backup/restauração. O calendário usa callbacks, mas seu smoke Tk não foi concluído; houve timeout com diálogos aninhados.
- Última validação, em 2026-11-14: **245 testes passaram em 280,84 s** numa cópia exata do índice do commit de correção, sem skips/xfails, com PyNaCl real. O `.app` existente ainda contém o escritor antigo; o módulo extraído reproduziu gravação aceita seguida de recusa na reabertura. O código-fonte corrigido não valida esse pacote.
- Achados restantes: referências a anexos/rótulos/cache de fórmulas permanecem após Fechar base (probe sintético sem GUI); MathText aplica o teto de pixels após rasterizar; teste com Mock fixo não detecta exclusão de rascunho. A retenção não demonstra gravação em claro ou exfiltração. `⌘Q`/menu Sair continua hipótese a testar.
- O patch local anterior propunha **100.000.000 bytes de conteúdo + 8 MiB de estrutura**. Sua cópia integral está em `build/auditoria/cpv1-antes-correcao-20261108-112333/`. A documentação prevê 10 MiB de plaintext, 14 MiB de arquivo, 8 MiB de manifesto e de anexos agregados.

## CPV1 — correção concluída em 2026-11-08

- Três regressões falharam como esperado contra o pacote isolado do commit `47fa106`, incluindo o salvamento de texto + PNG e a criação com 10 MiB + 1 byte.
- O usuário confirmou não ter criado/salvado cofres com a versão local de 100 MB. O candidato foi aplicado à fonte com os limites documentados; nenhum arquivo particular foi consultado. A preparação valida todos os bytes de registros/frames antes de escrever; excesso preserva o cofre/sessão e permite tentar salvar novamente.
- **245 testes passaram em 280,24 s** no candidato, sem skips/xfails, com PyNaCl real. A identidade dos módulos Python aplicados à fonte foi conferida; após aplicação, **36 regressões passaram em 69,50 s** na fonte principal. O cético deu concordância final. Relatórios em `build/auditoria/cpv1-candidato-pytest.xml` e `cpv1-fonte-regressoes.xml` no mesmo diretório; detalhes no plano criptográfico.
- Correção CPV1 concluída; o `.app` ainda precisa ser reconstruído e validado. Uso privado continua reprovado até os critérios do MVP.

## MVP com dados reais — sequência acordada com o cético

Escopo recomendado: individual, offline, um Mac, arquivo local e CPV1 atual (10 MiB de plaintext). Critérios resumidos em [`Plano_do_projeto.md`](Plano_do_projeto.md#sequência-para-mvp-com-dados-reais).

1. Limpar referências da sessão ao fechar/trocar; cancelar uma troca preserva a sessão ativa.
2. Estabilizar rascunhos, navegação, calendário, erros de salvamento e fechamento por janela/menu/`⌘Q`; atualizar `testar_ui.command`.
3. Testar falhas de I/O e encerramento abrupto com backend real, preservação/reabertura e resíduos cifrados.
4. Auditar gravações e dependências com marcadores sintéticos; não gravar conteúdo em claro fora do cofre nem persistir senha/chave.
5. Validar e reconstruir um `.app` identificável com a correção; smoke, ZIP/extração, aceite físico e instalação limpa. Conta nova sozinha não comprova independência do Python global.
6. Após aceite, iniciar piloto pequeno com dados recuperáveis e backup cifrado cuja restauração foi comprovada.

**Decisão pendente:** recomendamos fórmulas literais no MVP, sem rotas de rasterização, mas o usuário ainda não escolheu. Se mantiver MathText visual, controlar o orçamento antes da alocação é condição do piloto. Nenhum corte de funcionalidade foi autorizado.

**Aceite:** todos os fluxos oferecidos validados, incluindo atalhos/menus, e nenhuma falha conhecida sem mitigação que comprometa confidencialidade, integridade, recuperação ou fechamento seguro nesse escopo. Aumento de capacidade, nova arquitetura, sincronização, backup automático, colagem e distribuição ampla ficam adiados. Próxima entrega sugerida: limpeza do ciclo de sessão.

## Retomada prática

- Janela sintética: `./testar_ui.command` roda os testes focados e abre o app em perfil isolado que rejeita cofres externos. Usar somente dados sintéticos.
- Build e smoke: `scripts/build_macos_app.command` e `scripts/package_ui_smoke.py`. Evidências anteriores em `build/auditoria/`; `build/` é ignorado pelo Git.
- Acessibilidade e comportamento ao fechar continuam pendentes. Colagem de imagens fica para avaliação separada; compatibilidade ampla, assinatura/notarização e distribuição seguem adiadas.
