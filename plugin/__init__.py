# -*- coding: utf-8 -*-
from __future__ import print_function
from Components.config import config, ConfigSubsection, ConfigText, ConfigYesNo, ConfigSelection

PLUGIN_NAME = "mizou1984backup"
PLUGIN_VERSION = "1.4.2"
GITHUB_USER = "mizouh1984"
GITHUB_REPO = "mizou1984backup"
GITHUB_BRANCH = "main"
RAW_BASE_URL = "https://raw.githubusercontent.com/mizouh1984/mizou1984backup/main"
JSDELIVR_BASE_URL = "https://cdn.jsdelivr.net/gh/mizouh1984/mizou1984backup@main"
VERSION_JSON_URL = "%s/version.json" % RAW_BASE_URL
VERSION_CDN_URL = "%s/version.json" % JSDELIVR_BASE_URL
RELEASES_BASE_URL = "https://github.com/mizouh1984/mizou1984backup/releases/latest/download"
DEFAULT_BACKUP_DIR = "/media/hdd/mizou1984_backup"
E2STORE_DEFAULT_REPO = "mizouh1984/E2Store"
CLOUD_WORKER_URL = "https://e2store-vault-api.hamouzmizou1984.workers.dev"
R2_BUCKET_NAME = "e2store-vault"

BACKUP_PATH_PRESETS = [
    ("/media/hdd/mizou1984_backup", "/media/hdd/mizou1984_backup"),
    ("/media/usb/mizou1984_backup", "/media/usb/mizou1984_backup"),
    ("/media/mmc/mizou1984_backup", "/media/mmc/mizou1984_backup"),
    ("/tmp/mizou1984_backup", "/tmp/mizou1984_backup"),
    ("/home/root/mizou1984_backup", "/home/root/mizou1984_backup"),
    ("custom", "Custom Path (Below)"),
]

config.plugins.mizou1984backup = ConfigSubsection()
config.plugins.mizou1984backup.backup_preset = ConfigSelection(
    default=DEFAULT_BACKUP_DIR if any(p[0] == DEFAULT_BACKUP_DIR for p in BACKUP_PATH_PRESETS) else "custom",
    choices=BACKUP_PATH_PRESETS,
)
config.plugins.mizou1984backup.backup_dir = ConfigText(default=DEFAULT_BACKUP_DIR, fixed_size=False)
config.plugins.mizou1984backup.compression_format = ConfigSelection(
    default="tar.gz",
    choices=[("tar.gz", "TAR.GZ (Fast & Compact)"), ("zip", "ZIP (Universal)")],
)
config.plugins.mizou1984backup.safe_epg = ConfigYesNo(default=True)
config.plugins.mizou1984backup.auto_restart_gui = ConfigYesNo(default=True)
config.plugins.mizou1984backup.auto_update = ConfigYesNo(default=True)
config.plugins.mizou1984backup.language = ConfigSelection(
    default="ar",
    choices=[("ar", "العربية (Arabic)"), ("en", "English"), ("fr", "Français (French)")],
)
config.plugins.mizou1984backup.preserve_tuner_network = ConfigYesNo(default=False)
config.plugins.mizou1984backup.backup_bouquets = ConfigYesNo(default=True)
config.plugins.mizou1984backup.e2store_enabled = ConfigYesNo(default=True)
config.plugins.mizou1984backup.e2store_repo = ConfigText(default=E2STORE_DEFAULT_REPO, fixed_size=False)
config.plugins.mizou1984backup.cloud_worker_url = ConfigText(default=CLOUD_WORKER_URL, fixed_size=False)
config.plugins.mizou1984backup.use_jsdelivr_cdn = ConfigYesNo(default=True)
config.plugins.mizou1984backup.backup_plugins_ext = ConfigYesNo(default=True)
config.plugins.mizou1984backup.backup_skins = ConfigYesNo(default=True)
config.plugins.mizou1984backup.backup_softcams_full = ConfigYesNo(default=True)
config.plugins.mizou1984backup.skin_mode = ConfigSelection(
    default="auto",
    choices=[
        ("auto", "Auto (Screen Detection)"),
        ("fhd", "Full-HD (1920x1080)"),
        ("wqhd", "WQHD (2560x1440 / 4K)"),
    ],
)
