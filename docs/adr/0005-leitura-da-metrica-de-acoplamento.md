# 0005. Exigir zona de dor vazia, com schemas como única exceção

- Status: aceita
- Data: 2026-12-30
- Nível: software

## Contexto

O acoplamento é medido por módulo de `app/helpdesk/` com a régua fixa do desafio, implementada em `metrics/measure.py`. Um componente está na zona de dor quando tem, ao mesmo tempo, A < 0,5, I < 0,5 e D ≥ 0,5: é concreto, e muitos dependem dele.

Na `v1-coupled`, três componentes estão nela:

| Componente | Ca | Ce | I | A | D |
|---|---|---|---|---|---|
| `config` | 6 | 0 | 0,00 | 0,00 | 1,00 |
| `schemas` | 5 | 0 | 0,00 | 0,00 | 1,00 |
| `llm` | 4 | 1 | 0,20 | 0,00 | 0,80 |

O `tickets` está no limite, com I = 0,50 e D = 0,50. Nenhum módulo tem classe abstrata.

A fórmula trata os três da mesma forma, mas eles não têm o mesmo risco. O que torna a zona de dor um problema é o componente **mudar** com muita gente dependendo dele, e a métrica não enxerga a frequência de mudança.

## Opções consideradas

1. **Nenhuma exceção.** É a regra mais simples, mas obrigaria a criar abstrações para tipos de dados só para melhorar o número.
2. **`schemas` como única exceção.**
3. **`schemas` e `config` como exceções.** Exigiria menos mudança, mas esconderia a causa da dor de trocar modelos.

## Decisão

Opção 2. O critério de pronto é: **nenhum componente na zona de dor, exceto `schemas`**.

- **`schemas` é estável por natureza.** Só contém os tipos de entrada e saída do contrato HTTP, que o desafio fixa para as quatro features. Não tem regra de negócio nem dependência de outro módulo.
- **`config` não é exceção.** Ele muda sempre que muda um modelo, uma chave ou uma URL. Precisa ser dividido ou esvaziado.
- **`llm` não pode ser exceção.** O desafio proíbe para o componente que chama o gateway, e é onde estão as causas das dores 2 e 3.

A métrica indica onde olhar, mas não é o objetivo. Nenhum import ou classe abstrata será criado só para tirar um módulo da zona.

## Consequências

- A refatoração tem um critério de pronto objetivo e igual nas três medições.
- As features passam a depender de uma abstração para chamar modelos, e não do SDK.
- Um módulo pode sair da zona sem ficar melhor. A leitura de cada medição precisa explicar o que mudou na estrutura.
- Se `schemas` ganhar regra de negócio, ou for dividido ou renomeado, a exceção precisa ser revista.
- Pela régua, imports que passam por um `__init__.py` não são contados. Reexports serão evitados, e o script avisa quando encontra um.

## Evidência

**Já observado:** `metrics/results/v1-coupled.csv`, igual ao cálculo feito à mão. Os comandos para reproduzir estão em "Como rodar", no README.

**Como verificar:** medir a `v2-decoupled` e a `main` com o mesmo script e conferir que só `schemas` aparece como zona de dor.

**Resultado na `v2-decoupled`:** só `schemas` está na zona de dor (`metrics/results/v2-decoupled.csv`). `config` e `llm` deixaram de existir.

**Resultado na `main`:** pendente, a preencher com `metrics/results/main.csv`.
