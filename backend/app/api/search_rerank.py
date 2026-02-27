from fastapi import APIRouter, HTTPException
from app.models.rerank import RerankRequest
from app.services.rerank_service import search_with_reranking

router = APIRouter()

@router.post("/search-rerank")
async def search_rerank(req: RerankRequest):
    if not req.query or req.k <= 0:
        raise HTTPException(status_code=422, detail="Invalid query or k")
    try:
        res = await search_with_reranking(req)
        return res
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
