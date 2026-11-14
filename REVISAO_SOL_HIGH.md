# Revisão de testes e código — GPT 6.1 Sol High

Data: 2026-11-04. Baseline: `47fa106`. Revisão em dois papéis, desenvolvedor e cético, ambos configurados como GPT 6.1 Sol com esforço High; a coordenação repetiu as duas reproduções principais. Usados somente dados sintéticos. Esta auditoria não modifica código de produção nem conclui a validação da v1.0.

## Parecer

**Reprovado para dados particulares.** Existe um defeito confirmado que permite substituir um cofre válido por outro que o próprio programa não consegue reabrir. A aprovação anterior das funcionalidades e uma suíte verde não cobrem esse cenário.

O histórico Git identifica commits e alterações, mas não demonstra qual modelo gerou cada trecho. Os achados são atribuídos ao código e à cobertura, sem atribuição de autoria ao modelo Luna.

## Achados confirmados

### Alto — salvamento produz cofre que o leitor rejeita

- Código: `src/caderno/vault/codec.py:120` (`encrypt_file`) e `:214` (limite do leitor); chamada de gravação em `src/caderno/vault/api.py:202` e publicação por `os.replace` em `:89`.
- O escritor aceita manifesto de até 8 MiB e anexos de até 8 MiB agregados, limitando o arquivo cifrado a 14 MiB. Ele não aplica o limite de 10 MiB de plaintext que o leitor exige.
- Reprodução com PyNaCl real: corpo ASCII de 6 MiB e PNG RGB sintético de 1400 × 1400 pixels, com aproximadamente 5,9 MB. A imagem e o teste de capacidade de anexos da UI passam. O plaintext total fica em aproximadamente 12,18 MB, acima de 10.485.760 bytes.
- `session.save()` retorna sucesso e substitui os bytes da versão anterior. Após fechar, `open_vault()` com a mesma senha levanta `InvalidVaultError: Conteúdo do cofre excede o limite`.
- A ausência da guarda já existia em `927f2a2`, cujo manifesto era limitado a 1 MiB. O aumento para 8 MiB em `2eefba0` tornou alcançável a divergência; a integração de anexos expõe a combinação pela UI. Os limites de escrita e leitura divergem.
- Cobertura ausente: fronteiras do tamanho total dos registros, combinando texto, anexos e overhead. A regressão necessária deve exigir rejeição antes da publicação e preservação dos bytes e do snapshot anteriores.

### Médio — limite de renderização matemática aplicado depois da alocação

- Código: `src/caderno/markdown_preview.py:307`, especialmente `parser.parse` em `:328` e o teste de pixels em `:335`.
- A expressão sintética `\genfrac{}{}{100000}{}{a}{b}`, com 28 caracteres, passa pelas guardas de comprimento, profundidade e comandos dimensionais.
- O parser real produz raster de 300.020 × 10 pixels (3.000.200 pixels), embora o teto configurado seja 500.000. O app devolve a fórmula literal somente depois dessa alocação; o cache interno da biblioteca mantém o resultado rejeitado.
- Valores numéricos maiores podem ampliar o consumo de recursos. Não foi provocado esgotamento de memória nem comprovado encerramento do processo; esse impacto é uma inferência, não um resultado do teste.
- Cobertura ausente: comandos dimensionais alternativos e garantia de orçamento antes da rasterização. O teste existente de `hspace` não cobre `genfrac`.

## Limitações dos testes e do smoke

- **Falsa garantia de preservação de rascunho:** `tests/test_ui_calendar.py:60` usa `Mock.get.return_value` fixo e substitui `_populate_note_list`. Uma mutação somente em memória que chama `body_editor.delete('1.0', 'end')` ainda deixa esse teste passar. Não foi aplicada essa mutação aos arquivos de produção.
- **Eventos reais ausentes nos fakes:** `FakeNoteList` altera listas Python sem gerar `<<ListboxSelect>>`. A sequência completa do smoke fonte ficou bloqueada por 120 s. O trace mostra seleção da lista → `select_entry` → confirmação de alterações → `wait_window`, com duas camadas de diálogo, dentro do loop da etapa de calendário. O trace é compatível com `quit` não encerrar uma espera modal aninhada; a origem precisa desses eventos ainda requer isolamento.
- **Limite dessa evidência:** um probe Tk isolado de aplicação do filtro, com nota ativa e rascunho, não abriu prompts e preservou o texto. Não foi demonstrada perda automática de rascunho pelo calendário. É necessário reproduzir e testar a sequência de eventos pendentes das etapas anteriores.
- **Layout:** as medidas aproximadas com Pillow não comprovam o layout das fontes reais do Tk na janela.
- **Suspeita sem confirmação:** o projeto registra `WM_DELETE_WINDOW`, mas não há tratamento explícito de CmdQ/menu Sair do macOS. A proteção de rascunhos por esse caminho precisa de teste real antes de classificar como defeito.

## Validações

`PYTHONPATH=src .venv/bin/python -m pytest -q -ra`: **209 passed in 420.39s**, exit code 0, sem skips ou xfails, com PyNaCl 1.6.2 real. A execução ocorreu junto de probes e reproduções; sua duração não é um benchmark isolado. Logs e resumo sanitizados: `build/auditoria/pytest-completo.txt` e `pytest-resumo.json`.

Checks sintáticos de 25 arquivos Python, sintaxe dos dois scripts `.command` e `git diff --check` passaram. A coleta encontrou 209 casos em nove módulos, incluindo 57 casos do cofre; não foram encontrados nomes de testes duplicados nem marcadores `xfail`.

Quatro probes adicionais com backend real rejeitaram corretamente schema inválido após autenticação, frames reordenados, frames duplicados e `TAG_FINAL` autenticado não vazio. Nenhum publicou uma sessão.

Scripts, métricas, mutação em memória e traces locais estão em `build/auditoria/`, ignorado pelo Git. As reproduções usam diretórios temporários e não alteram cofres existentes.

## Ordem recomendada para uma correção autorizada

1. Unificar limites de escrita/leitura e adicionar regressões de fronteira que preservem o cofre anterior.
2. Limitar o trabalho matemático antes da alocação e conferir caches da biblioteca.
3. Corrigir a cobertura de estado real e eventos Tk; concluir o smoke sem diálogos inesperados.
4. Reexecutar os testes afetados e o ciclo integrado; só então avaliar os demais gates da v1.0.
