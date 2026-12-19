import os
from datetime import datetime

from app import gamecfg


BOTH = "server.game.telemetry.enabled = 1\nserver.game.telemetry.trigger.actions.enabled = 1\n"


def make_game(base, *chans):
    root = base / "StarCitizen"
    for ch in chans:
        (root / ch / "Bin64").mkdir(parents=True)
        (root / ch / "Bin64" / "StarCitizen.exe").write_bytes(b"")
    return root


def test_find_root_configured_and_usual_places(tmp_path):
    root = make_game(tmp_path, "LIVE", "PTU")
    assert gamecfg.find_root(str(root), drives=[]) == root
    assert gamecfg.find_root(None, drives=[str(tmp_path)]) == root
    assert gamecfg.find_root(str(tmp_path / "nope"), drives=[]) is None


def test_channels_in_fixed_order(tmp_path):
    root = make_game(tmp_path, "PTU", "LIVE")
    assert gamecfg.channels(root) == ["LIVE", "PTU"]


def test_enabled_reads_the_last_setting(tmp_path):
    ch = make_game(tmp_path, "PTU") / "PTU"
    assert not gamecfg.telemetry_enabled(ch)
    (ch / "user.cfg").write_text("r_DisplayInfo = 2\n" + BOTH)
    assert gamecfg.telemetry_enabled(ch)
    (ch / "user.cfg").write_text(BOTH + "server.game.telemetry.enabled=0\n")
    assert not gamecfg.telemetry_enabled(ch)
    (ch / "user.cfg").write_text(BOTH.upper().replace("= 1", "true"))
    assert gamecfg.telemetry_enabled(ch)
    (ch / "user.cfg").write_text("server.game.telemetry.enabled = 1\n")        # actions still off
    assert not gamecfg.telemetry_enabled(ch)


def test_enable_creates_user_cfg(tmp_path):
    ch = make_game(tmp_path, "LIVE") / "LIVE"
    assert gamecfg.enable_telemetry(ch)
    assert (ch / "user.cfg").read_text() == BOTH
    assert not list(ch.glob("*.bak"))


def test_enable_appends_keeps_other_lines_and_backs_up(tmp_path):
    ch = make_game(tmp_path, "LIVE") / "LIVE"
    (ch / "user.cfg").write_text("r_DisplayInfo = 2")
    assert gamecfg.enable_telemetry(ch, now=datetime(2026, 11, 22, 12, 0, 0))
    assert (ch / "user.cfg").read_text() == "r_DisplayInfo = 2\n" + BOTH
    assert (ch / "user.cfg.20261122-120000.bak").read_text() == "r_DisplayInfo = 2"


def test_enable_replaces_an_off_setting_and_is_idempotent(tmp_path):
    ch = make_game(tmp_path, "PTU") / "PTU"
    (ch / "user.cfg").write_text("a = 1\nserver.game.telemetry.enabled = 0\nb = 2\n")
    assert gamecfg.enable_telemetry(ch)
    assert (ch / "user.cfg").read_text() == "a = 1\nserver.game.telemetry.enabled = 1\nb = 2\nserver.game.telemetry.trigger.actions.enabled = 1\n"
    assert not gamecfg.enable_telemetry(ch)
    assert (ch / "user.cfg").read_text().count("telemetry") == 2


def test_status(tmp_path):
    root = make_game(tmp_path, "LIVE", "PTU")
    gamecfg.enable_telemetry(root / "PTU")
    assert gamecfg.status(root) == [{"channel": "LIVE", "enabled": False}, {"channel": "PTU", "enabled": True}]


def test_passphrase_comes_from_the_channel_that_ran_last(tmp_path):
    root = make_game(tmp_path, "LIVE", "PTU")
    assert gamecfg.passphrase(None) == gamecfg.passphrase(root) == ""
    for ch, when in (("LIVE", 2000), ("PTU", 1000)):
        profile = root / ch / gamecfg.PROFILE
        profile.parent.mkdir(parents=True)
        profile.write_text(f'<Attributes>\n <Attr name="GameTelemetryPassphrase" value="{ch}-a-b"/>\n</Attributes>')
        (root / ch / "Game.log").write_text("")
        os.utime(root / ch / "Game.log", (when, when))
    assert gamecfg.passphrase(root) == "LIVE-a-b"
    os.utime(root / "PTU" / "Game.log", (3000, 3000))
    assert gamecfg.passphrase(root) == "PTU-a-b"
    (root / "PTU" / gamecfg.PROFILE).write_text("<Attributes>")      # half written
    assert gamecfg.passphrase(root) == ""
