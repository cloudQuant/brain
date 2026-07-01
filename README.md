# BrainDaily

BrainDaily 是一个开源大脑锻炼 Web/PWA 项目，目标是把工作记忆、注意控制、处理速度和延迟回忆训练压缩成每天 10-15 分钟的低负担习惯。产品坚持谨慎表述：它支持个人脑健康习惯和趋势跟踪，不提供诊断、治疗或疾病风险判断。

## Stack

- Backend: FastAPI, SQLAlchemy, Alembic
- Frontend: Vue 3, Vite, Pinia, Vitest
- Databases: MySQL for relational business data, MongoDB for training telemetry

## Local Tests

```bash
/Users/yunjinqi/opt/anaconda3/bin/conda run -n base python -m pytest
cd frontend && npm test && npm run build
```

## Docker Development

```bash
cp .env.example .env
docker compose up --build
```

Services:

- Frontend: http://localhost:5173
- Backend API: http://localhost:8000/api/v1/health
- OpenAPI: http://localhost:8000/docs
- MySQL: localhost:3307
- MongoDB: localhost:27018

The backend container runs Alembic migrations, seeds MySQL task/content data, creates MongoDB indexes, and then starts Uvicorn.

## Manual Backend Commands

```bash
cd backend
/Users/yunjinqi/opt/anaconda3/bin/conda run -n base python -m alembic -c alembic.ini upgrade head
/Users/yunjinqi/opt/anaconda3/bin/conda run -n base python -m scripts.seed_mysql
/Users/yunjinqi/opt/anaconda3/bin/conda run -n base python -m scripts.init_mongo
/Users/yunjinqi/opt/anaconda3/bin/conda run -n base python -m uvicorn app.main:app --reload
```

## Planning Artifacts

BMAD planning documents are under `_bmad-output/planning-artifacts/`, with the index in `docs/planning-index.md`.
