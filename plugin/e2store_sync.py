# -*- coding: utf-8 -*-
from __future__ import print_function
import os
import io
import json
import time

from Components.config import config
from . import PLUGIN_VERSION, GITHUB_USER, GITHUB_REPO, GITHUB_BRANCH, CLOUD_WORKER_URL
from .backup_engine import resolve_backup_dir, list_backups, append_log
from .cloud_vault import get_device_id, short_device_id, _normalize_worker_url


def sync_with_e2store(backup_dir=None):
    """
    Generates an E2Store-compatible manifest with jsDelivr CDN, GitHub Raw,
    and zero-secret Cloudflare Worker Cloud Vault endpoints.
    Never stores or distributes GitHub personal access tokens.
    """
    target_dir = resolve_backup_dir(backup_dir)
    repo = config.plugins.mizou1984backup.e2store_repo.value.strip() or "mizouh1984/E2Store"
    worker_url = _normalize_worker_url(config.plugins.mizou1984backup.cloud_worker_url.value)

    jsdelivr_url = "https://cdn.jsdelivr.net/gh/%s@%s/e2store_backups.json" % (repo, GITHUB_BRANCH)
    github_raw_url = "https://raw.githubusercontent.com/%s/%s/e2store_backups.json" % (repo, GITHUB_BRANCH)
    plugin_cdn_url = "https://cdn.jsdelivr.net/gh/%s/%s@%s/version.json" % (GITHUB_USER, GITHUB_REPO, GITHUB_BRANCH)

    backups = list_backups(target_dir)
    latest = backups[0] if backups else None
    dev_id = get_device_id()

    catalog = {
        "suite": "E2Store Unified Backup & Cloud Vault Hub",
        "plugin": "mizou1984backup",
        "version": PLUGIN_VERSION,
        "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "device_short_id": short_device_id(dev_id),
        "cloud_vault_worker": worker_url,
        "r2_object_key": "backups/%s/latest.enc" % dev_id,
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

    status_msg = "E2Store Manifest Ready (%s) | Cloud Vault: %s" % (short_device_id(dev_id), worker_url)
    append_log(target_dir, "E2Store Sync: %s" % status_msg)
    return {
        "ok": True,
        "jsdelivr_url": jsdelivr_url,
        "github_raw_url": github_raw_url,
        "cloud_worker_url": worker_url,
        "status": status_msg,
    }
