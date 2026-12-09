from pathlib import Path

from the42ontology.storage import OntologyStore, SessionStore, load_yaml, save_yaml

SAMPLES = Path(__file__).resolve().parents[1] / "samples"


def test_yaml_roundtrip(tmp_path):
    path = tmp_path / "nested" / "doc.yaml"
    data = {"a": 1, "nested": {"b": [1, 2, 3]}}
    save_yaml(path, data)
    assert load_yaml(path) == data


def test_session_save_load_list(tmp_path):
    store = SessionStore(tmp_path)
    store.save(
        "alpha",
        {"session": "alpha", "created_at": "t0", "updated_at": "t1", "model": "m", "messages": []},
    )
    store.save("beta", {"session": "beta", "updated_at": "t2", "messages": [{"role": "user", "content": "hi"}]})

    assert store.load("alpha")["model"] == "m"
    assert store.load("missing") is None
    rows = store.list_sessions()
    assert [r["name"] for r in rows] == ["alpha", "beta"]
    assert rows[1]["messages"] == 1


def test_ontology_store_init(tmp_path):
    store = OntologyStore(tmp_path / "onto")
    assert not store.is_initialized()
    store.init()
    assert store.is_initialized()
    assert (tmp_path / "onto" / "sessions").is_dir()
    assert store.entities() == []
    assert store.relations() == []
    assert store.axioms() == []


def test_ontology_store_init_never_overwrites(tmp_path):
    store = OntologyStore(tmp_path)
    store.init()
    store.entities_file.write_text("entities:\n  - id: e1\n")
    store.init()
    assert store.entities() == [{"id": "e1"}]


def test_ontology_store_sessions(tmp_path):
    store = OntologyStore(tmp_path)
    store.init()
    store.sessions().save("x", {"session": "x", "updated_at": "t", "messages": []})
    assert store.sessions().load("x")["session"] == "x"


def test_sample_session_loads():
    data = load_yaml(SAMPLES / "session_demo.yaml")
    assert data["session"] == "demo"
    assert data["messages"][-1]["role"] == "assistant"


def test_sample_prompts_loads():
    data = load_yaml(SAMPLES / "prompts.yaml")
    assert len(data["prompts"]) == 3
    assert all("text" in p for p in data["prompts"])


def test_sample_ontology_loads():
    onto = OntologyStore(SAMPLES / "ontology")
    assert onto.is_initialized()
    assert len(onto.entities()) >= 6
    assert len(onto.relations()) >= 6
    assert len(onto.axioms()) == 2
    assert all("id" in e for e in onto.entities())
    assert all("id" in r for r in onto.relations())
