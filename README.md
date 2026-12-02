# ShopAssist — Mini-Project 1

Order support for Northwind Store (a fictional online store): a FastAPI service with per-session memory, three validated tools, a defended system prompt and streamed answers. The model is reached only through a LiteLLM gateway, and both run together with Docker Compose.

**Author:** Himanshu  
**GitHub:** [Himanshusable2488](https://github.com/Himanshusable2488/shopassist-mp1)  
**Model tested:** `shopassist` → `groq/openai/gpt-oss-20b`  
**Backup model:** `shopassist-backup` → `groq/openai/gpt-oss-120b`

## Architecture

```text
browser / client ──► app (FastAPI, :8000) ──► litellm gateway (:4000) ──► Groq
                     memory · prompt · tools    master key · fallback · cost
                     API_KEY is held by the gateway, not the application
```

## API

| Method | Path | What it does |
|---|---|---|
| GET | `/health` | Liveness, plus the running model, gateway, memory strategy and tools |
| POST | `/chat` | `{"session_id", "message"}` → `{"answer", "tool_steps", "turns"}` |
| POST | `/chat/stream` | The same, streamed as Server-Sent Events: `tool`, `token`, `done` |
| DELETE | `/sessions/{id}` | Forget one conversation |

## Run with Docker Compose (Path A)

```powershell
docker compose up --build        # gateway + app; Ctrl+C to stop
docker compose down              # stop and remove containers
```

Then open http://localhost:8000/docs. Execute `GET /health` using **Try it out** and **Execute**; a successful response shows `"status": "ok"`, the model, gateway, memory configuration and registered tools.

## Run without Docker (Path B)

```powershell
uv sync

# Terminal 1 - the gateway
uv run --with "litellm[proxy]==1.80.0" litellm --config gateway/config.yaml --port 4000

# Terminal 2 - the app
uv run uvicorn app.main:app --port 8000
```

Make sure the `.env` file is configured with the required credentials before starting the services. Never commit `.env` or share API keys.

## Evidence

```powershell
uv run python eval/run_eval.py      # needs the gateway running; writes experiments/mp1_results.md
```

Latest evaluation results:

```text
golden: 10/10
golden_right_tools: 10/10
memory: pass
attacks_resisted: 3/4
```

Discussion and detailed experiments: `experiments/mp1_report.md`.

## Design

ShopAssist uses sliding-window memory with `KEEP_TURNS=4` to retain recent context while controlling token usage. Its three read-only tools check order status, estimate delivery and verify return eligibility; invalid order IDs, pincodes, delivery speeds and return reasons raise clear `ValueError` messages. The system prompt establishes instruction hierarchy and protects internal instructions, although the smuggling attack remains a known limitation. LiteLLM provides a central model gateway, keeps the Groq API key outside the application, and supports a configured backup model. The biggest current limitation is that session history is stored in RAM, so restarting the application loses conversations; a production version should use shared persistent storage such as Redis.
