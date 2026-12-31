from openai import OpenAI

from ..ports import LanguageModel

MAX_OUTPUT_TOKENS = 2000


class GatewayLanguageModel(LanguageModel):
    def __init__(self, base_url: str, api_key: str):
        # O gateway já faz os retries; repetir aqui multiplicaria as chamadas ao provider.
        self._client = OpenAI(base_url=base_url, api_key=api_key, max_retries=0)

    def complete(self, capability: str, task: str, content: str) -> str:
        response = self._client.chat.completions.create(
            model=capability,
            max_tokens=MAX_OUTPUT_TOKENS,
            messages=[{"role": "user", "content": f"TASK: {task}\n{content}"}],
        )
        return response.choices[0].message.content
