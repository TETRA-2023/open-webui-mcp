"""Integration tests for OpenAPI-generated MCP tools.

Run with: pytest tests/test_integration.py -v -m integration

Tool names come from the route, not from Open WebUI's operationIds: `/chats/`
is `chats_get`, `/chats/{id}` is `chats_id_get`. See NOTICE for why.
"""

import os

import httpx
import pytest
from fastmcp.client import Client

MCP_SERVER_URL = os.getenv("MCP_SERVER_URL", "http://127.0.0.1:8000/mcp")
WEBUI_URL = os.getenv("WEBUI_URL", "http://127.0.0.1:3000")

_api_key = ""
try:
    with open(".openwebui-api-key") as f:
        _api_key = f.read().strip()
except FileNotFoundError:
    _api_key = os.getenv("WEBUI_API_KEY", "")
WEBUI_API_KEY = _api_key


class BearerAuth(httpx.Auth):
    def __init__(self, token: str):
        self.token = token

    def auth_flow(self, request):
        request.headers["Authorization"] = f"Bearer {self.token}"
        yield request


async def get_openwebui_token():
    if WEBUI_API_KEY:
        return WEBUI_API_KEY
    admin_email = os.getenv("WEBUI_ADMIN_EMAIL", "")
    admin_password = os.getenv("WEBUI_ADMIN_PASSWORD", "password")
    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{WEBUI_URL}/api/v1/auths/signin",
            json={"email": admin_email, "password": admin_password},
        )
        if response.status_code == 200:
            return response.json().get("token", "")
    return ""


@pytest.fixture
async def auth_token():
    return await get_openwebui_token()


@pytest.fixture
async def mcp_client():
    auth = BearerAuth(WEBUI_API_KEY) if WEBUI_API_KEY else None
    async with Client(MCP_SERVER_URL, auth=auth) as client:
        yield client


@pytest.mark.integration
class TestServerConnectivity:
    async def test_server_responds(self, mcp_client):
        tools = await mcp_client.list_tools()
        assert len(tools) > 100

    async def test_tools_have_descriptions(self, mcp_client):
        tools = await mcp_client.list_tools()
        for tool in tools:
            assert tool.description, f"Tool {tool.name} has no description"

    async def test_tool_names_survive_a_client_prefix(self, mcp_client):
        """A prefixed name over 64 characters makes the provider reject every
        message in the conversation, not just the offending tool call."""
        prefix = "mcp__openwebui-mcp-server__"
        for tool in await mcp_client.list_tools():
            assert len(prefix + tool.name) <= 64, f"{tool.name} is too long once prefixed"

    async def test_chat_wipe_tool_is_not_exposed(self, mcp_client):
        """DELETE /api/v1/chats/ deletes every chat the key can reach in one
        unparameterised call, so it must not be offered to a model."""
        tools = {t.name for t in await mcp_client.list_tools()}
        assert "chats_del" not in tools, "the wipe tool is exposed under the collection route"
        assert "chats_id_del" in tools, "per-chat delete went missing alongside it"


@pytest.mark.integration
class TestUserEndpoints:
    async def test_get_current_user(self, mcp_client):
        result = await mcp_client.call_tool("auths_get", {})
        assert result.data is not None
        assert hasattr(result.data, "name") or isinstance(result.data, dict)

    async def test_list_users(self, mcp_client):
        result = await mcp_client.call_tool("users_get", {})
        assert result.data is not None


@pytest.mark.integration
class TestGroupEndpoints:
    async def test_list_groups(self, mcp_client):
        result = await mcp_client.call_tool("groups_get", {})
        assert result.data is not None


@pytest.mark.integration
class TestModelEndpoints:
    async def test_list_models(self, mcp_client):
        result = await mcp_client.call_tool("models_list_get", {})
        assert result.data is not None


@pytest.mark.integration
class TestKnowledgeEndpoints:
    async def test_list_knowledge_bases(self, mcp_client):
        result = await mcp_client.call_tool("knowledge_get", {})
        assert result.data is not None


@pytest.mark.integration
class TestFileEndpoints:
    async def test_list_files(self, mcp_client):
        try:
            result = await mcp_client.call_tool("files_get", {})
            assert result.data is not None
        except Exception as e:
            if "Output validation error" in str(e):
                pytest.skip("OpenAPI spec declares array output but API returns {items, total}")
            raise


@pytest.mark.integration
class TestChatEndpoints:
    async def test_list_chats(self, mcp_client):
        result = await mcp_client.call_tool("chats_list_get", {})
        assert result.data is not None

    async def test_collection_and_item_tools_are_both_listed(self, mcp_client):
        """`chats_get` lists the current user's chats; `chats_id_get` reads one.
        Dropping path parameters used to collapse the two into one name."""
        tools = {t.name for t in await mcp_client.list_tools()}
        assert "chats_get" in tools
        assert "chats_id_get" in tools


@pytest.mark.integration
class TestPromptEndpoints:
    async def test_list_prompts(self, mcp_client):
        result = await mcp_client.call_tool("prompts_get", {})
        assert result.data is not None


@pytest.mark.integration
class TestMemoryEndpoints:
    async def test_list_memories(self, mcp_client):
        result = await mcp_client.call_tool("memories_get", {})
        assert result.data is not None


@pytest.mark.integration
class TestNoteEndpoints:
    async def test_list_notes(self, mcp_client):
        result = await mcp_client.call_tool("notes_get", {})
        assert result.data is not None


@pytest.mark.integration
class TestChannelEndpoints:
    async def test_list_channels(self, mcp_client):
        try:
            result = await mcp_client.call_tool("channels_list_get", {})
            assert result.data is not None
        except Exception as e:
            if "403" in str(e):
                pytest.skip("Permission denied for channels")
            raise


@pytest.mark.integration
class TestConfigEndpoints:
    async def test_get_system_config(self, mcp_client):
        result = await mcp_client.call_tool("configs_export_get", {})
        assert result.data is not None
        assert isinstance(result.data, dict)

    async def test_get_banners(self, mcp_client):
        result = await mcp_client.call_tool("configs_banners_get", {})
        assert result.data is not None


@pytest.mark.integration
class TestToolEndpoints:
    async def test_list_tools(self, mcp_client):
        result = await mcp_client.call_tool("tools_get", {})
        assert result.data is not None


@pytest.mark.integration
class TestFunctionEndpoints:
    async def test_list_functions(self, mcp_client):
        result = await mcp_client.call_tool("functions_get", {})
        assert result.data is not None


@pytest.mark.integration
class TestFolderEndpoints:
    async def test_list_folders(self, mcp_client):
        result = await mcp_client.call_tool("folders_get", {})
        assert result.data is not None
