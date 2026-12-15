# -*- coding: utf-8 -*-
from __future__ import print_function
from Components.config import config, ConfigSubsection, ConfigText, ConfigYesNo, ConfigSelection

PLUGIN_NAME = "mizou1984backup"
PLUGIN_VERSION = "1.2.0"
GITHUB_USER = "mizou1984"
GITHUB_REPO = "mizou1984backup"
GITHUB_BRANCH = "main"
RAW_BASE_URL = "https://raw.githubusercontent.com/mizou1984/mizou1984backup/main"
VERSION_JSON_URL = "%s/version.json" % RAW_BASE_URL
RELEASES_BASE_URL = "https://github.com/mizou1984/mizou1984backup/releases/latest/download"
DEFAULT_BACKUP_DIR = "/media/hdd/mizou1984_backup"

config.plugins.mizou1984backup = ConfigSubsection()
config.plugins.mizou1984backup.backup_dir = ConfigText(default=DEFAULT_BACKUP_DIR, fixed_size=False)
config.plugins.mizou1984backup.auto_update = ConfigYesNo(default=True)
config.plugins.mizou1984backup.language = ConfigSelection(default="ar", choices=[("ar", "العربية (Arabic)"), ("en", "English")])
config.plugins.mizou1984backup.preserve_tuner_network = ConfigYesNo(default=False)
config.plugins.mizou1984backup.backup_bouquets = ConfigYesNo(default=True)
