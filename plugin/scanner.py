# -*- coding: utf-8 -*-
from __future__ import print_function
import os
import glob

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
        "name": "NCam, CCcam & SoftCam Scripts",
        "category": "softcam",
        "paths": [
            "/etc/CCcam.cfg",
            "/etc/CCcam.prio",
            "/var/etc/CCcam.cfg",
            "/etc/init.d/softcam*",
            "/etc/init.d/cardserver*",
            "/usr/camscript/",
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
        "id": "bouquets_channels",
        "name": "Bouquets & Channel Lists",
        "category": "channels",
        "paths": [
            "/etc/enigma2/bouquets.tv",
            "/etc/enigma2/bouquets.radio",
            "/etc/enigma2/lamedb*",
            "/etc/enigma2/userbouquet.*"
        ]
    }
]

KNOWN_EXTRA_KEY_PATTERNS = [
    "/etc/enigma2/*",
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
    ("/etc/tuxbox/config", "SoftCam / Keys / Servers", "softcam"),
    ("/var/tuxbox/config", "SoftCam / Keys / Servers", "softcam"),
    ("/usr/keys", "SoftCam / Keys / Servers", "softcam"),
    ("/var/keys", "SoftCam / Keys / Servers", "softcam"),
    ("/etc/emu", "SoftCam / Keys / Servers", "softcam"),
    ("/usr/camscript", "SoftCam / Keys / Servers", "softcam"),
    ("/etc/network", "Network & WiFi Config", "network"),
    ("/etc/samba", "Samba Passwords & Shares", "password"),
    ("/etc/dropbear", "SSH / Dropbear Keys", "password"),
    ("/etc/ssh", "SSH Keys & Config", "password"),
]

MAX_SCAN_FILE_BYTES = 5 * 1024 * 1024  # 5 MB guard against EPG/crashlogs
SKIP_FILENAMES = (
    "epg.dat",
    "settings.bak_mizou",
    "settings.mizou_tmp",
)
SKIP_EXTENSIONS = (".tar.gz", ".zip", ".ipk", ".log", ".bak", ".pyc", ".pyo")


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
    # followlinks=True is vital on Enigma2 where /usr/keys or /var/tuxbox/config are symlinks
    for root, _dirs, files in os.walk(dir_path, followlinks=True):
        for fname in files:
            full_path = os.path.join(root, fname)
            if os.path.isfile(full_path) and not _should_skip_file(full_path):
                found.append(full_path)
    return found


def _classify_path(path):
    low = path.lower()
    if any(tok in low for tok in ("/etc/shadow", "/etc/passwd", "/etc/group", "smbpasswd", "smb.conf", "/dropbear/", "/etc/ssh/")):
        return "password"
    if any(tok in low for tok in ("/etc/network/", "wpa_supplicant", "resolv.conf", "/etc/hostname", "/etc/hosts", "automounts.xml", "/etc/fstab")):
        return "network"
    if any(tok in low for tok in ("/etc/enigma2/settings", "unicable.xml", "satellites.xml", "terrestrial.xml", "cables.xml", "timezone.xml", "timers.xml", "autotimer.xml")):
        return "tuner"
    if any(tok in low for tok in ("oscam", "ncam", "cccam", "softcam", "wicard", "gcam", "newcamd", "mg_cfg", "tuxbox/config", "/keys/", "camscript", "cardserver")):
        return "softcam"
    if any(tok in low for tok in ("estalker", "e-stalker", "portal")):
        return "portal"
    if any(tok in low for tok in ("xtream", "xklass", "jedi", "bouquetmaker", "playlist", ".m3u")):
        return "playlist"
    if any(tok in low for tok in (".key", ".api", "api", "token", "secret", "youtube", "tmdb", "omdb", "weather", "subs", "ajpanel", "e2iplayer")):
        return "api_key"
    if any(tok in low for tok in ("bouquet", "lamedb")):
        return "channels"
    return "plugin_config"


def _scan_plugin_extension_keys():
    """Finds user API key / playlist / portal files stored inside Plugin Extensions folders."""
    ext_root = "/usr/lib/enigma2/python/Plugins/Extensions"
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


def scan_system(include_channels=True):
    """
    Full Enigma2 receiver scanner (following symlinks):
    - Tuner & Satellite configs (/etc/enigma2/settings, unicable.xml, satellites.xml)
    - Network & WiFi credentials (/etc/network/*, wpa_supplicant, automounts.xml)
    - Root/Samba/SSH passwords (/etc/shadow, passwd, dropbear, samba)
    - Softcams, Servers & Keys (oscam.server, ncam.server, CCcam.cfg, SoftCam.Key)
    - ALL API keys, IPTV playlists (Xtreamity, XKlass, Jedi), Stalker portals (EStalker)
    - Plugin configs & Channel bouquets
    """
    discovered = []
    seen_paths = set()

    def _add_file(fpath, rule_name, category):
        if not include_channels and category == "channels":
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

    for rule in SCAN_RULES:
        category = rule.get("category", "plugin_config")
        if not include_channels and category == "channels":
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

    # Deep recursive sweep of softcam, network, samba, and ssh directories
    for folder, rname, rcat in FULL_SCAN_FOLDERS:
        if os.path.isdir(folder):
            for fpath in _collect_dir(folder):
                _add_file(fpath, rname, rcat)

    # Full sweep of /etc/enigma2 (all plugin folders, API keys, settings, bouquets)
    if os.path.isdir("/etc/enigma2"):
        for fpath in _collect_dir("/etc/enigma2"):
            _add_file(fpath, "Enigma2 Config / Key", _classify_path(fpath))

    # Secondary sweep for extra key/tuner/network/password patterns
    for pattern in KNOWN_EXTRA_KEY_PATTERNS:
        for path in glob.glob(pattern):
            if os.path.isdir(path):
                for fpath in _collect_dir(path):
                    _add_file(fpath, "Auto-Detected File", _classify_path(fpath))
            elif os.path.isfile(path):
                _add_file(path, "Auto-Detected File", _classify_path(path))

    # Scan inside Extensions plugin folders for API key/token files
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
