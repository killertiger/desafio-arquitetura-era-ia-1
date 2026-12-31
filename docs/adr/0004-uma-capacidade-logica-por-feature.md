# 0004. Definir uma capacidade lógica por feature

- Status: aceita
- Data: 2026-12-30
- Nível: solução

## Contexto

Na v1, `config.py` guarda o nome do modelo físico de cada feature. Alterar o modelo da classificação e só reiniciar a aplicação não teve efeito: a troca só apareceu em `/admin/calls` depois de reconstruir a imagem.

Com o gateway ([ADR 0002](0002-litellm-proxy-como-gateway.md)), a aplicação passa a pedir uma capacidade, e a configuração do gateway decide o modelo. Falta definir quais são os nomes.

As features têm necessidades diferentes:

- **F1** responde com o cliente esperando, e a saída é curta.
- **F2** tem saída longa, que um atendente lê e edita antes de enviar.
- **F3** processa milhares de tickets sem ninguém esperando.
- **F4** alimenta uma automação sem revisão humana. Em 30 tickets, o `gpt-fake-mini` divergiu do `gpt-fake-large` em 4: em 2 devolveu o número da nota fiscal como se fosse o do pedido, e em 2 não identificou o produto.

## Opções consideradas

1. **Uma capacidade por feature.** Cada feature tem modelo, fallback e limites próprios. São mais entradas na configuração.
2. **Capacidades por perfil, como `fast` e `smart`.** São menos nomes, mas trocar o modelo de um perfil afeta todas as features que o usam, e a política de modelo fraco não poderia variar entre elas.
3. **Uma única capacidade para tudo.** É a mais simples, mas elimina qualquer decisão por feature.

## Decisão

Opção 1, com estes nomes e modelos:

| Capacidade | Feature | Modelo primário | Equivalente no outro provider |
|---|---|---|---|
| `ticket-classification` | F1 | `gpt-fake-large` | `claude-fake-large` |
| `reply-suggestion` | F2 | `claude-fake-large` | `gpt-fake-large` |
| `topics-report` | F3 | `claude-fake-large` | `gpt-fake-large` |
| `order-extraction` | F4 | `gpt-fake-large` | `claude-fake-large` |

Os primários são os mesmos da v1, para a refatoração não mudar estrutura e modelo ao mesmo tempo. O uso dos modelos `mini` como fallback será decidido em um ADR próprio.

## Consequências

- O modelo de uma feature muda sem afetar as outras e sem tocar na aplicação.
- O nome lógico vira contrato entre a aplicação e o gateway: renomeá-lo exige mudar os dois.
- A configuração do gateway repete modelos em várias capacidades.
- Há uma economia possível: com o `gpt-fake-large` como primário da F2, o gasto estimado dela cairia de US$ 46,43 para US$ 31,07 por mês. Fica para depois da `v2-decoupled`.

## Evidência

**Já observado:** `gpt-fake-large` e `claude-fake-large` deram a mesma saída nas quatro tarefas, para o ticket TK-00002 e um lote de 150 tickets. O `provider-fake/README.md` declara os dois equivalentes.

**Como verificar:** trocar o modelo de `ticket-classification` na configuração em `gateway/`, reiniciar só o `gateway`, classificar um ticket e conferir o novo modelo em `/admin/calls`. O serviço `app` não pode ter reiniciado.

**Resultado na `v2-decoupled`:** com `ticket-classification` apontando para `*claude-fake-large` e só o `gateway` reiniciado, a chamada seguinte apareceu em `/admin/calls` como `anthropic` / `claude-fake-large`, com a mesma resposta. O serviço `app` manteve o mesmo horário de início. A troca foi desfeita.
