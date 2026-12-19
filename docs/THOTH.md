# Thoth — connect your own LLM or agent

Thoth is FundIQ's assistant. It explains matches, drafts next steps, answers eligibility questions, and can turn pasted funder-page text into a structured opportunity. FundIQ includes **no model** and defaults to **no cloud**: you decide what Thoth talks to.

## Connect (Settings → Thoth)

| Provider | Endpoint FundIQ calls | Notes |
|---|---|---|
| **Ollama** | `POST {address}/api/chat` | e.g. `http://my-server:11434`, model `llama3.2` |
| **OpenAI-compatible** | `POST {address}/v1/chat/completions` | vLLM, LM Studio, llama.cpp server, TGI, LiteLLM. If your address already ends in `/v1`, that's fine. |
| **Agent webhook** | `POST {address}` with `{"messages": [...], "model": "...", "temperature": 0.2}` | Reply `{"text": "..."}` (or an OpenAI-shaped body). Wrap any agent framework in a 10-line endpoint. |
| **Off** | — | Built-in heuristic explanations only |

Optional bearer token is sent as `Authorization: Bearer …` and can also come from `THOTH_LLM_API_KEY`. Press **Save & test** to verify.

### Minimal webhook agent

```python
from fastapi import FastAPI
app = FastAPI()

@app.post("/thoth")
def thoth(body: dict):
    last = body["messages"][-1]["content"]
    return {"text": my_agent.run(last)}   # your agent here
```

## What Thoth can see — and can't do

- **Sees:** your lab profile, the selected researcher profile, and the one opportunity you ask about.
- **Cannot:** browse, call tools, modify your data, or see other opportunities/keys.
- **Prompt-injection posture:** funder text is passed inside `<data>` tags with instructions to treat it as untrusted reference material.
- **Honesty rules:** it is told never to invent deadlines, amounts or eligibility, and to remind you to verify on the official page. Still — LLMs err. Verify.

## Troubleshooting

- *"Could not reach your LLM"* — check the address from the machine running FundIQ (not your laptop), and firewall rules.
- *Slow first answer* — local models load on first request; raise nothing, just retry.
- *Empty reply from a webhook* — return `text`, `response`, or an OpenAI `choices[0].message.content`.
