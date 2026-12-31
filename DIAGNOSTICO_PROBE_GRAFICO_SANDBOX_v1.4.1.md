# Diagnóstico do probe gráfico do App Sandbox — v1.4.1

Data da investigação: 31/12/2026

## Conclusão — causa localizada

O pacote não tem defeito. O probe aborta quando é iniciado por um processo que já está em um sandbox do macOS. Os mesmos binários, sem recompilação, deram estes resultados:

| Início do probe | Build | Resultado |
|---|---|---|
| Direto, sem sandbox externo | 1.4.1 e 1.4 | Fluxo completo aprovado e alvo externo preservado |
| `sandbox-exec` com perfil permissivo | 1.4.1 e 1.4 | `-5` (`SIGTRAP`), sem saída nem checkpoint |
| `sandbox-exec` sem acesso a `com.apple.secinitd`, ou com perfil restritivo | 1.4.1 | `-6` (`SIGABRT`), sem saída, checkpoint ou `.ips` |

No caso `-5`, o log registrou `Could not set sandbox profile data: Operation not permitted`, e o stack trace termina em `libsystem_secinit.dylib!_libsecinit_appsandbox`. Isso ocorre na carga do processo, antes do bootloader, do Python e do Tk.

**Limite:** o ambiente das execuções originais não foi registrado. Que elas partiram de um terminal restrito é uma inferência baseada na reprodução dos mesmos sintomas.

**Correção:** `scripts/run_sandbox_probe.py` detecta o sandbox externo antes de iniciar o probe, informa `NÃO EXECUTADO` e retorna 75. A leitura do `.ips` foi corrigida para o formato real (cabeçalho e corpo JSON, bibliotecas em `usedImages`) e aguarda até 10 segundos pela gravação. A detecção usa `sandbox_check`, uma API privada; se ela não existir, a prova segue sem o aviso.

**Regra:** execute o probe pelo Terminal.app, fora de outro sandbox. O aceite manual da cópia instalada continua pendente.

As seções seguintes preservam a investigação inicial. A conclusão acima substitui suas hipóteses e próximas etapas.

## Resumo inicial

O probe gráfico empacotado `CadernoSandboxProbe` terminou com código `-6` em três execuções no ambiente atual. No macOS, esse retorno corresponde ao encerramento por `SIGABRT`. As execuções não produziram saída do probe, checkpoint do fluxo Tk nem relatório `.ips` encontrado pelo executor.

O mesmo resultado ocorreu ao executar o probe guardado na build 1.4 anterior. Isso enfraquece a hipótese de que a alteração do Modo Carta, isoladamente, tenha causado o crash. Como as duas builds foram testadas no mesmo Mac e pelo mesmo executor, essa comparação não determina a causa.

## O que foi verificado

- A suíte completa da fonte passou: 370 testes em 440,01 segundos.
- `scripts/build_macos_app.command --build-only` terminou com sucesso.
- O app empacotado declara versão 1.4.1, usa executável arm64 e passou na verificação de assinatura ad hoc.
- Os probes empacotados de CPV1, troca de senha e backup/restauração passaram.
- O ZIP foi testado e não apresentou erro de integridade. SHA-256: `9ea2c17f0e2463de69a830c5ca0089199ef3bc2e59fb54e9e21a335b8b09a56c`.
- A execução gráfica da v1.4.1 falhou durante a build completa e novamente ao chamar o executor diretamente. O probe da v1.4 antiga também terminou com `-6`.
- O executor verificou o arquivo externo sintético depois de cada tentativa e não apontou alteração de conteúdo, permissões ou atributos estendidos.

## Diagnóstico disponível e limites

O executor confirma assinatura e entitlements antes de iniciar o processo. Depois, lança `CadernoSandboxProbe.app/Contents/MacOS/CadernoSandboxProbe` com um caminho sintético. O probe foi compilado como app windowed e tem checkpoints para a inicialização do Python, validação do container, recusas de escrita e inicialização do Tk.

O executor não recebeu stdout nem stderr e não localizou um `CadernoSandboxProbe*.ips` recente nos diretórios de relatórios de diagnóstico que consulta. Não apareceu checkpoint `result-progress.txt` ou `sandbox-probe-progress.txt`.

Esses sinais são compatíveis com um aborto no bootloader ou no início do runtime empacotado, antes de o fluxo registrar progresso. Como a aplicação é windowed e não há stack trace, não é possível determinar se a causa está no bootloader, no runtime, no Tk, no sandbox ou em outro componente do ambiente. O código `-6`, sozinho, não distingue essas causas.

A execução `--build-only` não testa a janela nem substitui o probe gráfico. O aceite manual da cópia instalada também continua pendente.

## Reprodução

Na raiz do repositório, para a build 1.4.1:

```sh
CADERNO_SANDBOX_BUILD_DIR=build/v1.4.1/ui-smoke \
  .venv/bin/python -B scripts/run_sandbox_probe.py --mvp
```

Para comparar com o probe da build 1.4 anterior:

```sh
CADERNO_SANDBOX_BUILD_DIR=build/v1.4/ui-smoke \
  .venv/bin/python -B scripts/run_sandbox_probe.py --mvp
```

O executor cria um arquivo externo sintético descartável, verifica a assinatura e os entitlements, lança o probe e confirma que o arquivo externo permanece intacto. Não use dados reais nessa investigação.

## Próximas etapas para localizar a causa

1. Repetir uma execução e consultar imediatamente o app Console em **Relatórios de Diagnóstico**, procurando `CadernoSandboxProbe`. Guardar o relatório `.ips` se o macOS gerar um.
2. Se não houver `.ips`, observar o log unificado durante a execução e registrar mensagens relacionadas a `CadernoSandboxProbe`, ao App Sandbox, ao carregamento de bibliotecas e ao Tk.
3. Criar uma variante diagnóstica do probe com console e os mesmos entitlements. Compará-la com a variante windowed ajuda a separar inicialização do bootloader de inicialização gráfica/Tk.
4. Acrescentar um checkpoint anterior ao primeiro import de Tk e manter checkpoints antes e depois da criação de `tk.Tk()`. Repetir até identificar a última etapa concluída.
5. Aplicar a correção à etapa localizada. Só considerar a prova aprovada depois que o fluxo completo passar, registrar os checkpoints até o encerramento e confirmar a integridade do alvo externo.

Não há evidência suficiente para alterar o Modo Carta como tentativa de corrigir este crash. Primeiro é preciso obter uma etapa ou stack trace que identifique o componente que aborta.
