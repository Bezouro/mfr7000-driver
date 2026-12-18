# MFR 7000 • LC0001 • contrato local v1

Base [intelbras-mfr, experimental/mfr7000](https://github.com/redddcyclone/intelbras-mfr/tree/7a6ce02c40ab2cf2ea1653eb25f397066f3f9378), de redddcyclone. Os módulos em vendor preservam LICENSE, NOTICE e THIRD_PARTY.md. A alteração local em persistence.mjs exige um diretório privado por dispositivo. O adaptador e a ligação por pipes são locais. O código Python do painel segue independente do Node.

## Escopo

As 25 operações do [catálogo LC0001](vendor/model_catalog.json) passam pelo validador [operation-contract.mjs](vendor/operation-contract.mjs). A lista descreve a interface de software. A aceitação física de cada operação pela MFR 7000 ainda precisa ser medida.

| Recurso | Operações | Critério |
|---|---|---|
| Som e hora | volume.set, clock.sync | Níveis de 0 a 3 via 0x13. O ACK do relógio só indica entrega. |
| Vínculo do controle | authorization.inspect, authorization.register, authorization.renew, authorization.recover, authorization.resume, authorization.adopt | O registro pode substituir outro hub. A adoção exige registro legado confirmado e compatível em disco. Uma sessão efêmera do painel não é importável. |
| Mecanismo | remote.lock, remote.unlock | A aceitação de aplicação não comprova o movimento nem a posição da porta. |
| Cadastro local | credential.enroll, credential.cancel, credential.delete, group.delete | PIN, digital e RFID. O cadastro depende da interação física solicitada pela 7K. A exclusão de grupo pressupõe grupo vazio verificado. |
| Senhas com prazo | temporal.create, temporal.edit, temporal.delete | Uso único com janela de 24 h, agenda de 10 min a 24 h ou dinâmica de 300 s. Apenas a agenda pode ser editada. A dinâmica expira sozinha. |
| Comprovação | credential.result, credential.ack, credential.review, credential.review_expired, credential.inactive, credential.reveal | Recibos por operação e geração. A revelação só devolve material gerado pelo driver, cifrado com a chave pública do solicitante. |
| Pós-reset | registry.reset_reconcile, registry.reset_result | A reconciliação apaga registros locais após restauração de fábrica verificada pelo proprietário. Não reinicia a fechadura. |

A extensão local usa um alvo LC0001 previamente vinculado, endereço curto 0x1241 e EP0. O coordenador autentica o tráfego. O cliente entrega ao driver apenas o perfil zero, cluster 0x0FA0 e extremos zero, após eliminar duplicatas. A fila local, o ACK APS, a resposta da aplicação e o movimento são sinais distintos. Não repita automaticamente operações de resultado incerto.

## Integração pelo host

Use Node.js 26 e um diretório privado por dispositivo, fora da árvore Git. O adaptador espera um host que confira o vínculo, filtre o tráfego autenticado e exija uma ação local explícita para cada operação. O host deve limitar permissões do processo, redigir logs e fornecer MFR_PRIVATE_DIR. Aponte o transporte serial da aplicação para o alvo verificado. Exemplos sintéticos em test_adapter.mjs.

Os campos aceitos ficam no [validador](vendor/operation-contract.mjs) e os intervalos em [temporal-profile.mjs](vendor/temporal-profile.mjs). O identificador de operação é gerado pelo cliente. Guarde o recibo para consultas e revisão. A primeira geração é 0. Antes de criar senhas com prazo, sincronize o relógio na mesma sessão e aguarde o fim da janela de observação. Use apenas uma identidade comprovadamente livre. Nunca digite uma senha pessoal no comando. Para credential.reveal, o cliente recebe SPKI RSA de 2048 bits em base64 e devolve ciphertext e oaep_label em base64 para RSA-OAEP com SHA-256. A etiqueta contém metadados privados.

**Privacidade.** O cliente cria arquivos locais sem criptografia de conteúdo em `~/.local/share/mfr7000/<hash>/`, diretório 0700 e arquivos privados. Podem conter autorização de longa duração e senhas temporárias. Não compartilhe, publique ou sincronize a pasta. O worker usa pipes privados que contêm quadros sensíveis. Nunca o execute diretamente nem redirecione sua saída a logs. A rede de teste usa chave inicial pública. Evite credenciais reais nesse ambiente.

## Cobertura e limites

A integração cobre a interface v1 do modelo, sem instalação de broker, entidades do Home Assistant ou funções exclusivas da MFR 3000V. O catálogo experimental mantém a 7K fora da admissão HA. RX05/13 corresponde a volume no perfil. RX05/09 com 0x0B continua como alerta de porta aberta observado localmente. A ausência do alerta e o estado dos ferrolhos não confirmam que a porta encostou no batente.

Na integração local, testes sintéticos cobrem o alvo, a confirmação, a validade temporal, duplicatas, consulta, registro de autorização, relógio, volume, perfil agendado de 35 bytes e a ponte entre Python e Node. A suíte de referência é executada separadamente. Nenhuma dessas simulações confirma o cadastro físico ou a exclusão de credenciais.
