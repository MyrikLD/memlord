import pytest

from memlord.auth import hash_password
from memlord.dao import MemoryDao
from memlord.dao.user import UserDao
from memlord.dao.workspace import WorkspaceDao
from memlord.schemas import MemoryType
from memlord.schemas.workspace import WorkspaceRole


@pytest.fixture
async def shared_workspace_id(session, user_id: int) -> int:
    ws = await WorkspaceDao(session, user_id).create(name="shared")
    return ws.id


@pytest.fixture
async def editor_id(session, shared_workspace_id: int, user_id: int) -> int:
    editor = await UserDao(session).create(
        email="editor@example.com",
        display_name="",  # no display name -> falls back to email
        hashed_password=hash_password("pw"),
    )
    await WorkspaceDao(session, user_id).add_member(
        shared_workspace_id, editor.id, WorkspaceRole.editor
    )
    return editor.id  # type: ignore[return-value]


@pytest.fixture
async def memory_id(session, user_id: int, shared_workspace_id: int) -> int:
    mid, _ = await MemoryDao(session, user_id).create(
        content="tracked memory",
        memory_type=MemoryType.fact,
        metadata={},
        tags={"a"},
        name="tracked",
        workspace_id=shared_workspace_id,
    )
    return mid


async def test_new_memory_has_creator_and_no_update(
    session, user_id, shared_workspace_id, memory_id
):
    mem = await MemoryDao(session, user_id).get(id=memory_id, workspace_id=shared_workspace_id)
    assert mem is not None
    assert mem.created_by == "Test User"
    assert mem.updated_at is None
    assert mem.updated_by is None


async def test_update_records_updater(session, user_id, editor_id, shared_workspace_id, memory_id):
    await MemoryDao(session, editor_id).update(
        id=memory_id, workspace_id=shared_workspace_id, content="edited content"
    )
    mem = await MemoryDao(session, user_id).get(id=memory_id, workspace_id=shared_workspace_id)
    assert mem is not None
    assert mem.created_by == "Test User"
    assert mem.updated_by == "editor@example.com"
    assert mem.updated_at is not None
    assert mem.updated_at >= mem.created_at


async def test_tags_only_update_records_updater(
    session, user_id, editor_id, shared_workspace_id, memory_id
):
    await MemoryDao(session, editor_id).update(
        id=memory_id, workspace_id=shared_workspace_id, tags={"b"}
    )
    mem = await MemoryDao(session, user_id).get(id=memory_id, workspace_id=shared_workspace_id)
    assert mem is not None
    assert mem.tags == {"b"}
    assert mem.updated_by == "editor@example.com"
    assert mem.updated_at is not None


async def test_move_records_updater(session, user_id, shared_workspace_id, memory_id):
    personal = await WorkspaceDao(session, user_id).get_personal()
    dao = MemoryDao(session, user_id)
    await dao.move(memory_id, shared_workspace_id, personal.id)
    mem = await dao.get(id=memory_id, workspace_id=personal.id)
    assert mem is not None
    assert mem.updated_by == "Test User"
    assert mem.updated_at is not None


async def test_deleting_updater_keeps_memory(
    session, user_id, editor_id, shared_workspace_id, memory_id
):
    await MemoryDao(session, editor_id).update(
        id=memory_id, workspace_id=shared_workspace_id, content="edited by editor"
    )
    await UserDao(session).delete_account(editor_id)
    mem = await MemoryDao(session, user_id).get(id=memory_id, workspace_id=shared_workspace_id)
    assert mem is not None
    assert mem.updated_by is None
    assert mem.updated_at is not None


async def test_get_memory_tool_and_rest_expose_fields(
    session, user_id, workspace_id, mcp_client, api_client
):
    dao = MemoryDao(session, user_id)
    mid, _ = await dao.create(
        content="exposed memory",
        memory_type=MemoryType.fact,
        metadata={},
        tags=set(),
        name="exposed",
    )
    await dao.update(id=mid, workspace_id=workspace_id, metadata={"k": "v"})

    r = await mcp_client.call_tool("get_memory", {"name": "exposed"})
    data = r.structured_content
    assert data is not None
    assert data["created_by"] == "Test User"
    assert data["updated_by"] == "Test User"
    assert data["updated_at"].endswith("+00:00")

    resp = await api_client.get(f"/api/memories/{workspace_id}/{mid}")
    assert resp.status_code == 200
    body = resp.json()
    assert body["created_by"] == "Test User"
    assert body["updated_by"] == "Test User"
    assert body["updated_at"].endswith("+00:00")


async def _personal_memory(session, user_id: int, workspace_id: int, *, update: bool) -> int:
    dao = MemoryDao(session, user_id)
    mid, _ = await dao.create(
        content="personal audit memory",
        memory_type=MemoryType.fact,
        metadata={},
        tags={"a"},
        name="personal",
    )
    if update:
        await dao.update(id=mid, workspace_id=workspace_id, metadata={"k": "v"})
    return mid


def _by_name(items: list[dict], name: str) -> dict:
    return next(i for i in items if i["name"] == name)


async def test_mcp_list_tools_omit_unset_audit_fields(session, user_id, workspace_id, mcp_client):
    """Never-updated personal memory: no updated_at and no author names in compact items."""
    await _personal_memory(session, user_id, workspace_id, update=False)

    calls = [
        ("list_memories", {}, "items"),
        ("search_by_tag", {"tags": ["a"]}, "items"),
        ("recall_memory", {"query": "personal audit memory"}, "items"),
        ("retrieve_memory", {"query": "personal audit memory", "similarity_threshold": 0.0}, None),
    ]
    for tool, args, key in calls:
        data = (await mcp_client.call_tool(tool, args)).structured_content
        assert data is not None
        items = data[key] if key else data["result"]
        item = _by_name(items, "personal")
        for field in ("updated_at", "created_by", "updated_by"):
            assert field not in item, f"{tool} should omit {field}: {item}"


async def test_mcp_list_tools_personal_updated(session, user_id, workspace_id, mcp_client):
    """Updated personal memory: updated_at present, author names still omitted."""
    await _personal_memory(session, user_id, workspace_id, update=True)

    data = (await mcp_client.call_tool("list_memories", {})).structured_content
    assert data is not None
    item = _by_name(data["items"], "personal")
    assert item["updated_at"].endswith("+00:00")
    assert "created_by" not in item
    assert "updated_by" not in item


async def test_mcp_list_tools_shared_include_authors(
    session, user_id, editor_id, shared_workspace_id, memory_id, mcp_client
):
    await MemoryDao(session, editor_id).update(
        id=memory_id, workspace_id=shared_workspace_id, metadata={"k": "v"}
    )

    calls = [
        ("list_memories", {}, "items"),
        ("search_by_tag", {"tags": ["a"]}, "items"),
        ("recall_memory", {"query": "tracked memory"}, "items"),
        ("retrieve_memory", {"query": "tracked memory", "similarity_threshold": 0.0}, None),
    ]
    for tool, args, key in calls:
        data = (await mcp_client.call_tool(tool, args)).structured_content
        assert data is not None
        items = data[key] if key else data["result"]
        item = _by_name(items, "tracked")
        assert item["created_by"] == "Test User", tool
        assert item["updated_by"] == "editor@example.com", tool
        assert item["updated_at"].endswith("+00:00"), tool


async def test_rest_list_and_search_include_audit_fields(
    session, user_id, editor_id, shared_workspace_id, memory_id, api_client
):
    await MemoryDao(session, editor_id).update(
        id=memory_id, workspace_id=shared_workspace_id, metadata={"k": "v"}
    )

    resp = await api_client.post("/api/memories", json={})
    assert resp.status_code == 200
    item = next(i for i in resp.json()["items"] if i["id"] == memory_id)
    assert item["created_by"] == "Test User"
    assert item["updated_by"] == "editor@example.com"
    assert item["updated_at"].endswith("+00:00")

    resp = await api_client.get("/api/search?q=tracked+memory&similarity_threshold=0")
    assert resp.status_code == 200
    item = next(i for i in resp.json()["results"] if i["id"] == memory_id)
    assert item["created_by"] == "Test User"
    assert item["updated_by"] == "editor@example.com"
    assert item["updated_at"].endswith("+00:00")
    assert item["created_at"].endswith("+00:00")
