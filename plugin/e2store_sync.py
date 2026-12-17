# -*- coding: utf-8 -*-
from __future__ import print_function
import os
import io
import json
import time
import base64
import ssl

try:
    from urllib.request import urlopen, Request
except ImportError:
    from urllib2 import urlopen, Request

from Components.config import config
from . import PLUGIN_VERSION, GITHUB_USER, GITHUB_REPO, GITHUB_BRANCH
from .backup_engine import resolve_backup_dir, list_backups, append_log


def sync_with_e2store(backup_dir=None):
    """
    Generates an E2Store-compatible manifest with jsDelivr CDN & GitHub mirror links,
    writes e2store_manifest.json locally, and optionally pushes backup metadata
    to the configured E2Store GitHub repo when a token is provided.
    """
    target_dir = resolve_backup_dir(backup_dir)
    repo = config.plugins.mizou1984backup.e2store_repo.value.strip() or "%s/e2store" % GITHUB_USER
    token = config.plugins.mizou1984backup.e2store_token.value.strip()

    jsdelivr_url = "https://cdn.jsdelivr.net/gh/%s@%s/e2store_backups.json" % (repo, GITHUB_BRANCH)
    github_raw_url = "https://raw.githubusercontent.com/%s/%s/e2store_backups.json" % (repo, GITHUB_BRANCH)
    plugin_cdn_url = "https://cdn.jsdelivr.net/gh/%s/%s@%s/version.json" % (GITHUB_USER, GITHUB_REPO, GITHUB_BRANCH)

    backups = list_backups(target_dir)
    latest = backups[0] if backups else None

    catalog = {
        "suite": "E2Store Unified Backup & Plugin Hub",
        "plugin": "mizou1984backup",
        "version": PLUGIN_VERSION,
        "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "mirrors": {
            "jsdelivr_cdn": jsdelivr_url,
            "github_raw": github_raw_url,
            "plugin_version_cdn": plugin_cdn_url,
        },
        "latest_backup": latest,
        "archives": backups[:10],
    }

    local_manifest = os.path.join(target_dir, "e2store_manifest.json")
    with io.open(local_manifest, "w", encoding="utf-8") as mf:
        mf.write(json.dumps(catalog, indent=2))

    status_msg = "Manifest saved locally (%s)" % local_manifest

    if token and "/" in repo:
        try:
            api_url = "https://api.github.com/repos/%s/contents/e2store_backups.json" % repo
            ctx = ssl._create_unverified_context() if hasattr(ssl, "_create_unverified_context") else None
            headers = {
                "Authorization": "token %s" % token,
                "User-Agent": "mizou1984backup-e2store",
                "Content-Type": "application/json",
            }
            sha = None
            try:
                req_get = Request(api_url, headers=headers)
                resp_get = urlopen(req_get, timeout=8, context=ctx) if ctx else urlopen(req_get, timeout=8)
                existing = json.loads(resp_get.read().decode("utf-8", "ignore"))
                sha = existing.get("sha")
            except Exception:
                pass

            payload_bytes = json.dumps(catalog, indent=2).encode("utf-8")
            b64_content = base64.b64encode(payload_bytes).decode("ascii")
            body = {
                "message": "E2Store Backup Catalog Sync (%s)" % time.strftime("%Y-%m-%d %H:%M"),
                "content": b64_content,
                "branch": GITHUB_BRANCH,
            }
            if sha:
                body["sha"] = sha

            req_put = Request(api_url, data=json.dumps(body).encode("utf-8"), headers=headers)
            req_put.get_method = lambda: "PUT"
            if ctx:
                urlopen(req_put, timeout=12, context=ctx).read()
            else:
                urlopen(req_put, timeout=12).read()
            status_msg = "Pushed to %s + jsDelivr CDN live" % repo
        except Exception as err:
            status_msg = "Saved locally (GitHub push notice: %s)" % err

    append_log(target_dir, "E2Store Sync: %s" % status_msg)
    return {
        "ok": True,
        "jsdelivr_url": jsdelivr_url,
        "github_raw_url": github_raw_url,
        "status": status_msg,
    }
