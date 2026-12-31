# 0002. Colocar o LiteLLM Proxy entre a aplicação e os providers

- Status: aceita
- Data: 2026-12-30
- Nível: solução

## Contexto

Na v1, a aplicação conhece os detalhes dos dois providers: SDK, formato da API, URL, credencial e nome do modelo. As dores do diagnóstico vêm daí:

- Trocar um modelo exigiu mudar `config.py` e reconstruir a imagem.
- Os clientes em `llm.py` usam os padrões dos SDKs, 600 s de leitura e 2 retries, contra os 30 s da borda. Cada requisição com a OpenAI em `error_500` gerou 3 chamadas.
- Não há alternativa quando um provider cai.

A métrica aponta os mesmos lugares: `config` (D = 1,00) e `llm` (D = 0,80) estão na zona de dor.

O desafio exige um gateway self-hosted com nomes lógicos, chaves próprias, orçamento, limite de requisições, timeout, retry e fallback. A política do [ADR 0001](0001-politica-de-providers-e-teto-de-gasto.md) exige um destino equivalente em outro provider.

## Opções consideradas

1. **LiteLLM Proxy.** Expõe uma API única no formato da OpenAI e oferece na configuração todas as capacidades exigidas. Para chaves virtuais, precisa de um Postgres.
2. **Outro gateway self-hosted.** Também seria aceito, mas traria uma ferramenta nova para o time sem uma necessidade identificada que o LiteLLM não atenda. Nenhum foi testado.
3. **Uma camada própria dentro da aplicação.** Evita um serviço novo, mas mantém credenciais, limites e resiliência no código, e uma troca de modelo continuaria exigindo deploy.

## Decisão

Opção 1. O LiteLLM Proxy roda como serviço `gateway`, entre `app` e `provider-fake`, com a configuração versionada em `gateway/`. A imagem é `ghcr.io/berriai/litellm:v1.102.1`, a versão com que o `provider-fake/README.md` declara ter testado a integração.

- A aplicação fala só com o gateway, em um único formato, usando nomes lógicos ([ADR 0004](0004-uma-capacidade-logica-por-feature.md)) e uma chave do próprio gateway.
- As chaves dos providers existem só no ambiente do gateway.
- Retry e fallback ficam em um lugar só. O SDK usado pela aplicação não faz retries, para que as tentativas não se multipliquem.

## Consequências

- Trocar de modelo passa a ser uma mudança de configuração, com reinício só do gateway.
- A aplicação deixa de depender de dois SDKs e dois formatos.
- O gateway vira um ponto único de falha e acrescenta um salto de rede a cada chamada.
- O gateway não conhece os preços dos modelos simulados. Eles precisam ser declarados na configuração, senão o custo calculado é zero e nenhum orçamento estoura.
- Há mais um serviço para operar e atualizar, além do banco ([ADR 0003](0003-postgres-como-banco-do-gateway.md)).
- Se alguma capacidade exigida não funcionar como esperado, a limitação será registrada aqui e resolvida na aplicação.

## Evidência

**Como verificar:**

1. `grep -rE "gpt-fake|claude-fake|FAKE_OPENAI_KEY|FAKE_ANTHROPIC_KEY|sk-fake-openai|sk-ant-fake" app/` não retorna nada.
2. `docker compose exec app env` não mostra as chaves dos providers.
3. Com o serviço `gateway` parado, uma chamada a uma feature falha e nada aparece em `/admin/calls`.
4. A suíte de caracterização passa sem alteração.

**Resultado na `v2-decoupled`:**

1. O `grep` não retorna nada.
2. O serviço `app` recebe só `GATEWAY_URL` e `GATEWAY_API_KEY`.
3. Com o `gateway` parado, as quatro features respondem `500` em menos de 0,1 s, e `/admin/calls` fica vazio.
4. A suíte passa inteira (22 de 22), sem alteração.

Um custo observado: com o provider em `error_500`, a falha pelo gateway leva de 4 a 5 s com as mesmas 3 tentativas. Os retries serão revistos junto com o fallback.
