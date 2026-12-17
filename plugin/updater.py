# -*- coding: utf-8 -*-
from __future__ import print_function
import os
import json
import ssl
import subprocess

try:
    from urllib.request import urlopen, Request
except ImportError:
    from urllib2 import urlopen, Request

from Components.config import config
from . import (
    PLUGIN_VERSION,
    VERSION_JSON_URL,
    VERSION_CDN_URL,
    RELEASES_BASE_URL,
)


def _parse_version(ver_str):
    parts = []
    for chunk in str(ver_str).strip().lstrip("v").split("."):
        try:
            parts.append(int(chunk))
        except Exception:
            parts.append(0)
    return tuple(parts)


def _http_get(url, timeout=8):
    req = Request(url, headers={"User-Agent": "mizou1984backup-enigma2"})
    ctx = ssl._create_unverified_context() if hasattr(ssl, "_create_unverified_context") else None
    if ctx is not None:
        resp = urlopen(req, timeout=timeout, context=ctx)
    else:
        resp = urlopen(req, timeout=timeout)
    return resp.read()


def check_for_update():
    """
    Checks jsDelivr CDN mirror first (if enabled) and falls back seamlessly
    to GitHub Raw version.json.
    """
    prefer_cdn = True
    try:
        prefer_cdn = config.plugins.mizou1984backup.use_jsdelivr_cdn.value
    except Exception:
        pass

    urls = [
        ("jsDelivr CDN", VERSION_CDN_URL),
        ("GitHub Raw", VERSION_JSON_URL),
    ]
    if not prefer_cdn:
        urls.reverse()

    last_err = ""
    for label, target_url in urls:
        try:
            raw = _http_get(target_url)
            if isinstance(raw, bytes):
                raw = raw.decode("utf-8", "ignore")
            info = json.loads(raw)
            remote_ver = info.get("version", PLUGIN_VERSION)
            has_update = _parse_version(remote_ver) > _parse_version(PLUGIN_VERSION)
            ipk_url = info.get(
                "ipk_url",
                "%s/enigma2-plugin-extensions-mizou1984backup_%s_all.ipk" % (RELEASES_BASE_URL, remote_ver),
            )
            return {
                "ok": True,
                "mirror": label,
                "current_version": PLUGIN_VERSION,
                "remote_version": remote_ver,
                "has_update": has_update,
                "changelog": info.get("changelog", ""),
                "ipk_url": ipk_url,
                "install_sh_url": info.get("install_sh_url", ""),
            }
        except Exception as err:
            last_err = "%s: %s" % (label, err)
            continue

    return {
        "ok": False,
        "current_version": PLUGIN_VERSION,
        "error": last_err or "Network unreachable",
    }


def apply_update(update_info):
    ipk_url = update_info.get("ipk_url")
    install_sh = update_info.get("install_sh_url")
    tmp_ipk = "/tmp/mizou1984backup_update.ipk"

    try:
        if ipk_url:
            data = _http_get(ipk_url, timeout=25)
            with open(tmp_ipk, "wb") as f:
                f.write(data)
            subprocess.check_call(["opkg", "install", "--force-reinstall", "--force-overwrite", tmp_ipk])
            if os.path.isfile(tmp_ipk):
                os.remove(tmp_ipk)
            return {"ok": True, "version": update_info.get("remote_version")}
        elif install_sh:
            cmd = 'wget -q --no-check-certificate "%s" -O - | /bin/sh' % install_sh
            subprocess.check_call(["/bin/sh", "-c", cmd])
            return {"ok": True, "version": update_info.get("remote_version")}
        return {"ok": False, "error": "No update package URL provided."}
    except Exception as err:
        return {"ok": False, "error": str(err)}
