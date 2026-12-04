"""Tests for generated tool names.

These need no running Open WebUI: the naming rules are pure functions of a
route, so a hand-written spec is enough to pin the invariants that matter.

Run with: pytest tests/test_tool_names.py -v
"""

import copy
import hashlib

import pytest

from openwebui_mcp.openapi_provider import (
    FUNCTION_NAME_LIMIT,
    _build_tool_names,
    _drop_operations,
    _short_tool_name,
    _tool_name_budget,
)

# What ``mcp__<server-name>__`` costs a client; a model provider rejects the
# whole request when name + prefix exceeds 64 printable characters.
CLIENT_PREFIX_LEN = 27

SPEC = {
    "paths": {
        "/api/v1/chats/": {
            "get": {"operationId": "get_session_user_chat_list_api_v1_chats"},
            "delete": {"operationId": "delete_all_user_chats_api_v1_chats"},
        },
        "/api/v1/chats/list": {
            "get": {"operationId": "get_session_user_chat_list_api_v1_chats_list_get"}
        },
        "/api/v1/chats/{id}": {
            "get": {"operationId": "get_chat_by_id_api_v1_chats"},
            "post": {"operationId": "update_chat_by_id_api_v1_chats"},
            "delete": {"operationId": "delete_chat_by_id_api_v1_chats"},
        },
        "/api/v1/auths/api_key": {"delete": {"operationId": "delete_api_key_api_v1_auths_api_key"}},
        # A path parameter and a literal segment that read the same way: the one
        # shape that still collides, so it needs the digest suffix.
        "/api/v1/notes/{id}": {"get": {"operationId": "get_note_api_v1_notes__id__get"}},
        "/api/v1/notes/id": {"get": {"operationId": "get_note_by_literal_api_v1_notes_id_get"}},
        # Long enough to need truncation.
        "/api/v1/channels/{id}/messages/{message_id}/reactions/remove": {
            "post": {
                "operationId": "add_reaction_api_v1_channels__id__messages__message_id__reactions_remove_post"
            }
        },
    }
}


def _dropped_spec():
    """The fixture as the server sees it: drops run before names are built."""
    spec = copy.deepcopy(SPEC)
    _drop_operations(spec)
    return spec


def _digest(method: str, path: str, width: int) -> str:
    return hashlib.sha1(f"{method} {path}".encode()).hexdigest()[:width]


def test_names_fit_a_prefixed_client():
    names = _build_tool_names(_dropped_spec())
    assert names, "no tool names were generated"
    over = {n for n in names.values() if len(n) + CLIENT_PREFIX_LEN > FUNCTION_NAME_LIMIT}
    assert not over, f"a {CLIENT_PREFIX_LEN}-character prefix would push these past the limit: {over}"


def test_names_are_unique():
    names = list(_build_tool_names(_dropped_spec()).values())
    assert len(names) == len(set(names)), "generated tool names collide"


def test_names_are_valid_function_names():
    for name in _build_tool_names(_dropped_spec()).values():
        assert name.isidentifier(), f"{name!r} is not a valid function name"
        assert name == name.strip(), f"{name!r} has surrounding whitespace"


def test_route_and_verb_survive_in_the_name():
    names = _build_tool_names(_dropped_spec())
    assert names["get_session_user_chat_list_api_v1_chats_list_get"] == "chats_list_get"
    assert names["update_chat_by_id_api_v1_chats"] == "chats_id_post"
    # DELETE reads as `del`, so it is not confused with a `delete_...` summary.
    assert names["delete_chat_by_id_api_v1_chats"] == "chats_id_del"


def test_collection_and_item_routes_are_told_apart_without_a_suffix():
    """/chats/ and /chats/{id} must not collapse into one name.

    Dropping path parameters makes them collide, and the only way apart is then
    a hash, which tells a model nothing about which of the two to call.
    """
    assert _short_tool_name("/api/v1/chats/", "get") == "chats_get"
    assert _short_tool_name("/api/v1/chats/{id}", "get") == "chats_id_get"
    names = _build_tool_names(_dropped_spec())
    assert names["get_session_user_chat_list_api_v1_chats"] == "chats_get"
    assert names["get_chat_by_id_api_v1_chats"] == "chats_id_get"


def test_collisions_are_split_by_a_route_derived_suffix():
    """/notes/{id} and /notes/id shorten alike, so they need the digest."""
    assert _short_tool_name("/api/v1/notes/{id}", "get") == _short_tool_name(
        "/api/v1/notes/id", "get"
    ), "the fixture no longer collides, so it tests nothing"

    names = _build_tool_names(_dropped_spec())
    by_param = names["get_note_api_v1_notes__id__get"]
    by_literal = names["get_note_by_literal_api_v1_notes_id_get"]
    assert by_param != by_literal, "colliding routes ended up with the same tool name"

    base = _short_tool_name("/api/v1/notes/{id}", "get")
    assert by_param == f"{base}_{_digest('get', '/api/v1/notes/{id}', 4)}"
    assert by_literal == f"{base}_{_digest('get', '/api/v1/notes/id', 4)}"


def test_names_do_not_depend_on_spec_order():
    """FastMCP's own ``_2`` counter numbers in spec order, so a route added
    upstream would silently renumber a tool a client is already calling."""
    before = _build_tool_names(_dropped_spec())

    reversed_spec = {
        "paths": {
            path: {method: copy.deepcopy(op) for method, op in reversed(list(item.items()))}
            for path, item in reversed(list(SPEC["paths"].items()))
        }
    }
    _drop_operations(reversed_spec)
    assert _build_tool_names(reversed_spec) == before


def test_adding_a_route_does_not_rename_existing_tools():
    """A client mid-conversation keeps the names it already has."""
    before = _build_tool_names(_dropped_spec())
    spec = _dropped_spec()
    spec["paths"]["/api/v1/widgets"] = {"get": {"operationId": "list_widgets_api_v1_widgets"}}
    after = _build_tool_names(spec)
    for operation_id, name in before.items():
        assert after[operation_id] == name, (
            f"{operation_id} changed from {name!r} to {after[operation_id]!r} "
            "when an unrelated route was added"
        )


def test_truncation_stays_within_budget():
    long_route = "/api/v1/channels/{id}/messages/{message_id}/reactions/remove"
    budget = _tool_name_budget()
    assert len(_short_tool_name(long_route, "post")) > budget, (
        "fixture no longer exercises truncation"
    )
    name = _build_tool_names(_dropped_spec())[
        "add_reaction_api_v1_channels__id__messages__message_id__reactions_remove_post"
    ]
    assert len(name) <= budget
    assert not name.endswith("_")


def test_chat_wipe_is_dropped_but_useful_chats_operations_survive():
    spec = copy.deepcopy(SPEC)
    removed = _drop_operations(spec)
    assert removed == ["DELETE /api/v1/chats/"]
    assert "delete" not in spec["paths"]["/api/v1/chats/"]
    # The GET on that same path is exactly what a RouteMap EXCLUDE would have
    # taken away with it, so it has to stay.
    assert "get" in spec["paths"]["/api/v1/chats/"]
    assert "delete" in spec["paths"]["/api/v1/chats/{id}"]
    names = set(_build_tool_names(spec).values())
    assert "chats_get" in names
    assert "chats_id_del" in names
    assert not [n for n in names if "delete_all" in n]


def test_unknown_drop_entry_warns_without_failing(capfd):
    assert _drop_operations({"paths": {}}) == []
    assert "not found" in capfd.readouterr().err


def test_budget_leaves_room_for_a_prefixed_client():
    assert _tool_name_budget() + CLIENT_PREFIX_LEN <= FUNCTION_NAME_LIMIT


@pytest.mark.parametrize("value", ["20", "999", "not-a-number", ""])
def test_budget_override(monkeypatch, value):
    monkeypatch.delenv("OPENWEBUI_TOOL_NAME_BUDGET", raising=False)
    default = _tool_name_budget()
    monkeypatch.setenv("OPENWEBUI_TOOL_NAME_BUDGET", value)

    budget = _tool_name_budget()
    assert 12 <= budget <= 50, f"{value!r} produced an out-of-range budget {budget}"
    if value.isdigit():
        assert budget == min(int(value), 50)
    else:
        assert budget == default, f"{value!r} did not fall back to the default {default}"

    # Built while the override is still set; building it after clearing the
    # variable compares names made with the default budget against this one.
    names = _build_tool_names(_dropped_spec())
    assert max(len(n) for n in names.values()) <= budget, (
        f"budget {budget} was not respected: {sorted(names.values(), key=len)[-3:]}"
    )
