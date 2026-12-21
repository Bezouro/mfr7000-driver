# MFR 7000 driver

Driver experimental independente para a MFR 7000 LC0001. Requer Python 3.9+ para observações e sessão efêmera, Node.js 26 para as operações gerenciadas e um transporte fornecido pelo integrador. O [contrato v1](managed/README.md) lista 25 operações de software.

## Histórico experimental v1

Na [RC26 do coordenador](https://github.com/Bezouro/esp32-classic-zigbee/blob/main/docs/rc26.md), use `python3 tools/prepare-rc26.py --rev3 --history-adapter ../mfr7000-driver/mfr_history.h` na raiz do coordenador depois de gerar a configuração local. O script instala o adaptador e as definições de histórico. As instruções manuais abaixo atendem outras compilações compatíveis.

O adaptador é opcional e requer um coordenador compatível com o histórico v1, como a compilação experimental RC26. Coloque [mfr_history.h](mfr_history.h) no caminho de inclusão do firmware. Habilite o histórico no perfil persistente e escolha a capacidade conforme a RAM disponível. O exemplo reserva 1.024 registros.

```c
#define LOCAL_HISTORY_SIZE 1024
#define LOCAL_HISTORY_ADAPTER "mfr_history.h"
```

No host, [`mfr_history.label(item.detail)`](mfr_history.py) traduz os códigos reconhecidos e devolve `None` quando não há resumo. Um registro pode indicar posição do mecanismo, método, alerta de porta aberta, diagnóstico RX24 ou RX05 ou bateria. O acionamento interno não distingue giro de botão. RX05/13 não comprova fechamento. A bateria RX05 é uma hipótese, separada do atributo ZCL. Os resumos omitem credenciais, referências individuais e corpos de mensagens.

Em bancada, foi possível recuperar a leitura de bateria ZCL após a desconexão do monitor. Reiniciar o coordenador limpa o histórico em RAM. Vários registros podem descrever um único acionamento. Mantenha o histórico separado do estado ao vivo.

## Cobertura do driver

| Situação | Evidência e limites |
|---|---|
| Testado com sucesso nos casos indicados | Uma unidade. Uso único aceito e reutilização recusada. Dinâmica aceita três vezes e recusada após cinco minutos. Agendada recusada antes, aceita dentro e recusada depois de um intervalo de dez minutos. Cadastro biométrico concluído e duas referências distintas observadas. Nenhum identificador real acompanha o código. |
| Testado funcionalmente | Autorização curta, comandos de travar e destravar com movimento observado, entrega de horário e testes de validade, alarme de porta aberta, bateria e eventos de acesso. |
| Parcial | Volume com eco confirmado em dois de três pedidos de uma série. O outro teve ACK sem eco correspondente. O estado da tranca não indica contato com o batente. Botão e giro são heurísticas. O evento não distingue senha agendada de uso único. Grupo é inferido apenas do cadastro local sem ambiguidade. |
| Implementado sem ensaio físico completo | Cadastro permanente de PIN e RFID, cancelamento, exclusão, alteração de agenda, recorrência semanal, recuperação e renovação da autorização longa, reconciliação após reset. |
| Ausente | Inventário completo de cadastros anteriores, congelamento de senhas e identificação inequívoca de todos os alarmes. |
| Fora de escopo | Rádio, interface de usuário, nuvem do fabricante, compatibilidade universal e instalação do Home Assistant. |

Amostras funcionais pequenas. Sem garantia estatística, de segurança ou de disponibilidade. O aceite de transporte não comprova movimento. Use rede de laboratório. O armazenamento gerenciado contém material de acesso em texto claro e deve permanecer fora do repositório, com permissões privadas.

**Verificação offline.** Execute `python3 -B -m unittest` e `node --test managed/test_adapter.mjs`. O teste do adaptador de histórico compila uma amostra sintética com `cc`. Os testes não enviam tráfego à fechadura. Código de [intelbras-mfr](https://github.com/redddcyclone/intelbras-mfr/tree/7a6ce02c40ab2cf2ea1653eb25f397066f3f9378) em managed/vendor sob Apache-2.0, com LICENSE, NOTICE e THIRD_PARTY.md. A adaptação da persistência está marcada no arquivo alterado.

## Referência técnica

Standalone Python 3.9+ device profile with a separate experimental remote session. It has no hardware, web, Zigbee stack or serial dependencies. 

The host owns discovery, authentication, device selection, delivery, parsing and retries. Instantiate one MFR7000 per device. Call request("lock") or request("battery") to obtain a standard HA Read Attributes descriptor. Supply validated values from the same device to update(endpoint, cluster, attribute, data_type, value). A None state means no valid measurement. Battery units are half-percent. Lock state does not indicate whether the door is open or closed.

The assumed endpoint is 1, based on the [community report for LC0001 / REXENSE](https://github.com/Koenkk/zigbee2mqtt/issues/31012). Validate the descriptor on each model. The standard attribute reader is independent of the optional LC0001 session and managed operations described below.

Bench observation on one module confirmed endpoint 1 for both attributes. The battery report and a later read may differ. This driver preserves the latest valid value and makes no estimate of physical charge. Network timeouts, parent polling and APS acknowledgements belong to the coordinator.

door_report reads DoorState (0x0003) independently of LockState. On one MFR 7000 the module reported closed with the physical door both open and closed. Treat the raw value as diagnostic only. Do not infer access or physical closure from either field.

## Experimental receive-only mapping

events.interpret accepts verified, already decoded application messages with the original trailer still attached. It deliberately ignores credential values and unrelated fields. No live adapter currently supplies such messages. The standalone tests use synthetic envelopes. Mapping references include the [community protocol notes](https://github.com/redddcyclone/intelbras-mfr/blob/main/docs/pt-BR/protocolo.md) and [MFR 7000 observations](https://github.com/Koenkk/zigbee2mqtt/issues/31012). A handle event does not measure the position of the door.

For the separate plaintext MFR 7000 variant, interpret_plain expects the complete network-verified application payload including its leading sequence byte and no trailer. No fallback between formats is attempted. Field widths and types remain hypotheses for a new unit pending local verification.

Hosts should call interpret_plain on verified unicast profile 0 cluster 4000 endpoint 0 messages. Handle, mechanism and access method mappings remain experimental. The decoder never assigns a personal identity and cannot infer physical closure. The tests use synthetic event bodies. Field observations cover one unit.

DP07 is exposed as internal_actuation. The legacy inside_handle flag is retained for compatibility. The same category appeared for a button and a mechanical turn on one unit. Do not infer the control used or the physical door position.

## Event precedence

Use one MFR7000 instance per authenticated session. Pass validated observations from interpret_plain to observe with RX05 or RX23 and a monotonic reception time in seconds. The lock property returns the last mechanism event, including abnormal status. The standard_lock field retains LockState for comparison. A standard read cannot overwrite a mechanism event. No last-known value implies physical closure or live reachability.

Only an internal actuation followed by an unlock can produce a method_hint. The lab heuristics are turn below one second and button from four through six seconds. Else the method stays unknown. These estimates are unsuitable for security decisions. Locking alone does not identify an actuator. inspect_rx05 validates the 12-byte envelope separately. Only field 0A/02 with a four-byte value at most 100 yields a candidate percentage. This never changes lock or battery. No raw field body is returned.

### Diagnóstico passivo da MFR 7000

Use `events.inspect_diagnostic(profile, cluster, source_ep, destination_ep, payload)` após autenticação e eliminação de duplicatas. O retorno inclui nome e valor opcional. RX05/13 e RX05/09 exigem tipo 04 e um byte. RX24 exige o formato 24 e corpo vazio no perfil zero, cluster 0x0FA0, EP0 para EP0. Um único RX24 confirma o formato. O perfil experimental LC0001 associa o campo 13 ao volume de 0 a 3. A periodicidade do RX24 permanece em estudo. Nenhum desses registros atualiza a posição física da porta.

### Aviso de porta mantida aberta

A mensagem RX05 com campo 09, tipo 04, tamanho 1 e valor 0B produz `Observation.door_open_alert`. Após remover duplicatas de transporte, passe a observação a `MFR7000.observe` usando um relógio monotônico. O driver conserva `last_open_alert`, o número de sequências `open_alert_series` e a contagem na sequência mais recente `open_alert_count`. A janela de 15 s de `open_alert_recent(now)` é uma estimativa de atualidade com base nos intervalos de 9,49 s observados. Uma mudança de mecanismo encerra essa indicação recente. O histórico permanece. Silêncio, movimento do mecanismo e DoorState não comprovam fechamento físico. A opção de aviso pode estar desligada na fechadura.

## LC0001 authorization and remote state machine

remote.Session is an independent Python implementation informed by the [LC0001 experimental work](https://github.com/redddcyclone/intelbras-mfr/tree/7a6ce02c40ab2cf2ea1653eb25f397066f3f9378) and [issue 4](https://github.com/redddcyclone/intelbras-mfr/issues/4). Use a fresh instance per authenticated device session. An opt-in test registration lasts 30 minutes and can replace an existing hub registration. The secret is generated locally, stays in process memory and cannot be reloaded. Closing the process does not revoke a record in the device. Do not log serialized packets. The tested site clock zone is America/Sao_Paulo.

The host must supply verified paired model identity and monotonic timestamps, filter incoming service messages, and call expire during idle time. An APS acknowledgement alone does not establish authorization. A motion report after application acceptance describes the mechanism only. Unknown outcomes require inspection and no automatic retry. Physical interoperability has not been established by unit tests.

## Operações gerenciadas para a 7K

Consulte o [contrato v1 e a matriz de cobertura](managed/README.md). O cliente Node opcional usa persistência separada. A sessão Python temporária continua somente em memória. O perfil de eventos distingue senha administrativa, temporária e dinâmica nos formatos reconhecidos.

### Identificação por digital

Em RX23, DP01 do tipo 02, a referência é um inteiro de quatro bytes em ordem de rede. O driver só aceita posições 1 a 998. A referência identifica a posição da digital. O grupo é derivado do cadastro local confirmado, por dispositivo e geração. Sem um vínculo único o grupo fica ausente. O índice fingerprints-v1.json armazena apenas geração e pares de posição e grupo, com permissões 0600. O registro acompanha as operações confirmadas pelo cliente local. Alterações feitas fora dele podem tornar o vínculo desatualizado. A indicação é informativa e não serve para autorizar ações.

### Licenças

Os componentes de terceiros mantêm suas licenças originais. Para o código próprio do driver ainda não foi definida uma licença adicional.
