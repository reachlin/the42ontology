from pathlib import Path

from the42ontology.context import build_ontology_context
from the42ontology.storage import OntologyStore

SAMPLES = Path(__file__).resolve().parents[1] / "samples"


def test_build_ontology_context_contains_sample_facts():
    store = OntologyStore(SAMPLES / "ontology")
    ctx = build_ontology_context(store)
    assert "person:ada" in ctx
    assert "Ada Lovelace" in ctx
    assert "knows" in ctx
    assert "ax-coworkers-know" in ctx


def test_empty_storage_gives_empty_context(tmp_path):
    store = OntologyStore(tmp_path)
    store.init()
    assert build_ontology_context(store) == ""
