"""RAG local con Chroma sobre la política personal de Pedro."""

from pathlib import Path

import chromadb
from chromadb.api import ClientAPI

from app.config import chroma_path, policies_dir

_COLLECTION = "politicas_pedro"


def _client() -> ClientAPI:
    """Cliente persistente de Chroma."""
    Path(chroma_path()).mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=chroma_path())


def ensure_index() -> None:
    """Carga los markdown de política en Chroma si la colección está vacía."""
    client = _client()
    collection = client.get_or_create_collection(name=_COLLECTION)
    if collection.count() > 0:
        return

    folder = Path(policies_dir())
    ids: list[str] = []
    docs: list[str] = []
    metas: list[chromadb.Metadata] = []
    for path in sorted(folder.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        ids.append(path.stem)
        docs.append(text)
        metas.append({"source": path.name})
    if docs:
        collection.upsert(ids=ids, documents=docs, metadatas=metas)


def search_policies(query: str, n_results: int = 2) -> list[str]:
    """Busca en la política personal los fragmentos más cercanos a la razón."""
    ensure_index()
    client = _client()
    collection = client.get_or_create_collection(name=_COLLECTION)
    result = collection.query(
        query_texts=[query],
        n_results=n_results,
        include=["documents"],
    )
    return result["documents"][0] if result["documents"] else []
