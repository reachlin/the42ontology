"""the42ontology CLI — chat with an OpenAI-compatible API; sessions and ontology stored as YAML."""
from __future__ import annotations

import sys
from pathlib import Path

import typer

from . import config
from .client import chat_stream, list_models, make_client
from .context import build_ontology_context
from .storage import OntologyStore, SessionStore, utc_now

app = typer.Typer(
    name="42cli",
    help="the42ontology CLI: chat with an OpenAI-compatible API; sessions and ontology stored as YAML.",
    no_args_is_help=True,
)

STORAGE_HELP = "Ontology storage directory (sessions live under <storage>/sessions/)."


def _storage_root(storage: str | None) -> Path | None:
    if storage:
        return Path(storage).expanduser()
    return config.default_storage()


def _session_store(storage: str | None) -> SessionStore:
    root = _storage_root(storage)
    if root:
        return OntologyStore(root).sessions()
    return SessionStore(config.sessions_dir())


def _get_storage(storage: str | None, create_if_missing: bool = False) -> OntologyStore | None:
    """Return the OntologyStore for --storage; optionally create it if new."""
    root = _storage_root(storage)
    if not root:
        return None
    store = OntologyStore(root)
    if not store.is_initialized():
        if not create_if_missing:
            return None
        store.init()
        typer.echo(f"[created ontology storage at {store.root}]", err=True)
    return store


def _resolve_model(session_data: dict | None, model: str | None) -> str:
    if model:
        return model
    if session_data and session_data.get("model"):
        return session_data["model"]
    return config.default_model()


def _print_reply(client, model: str, messages: list[dict], no_stream: bool) -> str:
    """Print the assistant reply (streaming by default) and return the full text."""
    if no_stream:
        resp = client.chat.completions.create(model=model, messages=messages)
        content = resp.choices[0].message.content or ""
        typer.echo(content)
        return content

    parts: list[str] = []
    for delta in chat_stream(client, model, messages):
        sys.stdout.write(delta)
        sys.stdout.flush()
        parts.append(delta)
    sys.stdout.write("\n")
    return "".join(parts)


def _save(
    sstore: SessionStore,
    session: str,
    model: str,
    messages: list[dict],
    created_at: str | None,
    storage_root: Path | None,
) -> None:
    data = sstore.load(session) or {}
    data.setdefault("session", session)
    data.setdefault("created_at", created_at or utc_now())
    if storage_root:
        data["storage"] = str(storage_root)
    data["model"] = model
    data["messages"] = messages
    data["updated_at"] = utc_now()
    sstore.save(session, data)


@app.command()
def chat(
    message: str = typer.Argument(None, help="Message to send. Omit to start an interactive session."),
    session: str = typer.Option(None, "--session", "-s", help="Persist this conversation as a YAML session."),
    storage: str = typer.Option(None, "--storage", "-o", help=STORAGE_HELP),
    model: str = typer.Option(None, "--model", "-m", help="Model name (default from config)."),
    system: str = typer.Option(None, "--system", help="System prompt for this conversation."),
    no_stream: bool = typer.Option(False, "--no-stream", help="Print the whole reply at once instead of streaming."),
    no_context: bool = typer.Option(False, "--no-context", help="Don't inject the ontology context into the prompt."),
) -> None:
    """Send a message to the model; optionally keep multi-turn history in a YAML session.

    With --storage, the ontology (entities/relations/axioms) is injected into the prompt
    so the model is grounded in it.
    """
    store = _get_storage(storage, create_if_missing=bool(session))
    sstore = store.sessions() if store else SessionStore(config.sessions_dir())
    data = sstore.load(session) if session else None
    messages: list[dict] = list(data["messages"]) if data else []
    model = _resolve_model(data, model)
    created_at = data.get("created_at") if data else None
    client = make_client(model)

    context = build_ontology_context(store) if store and not no_context else ""

    def api_messages() -> list[dict]:
        """System prompt + ontology context + stored turns (system/context never persisted)."""
        msgs: list[dict] = []
        if system:
            msgs.append({"role": "system", "content": system})
        if context:
            msgs.append({"role": "system", "content": context})
        return msgs + messages

    if message:
        messages.append({"role": "user", "content": message})
        reply = _print_reply(client, model, api_messages(), no_stream)
        messages.append({"role": "assistant", "content": reply})
        if session:
            _save(sstore, session, model, messages, created_at, store.root if store else None)
            typer.echo(f"[saved to session '{session}']", err=True)
        return

    # Interactive REPL.
    typer.echo(f"Session: {session or '(not saved)'} | model: {model} | type 'exit' to quit", err=True)
    while True:
        try:
            line = input("you> ").strip()
        except (EOFError, KeyboardInterrupt):
            typer.echo()
            break
        if not line:
            continue
        if line.lower() in ("exit", "quit"):
            break
        messages.append({"role": "user", "content": line})
        typer.echo("assistant>", err=True)
        reply = _print_reply(client, model, api_messages(), no_stream)
        messages.append({"role": "assistant", "content": reply})
        if session:
            _save(sstore, session, model, messages, created_at, store.root if store else None)


@app.command("models")
def models_cmd() -> None:
    """List available models on the configured endpoint."""
    client = make_client()
    for m in list_models(client):
        typer.echo(m)


@app.command("sessions")
def sessions_cmd(
    storage: str = typer.Option(None, "--storage", "-o", help=STORAGE_HELP),
) -> None:
    """List stored sessions."""
    rows = _session_store(storage).list_sessions()
    if not rows:
        typer.echo("No sessions yet. Try: 42cli chat --session NAME \"hello\"")
        return
    for r in rows:
        typer.echo(f"{r['name']}\t{r['messages']} msgs\t{r['model']}\t{r['updated_at']}")


@app.command()
def history(
    session: str = typer.Option(None, "--session", "-s", help="Session to print."),
    last: int = typer.Option(0, "--last", "-n", help="Show only the last N messages."),
    storage: str = typer.Option(None, "--storage", "-o", help=STORAGE_HELP),
) -> None:
    """Show a stored conversation; without --session, list all sessions."""
    if not session:
        sessions_cmd(storage)
        return
    data = _session_store(storage).load(session)
    if not data:
        typer.echo(f"No session '{session}'.", err=True)
        raise typer.Exit(1)
    msgs: list[dict] = data["messages"]
    if last:
        msgs = msgs[-last:]
    for m in msgs:
        typer.echo(f"--- {m['role']} ---")
        typer.echo(m["content"])


@app.command("store")
def store_cmd(
    storage: str = typer.Option(None, "--storage", "-o", help=STORAGE_HELP),
) -> None:
    """Show what's inside an ontology storage."""
    root = _storage_root(storage)
    if not root:
        typer.echo(
            "No storage given. Pass --storage PATH, set THE42_STORAGE, or run: 42cli init PATH",
            err=True,
        )
        raise typer.Exit(1)
    store = OntologyStore(root)
    if not store.is_initialized():
        typer.echo(f"Not an initialized ontology storage: {store.root}", err=True)
        raise typer.Exit(1)
    typer.echo(f"storage:   {store.root.resolve()}")
    typer.echo(f"entities:  {len(store.entities())}")
    typer.echo(f"relations: {len(store.relations())}")
    typer.echo(f"axioms:    {len(store.axioms())}")
    rows = store.sessions().list_sessions()
    typer.echo(f"sessions:  {len(rows)}")
    for r in rows:
        typer.echo(f"  - {r['name']} ({r['messages']} msgs)")


@app.command()
def init(
    path: str = typer.Argument(".", help="Directory to initialize as an ontology storage."),
) -> None:
    """Create a YAML ontology storage: entities/relations/axioms + sessions/."""
    store = OntologyStore(path)
    if store.is_initialized():
        typer.echo(f"Already initialized: {store.root}", err=True)
        raise typer.Exit(1)
    store.init()
    typer.echo(f"Initialized ontology storage at {store.root.resolve()}:")
    typer.echo(f"  {store.meta_file.name}")
    typer.echo(f"  {store.entities_file.name}")
    typer.echo(f"  {store.relations_file.name}")
    typer.echo(f"  {store.axioms_file.name}")
    typer.echo("  sessions/")


@app.command("config")
def config_cmd() -> None:
    """Show effective configuration (API key masked)."""
    model = config.default_model()
    key = config.api_key(model)
    masked = f"{key[:6]}...{key[-4:]}" if key else "(missing)"
    storage = config.default_storage()
    typer.echo(f"provider:  {config.provider_for(model)}")
    typer.echo(f"base_url:  {config.base_url(model)}")
    typer.echo(f"api_key:   {masked}")
    typer.echo(f"model:     {model}")
    typer.echo(f"sessions:  {config.sessions_dir()}")
    typer.echo(f"storage:   {storage if storage else '(unset; use --storage or THE42_STORAGE)'}")


if __name__ == "__main__":
    app()
