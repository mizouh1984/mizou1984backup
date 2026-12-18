# -*- coding: utf-8 -*-
from __future__ import print_function
import os
import io
import json
import ssl
import time
import shutil
import hashlib
import subprocess

try:
    from urllib.request import urlopen, Request
    from urllib.error import HTTPError
except ImportError:
    from urllib2 import urlopen, Request, HTTPError

from . import PLUGIN_VERSION, CLOUD_WORKER_URL
from .backup_engine import resolve_backup_dir, list_backups, instant_restore, append_log, init_operation_log


def _read_first_existing(paths):
    for p in paths:
        if os.path.isfile(p):
            try:
                with io.open(p, "r", encoding="utf-8", errors="ignore") as f:
                    val = f.read().strip()
                if val:
                    return val
            except Exception:
                pass
    return ""


def get_device_id():
    """
    Computes a deterministic hardware fingerprint (X-Device-ID) for this Enigma2 box
    without leaking raw MAC addresses over the wire.
    """
    mac = _read_first_existing([
        "/sys/class/net/eth0/address",
        "/sys/class/net/wlan0/address",
        "/sys/class/net/enp0s3/address",
    ])
    box = _read_first_existing([
        "/proc/stb/info/boxtype",
        "/proc/stb/info/model",
        "/etc/hostname",
    ])
    mach = _read_first_existing(["/etc/machine-id", "/var/lib/dbus/machine-id"])
    raw_seed = "%s|%s|%s|mizou1984_vault" % (mac.lower(), box.lower(), mach.lower())
    digest = hashlib.sha256(raw_seed.encode("utf-8")).hexdigest()
    return digest[:24]


def short_device_id(device_id=None):
    dev = device_id or get_device_id()
    return "MIZOU-%s" % dev[:8].upper()


def _normalize_worker_url(url):
    raw = (url or CLOUD_WORKER_URL or "").strip().rstrip("/")
    if not raw:
        return ""
    if not raw.startswith("http://") and not raw.startswith("https://"):
        raw = "https://" + raw.lstrip("/")
    return raw


def _ssl_context():
    if hasattr(ssl, "_create_unverified_context"):
        return ssl._create_unverified_context()
    return None


def _run_openssl(args, pin):
    """Runs OpenSSL passing PIN strictly via environment variable (never argv or logs)."""
    env = os.environ.copy()
    env["MIZOU_VAULT_PIN"] = str(pin)
    try:
        proc = subprocess.Popen(
            args,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
        )
        _out, err = proc.communicate()
        err_txt = err.decode("utf-8", "ignore") if isinstance(err, bytes) else str(err)
        return proc.returncode, err_txt.strip()
    except Exception as err:
        return -1, "OpenSSL execution error: %s" % err


def encrypt_archive_with_pin(archive_path, out_enc_path, pin):
    if not os.path.isfile(archive_path):
        return {"ok": False, "error": "Archive not found: %s" % archive_path}
    cmd_pbkdf2 = [
        "openssl", "enc", "-aes-256-cbc", "-salt", "-pbkdf2", "-iter", "100000",
        "-in", archive_path, "-out", out_enc_path, "-pass", "env:MIZOU_VAULT_PIN",
    ]
    rc, err = _run_openssl(cmd_pbkdf2, pin)
    if rc != 0:
        cmd_legacy = [
            "openssl", "enc", "-aes-256-cbc", "-salt",
            "-in", archive_path, "-out", out_enc_path, "-pass", "env:MIZOU_VAULT_PIN",
        ]
        rc, err = _run_openssl(cmd_legacy, pin)
    if rc != 0 or not os.path.isfile(out_enc_path):
        return {"ok": False, "error": err or "OpenSSL encryption failed"}
    return {"ok": True, "enc_path": out_enc_path, "size": os.path.getsize(out_enc_path)}


def decrypt_archive_with_pin(enc_path, out_archive_path, pin):
    if not os.path.isfile(enc_path):
        return {"ok": False, "error": "Encrypted file missing"}
    cmd_pbkdf2 = [
        "openssl", "enc", "-d", "-aes-256-cbc", "-pbkdf2", "-iter", "100000",
        "-in", enc_path, "-out", out_archive_path, "-pass", "env:MIZOU_VAULT_PIN",
    ]
    rc, err = _run_openssl(cmd_pbkdf2, pin)
    if rc != 0:
        cmd_legacy = [
            "openssl", "enc", "-d", "-aes-256-cbc",
            "-in", enc_path, "-out", out_archive_path, "-pass", "env:MIZOU_VAULT_PIN",
        ]
        rc, err = _run_openssl(cmd_legacy, pin)
    if rc != 0 or not os.path.isfile(out_archive_path) or os.path.getsize(out_archive_path) == 0:
        return {"ok": False, "error": "Invalid PIN or corrupted encrypted archive (%s)" % err}
    return {"ok": True, "archive_path": out_archive_path}


def upload_encrypted_backup(worker_url, archive_path, pin, backup_dir=None, image_info=""):
    """
    Encrypts the local backup archive (.tar.gz / .zip) using OpenSSL AES-256-CBC + PIN
    and POSTs it to Cloudflare Worker -> Cloudflare R2 (backups/{device_id}/latest.enc).
    """
    target_dir = resolve_backup_dir(backup_dir)
    init_operation_log(target_dir, "CLOUD VAULT UPLOAD (Item 10)")

    base_url = _normalize_worker_url(worker_url)
    if not base_url:
        append_log(target_dir, "ERROR: Empty Cloudflare Worker URL")
        return {"ok": False, "error": "Empty Cloudflare Worker URL"}

    if not archive_path or not os.path.isfile(archive_path):
        bks = list_backups(target_dir)
        if bks:
            archive_path = bks[0]["path"]
            image_info = image_info or bks[0].get("image_info", "")
        else:
            for ext in ("tar.gz", "zip"):
                candidate = os.path.join(target_dir, "latest_smart_backup.%s" % ext)
                if os.path.isfile(candidate):
                    archive_path = candidate
                    break
        if not archive_path or not os.path.isfile(archive_path):
            append_log(target_dir, "ERROR: No local backup archive found in %s" % target_dir)
            return {"ok": False, "error": "No local backup archive found to upload"}

    dev_id = get_device_id()
    short_id = short_device_id(dev_id)
    enc_tmp = "/tmp/mizou_vault_%s.enc" % int(time.time())

    try:
        append_log(target_dir, "Encrypting %s with AES-256-CBC + private PIN..." % os.path.basename(archive_path))
        enc_res = encrypt_archive_with_pin(archive_path, enc_tmp, pin)
        if not enc_res.get("ok"):
            append_log(target_dir, "ERROR: %s" % enc_res.get("error"))
            return enc_res

        with open(enc_tmp, "rb") as ef:
            payload = ef.read()

        fmt = "zip" if archive_path.endswith(".zip") else "tar.gz"
        headers = {
            "Content-Type": "application/octet-stream",
            "User-Agent": "mizou1984backup/%s" % PLUGIN_VERSION,
            "X-Device-ID": dev_id,
            "X-Archive-Name": os.path.basename(archive_path),
            "X-Archive-Format": fmt,
            "X-Plugin-Version": PLUGIN_VERSION,
            "X-Image-Info": str(image_info or "Enigma2"),
        }
        upload_url = "%s/upload" % base_url
        append_log(target_dir, "Uploading encrypted archive (%d KB) to %s..." % (max(1, len(payload) // 1024), upload_url))
        req = Request(upload_url, data=payload, headers=headers)
        req.get_method = lambda: "POST"
        ctx = _ssl_context()
        resp = urlopen(req, timeout=45, context=ctx) if ctx else urlopen(req, timeout=45)
        raw_resp = resp.read().decode("utf-8", "ignore")
        try:
            data = json.loads(raw_resp)
        except Exception:
            data = {"ok": True}

        r2_key = data.get("key", "backups/%s/latest.enc" % dev_id)
        size_kb = max(1, len(payload) // 1024)
        append_log(target_dir, "SUCCESS: Uploaded %s (%d KB) -> R2 %s (Device: %s)" % (os.path.basename(archive_path), size_kb, r2_key, short_id))
        return {
            "ok": True,
            "device_id": dev_id,
            "short_id": short_id,
            "r2_key": r2_key,
            "size_kb": size_kb,
            "archive_name": os.path.basename(archive_path),
            "format": fmt,
        }
    except HTTPError as herr:
        err_body = ""
        try:
            err_body = herr.read().decode("utf-8", "ignore")
        except Exception:
            pass
        msg = "HTTP %s: %s" % (herr.code, err_body or herr.reason)
        append_log(target_dir, "ERROR during Cloud Upload: %s" % msg)
        return {"ok": False, "error": msg}
    except Exception as err:
        append_log(target_dir, "ERROR during Cloud Upload: %s" % err)
        return {"ok": False, "error": str(err)}
    finally:
        if os.path.isfile(enc_tmp):
            try:
                os.remove(enc_tmp)
            except Exception:
                pass


def check_cloud_backup(worker_url):
    """
    0H Step 1: Sends X-Device-ID to Cloudflare Worker /check to detect saved backup in R2.
    """
    base_url = _normalize_worker_url(worker_url)
    dev_id = get_device_id()
    short_id = short_device_id(dev_id)
    if not base_url:
        return {"ok": False, "found": False, "device_id": dev_id, "short_id": short_id, "error": "Empty Cloudflare Worker URL"}
    headers = {
        "User-Agent": "mizou1984backup/%s" % PLUGIN_VERSION,
        "X-Device-ID": dev_id,
    }
    try:
        req = Request("%s/check" % base_url, headers=headers)
        ctx = _ssl_context()
        resp = urlopen(req, timeout=15, context=ctx) if ctx else urlopen(req, timeout=15)
        info = json.loads(resp.read().decode("utf-8", "ignore"))
        info["device_id"] = dev_id
        info["short_id"] = short_id
        return info
    except HTTPError as herr:
        if herr.code == 404:
            return {"ok": True, "found": False, "device_id": dev_id, "short_id": short_id}
        return {"ok": False, "found": False, "device_id": dev_id, "short_id": short_id, "error": "HTTP %s" % herr.code}
    except Exception as err:
        return {"ok": False, "found": False, "device_id": dev_id, "short_id": short_id, "error": str(err)}


def restore_from_cloud(worker_url, pin, backup_dir=None, protect_hardware=False, archive_meta=None):
    """
    0H Step 2: Downloads backups/{device_id}/latest.enc from Cloudflare Worker,
    decrypts locally with OpenSSL + PIN, and invokes instant_restore.
    """
    target_dir = resolve_backup_dir(backup_dir)
    init_operation_log(target_dir, "CLOUD VAULT 0H RESTORE")
    base_url = _normalize_worker_url(worker_url)
    if not base_url:
        append_log(target_dir, "ERROR: Empty Cloudflare Worker URL")
        return {"ok": False, "error": "Empty Cloudflare Worker URL"}
    dev_id = get_device_id()
    fmt = (archive_meta or {}).get("format", "tar.gz")
    ext = "zip" if str(fmt).lower() == "zip" else "tar.gz"

    enc_tmp = "/tmp/mizou_cloud_dl_%s.enc" % int(time.time())
    dec_tmp = os.path.join(target_dir, "mizou1984_cloud_restore_%s.%s" % (time.strftime("%Y%m%d_%H%M%S"), ext))

    try:
        headers = {
            "User-Agent": "mizou1984backup/%s" % PLUGIN_VERSION,
            "X-Device-ID": dev_id,
        }
        req = Request("%s/download" % base_url, headers=headers)
        ctx = _ssl_context()
        resp = urlopen(req, timeout=45, context=ctx) if ctx else urlopen(req, timeout=45)
        enc_data = resp.read()
        with open(enc_tmp, "wb") as ef:
            ef.write(enc_data)
        append_log(target_dir, "Downloaded encrypted vault (%d KB) for %s" % (max(1, len(enc_data) // 1024), short_device_id(dev_id)))

        dec_res = decrypt_archive_with_pin(enc_tmp, dec_tmp, pin)
        if not dec_res.get("ok"):
            append_log(target_dir, "ERROR: %s" % dec_res.get("error"))
            return dec_res

        append_log(target_dir, "Decrypted locally with OpenSSL; restoring channels, softcam & configs...")
        return instant_restore(
            archive_path=dec_tmp,
            backup_dir=target_dir,
            protect_hardware=protect_hardware,
        )
    except Exception as err:
        append_log(target_dir, "ERROR during Cloud 0H Restore: %s" % err)
        return {"ok": False, "error": str(err)}
    finally:
        if os.path.isfile(enc_tmp):
            try:
                os.remove(enc_tmp)
            except Exception:
                pass
