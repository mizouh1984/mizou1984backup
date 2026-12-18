#!/bin/sh
# Build valid Enigma2 .ipk package (with compiled .mo locales) locally or in GitHub Actions
set -e

PKG_NAME="enigma2-plugin-extensions-mizou1984backup"
VERSION="1.3.6"
ARCH="all"
IPK_FILE="${PKG_NAME}_${VERSION}_${ARCH}.ipk"

rm -rf /tmp/ipk_build
mkdir -p /tmp/ipk_build/CONTROL
mkdir -p /tmp/ipk_build/usr/lib/enigma2/python/Plugins/Extensions/Mizou1984Backup

cp -r plugin/* /tmp/ipk_build/usr/lib/enigma2/python/Plugins/Extensions/Mizou1984Backup/

if command -v msgfmt >/dev/null 2>&1; then
  for L in ar en fr; do
    PO_PATH="/tmp/ipk_build/usr/lib/enigma2/python/Plugins/Extensions/Mizou1984Backup/locale/$L/LC_MESSAGES/mizou1984backup.po"
    MO_PATH="/tmp/ipk_build/usr/lib/enigma2/python/Plugins/Extensions/Mizou1984Backup/locale/$L/LC_MESSAGES/mizou1984backup.mo"
    if [ -f "$PO_PATH" ]; then
      msgfmt "$PO_PATH" -o "$MO_PATH" || true
    fi
  done
fi

cat <<EOF > /tmp/ipk_build/CONTROL/control
Package: $PKG_NAME
Version: $VERSION
Description: E2Store Smart Enigma2 Backup (Py3, FHD/WQHD, Safe EPG, ZIP/TAR.GZ, AR/EN/FR)
Section: extra
Priority: optional
Maintainer: mizouh1984
Architecture: $ARCH
Homepage: https://github.com/mizouh1984/mizou1984backup
EOF

cat <<'EOF' > /tmp/ipk_build/CONTROL/postinst
#!/bin/sh
echo "mizou1984backup installed successfully! Restart Enigma2 GUI to activate."
exit 0
EOF
chmod 755 /tmp/ipk_build/CONTROL/postinst

echo "2.0" > /tmp/ipk_build/debian-binary
tar -czf /tmp/ipk_build/control.tar.gz -C /tmp/ipk_build/CONTROL .
tar -czf /tmp/ipk_build/data.tar.gz -C /tmp/ipk_build usr

(cd /tmp/ipk_build && ar -r "$IPK_FILE" debian-binary control.tar.gz data.tar.gz)
mv "/tmp/ipk_build/$IPK_FILE" "./$IPK_FILE"
rm -rf /tmp/ipk_build
echo "Built $IPK_FILE successfully!"
