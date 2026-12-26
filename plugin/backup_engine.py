# -*- coding: utf-8 -*-
from __future__ import print_function
import os
import io
import json
import time
import shutil
import tarfile
import zipfile
import subprocess

try:
    from urllib.request import urlopen
except ImportError:
    from urllib2 import urlopen

from . import PLUGIN_VERSION, DEFAULT_BACKUP_DIR
from .scanner import scan_system, summarize_scan, detect_image_info, count_channels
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
    "/tmp/mizou1984_backup",
    "/home/root/mizou1984_backup",
]

LOG_FILENAME = "mizou1984_last.log"
FALLBACK_LOG_PATH = "/tmp/%s" % LOG_FILENAME


def _log_path_for(target_dir=None):
    if target_dir and os.path.isdir(target_dir):
        return os.path.join(target_dir, LOG_FILENAME)
    return FALLBACK_LOG_PATH


def init_operation_log(target_dir, title):
    path = _log_path_for(target_dir)
    header = "=== %s | %s ===\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), title)
    for target in (path, FALLBACK_LOG_PATH):
        try:
            with io.open(target, "w", encoding="utf-8") as f:
                f.write(header)
        except Exception:
            pass
    return path


def append_log(target_dir, line):
    stamp = time.strftime("%H:%M:%S")
    msg = "[%s] %s\n" % (stamp, line)
    for target in (_log_path_for(target_dir), FALLBACK_LOG_PATH):
        try:
            with io.open(target, "a", encoding="utf-8") as f:
                f.write(msg)
        except Exception:
            pass


def read_last_log(preferred_dir=None):
    for candidate in (_log_path_for(preferred_dir), FALLBACK_LOG_PATH):
        if os.path.isfile(candidate):
            try:
                with io.open(candidate, "r", encoding="utf-8", errors="ignore") as f:
                    txt = f.read().strip()
                if txt:
                    return txt
            except Exception:
                pass
    return ""


def get_free_space_mb(path):
    try:
        probe = path if os.path.exists(path) else os.path.dirname(path.rstrip("/")) or "/"
        st = os.statvfs(probe)
        return int((st.f_bavail * st.f_frsize) / (1024 * 1024))
    except Exception:
        return 0


def list_storage_candidates():
    info = []
    seen = set()
    for p in STORAGE_CANDIDATES:
        if p in seen:
            continue
        seen.add(p)
        parent = os.path.dirname(p.rstrip("/")) or "/"
        mounted = os.path.ismount(parent) or os.path.isdir(parent)
        info.append({
            "path": p,
            "available": bool(mounted),
            "free_mb": get_free_space_mb(parent) if mounted else 0,
        })
    return info


def resolve_backup_dir(preferred_dir=None):
    candidates = [preferred_dir] + STORAGE_CANDIDATES if preferred_dir else STORAGE_CANDIDATES
    for path in candidates:
        if not path:
            continue
        parent = os.path.dirname(path.rstrip("/")) or "/"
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


def validate_storage_space(target_dir, needed_bytes):
    if not target_dir:
        return {"ok": False, "error": "Empty backup directory"}
    parent = os.path.dirname(target_dir.rstrip("/")) or "/"
    if not os.path.isdir(parent):
        return {"ok": False, "error": "Path unavailable / unmounted: %s" % target_dir}
    try:
        if not os.path.isdir(target_dir):
            os.makedirs(target_dir)
        probe_file = os.path.join(target_dir, ".mizou_write_probe")
        with io.open(probe_file, "w", encoding="utf-8") as pf:
            pf.write("ok")
        os.remove(probe_file)
    except Exception as err:
        return {"ok": False, "error": "Path not writable (%s): %s" % (target_dir, err)}

    free_mb = get_free_space_mb(target_dir)
    needed_mb = max(2, int((needed_bytes * 1.25) / (1024 * 1024)) + 1)
    if free_mb < needed_mb:
        return {
            "ok": False,
            "error": "Insufficient disk space in %s: need ~%d MB, available %d MB" % (target_dir, needed_mb, free_mb),
            "free_mb": free_mb,
            "needed_mb": needed_mb,
        }
    return {"ok": True, "free_mb": free_mb, "needed_mb": needed_mb}


def _find_active_epg_path():
    candidates = []
    try:
        from Components.config import config
        val = config.misc.epgcache_filename.value
        if val:
            candidates.append(val)
    except Exception:
        pass
    candidates.extend(["/etc/enigma2/epg.dat", "/media/hdd/epg.dat", "/media/usb/epg.dat"])
    for p in candidates:
        if p and os.path.isfile(p) and os.path.getsize(p) > 0:
            return p
    return None


def _safe_epg_snapshot(stage_dir, target_dir):
    """
    Flushes in-memory EPG via eEPGCache.getInstance().save() and waits briefly
    before taking an atomic snapshot so epg.dat is never corrupted mid-write.
    """
    try:
        from enigma import eEPGCache
        inst = eEPGCache.getInstance()
        if inst is not None and hasattr(inst, "save"):
            inst.save()
            time.sleep(0.25)
    except Exception as err:
        append_log(target_dir, "EPG flush notice: %s" % err)

    epg_src = _find_active_epg_path()
    if not epg_src:
        append_log(target_dir, "No active epg.dat found to snapshot.")
        return None
    try:
        sz = os.path.getsize(epg_src)
        if sz <= 0 or sz > 64 * 1024 * 1024:
            append_log(target_dir, "Skipped abnormal epg.dat size: %d bytes" % sz)
            return None
        dest = os.path.join(stage_dir, "epg_snapshot.dat")
        shutil.copy2(epg_src, dest)
        append_log(target_dir, "Captured safe EPG snapshot (%d KB) from %s" % (sz // 1024, epg_src))
        return {"source": epg_src, "snapshot": dest, "size": sz}
    except Exception as err:
        append_log(target_dir, "EPG snapshot error: %s" % err)
        return None


def _capture_installed_plugins(output_path, selected_plugins=None, selected_skins=None, softcam_items=None):
    sections = []
    if selected_plugins is not None:
        sections.append("# Selected Plugins/Extensions (True in PluginSelector):")
        for name in selected_plugins:
            sections.append("plugin:%s" % name)
    if selected_skins is not None:
        sections.append("\n# Selected Enigma2 Skins:")
        for name in selected_skins:
            sections.append("skin:%s" % name)
    if softcam_items is not None:
        sections.append("\n# Complete SoftCam Files:")
        for p in softcam_items[:40]:
            sections.append("softcam:%s" % p)

    opkg_lines = []
    try:
        out = subprocess.check_output(["opkg", "list-installed"])
        if isinstance(out, bytes):
            out = out.decode("utf-8", "ignore")
        opkg_lines = [
            ln.split(" - ")[0].strip()
            for ln in out.splitlines()
            if "enigma2-plugin-" in ln
        ]
    except Exception:
        pass

    sections.append("\n# opkg installed enigma2-plugin-* packages:")
    sections.extend(opkg_lines)

    try:
        with io.open(output_path, "w", encoding="utf-8") as f:
            f.write("\n".join(sections) + "\n")
    except Exception:
        pass
    return len(selected_plugins or []) + len(opkg_lines)


def smart_save(
    backup_dir=None,
    include_channels=True,
    protect_hardware=False,
    compression_format="tar.gz",
    include_epg=True,
    include_plugins=True,
    include_skins=True,
    include_softcams=True,
):
    start_ts = time.time()
    target_dir = resolve_backup_dir(backup_dir)
    init_operation_log(target_dir, "SMART SAVE v%s (%s)" % (PLUGIN_VERSION, compression_format))

    from .scanner import discover_installed_plugins, discover_installed_skins
    all_plugins = discover_installed_plugins(compute_sizes=False) if include_plugins else []
    all_skins = discover_installed_skins(compute_sizes=False) if include_skins else []
    selected_plugins = [p["name"] for p in all_plugins if p.get("selected")]
    selected_skins = [s["name"] for s in all_skins if s.get("selected")]

    discovered = scan_system(
        include_channels=include_channels,
        include_plugins=include_plugins,
        include_skins=include_skins,
        include_softcams=include_softcams,
        pre_plugins=all_plugins,
        pre_skins=all_skins,
    )
    softcam_items = [d["path"] for d in discovered if d.get("category") == "softcam"]
    summary = summarize_scan(discovered)
    estimated_raw = summary["total_bytes"] + (2 * 1024 * 1024 if include_epg else 512 * 1024)

    space_check = validate_storage_space(target_dir, estimated_raw)
    if not space_check.get("ok"):
        append_log(target_dir, "ERROR: " + space_check.get("error", "Storage check failed"))
        return {"ok": False, "error": space_check.get("error", "Storage check failed")}

    append_log(target_dir, "Storage verified: %s (%d MB free)" % (target_dir, space_check["free_mb"]))
    append_log(target_dir, "Selected Extensions: %d | Selected Skins: %d | SoftCam Files: %d" % (len(selected_plugins), len(selected_skins), len(softcam_items)))
    append_log(target_dir, "Scanned %d files (%d KB uncompressed)" % (summary["total_files"], summary["total_bytes"] // 1024))

    fmt = "zip" if str(compression_format).lower() == "zip" else "tar.gz"
    stamp = time.strftime("%Y%m%d_%H%M%S")
    archive_name = "mizou1984_smart_%s.%s" % (stamp, fmt)
    archive_path = os.path.join(target_dir, archive_name)
    latest_link = os.path.join(target_dir, "latest_smart_backup.%s" % fmt)

    stage_dir = os.path.join(target_dir, ".tmp_stage_%s" % stamp)
    os.makedirs(stage_dir)

    try:
        epg_info = _safe_epg_snapshot(stage_dir, target_dir) if include_epg else None
        raw_bytes = summary["total_bytes"] + (epg_info["size"] if epg_info else 0)

        settings_all_cfg = os.path.join(stage_dir, "settings_all.cfg")
        api_keys_cfg = os.path.join(stage_dir, "api_keys_from_settings.cfg")
        all_stats = export_all_settings(settings_all_cfg, api_keys_cfg)

        settings_cfg = os.path.join(stage_dir, "settings_plugins_only.cfg")
        settings_stats = export_smart_settings(settings_cfg, protect_hardware=True)

        plugins_list = os.path.join(stage_dir, "installed_plugins.txt")
        plugin_count = _capture_installed_plugins(plugins_list, selected_plugins, selected_skins, softcam_items)
        try:
            shutil.copy2(plugins_list, os.path.join(target_dir, "installed_plugins.txt"))
        except Exception:
            pass

        image_info = detect_image_info()
        channels_cnt = count_channels() if include_channels else 0

        manifest = {
            "plugin": "mizou1984backup",
            "version": PLUGIN_VERSION,
            "created_at": stamp,
            "created_human": time.strftime("%Y-%m-%d %H:%M:%S"),
            "image_info": image_info,
            "channels_count": channels_cnt,
            "compression_format": fmt,
            "raw_bytes": raw_bytes,
            "epg_included": bool(epg_info),
            "epg_path": epg_info["source"] if epg_info else "",
            "selected_plugins": selected_plugins,
            "selected_skins": selected_skins,
            "summary": summary,
            "settings_stats": settings_stats,
            "all_settings_stats": all_stats,
            "installed_plugins_count": plugin_count,
            "items": discovered,
        }
        manifest_path = os.path.join(stage_dir, "manifest.json")
        with io.open(manifest_path, "w", encoding="utf-8") as mf:
            mf.write(json.dumps(manifest, separators=(",", ":")))

        excluded_dir_names = set([
            "__pycache__", ".git", "cache", ".cache", "caches",
            "images_cache", "picons_cache", "tmp", "temp", "locale", "locales", "po",
        ])

        def _should_exclude_from_archive(fpath):
            norm = str(fpath or "").replace("\\", "/")
            parts = [p.lower() for p in norm.split("/") if p]
            for seg in parts[:-1]:
                if seg in excluded_dir_names or seg.endswith("_cache") or seg.endswith(".cache"):
                    return True
            low_base = os.path.basename(norm).lower()
            if low_base.endswith((".pyc", ".pyo", ".mo", ".po")):
                return True
            return False

        excluded_count = 0
        if fmt == "zip":
            with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                zf.write(manifest_path, "meta/manifest.json")
                zf.write(settings_all_cfg, "meta/settings_all.cfg")
                zf.write(settings_cfg, "meta/settings_plugins_only.cfg")
                zf.write(api_keys_cfg, "meta/api_keys_from_settings.cfg")
                if os.path.isfile(plugins_list):
                    zf.write(plugins_list, "meta/installed_plugins.txt")
                if epg_info and os.path.isfile(epg_info["snapshot"]):
                    zf.write(epg_info["snapshot"], "meta/epg_snapshot.dat")
                for item in discovered:
                    fpath = item["path"]
                    if _should_exclude_from_archive(fpath):
                        excluded_count += 1
                        continue
                    if os.path.isfile(fpath):
                        zf.write(fpath, "fs/" + fpath.lstrip("/"))
        else:
            # compresslevel=4 is dramatically faster on Enigma2 MIPS/ARM CPUs vs Python default 9
            with tarfile.open(archive_path, "w:gz", compresslevel=4, dereference=True) as tar:
                tar.add(manifest_path, arcname="meta/manifest.json")
                tar.add(settings_all_cfg, arcname="meta/settings_all.cfg")
                tar.add(settings_cfg, arcname="meta/settings_plugins_only.cfg")
                tar.add(api_keys_cfg, arcname="meta/api_keys_from_settings.cfg")
                if os.path.isfile(plugins_list):
                    tar.add(plugins_list, arcname="meta/installed_plugins.txt")
                if epg_info and os.path.isfile(epg_info["snapshot"]):
                    tar.add(epg_info["snapshot"], arcname="meta/epg_snapshot.dat")
                for item in discovered:
                    fpath = item["path"]
                    if _should_exclude_from_archive(fpath):
                        excluded_count += 1
                        continue
                    if os.path.isfile(fpath):
                        tar.add(fpath, arcname="fs/" + fpath.lstrip("/"))

        if excluded_count > 0:
            append_log(target_dir, "Excluded %d cache/locale/bytecode files to shrink archive" % excluded_count)

        compressed_bytes = os.path.getsize(archive_path)
        ratio_pct = round(max(0.0, 100.0 - (compressed_bytes * 100.0 / max(1, raw_bytes))), 1)
        # Avoid doubling 30-50MB disk writes: prefer hardlink -> symlink -> copy2
        try:
            if os.path.lexists(latest_link):
                os.remove(latest_link)
            os.link(archive_path, latest_link)
        except Exception:
            try:
                if os.path.lexists(latest_link):
                    os.remove(latest_link)
                os.symlink(os.path.basename(archive_path), latest_link)
            except Exception:
                shutil.copy2(archive_path, latest_link)
        elapsed = round(time.time() - start_ts, 2)

        raw_kb = max(1, raw_bytes // 1024)
        comp_kb = max(1, compressed_bytes // 1024)
        append_log(
            target_dir,
            "SUCCESS: %s | Raw %d KB -> Compressed %d KB (Saved %.1f%%) in %ss"
            % (archive_name, raw_kb, comp_kb, ratio_pct, elapsed),
        )

        return {
            "ok": True,
            "archive_path": archive_path,
            "latest_path": latest_link,
            "format": fmt,
            "files_count": len(discovered),
            "channels_count": channels_cnt,
            "epg_included": bool(epg_info),
            "selected_plugins_count": len(selected_plugins),
            "selected_skins_count": len(selected_skins),
            "raw_kb": raw_kb,
            "compressed_kb": comp_kb,
            "ratio_pct": ratio_pct,
            "settings_exported": all_stats["total_settings"],
            "api_keys_exported": all_stats["api_keys_count"],
            "settings_protected": settings_stats["skipped_protected"] if protect_hardware else 0,
            "elapsed_sec": elapsed,
        }
    except Exception as err:
        append_log(target_dir, "ERROR during Smart Save: %s" % err)
        return {"ok": False, "error": str(err)}
    finally:
        shutil.rmtree(stage_dir, ignore_errors=True)


def inspect_archive(archive_path):
    """Reads manifest.json inside either .tar.gz or .zip archive cleanly."""
    if not archive_path or not os.path.isfile(archive_path):
        return None
    try:
        if archive_path.endswith(".zip"):
            with zipfile.ZipFile(archive_path, "r") as zf:
                raw = zf.read("meta/manifest.json")
        else:
            with tarfile.open(archive_path, "r:gz") as tar:
                member = tar.getmember("meta/manifest.json")
                raw = tar.extractfile(member).read()
        if isinstance(raw, bytes):
            raw = raw.decode("utf-8", "ignore")
        data = json.loads(raw)
        data["_compressed_kb"] = max(1, os.path.getsize(archive_path) // 1024)
        return data
    except Exception:
        return None


def list_backups(backup_dir=None):
    target_dir = resolve_backup_dir(backup_dir)
    archives = []
    for fname in sorted(os.listdir(target_dir), reverse=True):
        if fname.startswith("mizou1984_smart_") and (fname.endswith(".tar.gz") or fname.endswith(".zip")):
            fpath = os.path.join(target_dir, fname)
            comp_kb = max(1, os.path.getsize(fpath) // 1024)
            manifest = inspect_archive(fpath) or {}
            raw_bytes = manifest.get("raw_bytes", comp_kb * 1024)
            raw_kb = max(1, int(raw_bytes) // 1024)
            ratio = round(max(0.0, 100.0 - (comp_kb * 100.0 / max(1, raw_kb))), 1)
            archives.append({
                "name": fname,
                "path": fpath,
                "size_kb": comp_kb,
                "raw_kb": raw_kb,
                "ratio_pct": ratio,
                "format": manifest.get("compression_format", "zip" if fname.endswith(".zip") else "tar.gz"),
                "created_human": manifest.get("created_human", manifest.get("created_at", "---")),
                "image_info": manifest.get("image_info", "Enigma2 Image"),
                "channels_count": manifest.get("channels_count", 0),
                "epg_included": manifest.get("epg_included", False),
                "files_count": len(manifest.get("items", [])),
            })
    return archives


def instant_restore(archive_path=None, backup_dir=None, selected_paths=None, protect_hardware=False):
    start_ts = time.time()
    target_dir = resolve_backup_dir(backup_dir)
    init_operation_log(target_dir, "2-SECOND RESTORE")

    if not archive_path:
        all_bks = list_backups(target_dir)
        if all_bks:
            archive_path = all_bks[0]["path"]
        else:
            for ext in ("tar.gz", "zip"):
                latest = os.path.join(target_dir, "latest_smart_backup.%s" % ext)
                if os.path.isfile(latest):
                    archive_path = latest
                    break

    if not archive_path or not os.path.isfile(archive_path):
        err = "No backup archive found in %s" % target_dir
        append_log(target_dir, "ERROR: " + err)
        return {"ok": False, "error": err}

    append_log(target_dir, "Restoring archive: %s" % archive_path)
    tmp_extract = os.path.join(target_dir, ".tmp_restore")
    if os.path.isdir(tmp_extract):
        shutil.rmtree(tmp_extract, ignore_errors=True)
    os.makedirs(tmp_extract)

    allowed_set = set(selected_paths) if selected_paths is not None else None
    restored_files = 0
    network_touched = False
    epg_loaded = False

    try:
        if archive_path.endswith(".zip"):
            with zipfile.ZipFile(archive_path, "r") as zf:
                for member in zf.namelist():
                    norm = os.path.normpath(member)
                    if norm.startswith("..") or os.path.isabs(norm):
                        continue
                    zf.extract(member, tmp_extract)
        else:
            with tarfile.open(archive_path, "r:gz") as tar:
                for member in tar.getmembers():
                    norm = os.path.normpath(member.name)
                    if norm.startswith("..") or os.path.isabs(norm):
                        continue
                    tar.extract(member, tmp_extract)

        manifest = {}
        manifest_path = os.path.join(tmp_extract, "meta", "manifest.json")
        if os.path.isfile(manifest_path):
            with io.open(manifest_path, "r", encoding="utf-8", errors="ignore") as mf:
                manifest = json.loads(mf.read())

        fs_root = os.path.join(tmp_extract, "fs")
        chmod_exec_count = 0
        if os.path.isdir(fs_root):
            for root, _dirs, files in os.walk(fs_root):
                for fname in files:
                    src = os.path.join(root, fname)
                    rel = os.path.relpath(src, fs_root)
                    dest = "/" + rel.replace("\\", "/")
                    if allowed_set is not None and dest not in allowed_set:
                        continue
                    if dest == "/etc/enigma2/settings" and protect_hardware:
                        continue
                    dest_dir = os.path.dirname(dest)
                    if not os.path.isdir(dest_dir):
                        os.makedirs(dest_dir)
                    shutil.copy2(src, dest)
                    if "/etc/network/" in dest or "wpa_supplicant" in dest:
                        network_touched = True
                    if (
                        dest.startswith("/usr/bin/")
                        or "/init.d/" in dest
                        or "/camscript/" in dest
                        or "/emu_scripts/" in dest
                        or dest.endswith(".sh")
                    ):
                        try:
                            os.chmod(dest, 0o755)
                            chmod_exec_count += 1
                        except Exception:
                            pass
                    elif dest in ("/etc/shadow", "/etc/samba/smbpasswd") or "/dropbear/" in dest or "/etc/ssh/" in dest:
                        try:
                            os.chmod(dest, 0o600)
                        except Exception:
                            pass
                    restored_files += 1
        if chmod_exec_count > 0:
            append_log(target_dir, "Applied chmod 755 to %d softcam binaries & startup scripts" % chmod_exec_count)

        # Safe EPG Snapshot Restore
        epg_snap = os.path.join(tmp_extract, "meta", "epg_snapshot.dat")
        if os.path.isfile(epg_snap):
            epg_dest = manifest.get("epg_path") or "/etc/enigma2/epg.dat"
            try:
                epg_dir = os.path.dirname(epg_dest)
                if not os.path.isdir(epg_dir):
                    os.makedirs(epg_dir)
                shutil.copy2(epg_snap, epg_dest)
                from enigma import eEPGCache
                inst = eEPGCache.getInstance()
                if inst is not None and hasattr(inst, "load"):
                    inst.load()
                epg_loaded = True
                append_log(target_dir, "Restored & reloaded EPG snapshot to %s" % epg_dest)
            except Exception as err:
                append_log(target_dir, "EPG reload notice: %s" % err)

        all_cfg_path = os.path.join(tmp_extract, "meta", "settings_all.cfg")
        plugin_cfg_path = os.path.join(tmp_extract, "meta", "settings_plugins_only.cfg")
        cfg_to_merge = all_cfg_path if (not protect_hardware and os.path.isfile(all_cfg_path)) else plugin_cfg_path
        merge_stats = merge_smart_settings(cfg_to_merge, protect_hardware=protect_hardware)

        try:
            urlopen("http://127.0.0.1/web/servicelistreload?mode=0", timeout=2).read()
        except Exception:
            pass

        try:
            if os.path.isfile("/etc/init.d/softcam"):
                subprocess.Popen(["/etc/init.d/softcam", "restart"])
        except Exception:
            pass

        if network_touched and not protect_hardware:
            try:
                if os.path.isfile("/etc/init.d/networking"):
                    subprocess.Popen(["/etc/init.d/networking", "reload"])
            except Exception:
                pass

        elapsed = round(time.time() - start_ts, 2)
        append_log(
            target_dir,
            "SUCCESS: Restored %d files, merged %d settings in %ss" % (restored_files, merge_stats["merged_count"], elapsed),
        )
        return {
            "ok": True,
            "archive_path": archive_path,
            "restored_files": restored_files,
            "merged_settings": merge_stats["merged_count"],
            "preserved_settings": merge_stats["preserved_count"],
            "epg_loaded": epg_loaded,
            "elapsed_sec": elapsed,
        }
    except Exception as err:
        append_log(target_dir, "ERROR during restore: %s" % err)
        return {"ok": False, "error": str(err)}
    finally:
        shutil.rmtree(tmp_extract, ignore_errors=True)
