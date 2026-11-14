# Model providers

Everything the application knows about a model lives in `config/providers.yaml`. The core code
depends only on the `LLMProvider` port, so changing a provider is a configuration change.

## Profiles

Select one with `SAGE_LLM_PROFILE`. Ingestion and answering can differ through
`SAGE_INGEST_LLM_PROFILE` and `SAGE_ANSWER_LLM_PROFILE`.

| Profile | Chain | Needs |
|---|---|---|
| `extractive` | the deterministic extractive provider | nothing; the default |
| `groq` | Groq, then NVIDIA, then extractive | at least one `GROQ_API_KEY_n`; `NVIDIA_API_KEY` is optional |
| `nvidia` | NVIDIA, then extractive | `NVIDIA_API_KEY` |
| `hosted-primary` | Gemini, Groq, NVIDIA, then extractive | at least one Groq key; Gemini and NVIDIA are optional |
| `local` | Ollama, then extractive | a running Ollama |

A provider marked `optional` in `config/providers.yaml` is used when its key is set and left out
quietly when it is not. A required provider with no key is an error, and so is a profile whose
only language model is optional and unkeyed, so a misconfigured run cannot silently turn into
an extractive one.

A chain tries each provider in order. The `model` field of a response names the provider and
model that actually answered (for example `nvidia/nemotron-3-ultra-550b-a55b` after Groq's
quota ran out), and `extractive-fallback` when no model did.

## What has been verified

Checked against the live services on 2026-11-14:

- **Groq**, model `openai/gpt-oss-120b`: structured output through `response_format` works.
  The API reports 8,000 tokens per minute and 1,000 requests per day for each key on this
  model. The old default model, `llama-3.3-70b-versatile`, is no longer served. Four keys work.
- **Ollama**, model `llama3.2:latest`: structured output works. A tiny prompt takes about 3
  seconds once loaded, but a real answer (about 1,000 prompt tokens) took 30 to 63 seconds, so the
  profile sets `timeout_s: 180` and `max_output_tokens: 350`. With the default 30 second timeout
  most answers timed out and fell back to the extractive composer. A full local evaluation run
  therefore takes well over half an hour. This model is a
  3B model with a small context, so expect weaker judgement than the hosted model; that is a
  finding to report, not hide.
- **NVIDIA** (`integrate.api.nvidia.com`), model `nvidia/nemotron-3-ultra-550b-a55b`: schema
  constrained output works and a call takes about 2 to 4 seconds. The model list returned by the
  API is not a list of what this account can call: of 55 chat-capable models probed, most
  answered 404 ("function not found for account"), one was retired, and only nine responded.
  `mistralai/mistral-large-4-1t-a52b` responded but took about 40 seconds and returned empty
  JSON-mode output, and `openai/gpt-oss-20b` timed out, so neither was chosen. It is the
  fallback when Groq's free-tier quota runs out. Its request rate limit is not documented in
  the API responses; the `rpm: 20` in the file is a conservative guess.
- **Gemini** (`gemini-2.5-flash` through its OpenAI-compatible endpoint): not verified. No key
  was available. Confirm the model id and limits with `python -m sage.infrastructure.llm.ping
  --profile hosted-primary` before relying on it.

The request-per-minute values in the file (`rpm`) are conservative guesses; only the token
limit above was confirmed by the API.

## Behaviour of the provider layer

- **Quota failover**: a limit that resets in minutes (a daily token quota) is not retried, because
  sleeping cannot outlast it. The call fails at once and the next key or provider takes over.
- **Per-provider limits**: `timeout_s` extends the caller's timeout for a slow provider and
  `max_output_tokens` caps how much it may generate. Neither can shorten what a caller asked for
  beyond the cap.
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
