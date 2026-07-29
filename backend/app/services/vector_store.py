from functools import lru_cache
from pathlib import Path

import chromadb

from app.core.config import get_settings


@lru_cache
def get_chroma_client() -> chromadb.ClientAPI:
    persist_directory = Path(get_settings().chroma_persist_directory)
    persist_directory.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(persist_directory))


def check_chroma() -> dict[str, object]:
    try:
        heartbeat = get_chroma_client().heartbeat()
    except Exception as exc:
        return {'status': 'error', 'detail': str(exc)}
    return {
        'status': 'ok',
        'heartbeat': heartbeat,
        'collection': get_settings().chroma_collection_name,
    }

