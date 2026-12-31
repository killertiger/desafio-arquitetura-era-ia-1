# Plano de refatoração: da `v1-coupled` à `v2-decoupled`

Leva a aplicação de "cada feature chama o SDK de um provider" para "cada feature pede uma capacidade, e o gateway decide o modelo", sem mudar o comportamento externo. As decisões que sustentam o plano estão nos ADRs [0001](adr/0001-politica-de-providers-e-teto-de-gasto.md) a [0005](adr/0005-leitura-da-metrica-de-acoplamento.md).

**Situação:** concluído. Os seis itens do critério de pronto foram conferidos.

## Ponto de partida

Medição da `v1-coupled` (`metrics/results/v1-coupled.csv`):

| Componente | Ca | Ce | I | A | D | Zona de dor |
|---|---|---|---|---|---|---|
| `config` | 6 | 0 | 0,00 | 0,00 | 1,00 | **sim** |
| `schemas` | 5 | 0 | 0,00 | 0,00 | 1,00 | **sim** (exceção, ADR 0005) |
| `llm` | 4 | 1 | 0,20 | 0,00 | 0,80 | **sim** |
| `tickets` | 1 | 1 | 0,50 | 0,00 | 0,50 | no limite |
| `classification`, `extraction`, `suggestion` | 1 | 3 | 0,75 | 0,00 | 0,25 | não |
| `report` | 1 | 4 | 0,80 | 0,00 | 0,20 | não |
| `main` | 0 | 5 | 1,00 | 0,00 | 0,00 | não |

## Escopo

**Muda:** a estrutura de `app/helpdesk/`, o `compose.yaml`, o `.env.example` e a nova pasta `gateway/`.

**Não muda até a `v2-decoupled`:**

- as rotas, os corpos, os códigos de status e o modo de resposta (as quatro features continuam síncronas);
- a suíte `tests/characterization/` e a régua em `metrics/measure.py`;
- `provider-fake/`, `edge/` e `data/`;
- os modelos primários, que continuam sendo os `large` da v1 (ADR 0004).

**Fica para depois da tag:** fallback, orçamentos, limites, streaming e relatório assíncrono. O relatório do mês continuará terminando em `504` na `v2-decoupled`.

## Estrutura-alvo

```
app/helpdesk/
├── main.py               ponto de composição: lê o ambiente, monta os adaptadores e as rotas
├── ports.py              interfaces: LanguageModel e TicketSource
├── schemas.py            tipos do contrato HTTP (não muda)
├── classification.py     F1 ┐
├── suggestion.py         F2 │ dependem só de ports e schemas
├── report.py             F3 │
├── extraction.py         F4 ┘
└── adapters/
    ├── gateway.py        único módulo que chama o gateway
    └── tickets.py        leitura de data/tickets.jsonl
```

`config.py` e `llm.py` deixam de existir.

## Componentes-alvo e estratégia

| Componente | Problema | Estratégia | Como |
|---|---|---|---|
| `llm` | Quatro features dependem dele, e ele está preso a dois SDKs e dois formatos | **Inverter a dependência** e **aumentar A** | A interface `LanguageModel` vai para `ports`. `adapters.gateway` a implementa com um único SDK. Cada feature recebe a interface por parâmetro |
| `config` | Seis módulos dependem dele, e ele mistura chaves, URLs, modelos e parâmetros | **Reduzir Ca** até eliminar o módulo | Modelos e chaves dos providers vão para o gateway. A URL e a chave do gateway são lidas no `main`. Cada constante vai para o único módulo que a usa, como `TICKETS_PER_CALL` para `report` |
| `tickets` | No limite da zona de dor, e o `report` depende de um arquivo em disco | **Inverter a dependência** | A interface `TicketSource` vai para `ports`, e `adapters.tickets` a implementa. O `report` recebe a interface |
| `classification`, `extraction`, `suggestion`, `report` | Conhecem o provider e o nome do modelo | **Inverter a dependência** | Pedem uma capacidade lógica (ADR 0004) à interface |
| `main` | Só liga rotas a features | **Compor** | Vira o único lugar que conhece os adaptadores |
| `schemas` | Muitos dependentes, mas estável por natureza | Nenhuma | Exceção declarada no ADR 0005 |

Nenhuma estratégia usa herança para reaproveitar código entre features: elas compartilham a interface por composição.

## Critério de pronto

A `v2-decoupled` está pronta quando **todos** os itens são verdadeiros:

1. A suíte de caracterização passa sem alteração, e `git diff v1-coupled -- tests/characterization/` não mostra nada.
2. Nenhum componente está na zona de dor, exceto `schemas`.
3. Só `adapters.gateway` importa um SDK ou cliente HTTP de modelos, e só o `main` importa os adaptadores.
4. Não há nome de modelo físico nem chave de provider em `app/` ou no ambiente do serviço `app`.
5. Toda chamada passa pelo gateway: com o serviço `gateway` parado, nada chega a `/admin/calls`.
6. O script de métrica não emite avisos de reexport por `__init__.py`.

### Métrica prevista

Obtida rodando `metrics/measure.py` sobre um esqueleto com os imports da estrutura-alvo. É uma **previsão**, a ser confrontada com a medição real:

| Componente | Ca | Ce | I | A | D | Zona de dor |
|---|---|---|---|---|---|---|
| `ports` | 6 | 0 | 0,00 | 1,00 | 0,00 | não |
| `adapters.gateway`, `adapters.tickets` | 1 | 1 | 0,50 | 0,00 | 0,50 | não, no limite |
| `classification`, `extraction`, `suggestion`, `report` | 1 | 2 | 0,67 | 0,00 | 0,33 | não |
| `main` | 0 | 7 | 1,00 | 0,00 | 0,00 | não |
| `schemas` | 5 | 0 | 0,00 | 0,00 | 1,00 | sim (exceção) |

## Riscos

| Risco | Tratamento |
|---|---|
| **Mover o problema em vez de resolver.** O esqueleto mostrou que um `config` importado só pelo `main`, ou um adaptador que não declara a interface que implementa, continua na zona de dor (I = 0, D = 1) | `config` é eliminado, não esvaziado. Os adaptadores declaram explicitamente a interface, o que também documenta o contrato |
| **Desenhar para a fórmula** | Todo import precisa ter um motivo além da métrica. Os adaptadores ficam no limite, e isso é aceito, não disfarçado |
| **O gateway mudar as respostas**, por exemplo com um limite de tokens padrão | A suíte compara o corpo inteiro. O limite de 2.000 tokens da v1 é mantido |
| **Retries multiplicados** entre SDK e gateway | O SDK da aplicação usa `max_retries=0`. Conferir a quantidade em `/admin/calls` |
| **O gateway ainda não estar pronto quando a aplicação sobe** | Healthcheck no `gateway` e `depends_on` com `service_healthy` |

## Etapas

Cada etapa termina com a suíte passando e um commit próprio.

1. **Gateway no compose.** Serviços `gateway` e Postgres, as quatro capacidades com preços declarados e a chave da aplicação criada na subida. A aplicação ainda não muda.
2. **Piloto** em `classification`.
3. **Revisão deste plano** com base no piloto.
4. **Escala:** `extraction`, `suggestion` e `report`, nesta ordem. O `report` é o último porque também exige a interface `TicketSource`.
5. **Limpeza:** remover `llm`, `config`, o SDK `anthropic` e as chaves dos providers do serviço `app`.
6. **Fechamento:** medir, versionar `metrics/results/v2-decoupled.csv` e `.svg`, conferir o critério de pronto, atualizar os ADRs e criar a tag.

## Piloto: `classification`

**Por que este componente:** é pequeno, usa os dois módulos problemáticos (`llm` e `config`) e responde em cerca de 1 s. Tem 7 testes de caracterização, então o ciclo de mudar, testar e medir é rápido. O padrão que ele validar é o mesmo das outras features.

**O que inclui:** criar `ports.LanguageModel` e `adapters.gateway`, passar a interface para `classify` e montar tudo no `main`. As outras três features continuam usando `llm` e `config`.

**O que precisa provar:**

- a suíte passa, e a chamada da F1 aparece em `/admin/calls` vinda do gateway, com o modelo esperado;
- uma requisição gera uma única chamada ao provider;
- a estrutura melhora como previsto.

**Medição:**

| Componente | v1: Ca / Ce / I / A / D | Previsto | Medido |
|---|---|---|---|
| `classification` | 1 / 3 / 0,75 / 0,00 / 0,25 | 1 / 2 / 0,67 / 0,00 / 0,33 | 1 / 2 / 0,67 / 0,00 / 0,33 |
| `config` | 6 / 0 / 0,00 / 0,00 / 1,00 | 5 / 0 / 0,00 / 0,00 / 1,00 | 5 / 0 / 0,00 / 0,00 / 1,00 |
| `llm` | 4 / 1 / 0,20 / 0,00 / 0,80 | 3 / 1 / 0,25 / 0,00 / 0,75 | 3 / 1 / 0,25 / 0,00 / 0,75 |
| `ports` | não existe | 2 / 0 / 0,00 / 1,00 / 0,00 | 2 / 0 / 0,00 / 1,00 / 0,00 |
| `adapters.gateway` | não existe | 1 / 1 / 0,50 / 0,00 / 0,50 | 1 / 1 / 0,50 / 0,00 / 0,50 |

O D da `classification` deve **piorar** um pouco, de 0,25 para 0,33. Isso é esperado: ela perde uma dependência e fica mais estável. O ganho está em deixar de conhecer o SDK e o modelo, o que a fórmula não mostra. `config` e `llm` só saem da zona de dor no fim da escala.

**Resultado:** a medição foi igual à prevista em todos os componentes.

| O que foi conferido | Resultado |
|---|---|
| Suíte de caracterização | 22 de 22, sem alteração |
| Duas requisições à F1 | Duas chamadas em `/admin/calls`, ambas ao `gpt-fake-large` |
| OpenAI em `error_500` | `500`, como na v1, com 3 tentativas em 4,1 s |
| Gateway parado | `500`, e nenhuma chamada chega ao provider |

## Revisões do plano

| Data | O que mudou | Por quê (medição ou teste que motivou) |
|---|---|---|
| 2026-12-30 | `config` passou a ser eliminado. O ADR 0005 previa que ele fosse "dividido ou esvaziado" | A medição de um esqueleto da estrutura mostrou que um `config` usado só pelo `main` continuaria na zona de dor (I = 0, D = 1) |
| 2026-12-31 | A configuração de retries, que o plano só mantinha igual à da v1, passa a ser revista logo depois da tag, junto com o fallback | No piloto, com a OpenAI em `error_500`, as 3 tentativas pelo gateway levaram 4,1 s, contra cerca de 1,3 s na v1. A F1 terá limite de 3 s, então não sobraria tempo para o fallback |

O piloto não mudou a estrutura-alvo nem a ordem das etapas: a métrica medida foi igual à prevista.

## Handoff para o agente de IA

A refatoração é feita com o Claude Code. O agente propõe; quem aceita ou rejeita são os testes, a métrica e a revisão humana.

**O que o agente recebe em cada etapa:**

- este plano e os ADRs 0001 a 0005;
- uma etapa por vez, com os arquivos que pode alterar;
- as proibições: não alterar `tests/characterization/`, `metrics/measure.py`, `provider-fake/`, `edge/` e `data/`; não criar componentes fora da estrutura-alvo; não mudar o comportamento externo.

**Como o resultado é julgado, nesta ordem:**

1. `git diff --stat v1-coupled -- tests/characterization provider-fake edge data` não mostra nada. Se mostrar, a mudança é rejeitada.
2. `./tests/characterization/run.sh` passa inteira. Se falhar, a correção é no código, nunca no teste.
3. `./metrics/run.sh app/helpdesk <nome>` é comparado com o previsto. Uma diferença precisa ser explicada: ou o código está errado, ou o plano é revisado.
4. `/admin/calls` mostra o modelo e o número de chamadas esperados.
5. A pessoa responsável revisa o diff e faz o commit.

**Registro:**

| Etapa | O que foi pedido | Testes | Métrica | Resultado (aceito, rejeitado, corrigido) |
|---|---|---|---|---|
| 1. Gateway no compose | Subir `gateway` e Postgres com as quatro capacidades, preços e chave da aplicação criada na subida, sem alterar `app/` | Suíte passou (22 de 22). As quatro capacidades deram a mesma saída que o `gpt-fake-large` chamado direto | Não se aplica: `app/` não mudou | Aceito (commit `16ea9a4`) |
| 2. Piloto | Criar `ports.LanguageModel` e `adapters.gateway` e migrar só a `classification` | Suíte passou (22 de 22), com uma chamada ao provider por requisição | Igual à prevista | Aceito (commit `45ed86d`) |
| 4. Escala | Migrar `extraction`, `suggestion` e `report`, uma por vez, e mover `tickets` para `adapters` | Os testes de cada feature passaram após a migração dela, e a suíte passou no fim (22 de 22). Com os providers em `error_500`, as quatro respondem `500` após 3 tentativas. Com o gateway parado, nada chega ao provider | Igual à prevista para os componentes da estrutura-alvo. Restam `llm`, sem dependentes, e `config`, usado só por `llm` | Aceito (commit `4d3441e`) |
| 5. Limpeza | Remover `llm`, `config`, o SDK `anthropic` e as chaves dos providers do serviço `app` | Suíte passou (22 de 22). O `app` recebe só `GATEWAY_URL` e `GATEWAY_API_KEY`. Com o gateway parado, nada chega ao provider | Igual à prevista em todos os componentes. Só `schemas` está na zona de dor | Aceito (commit `f03b052`) |
| 6. Fechamento | Medir, conferir o critério de pronto e atualizar README e ADRs | Em um clone limpo, o ambiente subiu sem passo manual e a suíte passou (22 de 22) | `metrics/results/v2-decoupled.csv` | Aguardando revisão |
