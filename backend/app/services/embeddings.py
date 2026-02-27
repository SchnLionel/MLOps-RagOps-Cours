import httpx
from typing import List, Optional
from app.core.config import settings
from app.core.logging import logger
from app.utils.hashing import md5_hash
from app.utils.cache import get_json, set_json

_CACHE_TTL = 3600  # seconds

async def _request_embeddings(texts: List[str]) -> Optional[List[List[float]]]:
    async with httpx.AsyncClient(timeout=60.0) as client:
        r = await client.post(
            f"{settings.TEI_URL}/embed",
            json={"inputs": texts},
            headers={"Content-Type": "application/json"}
        )
        if r.status_code != 200:
            logger.error(f"Embedding request failed: {r.status_code} - {r.text}")
            return None
        return r.json()

async def generate_embeddings(texts: List[str]) -> List[List[float]]:
    """
    Generate sentence embeddings via LiteLLM (TEI backend), with Redis cache.
    Uses utils.hashing + utils.cache for keys & JSON storage.
    """
    results: List[Optional[List[float]]] = [None] * len(texts)
    uncached, idxs = [], []

    # 1) cache lookups
    for i, t in enumerate(texts):
        key = f"embedding:{md5_hash(t)}"
        cached_vec = get_json(key)
        if cached_vec is not None:
            results[i] = cached_vec
        else:
            uncached.append(t)
            idxs.append(i)

    # 2) remote call if needed
    if uncached:
        batch_size = 32
        for i in range(0, len(uncached), batch_size):
            batch = uncached[i:i + batch_size]
            batch_idxs = idxs[i:i + batch_size]
            
            data = await _request_embeddings(batch)
            if data is None:
                continue

            for idx, vec in zip(batch_idxs, data):
                if isinstance(vec, dict) and "embedding" in vec:
                    vec = vec["embedding"]
                results[idx] = vec
                set_json(f"embedding:{md5_hash(texts[idx])}", vec, _CACHE_TTL)

    # 3) flatten and filter
    return [v for v in results if v is not None]
