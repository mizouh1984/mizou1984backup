# -*- coding: utf-8 -*-
from __future__ import print_function
import os
import io
import sys
import glob
import json

EXTENSIONS_ROOT = "/usr/lib/enigma2/python/Plugins/Extensions"
SKINS_ROOT = "/usr/share/enigma2"
SELECTION_STATE_PATH = "/etc/enigma2/mizou1984_selection.json"

SYSTEM_CORE_PLUGINS = (
    "MediaPlayer",
    "PicturePlayer",
    "GraphMultiEPG",
    "CutListEditor",
    "DVDPlayer",
    "PictureCenterFS",
    "SocketMMI",
    "WebInterface",
    "Hotplug",
    "SoftwareManager",
    "Satfinder",
    "DiseqcTester",
    "PositionerSetup",
    "TempFanControl",
    "Mizou1984Backup",
)

SYSTEM_NON_SKIN_DIRS = (
    "display",
    "countries",
    "menu",
    "rc_models",
    "spinner",
    "po",
    "icons",
    "keymaps",
    "defaults",
    "meta",
)

SYSTEM_CORE_SKINS = ("skin_default", "display")

SOFTCAM_BIN_PREFIXES = (
    "oscam",
    "ncam",
    "cccam",
    "wicardd",
    "doscam",
    "gbox",
)

SCAN_RULES = [
    {
        "id": "oscam_files",
        "name": "OSCam & SoftCam Keys",
        "category": "softcam",
        "paths": [
            "/etc/tuxbox/config/",
            "/var/tuxbox/config/",
            "/usr/keys/",
            "/var/keys/",
            "/etc/oscam/"
        ]
    },
    {
        "id": "ncam_cccam",
        "name": "SoftCam Complete (Binaries + Scripts + Configs)",
        "category": "softcam",
        "paths": [
            "/usr/bin/oscam*",
            "/usr/bin/ncam*",
            "/usr/bin/cccam*",
            "/usr/bin/wicardd*",
            "/usr/bin/doscam*",
            "/usr/bin/gbox*",
            "/etc/CCcam.cfg",
            "/etc/CCcam.prio",
            "/var/etc/CCcam.cfg",
            "/etc/init.d/softcam*",
            "/etc/init.d/cardserver*",
            "/usr/camscript/",
            "/usr/emu_scripts/",
            "/etc/emu/"
        ]
    },
    {
        "id": "xtreamity_cfg",
        "name": "Xtreamity Playlists & Settings",
        "category": "playlist",
        "paths": [
            "/etc/enigma2/xtreamity/playlists.txt",
            "/etc/enigma2/xtreamity/e2_playlists.txt",
            "/etc/enigma2/xtreamity/vod_history.json"
        ]
    },
    {
        "id": "estalker_portals",
        "name": "EStalker Portals & MACs",
        "category": "portal",
        "paths": [
            "/etc/enigma2/estalker/playlists.txt",
            "/etc/enigma2/e-stalker/portals.txt",
            "/etc/enigma2/estalker/"
        ]
    },
    {
        "id": "xklass_jedi",
        "name": "XKlass & JediMakerXtream",
        "category": "playlist",
        "paths": [
            "/etc/enigma2/xklass/playlists.txt",
            "/etc/enigma2/jediplaylists/playlists.txt",
            "/etc/enigma2/bouquetmakerxtream/playlists.txt"
        ]
    },
    {
        "id": "tuner_config",
        "name": "Tuner, Dish & Satellite Configs",
        "category": "tuner",
        "paths": [
            "/etc/enigma2/settings",
            "/etc/enigma2/unicable.xml",
            "/etc/enigma2/timers.xml",
            "/etc/enigma2/autotimer.xml",
            "/etc/tuxbox/satellites.xml",
            "/etc/tuxbox/terrestrial.xml",
            "/etc/tuxbox/cables.xml",
            "/etc/tuxbox/timezone.xml"
        ]
    },
    {
        "id": "network_wifi",
        "name": "Network, WiFi & Mounts",
        "category": "network",
        "paths": [
            "/etc/network/interfaces",
            "/etc/resolv.conf",
            "/etc/hostname",
            "/etc/hosts",
            "/etc/wpa_supplicant*.conf",
            "/etc/enigma2/automounts.xml",
            "/etc/fstab"
        ]
    },
    {
        "id": "passwords_auth",
        "name": "Root Passwords, SSH & Samba",
        "category": "password",
        "paths": [
            "/etc/shadow",
            "/etc/passwd",
            "/etc/group",
            "/etc/samba/smb.conf",
            "/etc/samba/smbpasswd",
            "/etc/dropbear/",
            "/etc/ssh/"
        ]
    },
    {
        "id": "api_keys",
        "name": "All Plugin API Keys & Configs",
        "category": "api_key",
        "paths": [
            "/etc/enigma2/*.key",
            "/etc/enigma2/*.api",
            "/etc/enigma2/*.json",
            "/etc/enigma2/*.cfg",
            "/etc/enigma2/*.txt",
            "/etc/enigma2/*.m3u*",
            "/etc/enigma2/AJPanel/",
            "/etc/enigma2/e2iplayer/",
            "/etc/enigma2/YouTube/",
            "/etc/enigma2/tmdb/"
        ]
    },
    {
        "id": "epg_safe",
        "name": "Safe EPG Database (epg.dat)",
        "category": "epg",
        "paths": [
            "/etc/enigma2/epg.dat",
            "/media/hdd/epg.dat",
            "/media/usb/epg.dat"
        ]
    },
    {
        "id": "bouquets_channels",
        "name": "Bouquets & Channel Lists",
        "category": "channels",
        "paths": [
            "/etc/enigma2/bouquets.tv",
            "/etc/enigma2/bouquets.radio",
            "/etc/enigma2/lamedb*",
            "/etc/enigma2/userbouquet.*"
        ]
    },
    {
        "id": "plugins_dynamic",
        "name": "Installed Extensions (PluginSelector)",
        "category": "plugin_ext",
        "paths": [
            "/usr/lib/enigma2/python/Plugins/Extensions/"
        ]
    },
    {
        "id": "skins_components",
        "name": "Enigma2 Skins, Renderers & Converters",
        "category": "skin",
        "paths": [
            "/usr/share/enigma2/",
            "/usr/lib/enigma2/python/Components/Renderer/",
            "/usr/lib/enigma2/python/Components/Converter/",
            "/etc/enigma2/skin_user*.xml"
        ]
    }
]

KNOWN_EXTRA_KEY_PATTERNS = [
    "/etc/enigma2/*",
    "/etc/enigma2/skin_user*.xml",
    "/etc/enigma2/skin_*.xml",
    "/etc/tuxbox/*.xml",
    "/etc/tuxbox/config/*",
    "/etc/tuxbox/config/*/*",
    "/var/tuxbox/config/*",
    "/var/tuxbox/config/*/*",
    "/usr/keys/*",
    "/usr/keys/*/*",
    "/var/keys/*",
    "/var/keys/*/*",
    "/etc/CCcam*",
    "/var/etc/CCcam*",
    "/etc/oscam*",
    "/etc/ncam*",
    "/etc/init.d/softcam*",
    "/etc/init.d/cardserver*",
    "/usr/camscript/*",
    "/usr/emu_scripts/*",
    "/etc/network/*",
    "/etc/network/*/*",
    "/etc/wpa_supplicant*.conf",
    "/etc/resolv.conf",
    "/etc/hostname",
    "/etc/hosts",
    "/etc/fstab",
    "/etc/shadow",
    "/etc/passwd",
    "/etc/group",
    "/etc/samba/*",
    "/etc/dropbear/*",
    "/etc/ssh/*",
]

FULL_SCAN_FOLDERS = [
    ("/etc/tuxbox/config", "SoftCam Configs (/etc/tuxbox/config)", "softcam"),
    ("/var/tuxbox/config", "SoftCam Configs (/var/tuxbox/config)", "softcam"),
    ("/usr/keys", "SoftCam Keys (/usr/keys)", "softcam"),
    ("/var/keys", "SoftCam Keys (/var/keys)", "softcam"),
    ("/etc/emu", "SoftCam Scripts (/etc/emu)", "softcam"),
    ("/usr/camscript", "SoftCam Scripts (/usr/camscript)", "softcam"),
    ("/usr/emu_scripts", "SoftCam Scripts (/usr/emu_scripts)", "softcam"),
    ("/etc/network", "Network & WiFi Config", "network"),
    ("/etc/samba", "Samba Passwords & Shares", "password"),
    ("/etc/dropbear", "SSH / Dropbear Keys", "password"),
    ("/etc/ssh", "SSH Keys & Config", "password"),
]

MAX_SCAN_FILE_BYTES = 25 * 1024 * 1024
SKIP_DIRS = (
    "__pycache__",
    ".git",
    "cache",
    ".cache",
    "caches",
    "images_cache",
    "picons_cache",
    "tmp",
    "temp",
    "locale",
    "locales",
    "po",
)
SKIP_FILENAMES = (
    "epg.dat",
    "settings.bak_mizou",
    "settings.mizou_tmp",
    "mizou1984_last.log",
)
SKIP_EXTENSIONS = (".tar.gz", ".zip", ".ipk", ".log", ".bak", ".pyc", ".pyo", ".mo", ".po")


_SKIP_DIRS_SET = frozenset(SKIP_DIRS)


def _is_skipped_dir(dirname):
    low = str(dirname or "").lower()
    return low in _SKIP_DIRS_SET or low.endswith("_cache") or low.endswith(".cache")


def format_size(num_bytes):
    """Formats byte size into human-readable MB or KB (e.g. '35.5 MB' or '640.0 KB')."""
    try:
        val = float(max(0, num_bytes))
    except Exception:
        val = 0.0
    if val >= 1024.0 * 1024.0:
        return "%.1f MB" % (val / (1024.0 * 1024.0))
    if val >= 1024.0:
        return "%.1f KB" % (val / 1024.0)
    return "%d B" % int(val)


def get_dir_size(dir_path):
    """Fast folder size calculator using os.scandir() (Py3) with os.walk() fallback (Py2)."""
    total = 0
    if not dir_path or not os.path.isdir(dir_path):
        return 0
    if hasattr(os, "scandir"):
        stack = [dir_path]
        while stack:
            cur = stack.pop()
            try:
                it = os.scandir(cur)
                try:
                    for entry in it:
                        name = entry.name
                        if entry.is_dir(follow_symlinks=False):
                            if not _is_skipped_dir(name):
                                stack.append(entry.path)
                        elif entry.is_file(follow_symlinks=False):
                            low = name.lower()
                            if name in SKIP_FILENAMES or low.endswith(SKIP_EXTENSIONS) or low.startswith("enigma2_crash"):
                                continue
                            try:
                                total += entry.stat(follow_symlinks=False).st_size
                            except Exception:
                                pass
                finally:
                    try:
                        it.close()
                    except Exception:
                        pass
            except Exception:
                pass
        return total
    try:
        for root, dirs, files in os.walk(dir_path, followlinks=False):
            dirs[:] = [d for d in dirs if not _is_skipped_dir(d)]
            for fname in files:
                low = fname.lower()
                if fname in SKIP_FILENAMES or low.endswith(SKIP_EXTENSIONS) or low.startswith("enigma2_crash"):
                    continue
                fpath = os.path.join(root, fname)
                try:
                    total += os.path.getsize(fpath)
                except Exception:
                    pass
    except Exception:
        pass
    return total


def get_dir_size_str(dir_path):
    """Returns formatted folder size string (e.g. '35.5 MB' or '840.0 KB')."""
    return format_size(get_dir_size(dir_path))


def _safe_read_text(path):
    try:
        with io.open(path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()
    except Exception:
        return ""


def load_backup_selection():
    if os.path.isfile(SELECTION_STATE_PATH):
        try:
            with io.open(SELECTION_STATE_PATH, "r", encoding="utf-8", errors="ignore") as f:
                data = json.loads(f.read())
            if isinstance(data, dict):
                return {
                    "plugins": data.get("plugins", {}),
                    "skins": data.get("skins", {}),
                    "include_skin_extras": data.get("include_skin_extras", True),
                }
        except Exception:
            pass
    return {"plugins": {}, "skins": {}, "include_skin_extras": True}


def save_backup_selection(plugins_map, skins_map, include_skin_extras=True):
    try:
        parent = os.path.dirname(SELECTION_STATE_PATH)
        if not os.path.isdir(parent):
            os.makedirs(parent)
        payload = {
            "plugins": dict(plugins_map or {}),
            "skins": dict(skins_map or {}),
            "include_skin_extras": bool(include_skin_extras),
        }
        with io.open(SELECTION_STATE_PATH, "w", encoding="utf-8") as f:
            f.write(json.dumps(payload, indent=2))
        return True
    except Exception:
        return False


def discover_installed_plugins(compute_sizes=True):
    """
    Dynamically scans /usr/lib/enigma2/python/Plugins/Extensions/ for installed plugins.
    Pass compute_sizes=False for fast scans when directory sizes aren't displayed.
    """
    saved = load_backup_selection().get("plugins", {})
    items = []
    if not os.path.isdir(EXTENSIONS_ROOT):
        return items
    for name in sorted(os.listdir(EXTENSIONS_ROOT), key=lambda s: s.lower()):
        if name.startswith(".") or _is_skipped_dir(name):
            continue
        full_path = os.path.join(EXTENSIONS_ROOT, name)
        if not os.path.isdir(full_path):
            continue
        is_system = name in SYSTEM_CORE_PLUGINS
        selected = bool(saved[name]) if name in saved else (not is_system)
        size_bytes = get_dir_size(full_path) if compute_sizes else 0
        items.append({
            "name": name,
            "path": full_path,
            "kind": "plugin",
            "is_system": is_system,
            "selected": selected,
            "size_bytes": size_bytes,
            "size_str": format_size(size_bytes) if compute_sizes else "",
        })
    return items


def discover_installed_skins(compute_sizes=True):
    """
    Dynamically scans /usr/share/enigma2/ for installed Enigma2 Skins.
    Pass compute_sizes=False for fast scans when directory sizes aren't displayed.
    """
    saved = load_backup_selection().get("skins", {})
    items = []
    if not os.path.isdir(SKINS_ROOT):
        return items
    for name in sorted(os.listdir(SKINS_ROOT), key=lambda s: s.lower()):
        if name.startswith(".") or name in SYSTEM_NON_SKIN_DIRS or _is_skipped_dir(name):
            continue
        full_path = os.path.join(SKINS_ROOT, name)
        if not os.path.isdir(full_path):
            continue
        has_skin_xml = (
            os.path.isfile(os.path.join(full_path, "skin.xml"))
            or os.path.isfile(os.path.join(full_path, "skin_default.xml"))
            or any(fn.endswith(".xml") for fn in os.listdir(full_path))
        )
        if not has_skin_xml:
            continue
        is_system = name in SYSTEM_CORE_SKINS
        selected = bool(saved[name]) if name in saved else (not is_system)
        size_bytes = get_dir_size(full_path) if compute_sizes else 0
        items.append({
            "name": name,
            "path": full_path,
            "kind": "skin",
            "is_system": is_system,
            "selected": selected,
            "size_bytes": size_bytes,
            "size_str": format_size(size_bytes) if compute_sizes else "",
        })
    return items


def detect_image_info():
    """Returns a concise receiver/image/Python3 descriptor for Archive Info Cards."""
    distro = "Enigma2"
    ver = ""
    box = ""
    for p in ("/etc/image-version", "/etc/issue"):
        if os.path.isfile(p):
            txt = _safe_read_text(p)
            for line in txt.splitlines():
                low = line.lower().strip()
                if low.startswith("distro="):
                    distro = line.split("=", 1)[1].strip()
                elif low.startswith("version="):
                    ver = line.split("=", 1)[1].strip()
                elif low.startswith("box_type=") or low.startswith("machine="):
                    box = line.split("=", 1)[1].strip()
            if distro == "Enigma2" and txt.strip():
                first = txt.strip().splitlines()[0].replace("\\n", "").replace("\\l", "").strip()
                if first:
                    distro = first[:24]
            break
    if not box and os.path.isfile("/etc/hostname"):
        box = _safe_read_text("/etc/hostname").strip()
    py_tag = "Py%d.%d" % (sys.version_info[0], sys.version_info[1])
    parts = [p for p in (distro, ver, box, py_tag) if p]
    return " · ".join(parts)


def count_channels():
    """Fast count of covered TV/Radio services from /etc/enigma2/lamedb or bouquets."""
    lamedb = "/etc/enigma2/lamedb"
    if os.path.isfile(lamedb):
        try:
            in_services = False
            cnt = 0
            with io.open(lamedb, "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    s = line.strip()
                    if s == "services":
                        in_services = True
                        continue
                    if in_services and s == "end":
                        break
                    if in_services and ":" in s and len(s) > 10 and s.count(":") >= 4:
                        cnt += 1
            if cnt > 0:
                return cnt
        except Exception:
            pass
    # Fallback: count unique #SERVICE entries across userbouquet files
    total = 0
    for bfile in glob.glob("/etc/enigma2/userbouquet.*"):
        try:
            with io.open(bfile, "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    if line.startswith("#SERVICE ") and ":64:" not in line:
                        total += 1
        except Exception:
            pass
    return total


def _should_skip_file(fpath):
    base = os.path.basename(fpath)
    low = base.lower()
    if base in SKIP_FILENAMES or low.startswith("enigma2_crash"):
        return True
    if low.endswith(SKIP_EXTENSIONS):
        return True
    try:
        if os.path.getsize(fpath) > MAX_SCAN_FILE_BYTES:
            return True
    except Exception:
        pass
    return False


def _collect_dir(dir_path):
    found = []
    for root, dirs, files in os.walk(dir_path, followlinks=True):
        dirs[:] = [d for d in dirs if not _is_skipped_dir(d)]
        for fname in files:
            full_path = os.path.join(root, fname)
            if os.path.isfile(full_path) and not _should_skip_file(full_path):
                found.append(full_path)
    return found


def _classify_path(path):
    low = path.lower()
    if low.endswith("epg.dat"):
        return "epg"
    if any(tok in low for tok in ("/etc/shadow", "/etc/passwd", "/etc/group", "smbpasswd", "smb.conf", "/dropbear/", "/etc/ssh/")):
        return "password"
    if any(tok in low for tok in ("/etc/network/", "wpa_supplicant", "resolv.conf", "/etc/hostname", "/etc/hosts", "automounts.xml", "/etc/fstab")):
        return "network"
    if any(tok in low for tok in ("/etc/enigma2/settings", "unicable.xml", "satellites.xml", "terrestrial.xml", "cables.xml", "timezone.xml", "timers.xml", "autotimer.xml")):
        return "tuner"
    if any(tok in low for tok in (
        "oscam", "ncam", "cccam", "softcam", "wicard", "doscam", "gbox",
        "gcam", "newcamd", "mg_cfg", "tuxbox/config", "/keys/",
        "camscript", "emu_scripts", "cardserver",
    )):
        return "softcam"
    if "/usr/share/enigma2/" in low or "/components/renderer/" in low or "/components/converter/" in low or "/usr/share/fonts/" in low or "skin_user" in low:
        return "skin"
    if "/plugins/extensions/" in low:
        return "plugin_ext"
    if any(tok in low for tok in ("estalker", "e-stalker", "portal")):
        return "portal"
    if any(tok in low for tok in ("xtream", "xklass", "jedi", "bouquetmaker", "playlist", ".m3u")):
        return "playlist"
    if any(tok in low for tok in (".key", ".api", "api", "token", "secret", "youtube", "tmdb", "omdb", "weather", "subs", "ajpanel", "e2iplayer")):
        return "api_key"
    if any(tok in low for tok in ("bouquet", "lamedb")):
        return "channels"
    return "plugin_config"


def _collect_softcam_complete():
    """
    Collects ALL 4 SoftCam components:
    1. Binaries (/usr/bin/ starting with oscam, ncam, cccam, wicardd, doscam, gbox)
    2. Configs (/etc/tuxbox/config/, /etc/CCcam.cfg, /usr/keys/)
    3. Start/Stop Scripts (/etc/init.d/softcam*, /etc/init.d/cardserver*, /usr/camscript/, /usr/emu_scripts/)
    """
    found = []
    # 1. Binaries in /usr/bin and /usr/bin/cam
    for bin_dir in ("/usr/bin", "/usr/bin/cam"):
        if os.path.isdir(bin_dir):
            try:
                for fname in sorted(os.listdir(bin_dir)):
                    low = fname.lower()
                    if any(low.startswith(pref) for pref in SOFTCAM_BIN_PREFIXES):
                        fpath = os.path.join(bin_dir, fname)
                        if os.path.isfile(fpath) and not _should_skip_file(fpath):
                            found.append((fpath, "SoftCam Binary (/usr/bin)"))
            except Exception:
                pass

    # 2. Configs & Keys
    for cfg_dir in ("/etc/tuxbox/config", "/var/tuxbox/config", "/usr/keys", "/var/keys", "/etc/oscam"):
        if os.path.isdir(cfg_dir):
            for fpath in _collect_dir(cfg_dir):
                found.append((fpath, "SoftCam Config & Keys"))
    for single_cfg in ("/etc/CCcam.cfg", "/etc/CCcam.prio", "/var/etc/CCcam.cfg"):
        if os.path.isfile(single_cfg):
            found.append((single_cfg, "CCcam Config"))

    # 3. Startup / Stop Scripts
    for pat in ("/etc/init.d/softcam*", "/etc/init.d/cardserver*"):
        for fpath in glob.glob(pat):
            if os.path.isfile(fpath):
                found.append((fpath, "SoftCam Startup Script (init.d)"))
    for script_dir in ("/usr/camscript", "/usr/emu_scripts", "/etc/emu"):
        if os.path.isdir(script_dir):
            for fpath in _collect_dir(script_dir):
                found.append((fpath, "SoftCam Script"))
    return found


def _scan_plugin_extension_keys():
    ext_root = EXTENSIONS_ROOT
    found = []
    if not os.path.isdir(ext_root):
        return found
    for root, dirs, files in os.walk(ext_root, followlinks=True):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", "locale", "images", "icons", "Mizou1984Backup")]
        for fname in files:
            low = fname.lower()
            if low.endswith((".py", ".pyc", ".pyo", ".so", ".png", ".jpg", ".jpeg", ".gif", ".mo", ".po", ".xml")):
                continue
            if (
                low.endswith((".key", ".api", ".m3u", ".m3u8"))
                or any(tok in low for tok in ("api", "token", "secret", "playlists.", "portals.", "account", "mac"))
            ):
                full_path = os.path.join(root, fname)
                if os.path.isfile(full_path):
                    try:
                        if os.path.getsize(full_path) < 1024 * 1024:
                            found.append(full_path)
                    except Exception:
                        pass
    return found


def scan_system(include_channels=True, include_plugins=True, include_skins=True, include_softcams=True, pre_plugins=None, pre_skins=None):
    """
    Python 3 compatible full Enigma2 receiver scanner (following symlinks):
    - Tuner & Satellite configs (/etc/enigma2/settings, unicable.xml, satellites.xml)
    - Network & WiFi credentials (/etc/network/*, wpa_supplicant, automounts.xml)
    - Root/Samba/SSH passwords (/etc/shadow, passwd, dropbear, samba)
    - Complete 4-part Softcams (binaries /usr/bin, configs, keys, init.d/camscript/emu_scripts)
    - Selected Plugins/Extensions via PluginSelectorScreen + Skins & Renderers/Converters/Fonts
    - ALL API keys, IPTV playlists, Stalker portals, plugin configs & bouquets
    (epg.dat is handled separately via Safe EPG Snapshot so it never corrupts)
    """
    discovered = []
    seen_paths = set()

    def _add_file(fpath, rule_name, category):
        if not include_channels and category == "channels":
            return
        if category == "epg" or os.path.basename(fpath) == "epg.dat":
            return
        if not os.path.isfile(fpath) or _should_skip_file(fpath):
            return
        real = os.path.realpath(fpath)
        if fpath in seen_paths or real in seen_paths:
            return
        seen_paths.add(fpath)
        seen_paths.add(real)
        try:
            sz = os.path.getsize(fpath)
        except Exception:
            sz = 0
        discovered.append({
            "rule": rule_name,
            "category": category,
            "path": fpath,
            "size": sz,
        })

    # Dynamic rules (skipping bulk Extensions/ and /usr/share/enigma2/ which use PluginSelector)
    for rule in SCAN_RULES:
        category = rule.get("category", "plugin_config")
        if not include_channels and category == "channels":
            continue
        if category in ("epg", "plugin_ext", "skin"):
            continue
        if not include_softcams and category == "softcam":
            continue
        rule_name = rule.get("name", "Custom")
        for pattern in rule.get("paths", []):
            matches = glob.glob(pattern) if ("*" in pattern or "?" in pattern) else [pattern]
            for path in matches:
                if os.path.isdir(path):
                    for fpath in _collect_dir(path):
                        _add_file(fpath, rule_name, category)
                elif os.path.isfile(path):
                    _add_file(path, rule_name, category)

    # Selected Plugins from Extensions/ (ONLY True selections from PluginSelectorScreen!)
    if include_plugins:
        plug_list = pre_plugins if pre_plugins is not None else discover_installed_plugins(compute_sizes=False)
        for plug in plug_list:
            if plug.get("selected"):
                for fpath in _collect_dir(plug["path"]):
                    _add_file(fpath, "Plugin: %s" % plug["name"], "plugin_ext")

    # Selected Skins + Renderers + Converters + Fonts + skin_user.xml
    if include_skins:
        skin_list = pre_skins if pre_skins is not None else discover_installed_skins(compute_sizes=False)
        for sk in skin_list:
            if sk.get("selected"):
                for fpath in _collect_dir(sk["path"]):
                    _add_file(fpath, "Skin: %s" % sk["name"], "skin")
        for comp_dir, cname in (
            ("/usr/lib/enigma2/python/Components/Renderer", "Skin Renderer"),
            ("/usr/lib/enigma2/python/Components/Converter", "Skin Converter"),
            ("/usr/share/fonts", "Skin Fonts"),
        ):
            if os.path.isdir(comp_dir):
                for fpath in _collect_dir(comp_dir):
                    _add_file(fpath, cname, "skin")
        for sk_pat in ("/etc/enigma2/skin_user*.xml", "/etc/enigma2/skin_*.xml"):
            for fpath in glob.glob(sk_pat):
                _add_file(fpath, "User Skin XML", "skin")

    # Complete 4-Part Softcams (Binaries + Configs + Scripts)
    if include_softcams:
        for fpath, rname in _collect_softcam_complete():
            _add_file(fpath, rname, "softcam")

    for folder, rname, rcat in FULL_SCAN_FOLDERS:
        if not include_softcams and rcat == "softcam":
            continue
        if os.path.isdir(folder):
            for fpath in _collect_dir(folder):
                _add_file(fpath, rname, rcat)

    if os.path.isdir("/etc/enigma2"):
        for fpath in _collect_dir("/etc/enigma2"):
            _add_file(fpath, "Enigma2 Config / Key", _classify_path(fpath))

    for pattern in KNOWN_EXTRA_KEY_PATTERNS:
        for path in glob.glob(pattern):
            if os.path.isdir(path):
                for fpath in _collect_dir(path):
                    _add_file(fpath, "Auto-Detected File", _classify_path(fpath))
            elif os.path.isfile(path):
                _add_file(path, "Auto-Detected File", _classify_path(fpath))

    for fpath in _scan_plugin_extension_keys():
        _add_file(fpath, "Plugin Extension API Key", _classify_path(fpath))

    discovered.sort(key=lambda item: (item["category"], item["path"]))
    return discovered


def summarize_scan(items):
    summary = {
        "total_files": len(items),
        "total_bytes": sum(i.get("size", 0) for i in items),
        "by_category": {},
    }
    for item in items:
        cat = item.get("category", "other")
        summary["by_category"][cat] = summary["by_category"].get(cat, 0) + 1
    return summary
