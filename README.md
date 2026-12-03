# FarmGuard KH API

FastAPI service for flood/drought risk, back-test, farmer reports, AI chat and an admin login. Layout follows `nextgen-api`
(`src/{config,controllers,depends,models,services}`, `telegram_bot/`, `scripts/`, `deploy/`).

## Run

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                   # then fill SECRET_KEY, ADMIN_EMAIL, ADMIN_PASSWORD, MONGO_URI
uvicorn src.main:app --reload                          # http://127.0.0.1:8000/docs
pytest -q                                              # 59 tests, no network or database needed
python scripts/check_routes.py                         # list routes, fail on duplicates
python -m telegram_bot.main                            # optional bot (needs TELEGRAM_BOT_TOKEN)
```

Docker: `docker compose -f deploy/docker-compose.yml --env-file .env up --build` (API + MongoDB; add `--profile bot` for the bot).

## Endpoints (prefix `/api/v1`)

| Method | Path | Auth | Purpose |
|---|---|---|---|
| GET | `/health` (no prefix) | - | liveness |
| GET | `/provinces` | - | province list |
| GET | `/risk?crop=rice` | - | all provinces (errors listed per province) |
| GET | `/risk/{province_id}?crop=rice` | - | one province: flood + drought + advice |
| GET | `/backtest/{province_id}?start=&end=&event=` | - | replay (max 120 days) |
| POST | `/reports` | - | farmer report (10/hour/IP) |
| GET | `/reports` | - | verified reports; other statuses need admin |
| PATCH | `/reports/{id}?status=` | admin | verify / reject / pending |
| POST | `/chat` | - | grounded Khmer assistant (20/hour/IP) |
| POST | `/auth/login` | - | admin JWT (10 attempts / 15 min / IP) |
| GET | `/auth/me` | admin | current admin |
| GET | `/admin/stats` | admin | report counts, Telegram subscribers |

## Structure

```
farmguard-api/
├── deploy/
│   └── docker-compose.yml
├── scripts/
│   └── check_routes.py
├── src/
│   ├── config/
│   │   ├── __init__.py
│   │   ├── database.py
│   │   ├── mongo.py
│   │   └── settings.py
│   ├── controllers/
│   │   ├── __init__.py
│   │   ├── admin.py
│   │   ├── auth.py
│   │   ├── backtest.py
│   │   ├── chat.py
│   │   ├── reports.py
│   │   └── risk.py
│   ├── data/
│   │   ├── __init__.py
│   │   └── provinces.py
│   ├── depends/
│   │   ├── __init__.py
│   │   └── security.py
│   ├── models/
│   │   ├── __init__.py
│   │   ├── auth.py
│   │   ├── chat.py
│   │   ├── report.py
│   │   └── risk.py
│   ├── services/
│   │   ├── __init__.py
│   │   ├── advice.py
│   │   ├── backtest_service.py
│   │   ├── cache.py
│   │   ├── drought.py
│   │   ├── llm_service.py
│   │   ├── openmeteo.py
│   │   ├── rate_limiter.py
│   │   ├── risk_engine.py
│   │   ├── risk_presenter.py
│   │   └── risk_service.py
│   ├── __init__.py
│   └── main.py
├── telegram_bot/
│   ├── __init__.py
│   └── main.py
├── tests/
│   ├── __init__.py
│   ├── conftest.py
│   ├── test_api_risk.py
│   ├── test_auth_admin.py
│   ├── test_drought.py
│   ├── test_features.py
│   └── test_risk_engine.py
├── .dockerignore
├── .env.example
├── .gitignore
├── Dockerfile
├── render.yaml
└── requirements.txt
```

## Notes

- Never commit `.env`. `SECRET_KEY` is required (the app refuses to start without it).
- Chat is optional (`ANTHROPIC_API_KEY`); default model `claude-sonnet-5-5` can be changed with `CHAT_MODEL`.
- Render: `render.yaml` defines the web service. The Telegram bot needs an always-on worker (a paid plan on Render) or any other server.
- Free Open-Meteo is non-commercial, see `../docs/DATA_SOURCES.md`.
- Not verified here: live Open-Meteo, Telegram, Anthropic and MongoDB calls.
