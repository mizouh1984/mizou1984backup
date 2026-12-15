# -*- coding: utf-8 -*-
from __future__ import print_function
import os
import shutil

ENIGMA2_SETTINGS_PATH = "/etc/enigma2/settings"

# Hardware/Network prefixes — skipped ONLY if user enables "Skip Tuner & Network"
PROTECTED_PREFIXES = (
    "config.Nims.",
    "config.network.",
    "config.av.",
    "config.timezone."
)

# Restored plugin prefixes
RESTORED_PLUGIN_PREFIXES = (
    "config.plugins.xtreamity.",
    "config.plugins.estalker.",
    "config.plugins.xklass.",
    "config.plugins.JediMakerXtream.",
    "config.plugins.AJPanel.",
    "config.plugins.mizou1984backup."
)

API_KEY_TOKENS = (
    "api",
    "key",
    "token",
    "secret",
    "password",
    "passwd",
    "portal",
    "playlist",
    "mac",
    "account",
    "username",
    "xtream",
    "stalker",
    "tmdb",
    "omdb",
    "youtube",
    "weather",
)


def _read_lines(path):
    if not os.path.isfile(path):
        return []
    with open(path, "r") as handle:
        return [line.rstrip("\r\n") for line in handle if "=" in line]


def is_protected_key(key):
    for prefix in PROTECTED_PREFIXES:
        if key.startswith(prefix):
            return True
    return False


def is_restorable_plugin_key(key):
    for prefix in RESTORED_PLUGIN_PREFIXES:
        if key.startswith(prefix):
            return True
    return key.startswith("config.plugins.") and not is_protected_key(key)


def is_api_or_credential_line(key):
    low = key.lower()
    return any(tok in low for tok in API_KEY_TOKENS)


def export_all_settings(all_cfg_path, api_keys_cfg_path):
    """
    Exports 100% of /etc/enigma2/settings (including config.Nims.* tuners,
    config.network.*, config.av.*, and all plugin API keys) plus a dedicated
    extract of API/credential keys.
    """
    lines = _read_lines(ENIGMA2_SETTINGS_PATH)
    api_lines = []

    with open(all_cfg_path, "w") as out_all:
        for line in lines:
            out_all.write(line + "\n")
            key = line.split("=", 1)[0].strip()
            if is_api_or_credential_line(key):
                api_lines.append(line)

    with open(api_keys_cfg_path, "w") as out_api:
        for line in api_lines:
            out_api.write(line + "\n")

    return {
        "total_settings": len(lines),
        "api_keys_count": len(api_lines),
    }


def export_smart_settings(output_cfg_path, protect_hardware=False):
    """
    Exports settings from /etc/enigma2/settings. When protect_hardware is False,
    exports ALL keys (Tuners, Network, AV, Plugins, API keys). When True,
    strips hardware-specific Tuner (Nims) and Network entries.
    """
    lines = _read_lines(ENIGMA2_SETTINGS_PATH)
    kept = []
    skipped_protected = 0

    for line in lines:
        key = line.split("=", 1)[0].strip()
        if protect_hardware and is_protected_key(key):
            skipped_protected += 1
            continue
        if not protect_hardware or is_restorable_plugin_key(key) or is_api_or_credential_line(key):
            kept.append(line)

    with open(output_cfg_path, "w") as out:
        for line in kept:
            out.write(line + "\n")

    return {
        "exported_count": len(kept),
        "skipped_protected": skipped_protected,
    }


def merge_smart_settings(backup_cfg_path, protect_hardware=False):
    """
    Merges backed-up settings into /etc/enigma2/settings.
    When protect_hardware=False (default), restores ALL settings including
    Tuner (config.Nims.*), Network (config.network.*), and ALL API keys.
    """
    if not os.path.isfile(backup_cfg_path):
        return {"merged_count": 0, "preserved_count": 0}

    current_lines = _read_lines(ENIGMA2_SETTINGS_PATH)
    backup_lines = _read_lines(backup_cfg_path)

    current_map = {}
    ordered_keys = []
    preserved_count = 0

    for line in current_lines:
        k, v = line.split("=", 1)
        k = k.strip()
        current_map[k] = v
        ordered_keys.append(k)
        if protect_hardware and is_protected_key(k):
            preserved_count += 1

    merged_count = 0
    for line in backup_lines:
        k, v = line.split("=", 1)
        k = k.strip()
        if protect_hardware and is_protected_key(k):
            continue
        if k not in current_map:
            ordered_keys.append(k)
        current_map[k] = v
        merged_count += 1

    tmp_path = ENIGMA2_SETTINGS_PATH + ".mizou_tmp"
    with open(tmp_path, "w") as out:
        for k in ordered_keys:
            out.write("%s=%s\n" % (k, current_map[k]))

    if os.path.isfile(ENIGMA2_SETTINGS_PATH):
        shutil.copy2(ENIGMA2_SETTINGS_PATH, ENIGMA2_SETTINGS_PATH + ".bak_mizou")
    shutil.move(tmp_path, ENIGMA2_SETTINGS_PATH)

    try:
        from Components.config import configfile
        configfile.load()
    except Exception:
        pass

    return {
        "merged_count": merged_count,
        "preserved_count": preserved_count,
    }
