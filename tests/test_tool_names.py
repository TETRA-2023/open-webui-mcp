"""Tests for generated tool names.

These need no running Open WebUI: the naming rules are pure functions of a
route, so a hand-written spec is enough to pin the invariants that matter.

Run with: pytest tests/test_tool_names.py -v
"""

from openwebui_mcp.openapi_provider import (
    DEFAULT_TOOL_NAME_BUDGET,
    _build_tool_names,
    _drop_operations,
    _short_tool_name,
)

# A client prefix of 20 characters is what ``mcp__openwebui-mcp__`` costs; a
# model provider rejects the whole request if name + prefix exceeds 64.
CLIENT_PREFIX_BUDGET = 64
CLIENT_PREFIX_LEN = 20

SPEC = {
    "paths": {
        "/api/v1/chats/list": {"get": {"operationId": "get_session_user_chat_list_api_v1_chats_list_get"}},
        "/api/v1/chats/": {
            "get": {"operationId": "get_session_user_chat_list_api_v1_chats"},
            "delete": {"operationId": "delete_all_user_chats_api_v1_chats"},
        },
        "/api/v1/chats/{id}": {
            "get": {"operationId": "get_chat_by_id_api_v1_chats"},
            "delete": {"operationId": "delete_chat_by_id_api_v1_chats"},
            "post": {"operationId": "update_chat_by_id_api_v1_chats"},
        },
        "/api/v1/prompts/": {"get": {"operationId": "get_all_prompts_api_v1_prompts"}},
        "/api/v1/auths/api_key": {"delete": {"operationId": "delete_api_key_api_v1_auths_api_key"}},
        # Two routes that shorten to the same name: /{id} and /all collapse to
        # the same segments, so each needs a distinct suffix.
        "/api/v1/notes/{id}/delete": {"delete": {"operationId": "delete_note_by_id_api_v1_notes__id__delete"}},
        "/api/v1/notes/all/delete": {"delete": {"operationId": "delete_all_notes_api_v1_notes_all_delete"}},
        # Long enough to need truncation.
        "/api/v1/channels/{id}/messages/{message_id}/reactions/remove": {
            "post": {"operationId": "add_reaction_api_v1_channels__id__messages__message_id__reactions_remove_post"}
        },
    }
}


def test_names_are_short_enough_for_a_prefixed_client():
    names = _build_tool_names(SPEC)
    assert names, "no tool names were generated"
    over = {n for n in names.values() if len(n) + CLIENT_PREFIX_LEN > CLIENT_PREFIX_BUDGET}
    assert not over, f"these would be rejected by a client using a {CLIENT_PREFIX_LEN}-char prefix: {over}"


def test_names_are_unique():
    names = list(_build_tool_names(SPEC).values())
    assert len(names) == len(set(names)), "generated tool names collide"


def test_names_are_valid_function_names():
    for name in _build_tool_names(SPEC).values():
        assert name.isidentifier(), f"{name!r} is not a valid function name"
        assert name == name.strip(), f"{name!r} has surrounding whitespace"


def test_route_segments_and_verb_survive():
    names = _build_tool_names(SPEC)
    assert names["get_session_user_chat_list_api_v1_chats_list_get"] == "chats_list_get"
    assert names["update_chat_by_id_api_v1_chats"] == "chats_post"
    # DELETE uses `del` so it cannot be confused with a `delete_...` summary.
    assert names["delete_chat_by_id_api_v1_chats"] == "chats_del"


def test_colliding_routes_get_distinct_suffixes():
    names = _build_tool_names(SPEC)
    first = names["delete_note_by_id_api_v1_notes__id__delete"]
    second = names["delete_all_notes_api_v1_notes_all_delete"]
    assert first != second
    assert first.startswith("notes_") and second.startswith("notes_")


def test_suffixes_are_stable_when_the_spec_grows():
    """A route added later must not renumber the tools a client already calls."""
    before = dict(_build_tool_names(SPEC))
    grown = {
        "paths": dict(SPEC["paths"])
    }
    grown["paths"]["/api/v1/widgets"] = {"get": {"operationId": "list_widgets_api_v1_widgets"}}
    after = dict(_build_tool_names(grown))
    for operation_id, name in before.items():
        assert after[operation_id] == name, f"{operation_id} renamed when an unrelated route was added"


def test_truncation_stays_within_budget():
    name = _short_tool_name(
        "/api/v1/channels/{id}/messages/{message_id}/reactions/remove", "post"
    )
    assert len(name) > DEFAULT_TOOL_NAME_BUDGET, "fixture no longer exercises truncation"
    generated = _build_tool_names(SPEC)[
        "add_reaction_api_v1_channels__id__messages__message_id__reactions_remove_post"
    ]
    assert len(generated) <= DEFAULT_TOOL_NAME_BUDGET
    assert not generated.endswith("_")


def test_chat_wipe_is_dropped_but_per_chat_delete_survives():
    spec = {"paths": {p: dict(ops) for p, ops in SPEC["paths"].items()}}
    removed = _drop_operations(spec)
    assert removed == ["DELETE /api/v1/chats/"]
    assert "delete" not in spec["paths"]["/api/v1/chats/"]
    # The GET on the same path is what a RouteMap EXCLUDE would have taken too.
    assert "get" in spec["paths"]["/api/v1/chats/"]
    assert "delete" in spec["paths"]["/api/v1/chats/{id}"]


def test_dropping_an_unknown_operation_warns_without_failing():
    spec = {"paths": {}}
    assert _drop_operations(spec) == []


def test_budget_is_configurable(monkeypatch):
    monkeypatch.setenv("OPENWEBUI_TOOL_NAME_BUDGET", "20")
    names = _build_tool_names(SPEC)
    assert max(len(n) for n in names.values()) <= 20
    assert len(names) == len(set(names.values()))


def test_budget_falls_back_when_not_a_number(monkeypatch):
    monkeypatch.setenv("OPENWEBUI_TOOL_NAME_BUDGET", "wide")
    names = _build_tool_names(SPEC)
    assert max(len(n) for n in names.values()) <= DEFAULT_TOOL_NAME_BUDGET
