# Enterprise Agentic RAG — reference implementation
Python 3.11, Docker Compose v2. Demo data only. Copy .env.example to .env and set OPENAI_API_KEY and a random APP_API_KEY. Model is configurable. API usage may incur charges.

## Start
```sh
docker compose up --build -d
docker compose exec api python -m app.retrieval
```
Open http://localhost:8501 or http://localhost:8000/docs. First ingestion downloads embedding weights; first query downloads reranker weights. Add PDF/text files to data and rerun ingestion (upserts; removed documents are not automatically deleted).

## Project structure

```text
enterprise-agentic-rag/
├── app/
│   ├── __init__.py
│   ├── main.py             # FastAPI routes, chat history and metrics
│   ├── graph.py            # LangGraph routing and answer verification
│   ├── retrieval.py        # Document indexing, hybrid search and reranking
│   ├── sql_agent.py        # SQL validation and read-only execution
│   └── tools_server.py     # Demo MCP service status tool
├── data/
│   └── policy.txt
├── deploy/
│   ├── init.sql
│   ├── prometheus.yml
│   └── k8s.yaml
├── docs/
│   └── images/
│       ├── aws-architecture.svg
│       └── document-ingestion.svg
├── tests/
│   └── test_sql.py
├── ui.py                   # Streamlit chat interface
├── evaluate.py             # RAGAS evaluation
├── requirements.txt
├── Dockerfile
├── compose.yaml
├── .dockerignore
├── .env.example
└── README.md
```

## Document ingestion

The [ingestion script](app/retrieval.py) splits PDF, text and Markdown files into overlapping chunks and stores their embeddings in Qdrant. At query time, it combines vector search with BM25 keyword results and reranks the best matches.

<p align="center">
  <img src="docs/images/document-ingestion.svg" width="480" alt="Documents pass through text extraction, overlapping chunks and Sentence Transformer embeddings before Qdrant stores the vectors for hybrid retrieval.">
</p>

## Test queries
- How many annual leave days do employees get?
- What is total sales by region? (approve the SQL request in UI)
- What is payroll service status? (mock MCP tool)
- What is the remote work policy and total sales?

## Tests and evaluation
```sh
docker compose exec api pytest -q
docker compose exec api python evaluate.py
```
RAGAS example has one sample; expand to a representative labelled dataset before reporting metrics. LangSmith tracing is opt-in via env; avoid sending confidential data to external tracing services.

## Monitoring
Prometheus localhost:9090; Grafana localhost:3000 (change default admin password). Add Prometheus data source http://prometheus:9090. Example queries: sum(rate(rag_requests_total[5m])), histogram_quantile(0.95,sum by(le)(rate(rag_request_seconds_bucket[5m]))).

## AWS / Kubernetes

### Proposed AWS architecture

The diagram shows a possible deployment on Amazon EKS. The [Kubernetes manifest](deploy/k8s.yaml) defines only the API deployment and service.

<p align="center">
  <img src="docs/images/aws-architecture.svg" width="560" alt="An Application Load Balancer routes requests to services on Amazon EKS, backed by PostgreSQL on RDS, Redis on ElastiCache and Qdrant.">
</p>

Build and push the image to ECR. Provision EKS, RDS PostgreSQL (initialize schema and least-privilege reader), Redis, Qdrant and MCP service separately. Set service URLs and API keys in a Kubernetes secret named enterprise-rag-env; replace image in deploy/k8s.yaml and apply. Index documents from a job with mounted data. The manifest covers API only; ingress, TLS, IAM, backups, monitoring and other services require separate infrastructure configuration.

## Limitations
Reference implementation, not production-certified. Only Python syntax checked in the authoring environment; dependency installation, integration, evaluation and deployment not run. Shared API key and caller-supplied session IDs are for local trusted demo only; replace with per-user authentication, tenant isolation, document ACLs and server-side approval tokens before deployment. SQL approval is a resubmission flag, not a durable LangGraph interrupt. SSE emits status and completed response, not token streaming. MCP returns fictional service status; replace with authenticated real API. Prompt injection regex and LLM grounding checks are imperfect. BM25 scans the collection on each query; use indexed sparse retrieval at scale. Redis context is used for routing; PostgreSQL stores history but does not restore it into the graph. No measured accuracy or latency claims. Local compose credentials are demo-only. Dependencies use version ranges and require integration testing and locking before release.
