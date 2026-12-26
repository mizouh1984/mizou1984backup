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


_CACHED_DEVICE_ID = None
_CACHED_LEGACY_ID = None
_VIRTUAL_NIC_PREFIXES = ("lo", "sit", "tun", "tap", "veth", "docker", "br-", "wg")


def _read_hw_mac():
    """Reads permanent hardware NIC MAC address (ignores virtual NICs and zero MACs)."""
    candidates = [
        "/sys/class/net/eth0/address",
        "/sys/class/net/eth1/address",
        "/sys/class/net/wlan0/address",
    ]
    net_root = "/sys/class/net"
    if os.path.isdir(net_root):
        try:
            for iface in sorted(os.listdir(net_root)):
                if iface.startswith(_VIRTUAL_NIC_PREFIXES):
                    continue
                addr_path = os.path.join(net_root, iface, "address")
                if addr_path not in candidates:
                    candidates.append(addr_path)
        except Exception:
            pass
    for p in candidates:
        val = _read_first_existing([p]).lower()
        if val and val not in ("00:00:00:00:00:00", "ff:ff:ff:ff:ff:ff") and ":" in val:
            return val
    return ""


def _read_hw_box():
    """Reads persistent STB hardware model/board (never /etc/hostname which resets on flash)."""
    return _read_first_existing([
        "/proc/stb/info/boxtype",
        "/proc/stb/info/model",
        "/proc/stb/info/hwmodel",
        "/proc/stb/info/vumodel",
        "/proc/stb/info/chipset",
    ]).lower()


def _read_hw_serial():
    """Reads persistent hardware serial number if exposed by kernel driver."""
    for p in ("/proc/stb/info/sn", "/proc/stb/info/serial", "/proc/device-tree/serial-number"):
        if os.path.isfile(p):
            try:
                with open(p, "rb") as f:
                    raw = f.read().replace(b"\x00", b"").decode("utf-8", "ignore").strip()
                if raw:
                    return raw.lower()
            except Exception:
                pass
    return ""


def get_device_id():
    """
    Computes a PERMANENT hardware fingerprint (X-Device-ID) that stays IDENTICAL
    after flashing a fresh Enigma2 image (never uses /etc/machine-id or /etc/hostname).
    """
    global _CACHED_DEVICE_ID
    if _CACHED_DEVICE_ID:
        return _CACHED_DEVICE_ID
    mac = _read_hw_mac()
    box = _read_hw_box()
    serial = _read_hw_serial()
    raw_seed = "%s|%s|%s|mizou1984_hw_v2" % (mac, box, serial)
    digest = hashlib.sha256(raw_seed.encode("utf-8")).hexdigest()
    _CACHED_DEVICE_ID = digest[:24]
    return _CACHED_DEVICE_ID


def get_legacy_device_id():
    """Legacy v1.0-v1.4.1 ID (included machine-id/hostname) used ONLY as read fallback on /check."""
    global _CACHED_LEGACY_ID
    if _CACHED_LEGACY_ID:
        return _CACHED_LEGACY_ID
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
    _CACHED_LEGACY_ID = digest[:24]
    return _CACHED_LEGACY_ID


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


CLOUD_CONNECT_TIMEOUT = 30
CLOUD_TRANSFER_TIMEOUT = 300  # 5 minutes for large 20-50MB+ encrypted archives


def _find_curl():
    """Returns path to curl binary if installed, otherwise None."""
    which_fn = getattr(shutil, "which", None)
    if which_fn:
        found = which_fn("curl")
        if found:
            return found
    for candidate in ("/usr/bin/curl", "/bin/curl", "/usr/local/bin/curl"):
        if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    return None


def _run_curl(args, timeout_sec=CLOUD_TRANSFER_TIMEOUT):
    """Runs curl subprocess cleanly (never shell=True) and returns (returncode, stdout, stderr)."""
    proc = subprocess.Popen(
        args,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    try:
        out, err = proc.communicate(timeout=timeout_sec + 15)
    except TypeError:
        # Python 2 fallback without communicate(timeout=...)
        out, err = proc.communicate()
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass
        return 28, "", "curl timed out after %ds" % timeout_sec
    out_txt = out.decode("utf-8", "ignore") if isinstance(out, bytes) else str(out)
    err_txt = err.decode("utf-8", "ignore") if isinstance(err, bytes) else str(err)
    return proc.returncode, out_txt.strip(), err_txt.strip()


def _curl_upload_file(curl_bin, url, file_path, headers, timeout_sec=CLOUD_TRANSFER_TIMEOUT):
    """Streams encrypted archive from disk via curl --data-binary @file (avoids RAM spike & urllib write timeout)."""
    resp_tmp = "/tmp/mizou_curl_resp_%s.txt" % int(time.time() * 1000)
    cmd = [
        curl_bin, "-sS", "-k", "-L",
        "-X", "POST",
        "--connect-timeout", str(CLOUD_CONNECT_TIMEOUT),
        "--max-time", str(timeout_sec),
        "--data-binary", "@%s" % file_path,
        "-o", resp_tmp,
        "-w", "%{http_code}",
    ]
    for hk, hv in headers.items():
        cmd.extend(["-H", "%s: %s" % (hk, hv)])
    cmd.append(url)
    try:
        rc, code_str, err_txt = _run_curl(cmd, timeout_sec=timeout_sec)
        body = ""
        if os.path.isfile(resp_tmp):
            with io.open(resp_tmp, "r", encoding="utf-8", errors="ignore") as rf:
                body = rf.read()
        try:
            http_code = int((code_str or "0").strip()[-3:])
        except Exception:
            http_code = 0
        if rc != 0:
            if rc == 28:
                return False, http_code, "curl upload timed out after %ds" % timeout_sec
            return False, http_code, err_txt or ("curl failed with exit code %d" % rc)
        if 200 <= http_code < 300:
            return True, http_code, body
        return False, http_code, "HTTP %d: %s" % (http_code, body or err_txt or "Upload rejected")
    finally:
        if os.path.isfile(resp_tmp):
            try:
                os.remove(resp_tmp)
            except Exception:
                pass


def _curl_download_file(curl_bin, url, out_path, headers, timeout_sec=CLOUD_TRANSFER_TIMEOUT):
    """Streams encrypted archive to disk via curl -o (handles 20-50MB+ safely)."""
    cmd = [
        curl_bin, "-sS", "-k", "-L",
        "--connect-timeout", str(CLOUD_CONNECT_TIMEOUT),
        "--max-time", str(timeout_sec),
        "-o", out_path,
        "-w", "%{http_code}",
    ]
    for hk, hv in headers.items():
        cmd.extend(["-H", "%s: %s" % (hk, hv)])
    cmd.append(url)
    rc, code_str, err_txt = _run_curl(cmd, timeout_sec=timeout_sec)
    try:
        http_code = int((code_str or "0").strip()[-3:])
    except Exception:
        http_code = 0
    if rc != 0:
        if rc == 28:
            return False, http_code, "curl download timed out after %ds" % timeout_sec
        return False, http_code, err_txt or ("curl failed with exit code %d" % rc)
    if 200 <= http_code < 300 and os.path.isfile(out_path) and os.path.getsize(out_path) > 0:
        return True, http_code, ""
    return False, http_code, "HTTP %d: %s" % (http_code, err_txt or "Download failed")


def _curl_get_text(curl_bin, url, headers, timeout_sec=30):
    resp_tmp = "/tmp/mizou_curl_get_%s.txt" % int(time.time() * 1000)
    cmd = [
        curl_bin, "-sS", "-k", "-L",
        "--connect-timeout", str(min(15, timeout_sec)),
        "--max-time", str(timeout_sec),
        "-o", resp_tmp,
        "-w", "%{http_code}",
    ]
    for hk, hv in headers.items():
        cmd.extend(["-H", "%s: %s" % (hk, hv)])
    cmd.append(url)
    try:
        rc, code_str, err_txt = _run_curl(cmd, timeout_sec=timeout_sec)
        body = ""
        if os.path.isfile(resp_tmp):
            with io.open(resp_tmp, "r", encoding="utf-8", errors="ignore") as rf:
                body = rf.read()
        try:
            http_code = int((code_str or "0").strip()[-3:])
        except Exception:
            http_code = 0
        if rc != 0:
            return False, http_code, err_txt or ("curl exit %d" % rc)
        return (200 <= http_code < 300), http_code, body
    finally:
        if os.path.isfile(resp_tmp):
            try:
                os.remove(resp_tmp)
            except Exception:
                pass


def upload_encrypted_backup(worker_url, archive_path, pin, backup_dir=None, image_info=""):
    """
    Encrypts the local backup archive (.tar.gz / .zip) using OpenSSL AES-256-CBC + PIN
    and POSTs it to Cloudflare Worker -> Cloudflare R2 (backups/{device_id}/latest.enc).
    Uses curl with a 300s timeout (streams directly from disk) and falls back to urllib (300s) if curl is missing.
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

        enc_size_bytes = os.path.getsize(enc_tmp)
        size_kb = max(1, enc_size_bytes // 1024)
        size_mb = enc_size_bytes / (1024.0 * 1024.0)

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
        curl_bin = _find_curl()

        if curl_bin:
            append_log(
                target_dir,
                "Uploading %.2f MB (%d KB) via curl (timeout %ds) to %s..."
                % (size_mb, size_kb, CLOUD_TRANSFER_TIMEOUT, upload_url),
            )
            ok, _code, raw_resp = _curl_upload_file(
                curl_bin, upload_url, enc_tmp, headers, timeout_sec=CLOUD_TRANSFER_TIMEOUT
            )
            if not ok:
                append_log(target_dir, "ERROR during curl Cloud Upload: %s" % raw_resp)
                return {"ok": False, "error": raw_resp}
            transport = "curl"
        else:
            append_log(
                target_dir,
                "curl not found; falling back to urllib (timeout %ds) for %.2f MB upload..."
                % (CLOUD_TRANSFER_TIMEOUT, size_mb),
            )
            with open(enc_tmp, "rb") as ef:
                payload = ef.read()
            req = Request(upload_url, data=payload, headers=headers)
            req.get_method = lambda: "POST"
            ctx = _ssl_context()
            resp = (
                urlopen(req, timeout=CLOUD_TRANSFER_TIMEOUT, context=ctx)
                if ctx
                else urlopen(req, timeout=CLOUD_TRANSFER_TIMEOUT)
            )
            raw_resp = resp.read().decode("utf-8", "ignore")
            transport = "urllib"

        try:
            data = json.loads(raw_resp)
        except Exception:
            data = {"ok": True}

        r2_key = data.get("key", "backups/%s/latest.enc" % dev_id)
        append_log(
            target_dir,
            "SUCCESS (%s): Uploaded %s (%.2f MB / %d KB) -> R2 %s (Device: %s)"
            % (transport, os.path.basename(archive_path), size_mb, size_kb, r2_key, short_id),
        )
        return {
            "ok": True,
            "device_id": dev_id,
            "short_id": short_id,
            "r2_key": r2_key,
            "size_kb": size_kb,
            "size_mb": round(size_mb, 2),
            "transport": transport,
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


def _check_single_device_id(base_url, dev_id):
    headers = {
        "User-Agent": "mizou1984backup/%s" % PLUGIN_VERSION,
        "X-Device-ID": dev_id,
    }
    check_url = "%s/check" % base_url
    curl_bin = _find_curl()
    if curl_bin:
        ok, http_code, body = _curl_get_text(curl_bin, check_url, headers, timeout_sec=30)
        if http_code == 404:
            return {"ok": True, "found": False, "device_id": dev_id, "short_id": short_device_id(dev_id)}
        if not ok:
            return {"ok": False, "found": False, "device_id": dev_id, "short_id": short_device_id(dev_id), "error": body or ("HTTP %d" % http_code)}
        info = json.loads(body)
    else:
        req = Request(check_url, headers=headers)
        ctx = _ssl_context()
        resp = urlopen(req, timeout=30, context=ctx) if ctx else urlopen(req, timeout=30)
        info = json.loads(resp.read().decode("utf-8", "ignore"))
    info["device_id"] = dev_id
    info["short_id"] = short_device_id(dev_id)
    return info


def check_cloud_backup(worker_url):
    """
    0H Step 1: Checks permanent hardware X-Device-ID first, then automatically
    checks legacy v1.0-v1.4.1 ID if not found (seamless migration after image flash).
    """
    base_url = _normalize_worker_url(worker_url)
    dev_id = get_device_id()
    short_id = short_device_id(dev_id)
    if not base_url:
        return {"ok": False, "found": False, "device_id": dev_id, "short_id": short_id, "error": "Cloud service unavailable"}
    try:
        info = _check_single_device_id(base_url, dev_id)
        if info.get("ok") and info.get("found"):
            return info
        legacy_id = get_legacy_device_id()
        if legacy_id and legacy_id != dev_id:
            legacy_info = _check_single_device_id(base_url, legacy_id)
            if legacy_info.get("ok") and legacy_info.get("found"):
                legacy_info["legacy_match"] = True
                return legacy_info
        return info
    except HTTPError as herr:
        if herr.code == 404:
            return {"ok": True, "found": False, "device_id": dev_id, "short_id": short_id}
        return {"ok": False, "found": False, "device_id": dev_id, "short_id": short_id, "error": "HTTP %s" % herr.code}
    except Exception as err:
        return {"ok": False, "found": False, "device_id": dev_id, "short_id": short_id, "error": str(err)}


def restore_from_cloud(worker_url, pin, backup_dir=None, protect_hardware=False, archive_meta=None):
    """
    0H Step 2: Downloads encrypted backup from Cloud Vault
    via curl (300s timeout, urllib fallback), decrypts locally with OpenSSL + PIN,
    and invokes instant_restore.
    """
    target_dir = resolve_backup_dir(backup_dir)
    init_operation_log(target_dir, "CLOUD VAULT 0H RESTORE")
    base_url = _normalize_worker_url(worker_url)
    if not base_url:
        append_log(target_dir, "ERROR: Cloud service unavailable")
        return {"ok": False, "error": "Cloud service unavailable"}
    dev_id = (archive_meta or {}).get("device_id") or get_device_id()
    fmt = (archive_meta or {}).get("format", "tar.gz")
    ext = "zip" if str(fmt).lower() == "zip" else "tar.gz"

    enc_tmp = "/tmp/mizou_cloud_dl_%s.enc" % int(time.time())
    dec_tmp = os.path.join(target_dir, "mizou1984_cloud_restore_%s.%s" % (time.strftime("%Y%m%d_%H%M%S"), ext))

    try:
        headers = {
            "User-Agent": "mizou1984backup/%s" % PLUGIN_VERSION,
            "X-Device-ID": dev_id,
        }
        dl_url = "%s/download" % base_url
        curl_bin = _find_curl()
        if curl_bin:
            append_log(target_dir, "Downloading vault via curl (timeout %ds)..." % CLOUD_TRANSFER_TIMEOUT)
            ok, _code, err_txt = _curl_download_file(curl_bin, dl_url, enc_tmp, headers, timeout_sec=CLOUD_TRANSFER_TIMEOUT)
            if not ok:
                append_log(target_dir, "ERROR during curl download: %s" % err_txt)
                return {"ok": False, "error": err_txt}
            dl_kb = max(1, os.path.getsize(enc_tmp) // 1024)
        else:
            append_log(target_dir, "curl not found; downloading via urllib (timeout %ds)..." % CLOUD_TRANSFER_TIMEOUT)
            req = Request(dl_url, headers=headers)
            ctx = _ssl_context()
            resp = (
                urlopen(req, timeout=CLOUD_TRANSFER_TIMEOUT, context=ctx)
                if ctx
                else urlopen(req, timeout=CLOUD_TRANSFER_TIMEOUT)
            )
            enc_data = resp.read()
            with open(enc_tmp, "wb") as ef:
                ef.write(enc_data)
            dl_kb = max(1, len(enc_data) // 1024)
        append_log(target_dir, "Downloaded encrypted vault (%d KB) for %s" % (dl_kb, short_device_id(dev_id)))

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
