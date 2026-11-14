# Model providers

Everything the application knows about a model lives in `config/providers.yaml`. The core code
depends only on the `LLMProvider` port, so changing a provider is a configuration change.

## Profiles

Select one with `SAGE_LLM_PROFILE`. Ingestion and answering can differ through
`SAGE_INGEST_LLM_PROFILE` and `SAGE_ANSWER_LLM_PROFILE`.

| Profile | Chain | Needs |
|---|---|---|
| `extractive` | the deterministic extractive provider | nothing; the default |
| `groq` | Groq, then extractive | at least one `GROQ_API_KEY_n` |
| `hosted-primary` | Gemini, then Groq, then extractive | `GEMINI_API_KEY` and a Groq key |
| `local` | Ollama, then extractive | a running Ollama |

A chain tries each provider in order. The `model` field of a response names the provider that
actually answered, and `extractive-fallback` when no model did.

## What has been verified

Checked against the live services on 2026-11-14:

- **Groq**, model `openai/gpt-oss-120b`: structured output through `response_format` works.
  The API reports 8,000 tokens per minute and 1,000 requests per day for each key on this
  model. The old default model, `llama-3.3-70b-versatile`, is no longer served. Four keys work.
- **Ollama**, model `llama3.2:latest`: structured output works. The first call after the model
  is idle took about 18 seconds (model load) and later calls about 3 seconds. This model is a
  3B model with a small context, so expect weaker judgement than the hosted model; that is a
  finding to report, not hide.
- **Gemini** (`gemini-2.5-flash` through its OpenAI-compatible endpoint): not verified. No key
  was available. Confirm the model id and limits with `python -m sage.infrastructure.llm.ping
  --profile hosted-primary` before relying on it.

The request-per-minute values in the file (`rpm`) are conservative guesses; only the token
limit above was confirmed by the API.

## Behaviour of the provider layer

- **Retries** happen only for rate limits, server errors and timeouts, with exponential backoff
  and jitter. `Retry-After` is honoured. Bad requests and rejected credentials are never retried.
- **Rate limits** are enforced locally with a token bucket for requests and tokens.
- **Several keys**: when a provider lists `api_key_envs`, every key that is set is used,
  round-robin, each with its own rate-limit bucket. A key that is rate limited or rejected is
  skipped for that call. This is how four free-tier Groq keys serve one evaluation.
- **Circuit breaker**: after consecutive failures a provider is skipped for a cool-down.
- **Structured output** uses the provider's JSON-schema mode when available, otherwise asks for
  JSON in the prompt, parses tolerantly, validates with Pydantic and repairs once.
- **Keys** are read from environment variables named in the file. They never appear in logs,
  reprs or error messages, and the log formatter redacts anything key-shaped as a second line
  of defence.

## Trying a profile

```bash
python -m sage.infrastructure.llm.ping --profile groq
```

## Free-tier terms

Free tiers can use prompts for training or are rate limited hard. The Paperkite knowledge base
is fictional, so this is acceptable here. Do not point these profiles at real customer data.
