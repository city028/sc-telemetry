"""Where Star Citizen is installed, whether telemetry is on in user.cfg, and
the telemetry passphrase from the game's own settings.

The game reads user.cfg only at startup, so enabling telemetry here takes effect
at the next game start. Triggering actions is a second setting, off by default.
"""
import re
import shutil
import string
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

CHANNELS = ("LIVE", "PTU", "EPTU", "TECH-PREVIEW", "HOTFIX")
PROFILE = Path("user/client/0/Profiles/default/attributes.xml")     # the game's saved settings
SETTINGS = ("server.game.telemetry.enabled", "server.game.telemetry.trigger.actions.enabled")
_SETTING = re.compile(r"^\s*(server\.game\.telemetry\.(?:trigger\.actions\.)?enabled)\b\s*=?\s*(\S*)", re.IGNORECASE)
_SUBPATHS = (r"Program Files\Roberts Space Industries\StarCitizen",
             r"Roberts Space Industries\StarCitizen",
             r"Games\Roberts Space Industries\StarCitizen",
             r"StarCitizen")


def is_channel(path):
    path = Path(path)
    return (path / "Bin64" / "StarCitizen.exe").exists() or (path / "Game.log").exists()


def is_root(path):
    """Is this the StarCitizen folder that holds LIVE, PTU, ...?"""
    return bool(path) and any(is_channel(Path(path) / ch) for ch in CHANNELS)


def candidates(drives=None):
    """Usual install folders on every drive letter."""
    drives = drives if drives is not None else [f"{d}:\\" for d in string.ascii_uppercase]
    for drive in drives:
        for sub in _SUBPATHS:
            yield Path(drive) / sub


def find_root(configured=None, drives=None):
    """The configured folder if it is a game folder, else the first usual one found."""
    if configured and is_root(configured):
        return Path(configured)
    for path in candidates(drives):
        try:
            if is_root(path):
                return path
        except OSError:                 # drive not ready (card reader, DVD)
            continue
    return None


def channels(root):
    return [ch for ch in CHANNELS if is_channel(Path(root) / ch)]


def _read(cfg):
    return cfg.read_text(encoding="utf-8", errors="surrogateescape") if cfg.exists() else ""


def telemetry_enabled(channel_dir):
    """True when user.cfg sets both SETTINGS to 1 or true; the last line of each counts."""
    values = {}
    for line in _read(Path(channel_dir) / "user.cfg").splitlines():
        m = _SETTING.match(line)
        if m:
            values[m.group(1).lower()] = m.group(2).lower()
    return all(values.get(s) in ("1", "true") for s in SETTINGS)


def enable_telemetry(channel_dir, now=None):
    """Turn telemetry and its actions on in this channel's user.cfg. Any existing user.cfg is
    copied to user.cfg.<timestamp>.bak first. Returns False if it was already on.
    Raises OSError if the file cannot be written."""
    cfg = Path(channel_dir) / "user.cfg"
    if telemetry_enabled(channel_dir):
        return False
    text = _read(cfg)
    if cfg.exists():
        stamp = (now or datetime.now()).strftime("%Y%m%d-%H%M%S")
        shutil.copy2(cfg, cfg.with_name(f"user.cfg.{stamp}.bak"))
    lines, found = text.splitlines(), set()
    for i, line in enumerate(lines):
        m = _SETTING.match(line)
        if m:
            found.add(m.group(1).lower())
            lines[i] = f"{m.group(1).lower()} = 1"
    lines += [f"{s} = 1" for s in SETTINGS if s not in found]
    cfg.write_text("\n".join(lines) + "\n", encoding="utf-8", errors="surrogateescape")
    return True


def status(root):
    """[{"channel": "LIVE", "enabled": bool}, ...] for each installed channel."""
    return [{"channel": ch, "enabled": telemetry_enabled(Path(root) / ch)} for ch in channels(root)]


def _last_run(channel_dir):
    """When Game.log was last written: the running game keeps writing to it."""
    try:
        return (channel_dir / "Game.log").stat().st_mtime
    except OSError:
        return 0


def passphrase(root):
    """The Game Telemetry Passphrase of the channel that ran last, or "". Each
    channel has its own; Game.log says when one is made but not what it is."""
    if not root:
        return ""
    channel = max((Path(root) / ch for ch in channels(root)), key=_last_run)
    try:
        attr = ET.parse(channel / PROFILE).find("Attr[@name='GameTelemetryPassphrase']")
    except (OSError, ET.ParseError):        # no profile yet, or the game is writing it
        return ""
    return attr.get("value", "") if attr is not None else ""
