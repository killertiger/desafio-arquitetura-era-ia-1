# 0003. Adicionar um Postgres usado só pelo gateway

- Status: proposta
- Data: 2026-12-30
- Nível: solução

## Contexto

O desafio exige pelo menos uma chave com orçamento e uma com limite de requisições, com recusa antes de a chamada chegar ao provider. Também exige que a aplicação use uma chave do próprio gateway.

No LiteLLM ([ADR 0002](0002-litellm-proxy-como-gateway.md)), isso é feito com chaves virtuais, e a [documentação](https://docs.litellm.ai/docs/proxy/virtual_keys) lista como requisito um banco Postgres, informado em `DATABASE_URL`. É nele que ficam as chaves e o gasto acumulado.

## Opções consideradas

1. **Um Postgres dedicado ao gateway.** É o caminho documentado e acrescenta um serviço ao compose.
2. **Sem banco, com orçamento e limites na aplicação.** Evita o serviço, mas a aplicação passaria a contar tokens e custo, justamente o que o gateway deveria tirar dela.
3. **Outro gateway que não precise de banco.** Nenhum foi avaliado. Só faria sentido se operar o Postgres se mostrasse um problema.

## Decisão

Opção 1. Um serviço Postgres no compose, acessado só pelo gateway. A aplicação não o conhece e não guarda nada nele.

As chaves virtuais são criadas automaticamente na subida, sem passo manual, para que `docker compose up -d --build --wait` continue sendo o único comando necessário.

## Consequências

- Orçamento e limite por chave passam a existir sem código na aplicação.
- Há mais um serviço para operar, com credencial própria e dados que precisam sobreviver a um reinício do gateway, senão o gasto acumulado se perde.
- A subida fica mais longa, e a ordem passa a importar: banco, gateway, criação das chaves e só então a aplicação.
- Se o banco ficar indisponível, o gateway pode deixar de validar chaves. O comportamento exato ainda não foi verificado.

**Definido na implementação:**

- **Imagem:** `postgres:17-alpine`, no serviço `gateway-db`, sem porta exposta no host.
- **Persistência:** volume nomeado `gateway-db`. `docker compose down` preserva as chaves e o gasto; `docker compose down -v` apaga tudo.
- **Criação das chaves:** `gateway/create_keys.py` roda dentro do próprio serviço `gateway` a cada subida e cria ou atualiza as chaves. Um serviço extra só para isso foi evitado.
- **Prontidão:** o healthcheck do `gateway` só passa quando a chave da aplicação já é aceita.

## Evidência

**Como verificar:**

1. Em um clone limpo, `cp .env.example .env && docker compose up -d --build --wait` sobe tudo, e uma chamada a uma feature funciona logo em seguida.
2. As chaves continuam válidas depois de `docker compose restart gateway`.
3. A definição do serviço `app` em `docker compose config` não contém a URL nem a credencial do banco.

**Resultado parcial** (etapa 1 do plano de refatoração):

1. Em uma cópia limpa, com volume vazio, a subida terminou sem erro em 20 s, com as imagens públicas já baixadas. Uma chamada a `ticket-classification` com a chave da aplicação respondeu `200` em seguida. Falta repetir passando por uma feature.
2. Depois de reiniciar o `gateway`, a chave continuou válida, e o gasto acumulado foi preservado (US$ 0,035554 antes e depois).
3. Pendente: o serviço `app` ainda recebe o `.env` inteiro, o que só muda na limpeza da `v2-decoupled`.
