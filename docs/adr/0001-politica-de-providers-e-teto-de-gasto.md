# 0001. Aceitar só OpenAI e Anthropic, com teto de gasto mensal

- Status: proposta
- Data: 2026-12-30
- Nível: corporativa

## Contexto

O helpdesk usa dois providers, mas cada feature está presa a um só: classificação e extração à OpenAI, sugestão e relatório à Anthropic. Com a OpenAI em `error_500`, classificação e extração responderam `500`, enquanto sugestão e relatório continuaram funcionando (ver "Diagnóstico da v1" no README). Ter dois fornecedores contratados não trouxe nenhuma redundância.

Também não há limite de gasto. O relatório do mês mostrou o risco: a borda devolveu `504` aos 30 s, e a aplicação continuou chamando o provider por minutos, pagando por um resultado que ninguém receberia.

**Estimativa** do gasto mensal com os modelos da v1. Usa os preços do `provider-fake/README.md`, os tokens de entrada calculados sobre `data/tickets.jsonl` e o tamanho das saídas observadas. Supõe que cada um dos 5.000 tickets do mês passe uma vez por cada feature e que seja gerado um relatório mensal:

| Feature | Modelo | US$/mês |
|---|---|---|
| F1 Classificação | `gpt-fake-large` | 1,22 |
| F2 Sugestão | `claude-fake-large` | 46,43 |
| F3 Relatório | `claude-fake-large` | 0,85 |
| F4 Extração | `gpt-fake-large` | 1,17 |
| Total | | 49,67 |

## Opções consideradas

1. **Um único provider.** Um contrato e uma credencial, mas a queda dele para tudo.
2. **Dois providers homologados, com destino equivalente nos dois e teto de gasto.** Exige manter dois contratos e uma camada que faça a troca.
3. **Qualquer provider que o time quiser.** Mais liberdade, porém mais contratos, credenciais e destinos dos dados dos clientes para controlar.

## Decisão

Opção 2:

- Só OpenAI e Anthropic são aceitos. Incluir outro provider exige um novo ADR neste nível.
- Toda capacidade de IA tem um destino equivalente em cada um dos dois.
- O gasto com IA do helpdesk tem teto de **US$ 100 por mês**, cerca de 2× a estimativa atual. A folga cobre crescimento de volume, retries e relatórios extras. Passar do teto é uma decisão de negócio, não de código.

## Consequências

- A queda de um provider deixa de ser motivo para uma feature parar.
- As duas credenciais e os dois contratos precisam ser mantidos, mesmo que um deles seja pouco usado.
- O teto precisa ser aplicado de forma automática. Quando ele é atingido, novas chamadas são recusadas, e isso afeta o atendimento.
- A estimativa depende das premissas acima e deve ser revista com o consumo real.

## Evidência

**Já observado:** a queda parcial descrita no Contexto, com comandos e registros no README.

**Como verificar:**

1. Colocar o provider primário de uma capacidade em `error_500` e confirmar em `/admin/calls` que o outro provider atendeu.
2. Estourar um orçamento e confirmar que a chamada recusada não chega a `/admin/calls`.

**Resultado:** pendente, a preencher quando o fallback e os orçamentos estiverem configurados.
