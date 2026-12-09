# NVIDIA Auto-Ontology — Study Notes & Comparison

Studied 2026-12-09 from a clone at `refer/auto-ontology/` (gitignored reference).
Source: https://github.com/NVIDIA/auto-ontology (Apache-2.0, ~1470 files).

## What it is

An open library that drafts an ontology from existing context (schemas, metadata,
query history), reconciles definitions across systems, and serves it to agent
harnesses via MCP, CLI, and API. First use case: structured-data analytics
(text-to-SQL). #1 on BIRD-Interact and BEAVER leaderboards.

Two stages: **Generate** (ingestion builds a draft; humans certify) and
**Answer** (agent answers questions grounded in the ontology).

Stack: Next.js frontend (:3000, auth + API gateway) → FastAPI backend (:3001) +
ingestion service (:3002, private) → Postgres + pgvector. MCP server (FastMCP,
:3003, read-only). 11 source-DB connectors. 4 model roles (reasoning /
non-reasoning / embed / rerank), NVIDIA NIM or any OpenAI-compatible endpoint.

## Their six ontology elements vs. our metamodel

| Auto-Ontology element | Question it answers | Our equivalent | Verdict |
|---|---|---|---|
| Concept | What does it mean? | Entity | Same idea |
| Mapping | Where is it? (term → table/column) | *(missing)* | Borrow: generalize to entity → source/reference |
| Relationship | What's connected? (joins) | Relation | Same, plus evidence-tagging |
| Metric | How do I calculate it? (reviewed SQL) | *(missing)* | Skip for now (analytics-specific) |
| Lineage | Where does it come from? | Provenance | Same idea |
| Certification | Should I use it? | *(planned)* | Borrow: human-only `*_certified` flags |
| — | — | Axiom (infer/forbid rules) | **They don't have this** — our differentiator |

## Key design decisions worth studying

- **Evidence-first edges**: every inferred relation stores `method`
  (`declared | value_confirmed | llm_pick | ...`), containment share, rationale.
  LLM outputs are only *candidates*; SQL/value/join checks decide.
- **Deterministic-first pipeline order**: declared FKs → name matching → value
  containment → join verification → LLM as last-resort tiebreak.
- **`generation_status: generated|fallback`**: failed model steps degrade to
  marked placeholders instead of pretending to be meaning.
- **Human-only certification**: `*_certified` columns are set only by the UI;
  ingest never overwrites them; SQL reviews are snapshotted against drift
  (`expression_hash`).
- **Derive, don't adjudicate**: supersedes/contradicts computed from
  `attribute_key`+`value`+turn order — never an LLM call.
- **Conversation graph**: transcript nodes carry `kinds`, `normalized_name`,
  `evidence` (verbatim quote), `turn_indexes` provenance; Q/A pair grain.
- **PII safety**: PII-tagged columns never sampled, embedded, or prompted.
- **Data model conventions** (`dal/schema.py`): containment as parent FK with
  CASCADE, text UUIDs, `catalog_` prefix, trigram GIN indexes for ILIKE search.

## Interfaces

- **MCP**: 9 read-only tools generated from the committed OpenAPI spec with an
  allow-list: search_terms, get_term*, describe_table, check_answerable,
  ask_question (SSE → structured `{answer, sql, rows, reasoning}`), check_readiness.
  Zero credentials — backend acts as OAuth authorization server.
- **REST**: 16 routers under `/api` (terms, sql-attributes, connections,
  datasources, exploration, chat with SSE stream + watch/cancel, model
  import/export, search, compilation status, health).
- **Ossie**: import/export as three YAML files (`semantic_model.yaml`,
  `ontology.yaml`, `mapping.yaml`); format auto-detection; typed conflict
  envelopes (409 + per-conflict existing_ids); advisory-lock serialization.
- **No CLI** — only console script is the MCP server; management happens in the
  web UI and agent skills. **Our 42cli fills this gap.**
- **Skills**: nvidia-ontology-setup / -management / -query with per-route
  permission tables; evals as prompt/expected/assertion JSON triplets.

## Answering loop

Plain-Python ReAct episode (RL-replayable trajectory): tools `retrieve`,
`run_sql`, `submit`, `grep`, `ask_user`, `predict`. Hard budgets (24 tool calls,
10 SQL runs, 8000-char observations), repeated-call refusal, catalog "did you
mean" validation before any SQL runs, read-only guards. Every answer returns its
SQL, steps, and relevant tables. `check_answerable` grades entity coverage
cheaply before the agent runs.

## Borrow list (cheap in YAML, high value for us)

1. Evidence-tagged provenance: `{source, method, evidence, confidence}`
2. Deterministic-first pipeline: LLM proposes, rules decide
3. `generation_status: generated|fallback` + human-only `certified` flags
4. Coverage pre-flight before answering (check_answerable)
5. Answer transparency: cite entity IDs / steps used
6. Conversation-graph memory: attribute_key/value + evidence quotes,
   supersedes/contradicts by field comparison
7. Ossie YAML as the interchange standard (instead of OWL export)
8. Read-only MCP + writes via CLI/human review
9. Entity `references` field ("where this entity lives")
10. Evals as prompt/expected/assertion triplets; measure lift (accuracy with
    fewer tool calls/tokens), not ontology aesthetics

## Heavy parts (justified only at enterprise scale)

Postgres/pgvector + 30-table Alembic schema · two-service backend + OAuth
gateway · full ReAct SQL agent · multi-tenant governance (zones/groups) ·
query-dedup fingerprints · RL trajectory recording · KumoRFM predictions ·
skill-catalog CI pipeline.

## Where we're already ahead

- CLI-first (`42cli`) — they have no CLI
- Zero infrastructure — files + one API key vs. Docker/Postgres/4 model roles
- Axioms/rule engine — they have nothing equivalent
- General-purpose domain (person *or* company) vs. analytics-only

## Competitive landscape (web survey, 2026-12-09)

Five camps:

1. **Text-to-SQL semantic layers** (NVIDIA's camp): Wren AI (open core,
   strongest community, any LLM, git-based context), OrionBelt (RDF/OWL + MCP,
   BSL 1.1), Cube Core / dbt MetricFlow (human-authored metrics, incumbents),
   MiniML, Intugle, Inconvo.
2. **Agent memory / KGs**: Mem0 (graph tier went paid), Graphiti/Zep
   (bi-temporal, Zep cloud-only now), Cognee (multi-layer ECL pipeline),
   Microsoft GraphRAG (batch indexing).
3. **Enterprise platforms**: Palantir Foundry (operational ontology + OAG, the
   market model), Stardog (OWL/SHACL + Safety RAG), PoolParty (Squirro),
   TopBraid EDG. Vendor market consolidated 2023–24.
4. **OSS Palantir-alternatives / world models**: Semantica (OWL/SHACL/SKOS +
   PROV-O provenance + deterministic reasoning, MCP/CLI/REST — closest to the
   general vision), Utopia (bitemporal, Rust binary + Postgres), OpenFoundry,
   BKN Foundry, fuyuxiang/ontology, cortexdb (single-file Go, local-first).
5. **Standards/DIY toolkit**: Protégé, Apache Jena, Owlready2, pySHACL, Ontop.

Implications for the fork decision: NVIDIA fork remains best shortcut for
text-to-SQL + certification surface (Wren AI = main alternative, more community,
no auto-generation pipeline). General-purpose ontology vision → study Semantica
before cementing our YAML format. Caveats: open-core/BSL licenses, cloud-only
pivots, self-reported benchmarks. Survey finding: most production GraphRAG
systems induce graphs from text rather than reuse formal ontologies — the
enterprise-ontology market is open; governance/certification loop is the
differentiator.
