# -*- coding: utf-8 -*-
from __future__ import print_function
import os
import re
import json
import ssl
import time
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
    nums = re.findall(r"\d+", str(ver_str))
    if not nums:
        return (0,)
    return tuple(int(n) for n in nums)


def _http_get(url, timeout=10):
    req = Request(url, headers={"User-Agent": "mizou1984backup-enigma2", "Cache-Control": "no-cache"})
    ctx = ssl._create_unverified_context() if hasattr(ssl, "_create_unverified_context") else None
    if ctx is not None:
        resp = urlopen(req, timeout=timeout, context=ctx)
    else:
        resp = urlopen(req, timeout=timeout)
    return resp.read()


def check_for_update():
    """
    Checks GitHub Raw version.json first (cache-busted so new releases appear immediately)
    and falls back to jsDelivr CDN mirror if unreachable.
    """
    bust = int(time.time())
    urls = [
        ("GitHub Raw", "%s?t=%d" % (VERSION_JSON_URL, bust)),
        ("jsDelivr CDN", "%s?t=%d" % (VERSION_CDN_URL, bust)),
    ]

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
    last_err = None

    if ipk_url:
        try:
            data = _http_get(ipk_url, timeout=25)
            with open(tmp_ipk, "wb") as f:
                f.write(data)
            subprocess.check_call(["opkg", "install", "--force-reinstall", "--force-overwrite", tmp_ipk])
            if os.path.isfile(tmp_ipk):
                os.remove(tmp_ipk)
            return {"ok": True, "version": update_info.get("remote_version")}
        except Exception as err:
            last_err = err
            if os.path.isfile(tmp_ipk):
                try:
                    os.remove(tmp_ipk)
                except Exception:
                    pass

    if install_sh:
        try:
            cmd = 'wget -q --no-check-certificate "%s" -O - | /bin/sh' % install_sh
            subprocess.check_call(["/bin/sh", "-c", cmd])
            return {"ok": True, "version": update_info.get("remote_version")}
        except Exception as err:
            last_err = err

    return {"ok": False, "error": str(last_err or "No update package URL provided.")}
