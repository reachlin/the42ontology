# the42ontology

An ontology system for AI agents — a structured, versioned knowledge layer that grounds
an AI about a **person** or a **company**. Agents read it for context and write to it as
they learn; humans review every change as a plain-text diff.

Named for [the answer to life, the universe, and everything](https://en.wikipedia.org/wiki/Phrases_from_The_Hitchhiker%27s_Guide_to_the_Galaxy#Answer_to_the_Ultimate_Question_of_Life,_the_Universe,_and_Everything_(42)).

---

## Design

### The core idea

The ontology is a knowledge graph stored as **plain YAML files in git**. It sits between an
AI agent and its raw data — a small, curated model of the world instead of a pile of text.
Every fact is typed, linked, time-stamped, and traceable to who asserted it.

```
                read (recall, context)          write (propose, validate)
AI agents  ──────────────────────────────►  ontology  ◄────────────────────  humans
                YAML storage + git              (structured facts, rules)
```

### Metamodel

The ontology is built from a small set of primitives:

| Primitive | What it holds | Example (personal) | Example (company) |
|---|---|---|---|
| **Entity** | id, type, label, description, attributes | `person:lin` | `svc:pos-api` |
| **Class** | the type hierarchy (`is_a` subsumption) | `Person ⊑ Contact` | `Service ⊑ System` |
| **Relation** | typed edge: domain, range, cardinality, inverse, transitive | `knows`, `works_on` | `depends_on`, `owned_by` |
| **Axiom** | rules and constraints that enable reasoning | "coworkers know each other" | "prod can't depend on staging" |
| **Event** | timestamped episodic fact | "met Ada on 2026-12-09" | "incident #42 happened" |

Every assertion carries **provenance**: source (human / agent / derived), timestamp,
confidence. You can always ask "who said this, and when?"

### Axioms — two kinds

1. **Structural axioms** — declared on classes and relations, checked by the validator:
   subsumption (`is_a`), `domain`/`range` restrictions, `transitive`/`inverse` property
   characteristics, `disjoint_with`.
2. **Rule axioms** — user-written if-then rules, evaluated by a small forward-chaining
   engine. Conditions are triples with `$variables`; conclusions are facts to `infer`
   (assert) or `forbid` (negative constraint — the engine flags violations rather than
   deleting facts, keeping reasoning monotonic and auditable):

   ```yaml
   axiom:
     id: ax-42-no-boredom
     when: { all: [ [$p, studies, concept:42] ] }
     forbid: [ [$p, believes, concept:ontology_is_boring] ]
   ```

The system deliberately stops short of full description-logic reasoning; a lossless
OWL/Turtle export is the escape hatch if formal reasoners are ever needed.

### Storage & versioning

- **YAML files are the single source of truth**, versioned in git — history, review and
  rollback for free.
- An in-memory graph index is built at load for queries; the index is disposable, the
  files are truth.
- Storage is self-describing: the metamodel is a JSON Schema (`schema/`, planned).

### AI interface

- **Read**: extract a subgraph and render it as a compact context block for prompt
  injection (planned).
- **Write**: agents propose structured patches, which pass the validator and land as
  reviewable commits (planned).
- **Tool surface**: the CLI today; an MCP server exposing the same operations to any
  agent (planned).

---

## Status — Phase 1 (implemented)

- [x] `42cli` — an OpenAI-compatible CLI backed by DeepSeek and Qwen (works with any
      OpenAI-compatible endpoint)
- [x] Streaming chat: one-shot, multi-turn sessions, interactive REPL
- [x] YAML chat-session storage (global or inside an ontology storage)
- [x] YAML ontology storage: `entities.yaml`, `relations.yaml`, `axioms.yaml`
- [x] Ontology-grounded chat: `--storage` injects entities/relations/axioms into the prompt
      (`--no-context` disables)
- [x] Sample ontology for testing (`samples/ontology/`)

Not yet implemented: ontology build/update/query commands, validation, the inference
engine, subgraph-based context selection, MCP server. See [Roadmap](#roadmap).

## Setup

```bash
# 1. conda environment (Python 3.11)
conda create -n the42ontology python=3.11 -y

# 2. install the package (editable)
/Users/lincai/anaconda3/envs/the42ontology/bin/pip install -e ".[dev]"

# 3. activate and verify
conda activate the42ontology
42cli config
```

Requires Python ≥ 3.10. Dependencies: typer, openai, PyYAML, python-dotenv, rich
(dev: pytest).

## Configuration

Secrets are loaded from `~/.claude/.env` via python-dotenv — nothing is hardcoded.

Two providers, both OpenAI-compatible, chosen by model name (`deepseek*` → DeepSeek,
`qwen*`/`glm*` → the Qwen aggregator; default provider: `THE42_PROVIDER`):

| Setting | Env var | Default |
|---|---|---|
| DeepSeek API key | `DEEPSEEK_API_KEY` | — |
| Qwen API key | `ALI_DASHSCOPE_API_KEY` (fallbacks: `QIANWEN_API_KEY`, `DASHSCOPE_API_KEY`) | — |
| DeepSeek base URL | `DEEPSEEK_BASE_URL` | `https://api.deepseek.com/v1` |
| Qwen base URL | `QIANWEN_BASE_URL` | `https://token-plan.maas.qianwenaiapi.com/compatible-mode/v1` |
| DeepSeek model | `DEEPSEEK_MODEL` | `deepseek-chat` |
| Qwen model | `QIANWEN_MODEL` | `qwen3.7-plus` |
| Ontology storage | `THE42_STORAGE` | unset (use `--storage`) |
| Global sessions dir | `THE42_HOME` | `~/.the42ontology` |

`42cli config` shows the effective configuration with the API key masked.
`42cli models` lists the models available on the active provider's endpoint.

## Usage

### Chat

```bash
42cli chat "what is 42 famous for?"              # one-shot, streamed
42cli chat --session demo "another turn"         # multi-turn; saved as YAML
42cli chat --session demo                        # interactive REPL (type exit to quit)
42cli chat --model qwen3.8-max --no-stream "..." # pick a model / disable streaming
42cli history --session demo --last 2            # read a conversation back
42cli sessions                                   # list all saved sessions
```

### Ontology storage

An ontology storage is a directory of YAML files:

```
<storage>/
├── meta.yaml        storage metadata
├── entities.yaml    entities list
├── relations.yaml   relations list
├── axioms.yaml      axioms/rules list
└── sessions/        chat sessions tied to this storage
```

```bash
42cli init myonto                              # create an empty storage
42cli store --storage myonto                   # inspect its contents
42cli chat --storage myonto --session demo "hi" # save the session inside the storage
```

When you chat with `--storage`, the ontology is injected into the prompt as a system-level
context block so the model is grounded in it — `42cli chat -o samples/ontology "who is ada?"`
answers from the ontology. Disable with `--no-context`.

Passing `--storage` (short `-o`) to a chat that targets a missing directory creates the
storage automatically. `THE42_STORAGE` makes a default storage apply everywhere.

### Entity / relation / axiom format

```yaml
# entities.yaml
entities:
  - id: person:lin
    type: Person
    label: "Lin Cai"
    description: Backend/infra engineer.
```

```yaml
# relations.yaml
relations:
  - id: knows
    label: knows
    domain: Person
    range: Person
    inverse: known_by
```

```yaml
# axioms.yaml
axioms:
  - id: ax-coworkers-know
    description: Two people working on the same project know each other.
    when:
      all:
        - [$a, works_on, $p]
        - [$b, works_on, $p]
    infer:
      - [$a, knows, $b]
```

## Samples

| Path | What it is |
|---|---|
| `samples/ontology/` | Ready-to-use sample storage: 8 entities, 8 relations, 2 axioms |
| `samples/session_demo.yaml` | Pre-seeded chat session (copy into a sessions dir to continue) |
| `samples/prompts.yaml` | Prompt dataset for smoke-testing |

```bash
42cli store --storage samples/ontology
42cli chat --storage samples/ontology --session demo "hello"
```

## Tests

```bash
/Users/lincai/anaconda3/envs/the42ontology/bin/python -m pytest tests/ -q
```

## Roadmap

- **Phase 2 — build & query**: `42cli add entity/relation/axiom`, `42cli edit`, `42cli query`
  (neighborhood, paths, search), validation (schema + referential integrity, structural axioms)
- **Phase 3 — reasoning**: inference engine (subsumption/inverse/transitive closure + rule
  axioms with `infer`/`forbid`), `42cli infer`, `42cli check --fact ...`
- **Phase 4 — AI integration**: subgraph → prompt context block export, agent-proposed
  patches (`42cli remember --text "..."` → structured fact proposals for review), MCP server
  exposing recall/search/remember to any agent
- **Later**: OWL/Turtle export, embeddings for fuzzy entity search, JSON Schema for the
  metamodel (`schema/`)
