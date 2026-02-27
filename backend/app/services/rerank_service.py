import httpx
import numpy as np
from typing import Dict, Any, List
from app.models.rerank import RerankRequest
from app.services.search_service import search_chunks
from app.services.embeddings import generate_embeddings
from app.core.config import settings
import logging

logger = logging.getLogger("ragops")

def cosine_sim(a: List[float], b: List[float]) -> float:
    a, b = np.array(a), np.array(b)
    norm_a = np.linalg.norm(a)
    norm_b = np.linalg.norm(b)
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return float(np.dot(a, b) / (norm_a * norm_b))

async def search_with_reranking(req: RerankRequest) -> Dict[str, Any]:
    # 1. Search initially
    base_results = await search_chunks(req.query, req.k, use_embeddings=True)
    hits = base_results.get("hits", [])
    
    if not hits:
        return {
            "query": req.query, 
            "chunks": [], 
            "rerank_scores": [], 
            "total_chunks_found": 0, 
            "search_method": "hybrid+rerank"
        }

    # 2. Generate embeddings for query and docs
    # Note: We use our already fixed generate_embeddings service which points directly to TEI
    doc_texts = [chunk["content"] for chunk in hits]
    
    # We call generate_embeddings for [query, doc1, doc2...] in one go or separately
    # Let's do it in one call for efficiency
    all_texts = [req.query] + doc_texts
    all_embeddings = await generate_embeddings(all_texts)
    
    if not all_embeddings or len(all_embeddings) < 2:
        logger.error("Rerank failed: could not generate embeddings")
        return {
            "query": req.query, 
            "chunks": hits, 
            "rerank_scores": [0.0] * len(hits), 
            "total_chunks_found": base_results.get("total", len(hits)), 
            "search_method": "hybrid+rerank-failed"
        }

    query_embedding = all_embeddings[0]
    doc_embeddings = all_embeddings[1:]

    # 3. Calculate similarity and sort
    scored_chunks = []
    for i, chunk in enumerate(hits):
        # Safety check in case generate_embeddings returned fewer results than texts
        if i < len(doc_embeddings):
            score = cosine_sim(query_embedding, doc_embeddings[i])
            scored_chunks.append({"chunk": chunk, "score": score})
        else:
            scored_chunks.append({"chunk": chunk, "score": 0.0})

    scored_chunks.sort(key=lambda x: x["score"], reverse=True)

    return {
        "query": req.query,
        "chunks": [sc["chunk"] for sc in scored_chunks],
        "rerank_scores": [sc["score"] for sc in scored_chunks],
        "total_chunks_found": base_results.get("total", len(hits)),
        "search_method": "hybrid+rerank"
    }
