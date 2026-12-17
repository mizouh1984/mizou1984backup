# -*- coding: utf-8 -*-
from __future__ import print_function
import os
import io
import shutil

ENIGMA2_SETTINGS_PATH = "/etc/enigma2/settings"

PROTECTED_PREFIXES = (
    "config.Nims.",
    "config.network.",
    "config.av.",
    "config.timezone."
)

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
    with io.open(path, "r", encoding="utf-8", errors="ignore") as handle:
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
    lines = _read_lines(ENIGMA2_SETTINGS_PATH)
    api_lines = []

    with io.open(all_cfg_path, "w", encoding="utf-8") as out_all:
        for line in lines:
            out_all.write(line + "\n")
            key = line.split("=", 1)[0].strip()
            if is_api_or_credential_line(key):
                api_lines.append(line)

    with io.open(api_keys_cfg_path, "w", encoding="utf-8") as out_api:
        for line in api_lines:
            out_api.write(line + "\n")

    return {
        "total_settings": len(lines),
        "api_keys_count": len(api_lines),
    }


def export_smart_settings(output_cfg_path, protect_hardware=False):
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

    with io.open(output_cfg_path, "w", encoding="utf-8") as out:
        for line in kept:
            out.write(line + "\n")

    return {
        "exported_count": len(kept),
        "skipped_protected": skipped_protected,
    }


def merge_smart_settings(backup_cfg_path, protect_hardware=False):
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
    with io.open(tmp_path, "w", encoding="utf-8") as out:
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
