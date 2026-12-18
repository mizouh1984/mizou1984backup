#!/bin/sh
# One-line Enigma2 Installer for mizou1984backup (supports jsDelivr CDN + GitHub Releases)
# Usage: wget -q "--no-check-certificate" https://raw.githubusercontent.com/mizouh1984/mizou1984backup/main/install.sh -O - | /bin/sh

set -e
PLUGIN_DIR="/usr/lib/enigma2/python/Plugins/Extensions/Mizou1984Backup"
CDN_URL="https://cdn.jsdelivr.net/gh/mizouh1984/mizou1984backup@main/plugin"
RAW_URL="https://raw.githubusercontent.com/mizouh1984/mizou1984backup/main/plugin"
TMP_IPK="/tmp/enigma2-plugin-extensions-mizou1984backup_1.3.6_all.ipk"
RELEASE_IPK="https://github.com/mizouh1984/mizou1984backup/releases/latest/download/enigma2-plugin-extensions-mizou1984backup_1.3.6_all.ipk"

echo "========================================="
echo "  Installing mizou1984backup v1.3.6  "
echo "========================================="

if wget -q --no-check-certificate "$RELEASE_IPK" -O "$TMP_IPK" 2>/dev/null && [ -s "$TMP_IPK" ]; then
    opkg install --force-reinstall --force-overwrite "$TMP_IPK"
    rm -f "$TMP_IPK"
else
    for L in ar en fr; do
        mkdir -p "$PLUGIN_DIR/locale/$L/LC_MESSAGES"
    done
    for FILE in __init__.py i18n.py plugin.py scanner.py settings_handler.py backup_engine.py cloud_vault.py installer.py updater.py e2store_sync.py skin.xml plugin.png favorite_plugins.json locale/ar/LC_MESSAGES/mizou1984backup.po locale/en/LC_MESSAGES/mizou1984backup.po locale/fr/LC_MESSAGES/mizou1984backup.po; do
        wget -q --no-check-certificate "$CDN_URL/$FILE" -O "$PLUGIN_DIR/$FILE" || wget -q --no-check-certificate "$RAW_URL/$FILE" -O "$PLUGIN_DIR/$FILE"
    done
fi

echo "Done! Restart Enigma2 GUI or open Plugins Menu -> mizou1984backup."
exit 0
