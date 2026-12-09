"""YAML-backed storage helpers."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_yaml(path: Path) -> Any:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def save_yaml(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        yaml.safe_dump(data, f, sort_keys=False, allow_unicode=True)


class SessionStore:
    """Persist chat sessions as one YAML file per session."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, name: str) -> Path:
        return self.root / f"{name}.yaml"

    def load(self, name: str) -> dict | None:
        path = self._path(name)
        if not path.exists():
            return None
        return load_yaml(path)

    def save(self, name: str, session: dict) -> None:
        save_yaml(self._path(name), session)

    def list_sessions(self) -> list[dict]:
        sessions = []
        for path in sorted(self.root.glob("*.yaml")):
            data = load_yaml(path)
            sessions.append(
                {
                    "name": path.stem,
                    "updated_at": data.get("updated_at"),
                    "messages": len(data.get("messages", [])),
                    "model": data.get("model"),
                }
            )
        return sessions


class OntologyStore:
    """YAML-backed ontology storage.

    Layout:
        <root>/meta.yaml       storage metadata
        <root>/entities.yaml   entities list
        <root>/relations.yaml  relations list
        <root>/axioms.yaml     axioms/rules list
        <root>/sessions/       chat sessions (SessionStore)
    """

    def __init__(self, root: Path | str) -> None:
        self.root = Path(root).expanduser()

    @property
    def meta_file(self) -> Path:
        return self.root / "meta.yaml"

    @property
    def entities_file(self) -> Path:
        return self.root / "entities.yaml"

    @property
    def relations_file(self) -> Path:
        return self.root / "relations.yaml"

    @property
    def axioms_file(self) -> Path:
        return self.root / "axioms.yaml"

    def is_initialized(self) -> bool:
        return self.meta_file.exists()

    def init(self) -> None:
        """Create the storage layout; never overwrites existing files."""
        self.root.mkdir(parents=True, exist_ok=True)
        if not self.meta_file.exists():
            save_yaml(
                self.meta_file,
                {"format": "the42ontology", "version": 1, "created_at": utc_now()},
            )
        for path, key in (
            (self.entities_file, "entities"),
            (self.relations_file, "relations"),
            (self.axioms_file, "axioms"),
        ):
            if not path.exists():
                save_yaml(path, {key: []})
        self.sessions().root.mkdir(parents=True, exist_ok=True)

    def sessions(self) -> SessionStore:
        return SessionStore(self.root / "sessions")

    def _load_list(self, path: Path) -> list:
        if not path.exists():
            return []
        return load_yaml(path).get(path.stem, [])

    def entities(self) -> list:
        return self._load_list(self.entities_file)

    def relations(self) -> list:
        return self._load_list(self.relations_file)

    def axioms(self) -> list:
        return self._load_list(self.axioms_file)
