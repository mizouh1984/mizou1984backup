# -*- coding: utf-8 -*-
from __future__ import print_function
import os
import json
from enigma import eConsoleAppContainer

FAVORITE_PLUGINS_FILE = os.path.join(os.path.dirname(__file__), "favorite_plugins.json")


def load_favorite_plugins():
    if not os.path.isfile(FAVORITE_PLUGINS_FILE):
        return []
    with open(FAVORITE_PLUGINS_FILE, "r") as handle:
        data = json.load(handle)
    return [item for item in data if item.get("enabled", True)]


def build_install_command(plugins_list):
    """
    Generates a single shell batch pipeline to install all favorite plugins
    on a fresh Enigma2 image (~10 minutes depending on internet speed).
    """
    cmds = ["opkg update"]
    for plugin in plugins_list:
        opkg_name = plugin.get("opkg_name", "").strip()
        ipk_url = plugin.get("ipk_url", "").strip()

        if ipk_url.startswith("http") and ipk_url.endswith(".sh"):
            cmds.append('wget -q --no-check-certificate "%s" -O - | /bin/sh' % ipk_url)
        elif ipk_url.startswith("http") and ipk_url.endswith(".ipk"):
            tmp_ipk = "/tmp/%s.ipk" % plugin.get("id", "pkg")
            cmds.append('wget -q --no-check-certificate "%s" -O "%s" && opkg install --force-overwrite "%s" && rm -f "%s"' % (ipk_url, tmp_ipk, tmp_ipk, tmp_ipk))
        elif opkg_name:
            cmds.append("opkg install --force-overwrite %s || true" % opkg_name)

    return " && ".join(cmds)


class BatchPluginInstaller(object):
    def __init__(self, on_output, on_finished):
        self.container = eConsoleAppContainer()
        self.on_output = on_output
        self.on_finished = on_finished
        self.container.dataAvail.append(self._handle_data)
        self.container.appClosed.append(self._handle_closed)

    def _handle_data(self, data):
        try:
            text = data.decode("utf-8", "ignore") if isinstance(data, bytes) else str(data)
            if self.on_output:
                self.on_output(text)
        except Exception:
            pass

    def _handle_closed(self, retval):
        if self.on_finished:
            self.on_finished(retval)

    def start(self, plugins_list=None):
        items = plugins_list if plugins_list is not None else load_favorite_plugins()
        cmd = build_install_command(items)
        self.container.execute("/bin/sh", "/bin/sh", "-c", cmd)
