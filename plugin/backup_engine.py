# -*- coding: utf-8 -*-
from __future__ import print_function
import os
import json
import time
import shutil
import tarfile
import subprocess

try:
    from urllib.request import urlopen
except ImportError:
    from urllib2 import urlopen

from . import PLUGIN_VERSION, DEFAULT_BACKUP_DIR
from .scanner import scan_system, summarize_scan
from .settings_handler import (
    export_all_settings,
    export_smart_settings,
    merge_smart_settings,
)

STORAGE_CANDIDATES = [
    DEFAULT_BACKUP_DIR,
    "/media/hdd/mizou1984_backup",
    "/media/usb/mizou1984_backup",
    "/media/mmc/mizou1984_backup",
    "/home/root/mizou1984_backup",
]


def resolve_backup_dir(preferred_dir=None):
    candidates = [preferred_dir] + STORAGE_CANDIDATES if preferred_dir else STORAGE_CANDIDATES
    for path in candidates:
        if not path:
            continue
        parent = os.path.dirname(path.rstrip("/"))
        if os.path.ismount(parent) or os.path.isdir(parent):
            try:
                if not os.path.isdir(path):
                    os.makedirs(path)
                return path
            except Exception:
                continue
    fallback = "/home/root/mizou1984_backup"
    if not os.path.isdir(fallback):
        os.makedirs(fallback)
    return fallback


def get_free_space_mb(path):
    try:
        st = os.statvfs(path)
        return int((st.f_bavail * st.f_frsize) / (1024 * 1024))
    except Exception:
        return 0


def _capture_installed_plugins(output_path):
    try:
        out = subprocess.check_output(["opkg", "list-installed"])
        if isinstance(out, bytes):
            out = out.decode("utf-8", "ignore")
        lines = [
            ln.split(" - ")[0].strip()
            for ln in out.splitlines()
            if "enigma2-plugin-" in ln
        ]
        with open(output_path, "w") as f:
            f.write("\n".join(lines) + "\n")
        return len(lines)
    except Exception:
        return 0


def smart_save(backup_dir=None, include_channels=True, protect_hardware=False):
    """
    1-Click Full Smart Save:
    Scans Tuner configs, Network/WiFi, Root/Samba/SSH passwords, ALL API keys,
    playlists, portals, oscam.server/SoftCam.Key, bouquets, and exports both
    full /etc/enigma2/settings and plugin-filtered settings.
    """
    start_ts = time.time()
    target_dir = resolve_backup_dir(backup_dir)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    archive_name = "mizou1984_smart_%s.tar.gz" % stamp
    archive_path = os.path.join(target_dir, archive_name)
    latest_link = os.path.join(target_dir, "latest_smart_backup.tar.gz")

    stage_dir = os.path.join(target_dir, ".tmp_stage_%s" % stamp)
    os.makedirs(stage_dir)

    try:
        discovered = scan_system(include_channels=include_channels)
        summary = summarize_scan(discovered)

        settings_all_cfg = os.path.join(stage_dir, "settings_all.cfg")
        api_keys_cfg = os.path.join(stage_dir, "api_keys_from_settings.cfg")
        all_stats = export_all_settings(settings_all_cfg, api_keys_cfg)

        settings_cfg = os.path.join(stage_dir, "settings_plugins_only.cfg")
        settings_stats = export_smart_settings(settings_cfg, protect_hardware=True)

        plugins_list = os.path.join(stage_dir, "installed_plugins.txt")
        plugin_count = _capture_installed_plugins(plugins_list)

        manifest = {
            "plugin": "mizou1984backup",
            "version": PLUGIN_VERSION,
            "created_at": stamp,
            "summary": summary,
            "settings_stats": settings_stats,
            "all_settings_stats": all_stats,
            "installed_plugins_count": plugin_count,
            "items": discovered,
        }
        manifest_path = os.path.join(stage_dir, "manifest.json")
        with open(manifest_path, "w") as mf:
            json.dump(manifest, mf, indent=2)

        # dereference=True guarantees symlinked softcam/key/network files are archived as real files
        with tarfile.open(archive_path, "w:gz", dereference=True) as tar:
            tar.add(manifest_path, arcname="meta/manifest.json")
            tar.add(settings_all_cfg, arcname="meta/settings_all.cfg")
            tar.add(settings_cfg, arcname="meta/settings_plugins_only.cfg")
            tar.add(api_keys_cfg, arcname="meta/api_keys_from_settings.cfg")
            if os.path.isfile(plugins_list):
                tar.add(plugins_list, arcname="meta/installed_plugins.txt")

            for item in discovered:
                fpath = item["path"]
                if os.path.isfile(fpath):
                    arcname = "fs/" + fpath.lstrip("/")
                    tar.add(fpath, arcname=arcname)

        shutil.copy2(archive_path, latest_link)
        elapsed = round(time.time() - start_ts, 2)
        return {
            "ok": True,
            "archive_path": archive_path,
            "latest_path": latest_link,
            "files_count": len(discovered),
            "settings_exported": all_stats["total_settings"],
            "api_keys_exported": all_stats["api_keys_count"],
            "settings_protected": settings_stats["skipped_protected"] if protect_hardware else 0,
            "elapsed_sec": elapsed,
        }
    finally:
        shutil.rmtree(stage_dir, ignore_errors=True)


def list_backups(backup_dir=None):
    target_dir = resolve_backup_dir(backup_dir)
    archives = []
    for fname in sorted(os.listdir(target_dir), reverse=True):
        if fname.startswith("mizou1984_smart_") and fname.endswith(".tar.gz"):
            fpath = os.path.join(target_dir, fname)
            archives.append({
                "name": fname,
                "path": fpath,
                "size_kb": max(1, os.path.getsize(fpath) // 1024),
            })
    return archives


def inspect_archive(archive_path):
    """Reads manifest.json inside a backup archive without modifying the system."""
    if not os.path.isfile(archive_path):
        return None
    try:
        with tarfile.open(archive_path, "r:gz") as tar:
            member = tar.getmember("meta/manifest.json")
            raw = tar.extractfile(member).read()
            if isinstance(raw, bytes):
                raw = raw.decode("utf-8", "ignore")
            return json.loads(raw)
    except Exception:
        return None


def instant_restore(archive_path=None, backup_dir=None, selected_paths=None, protect_hardware=False):
    """
    2-Second Instant Restore:
    Restores Tuner configs, Network/WiFi, Passwords, ALL API keys, playlists,
    portals, oscam.server, SoftCam.Key, bouquets, and merges /etc/enigma2/settings.
    """
    start_ts = time.time()
    target_dir = resolve_backup_dir(backup_dir)

    if not archive_path:
        latest = os.path.join(target_dir, "latest_smart_backup.tar.gz")
        if os.path.isfile(latest):
            archive_path = latest
        else:
            all_bks = list_backups(target_dir)
            if not all_bks:
                return {"ok": False, "error": "No backup archive found in %s" % target_dir}
            archive_path = all_bks[0]["path"]

    if not os.path.isfile(archive_path):
        return {"ok": False, "error": "Archive not found: %s" % archive_path}

    tmp_extract = os.path.join(target_dir, ".tmp_restore")
    if os.path.isdir(tmp_extract):
        shutil.rmtree(tmp_extract, ignore_errors=True)
    os.makedirs(tmp_extract)

    allowed_set = set(selected_paths) if selected_paths is not None else None
    restored_files = 0
    network_touched = False
    try:
        with tarfile.open(archive_path, "r:gz") as tar:
            for member in tar.getmembers():
                norm = os.path.normpath(member.name)
                if norm.startswith("..") or os.path.isabs(norm):
                    continue
                tar.extract(member, tmp_extract)

        fs_root = os.path.join(tmp_extract, "fs")
        if os.path.isdir(fs_root):
            for root, _dirs, files in os.walk(fs_root):
                for fname in files:
                    src = os.path.join(root, fname)
                    rel = os.path.relpath(src, fs_root)
                    dest = "/" + rel.replace("\\", "/")
                    if allowed_set is not None and dest not in allowed_set:
                        continue
                    # Merge /etc/enigma2/settings carefully below instead of blind overwrite when protecting hardware
                    if dest == "/etc/enigma2/settings" and protect_hardware:
                        continue
                    dest_dir = os.path.dirname(dest)
                    if not os.path.isdir(dest_dir):
                        os.makedirs(dest_dir)
                    shutil.copy2(src, dest)
                    if "/etc/network/" in dest or "wpa_supplicant" in dest:
                        network_touched = True
                    if "/init.d/" in dest or "/camscript/" in dest or dest.endswith(".sh"):
                        try:
                            os.chmod(dest, 0o755)
                        except Exception:
                            pass
                    elif dest in ("/etc/shadow", "/etc/samba/smbpasswd") or "/dropbear/" in dest or "/etc/ssh/" in dest:
                        try:
                            os.chmod(dest, 0o600)
                        except Exception:
                            pass
                    restored_files += 1

        all_cfg_path = os.path.join(tmp_extract, "meta", "settings_all.cfg")
        plugin_cfg_path = os.path.join(tmp_extract, "meta", "settings_plugins_only.cfg")
        cfg_to_merge = all_cfg_path if (not protect_hardware and os.path.isfile(all_cfg_path)) else plugin_cfg_path
        merge_stats = merge_smart_settings(cfg_to_merge, protect_hardware=protect_hardware)

        try:
            urlopen("http://127.0.0.1/web/servicelistreload?mode=0", timeout=2).read()
        except Exception:
            pass

        # Restart softcam silently so oscam.server / SoftCam.Key apply immediately
        try:
            if os.path.isfile("/etc/init.d/softcam"):
                subprocess.Popen(["/etc/init.d/softcam", "restart"])
        except Exception:
            pass

        # Reload networking if interfaces or wpa_supplicant were restored
        if network_touched and not protect_hardware:
            try:
                if os.path.isfile("/etc/init.d/networking"):
                    subprocess.Popen(["/etc/init.d/networking", "reload"])
            except Exception:
                pass

        elapsed = round(time.time() - start_ts, 2)
        return {
            "ok": True,
            "archive_path": archive_path,
            "restored_files": restored_files,
            "merged_settings": merge_stats["merged_count"],
            "preserved_settings": merge_stats["preserved_count"],
            "elapsed_sec": elapsed,
        }
    finally:
        shutil.rmtree(tmp_extract, ignore_errors=True)
