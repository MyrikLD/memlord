from fastapi import APIRouter

from memlord.config import settings
from memlord.dao import MemoryDao
from memlord.dao.workspace import WorkspaceDao
from memlord.db import APISessionDep
from memlord.schemas.api import SearchItem, SearchResponse
from memlord.search import hybrid_search
from memlord.ui.utils import APIUserDep

router = APIRouter(prefix="/search")


@router.get("", response_model=SearchResponse)
async def search(
    s: APISessionDep,
    user: APIUserDep,
    q: str = "",
    similarity_threshold: float = settings.sim_threshold,
) -> SearchResponse:
    if not q:
        return SearchResponse(results=[], query=q)

    workspace_ids = await WorkspaceDao(s, user.id).get_accessible_workspace_ids()
    raw = await hybrid_search(
        s,
        query=q,
        workspace_ids=workspace_ids,
        limit=20,
        similarity_threshold=similarity_threshold,
    )

    if not raw:
        return SearchResponse(results=[], query=q)

    ids = [r.id for r in raw]
    dao = MemoryDao(s, user.id)
    tags_map = await dao.fetch_tags(ids)
    audit_map = await dao.fetch_audit(ids)

    results = [
        SearchItem(
            id=r.id,
            content=r.content,
            memory_type=r.memory_type,
            created_at=audit_map[r.id].created_at,
            created_by=audit_map[r.id].created_by,
            updated_at=audit_map[r.id].updated_at,
            updated_by=audit_map[r.id].updated_by,
            workspace_id=r.workspace_id,
            workspace_name=r.workspace,
            tags=sorted(tags_map.get(r.id, set())),
            rrf_score=round(r.rrf_score, 4),
        )
        for r in raw
    ]

    return SearchResponse(results=results, query=q)
