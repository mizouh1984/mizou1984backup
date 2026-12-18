# -*- coding: utf-8 -*-
"""
E2Store Panel Hook:
  mizou1984 Panel Settings & System Tools -> 0H. Restore from Cloud (Cloud Vault)

Drop this file into mizouh1984/E2Store so users on a fresh Enigma2 image can install ONLY E2Store,
press 0H. Restore from Cloud (Cloud Vault), enter their PIN, decrypt locally via OpenSSL,
and restore channels, SoftCam, playlists & settings before GUI Restart.
"""
from __future__ import print_function
import os
import sys

PLUGIN_BASE = "/usr/lib/enigma2/python/Plugins/Extensions/Mizou1984Backup"
if PLUGIN_BASE not in sys.path:
    sys.path.insert(0, os.path.dirname(PLUGIN_BASE))


def open_0h_cloud_vault(session, worker_url="https://e2store-vault-api.hamouzmizou1984.workers.dev"):
    from Screens.MessageBox import MessageBox
    try:
        from Plugins.Extensions.Mizou1984Backup.plugin import run_cloud_0h_restore_flow
        run_cloud_0h_restore_flow(session, worker_url=worker_url)
    except Exception:
        # Standalone fallback even before full mizou1984backup package is installed
        from Plugins.Extensions.Mizou1984Backup.cloud_vault import check_cloud_backup
        info = check_cloud_backup(worker_url)
        session.open(
            MessageBox,
            "Cloud Vault Check (%s): found=%s" % (info.get("short_id", "---"), info.get("found", False)),
            MessageBox.TYPE_INFO,
        )
