"""GameClient against an in-process fake of the game's gRPC service."""
import time
from concurrent import futures
from pathlib import Path

import grpc
import pytest

from app.telemetry import FrameBatcher, GameClient, Schema, to_dict

PROTO = Path(__file__).resolve().parent.parent / "proto"
PASS = "test-pass-phrase"


@pytest.fixture(scope="module")
def schema():
    return Schema(PROTO)


def frame(schema, health=99.5, event_type=None):
    msg = schema.StreamResponse()
    msg.actor.vitals.health.current = health
    msg.actor.vitals.health.max = 100
    msg.actor.state.locomotion = 1               # ON_FOOT
    msg.actor.state.uec_balance = 1234
    if event_type:
        msg.events.events.add(type=event_type)
    return msg


@pytest.fixture
def game(schema):
    """A fake game on a free port: streams two frames, knows one action,
    and refuses calls without the passphrase, as the game does."""
    def authed(fn):
        def wrapped(req, ctx):
            if ("authorization", "Bearer " + PASS) not in ctx.invocation_metadata():
                ctx.abort(grpc.StatusCode.UNAUTHENTICATED, "Missing or wrong telemetry passphrase.")
            return fn(req, ctx)
        return wrapped

    @authed
    def stream(req, ctx):
        yield frame(schema)
        yield frame(schema, 50.0, event_type=3)  # ACTOR_ENTER_SEAT
        time.sleep(0.2)

    @authed
    def trigger(req, ctx):
        if req.action_name == "actions_off":
            ctx.abort(grpc.StatusCode.PERMISSION_DENIED, "actions are off")
        resp = schema.TriggerResponse()
        resp.status = 1 if req.action_name == "toggle_flashlight" else 2    # OK / UNKNOWN_ACTION
        if req.HasField("hold_ms"):
            resp.message = f"held {req.hold_ms}"
        return resp

    @authed
    def list_actions(req, ctx):
        resp = schema.ListResponse()
        resp.actions.add(action_name="toggle_flashlight", category="player")
        resp.actions.add(action_name="v_invoke_ping", category="spaceship_radar", holdable=True)
        return resp

    S = schema
    handler = grpc.method_handlers_generic_handler("sc.game.telemetry.v1.GameTelemetryService", {
        "TelemetryStream": grpc.unary_stream_rpc_method_handler(
            stream, S.StreamRequest.FromString, S.StreamResponse.SerializeToString),
        "TriggerGameAction": grpc.unary_unary_rpc_method_handler(
            trigger, S.TriggerRequest.FromString, S.TriggerResponse.SerializeToString),
        "ListTriggerableActions": grpc.unary_unary_rpc_method_handler(
            list_actions, S.ListRequest.FromString, S.ListResponse.SerializeToString),
    })
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=4))
    server.add_generic_rpc_handlers((handler,))
    port = server.add_insecure_port("127.0.0.1:0")
    server.start()
    yield f"127.0.0.1:{port}"
    server.stop(None)


def wait_for(cond, timeout=5):
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.02)
    return False


def test_to_dict_uses_field_and_enum_names(schema):
    d = to_dict(frame(schema, event_type=6))
    assert d["actor"]["vitals"]["health"] == {"current": 99.5, "max": 100.0}
    assert d["actor"]["state"]["locomotion"] == "ACTOR_LOCOMOTION_STATE_ON_FOOT"
    assert d["actor"]["state"]["uec_balance"] == "1234"          # int64 comes as a string
    assert d["events"]["events"] == [{"type": "GAME_EVENT_TYPE_ACTOR_DOWNED"}]


def test_schema_has_the_dec_2026_fields(schema):
    msg = schema.StreamResponse()
    msg.header.sequence = 7
    msg.actor.state.location.hierarchy.add(id="NyxStar", display_name="Nyx")
    msg.actor.state.location.jurisdiction.display_name = "Ungoverned"
    msg.vehicle.state.quantum_travel.state = 4                 # TRAVELING
    msg.game.state = 3                                         # IN_GAME
    d = to_dict(msg)
    assert d["header"]["sequence"] == "7"
    assert d["actor"]["state"]["location"]["hierarchy"] == [{"id": "NyxStar", "display_name": "Nyx"}]
    assert d["vehicle"]["state"]["quantum_travel"]["state"] == "QUANTUM_TRAVEL_STATE_TRAVELING"
    assert d["game"]["state"] == "GAME_STATE_IN_GAME"


def test_contract_details_are_kept_until_they_change_or_it_is_untracked():
    def actor(contract=None):
        return {"actor": {"state": {"tracked_contract": contract} if contract else {}}}

    def title():
        return batcher.take()["actor"]["state"].get("tracked_contract", {}).get("details", {}).get("title")

    batcher = FrameBatcher()
    batcher.add(actor({"revision": 3, "details": {"title": "Haul"}}))
    batcher.add(actor({"revision": 3}))
    assert title() == "Haul"
    batcher.add(actor({"revision": 3}))         # also after a push
    assert title() == "Haul"
    batcher.add(actor({"revision": 4, "details": {"title": "Bounty"}}))
    assert title() == "Bounty"
    batcher.add(actor())
    batcher.add(actor({"revision": 5}))
    assert title() is None


def test_stream_delivers_frames_and_status(schema, game):
    frames, statuses = [], []
    client = GameClient(schema, frames.append, statuses.append, target=game, retry=0.2, passphrase=PASS)
    client.start()
    try:
        assert wait_for(lambda: len(frames) >= 2)
        assert statuses[0] == "connected"
        assert frames[1]["actor"]["vitals"]["health"]["current"] == 50.0
        assert frames[1]["events"]["events"][0]["type"] == "GAME_EVENT_TYPE_ACTOR_ENTER_SEAT"
    finally:
        client.stop()
    assert statuses[-1] == "disconnected"


def test_wrong_passphrase_is_reported_then_fixed(schema, game):
    frames, statuses = [], []
    client = GameClient(schema, frames.append, statuses.append, target=game, retry=0.1, passphrase="wrong")
    client.start()
    try:
        assert wait_for(lambda: statuses == ["unauthenticated"])
        assert frames == []
        assert client.trigger("toggle_flashlight")["status"] == "UNAUTHENTICATED"
        assert client.list_actions() == []
        client.set_passphrase(PASS)
        assert wait_for(lambda: frames and statuses[-1] == "connected")
    finally:
        client.stop()


@pytest.mark.parametrize("found, entered", [(PASS, "old"), ("old", PASS), ("", PASS)])
def test_found_passphrase_first_then_the_entered_one(schema, game, found, entered):
    frames = []
    client = GameClient(schema, frames.append, lambda s: None, target=game, retry=0.1,
                        passphrase=entered, find_passphrase=lambda: found)
    client.start()
    try:
        assert wait_for(lambda: frames)
        assert client.passphrase == PASS
    finally:
        client.stop()


def test_stream_reconnects_after_the_game_ends_it(schema, game):
    frames = []
    client = GameClient(schema, frames.append, lambda s: None, target=game, retry=0.1, passphrase=PASS)
    client.start()
    try:
        assert wait_for(lambda: len(frames) >= 4)      # 2 frames per stream: it came back
    finally:
        client.stop()


def test_no_game_means_not_connected(schema):
    statuses = []
    client = GameClient(schema, lambda f: None, statuses.append, target="127.0.0.1:1", retry=0.1)
    client.start()
    time.sleep(0.5)
    client.stop()
    assert statuses == []


def test_trigger_statuses(schema, game):
    client = GameClient(schema, None, None, target=game, passphrase=PASS)
    try:
        assert client.trigger("toggle_flashlight") == {"status": "OK", "message": ""}
        assert client.trigger("nope")["status"] == "UNKNOWN_ACTION"
        assert client.trigger("v_invoke_ping", 500)["message"] == "held 500"
        assert client.trigger("actions_off")["status"] == "ACTIONS_OFF"
    finally:
        client.stop()


def test_trigger_unreachable(schema):
    client = GameClient(schema, None, None, target="127.0.0.1:1")
    assert client.trigger("toggle_flashlight", timeout=0.5)["status"] == "UNREACHABLE"
    assert client.list_actions(timeout=0.5) == []
    client.stop()


def test_list_actions(schema, game):
    client = GameClient(schema, None, None, target=game, passphrase=PASS)
    try:
        actions = client.list_actions()
    finally:
        client.stop()
    assert actions == [{"action_name": "toggle_flashlight", "category": "player"},
                       {"action_name": "v_invoke_ping", "category": "spaceship_radar", "holdable": True}]


def test_batcher_keeps_newest_sections_and_all_events():
    b = FrameBatcher()
    assert b.take() is None
    b.add({"actor": {"x": 1}, "events": {"events": [{"type": "A"}]}})
    b.add({"actor": {"x": 2}, "vehicle": {"y": 1}})
    b.add({"events": {"events": [{"type": "B"}]}})
    assert b.take() == {"actor": {"x": 2}, "vehicle": {"y": 1}, "events": {"events": [{"type": "A"}, {"type": "B"}]}}
    assert b.take() is None
