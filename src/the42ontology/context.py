"""Render an ontology storage as a compact context block for LLM prompts."""
from __future__ import annotations

from .storage import OntologyStore

MAX_CHARS = 8000


def _render_entity(e: dict) -> str:
    parts = [str(e.get("id", "?"))]
    if e.get("type"):
        parts.append(f"({e['type']})")
    if e.get("label"):
        parts.append(f"— {e['label']}")
    if e.get("description"):
        parts.append(f"— {e['description']}")
    return " ".join(parts)


def _render_relation(r: dict) -> str:
    parts = [str(r.get("id", "?")), ":"]
    if r.get("domain") and r.get("range"):
        parts.append(f"{r['domain']} -> {r['range']}")
    if r.get("inverse"):
        parts.append(f"(inverse: {r['inverse']})")
    if r.get("transitive"):
        parts.append("(transitive)")
    if r.get("label"):
        parts.append(f"— {r['label']}")
    return " ".join(parts)


def _render_axiom(a: dict) -> str:
    parts = [str(a.get("id", "?")), ":"]
    if a.get("description"):
        parts.append(str(a["description"]))
    return " ".join(parts)


def build_ontology_context(store: OntologyStore) -> str:
    """Serialize the whole storage as a prompt context block; empty string if no content."""
    entities, relations, axioms = store.entities(), store.relations(), store.axioms()
    lines: list[str] = []
    if entities:
        lines.append("\nEntities:")
        lines += [f"- {_render_entity(e)}" for e in entities]
    if relations:
        lines.append("\nRelations:")
        lines += [f"- {_render_relation(r)}" for r in relations]
    if axioms:
        lines.append("\nAxioms:")
        lines += [f"- {_render_axiom(a)}" for a in axioms]
    if not lines:
        return ""
    text = (
        "[Ontology context — facts from the user's ontology. Prefer these facts over general knowledge.]"
        + "\n".join(lines)
    )
    if len(text) > MAX_CHARS:
        text = text[:MAX_CHARS] + "\n[... ontology context truncated ...]"
    return text
