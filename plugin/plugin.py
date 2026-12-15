# -*- coding: utf-8 -*-
from __future__ import print_function
import os
import sys
from Plugins.Plugin import PluginDescriptor
from Screens.Screen import Screen
from Screens.MessageBox import MessageBox
from Screens.Standby import TryQuitMainloop
from Components.ActionMap import ActionMap
from Components.Label import Label
from Components.MenuList import MenuList
from Components.ProgressBar import ProgressBar
from Components.ConfigList import ConfigListScreen
from Components.config import config, getConfigListEntry
from enigma import getDesktop

from . import PLUGIN_NAME, PLUGIN_VERSION
from .i18n import tr
from .scanner import scan_system, summarize_scan
from .backup_engine import (
    smart_save,
    instant_restore,
    resolve_backup_dir,
    list_backups,
    inspect_archive,
    get_free_space_mb,
)
from .installer import load_favorite_plugins, BatchPluginInstaller
from .updater import check_for_update, apply_update


def _load_screen_skin(screen_name):
    skin_path = os.path.join(os.path.dirname(__file__), "skin.xml")
    if os.path.isfile(skin_path):
        with open(skin_path, "r") as f:
            content = f.read()
        marker = '<screen name="%s"' % screen_name
        start = content.find(marker)
        if start != -1:
            end = content.find("</screen>", start) + len("</screen>")
            raw_skin = content[start:end]
            # Auto-scale down cleanly on 1280x720 HD skins
            if getDesktop(0).size().width() < 1600 and screen_name == "Mizou1984MainScreen":
                raw_skin = raw_skin.replace('size="1520,880"', 'size="1180,660"')
            return raw_skin
    return '<screen name="%s" position="center,center" size="1100,640" title="mizou1984backup"></screen>' % screen_name


class Mizou1984SetupScreen(ConfigListScreen, Screen):
    skin = _load_screen_skin("Mizou1984SetupScreen")

    def __init__(self, session):
        Screen.__init__(self, session)
        self["setup_title"] = Label(tr("setup_title"))
        self["key_red"] = Label(tr("key_back"))
        self["key_green"] = Label(tr("key_save_cfg"))

        entries = [
            getConfigListEntry(tr("cfg_lang"), config.plugins.mizou1984backup.language),
            getConfigListEntry(tr("cfg_dir"), config.plugins.mizou1984backup.backup_dir),
            getConfigListEntry(tr("cfg_autoupdate"), config.plugins.mizou1984backup.auto_update),
            getConfigListEntry(tr("cfg_protect"), config.plugins.mizou1984backup.preserve_tuner_network),
            getConfigListEntry(tr("cfg_bouquets"), config.plugins.mizou1984backup.backup_bouquets),
        ]
        ConfigListScreen.__init__(self, entries, session=session)
        self["actions"] = ActionMap(
            ["OkCancelActions", "ColorActions"],
            {
                "cancel": self.key_cancel,
                "red": self.key_cancel,
                "green": self.key_save,
            },
            -1,
        )

    def key_save(self):
        for x in self["config"].list:
            x[1].save()
        self.close(True)

    def key_cancel(self):
        for x in self["config"].list:
            x[1].cancel()
        self.close(False)


class Mizou1984BackupPickerScreen(Screen):
    skin = _load_screen_skin("Mizou1984BackupPickerScreen")

    def __init__(self, session):
        Screen.__init__(self, session)
        self.session = session
        self.archives = list_backups(config.plugins.mizou1984backup.backup_dir.value)
        self.selected_archive = None
        self.manifest_items = []
        self.active_pane = "left"

        self["picker_title"] = Label(tr("picker_title"))
        self["picker_hint"] = Label(tr("picker_hint_left"))
        self["pane_left_label"] = Label(tr("pane_left_label"))
        self["pane_right_label"] = Label(tr("pane_right_label"))
        self["key_red"] = Label(tr("key_back"))
        self["key_green"] = Label(tr("key_restore_sel"))
        self["key_yellow"] = Label(tr("key_toggle"))

        archive_entries = [
            ("%s (%d KB)" % (a["name"], a["size_kb"]), a["path"]) for a in self.archives
        ]
        if not archive_entries:
            archive_entries = [(tr("no_backups"), None)]

        self["archive_list"] = MenuList(archive_entries)
        self["file_list"] = MenuList([])

        self["actions"] = ActionMap(
            ["OkCancelActions", "ColorActions", "DirectionActions"],
            {
                "ok": self.on_ok,
                "cancel": self.close,
                "red": self.close,
                "green": self.do_restore_selected,
                "yellow": self.toggle_current_file,
                "up": self.move_up,
                "down": self.move_down,
                "left": self.focus_left_pane,
                "right": self.focus_right_pane,
            },
            -1,
        )
        self.onLayoutFinish.append(self._init_panes)

    def _init_panes(self):
        self.load_selected_archive()
        self.focus_left_pane()

    def focus_left_pane(self):
        self.active_pane = "left"
        try:
            self["archive_list"].selectionEnabled(1)
            self["file_list"].selectionEnabled(0)
        except Exception:
            pass
        self["picker_hint"].setText(tr("picker_hint_left"))

    def focus_right_pane(self):
        if not self.manifest_items:
            return
        self.active_pane = "right"
        try:
            self["archive_list"].selectionEnabled(0)
            self["file_list"].selectionEnabled(1)
        except Exception:
            pass
        self["picker_hint"].setText(tr("picker_hint_right"))

    def move_up(self):
        if self.active_pane == "right":
            self["file_list"].up()
        else:
            self["archive_list"].up()
            self.load_selected_archive()

    def move_down(self):
        if self.active_pane == "right":
            self["file_list"].down()
        else:
            self["archive_list"].down()
            self.load_selected_archive()

    def load_selected_archive(self):
        cur = self["archive_list"].getCurrent()
        if not cur or not cur[1]:
            self.manifest_items = []
            self["file_list"].setList([])
            return
        self.selected_archive = cur[1]
        manifest = inspect_archive(self.selected_archive)
        if not manifest:
            self.manifest_items = []
            self["file_list"].setList([])
            return
        raw_items = manifest.get("items", [])
        self.manifest_items = [
            {"path": item["path"], "category": item.get("category", "file"), "checked": True}
            for item in raw_items
        ]
        self._refresh_file_list()

    def _refresh_file_list(self):
        entries = []
        for idx, item in enumerate(self.manifest_items):
            mark = "[x]" if item["checked"] else "[ ]"
            entries.append(("%s [%s] %s" % (mark, item["category"], item["path"]), idx))
        self["file_list"].setList(entries)

    def toggle_current_file(self):
        if self.active_pane != "right":
            self.focus_right_pane()
            return
        cur = self["file_list"].getCurrent()
        if not cur:
            return
        idx = cur[1]
        self.manifest_items[idx]["checked"] = not self.manifest_items[idx]["checked"]
        self._refresh_file_list()

    def on_ok(self):
        if self.active_pane == "left":
            self.load_selected_archive()
            self.focus_right_pane()
        else:
            self.toggle_current_file()

    def do_restore_selected(self):
        if not self.selected_archive:
            return
        chosen = [i["path"] for i in self.manifest_items if i["checked"]]
        protect = config.plugins.mizou1984backup.preserve_tuner_network.value
        res = instant_restore(
            archive_path=self.selected_archive,
            backup_dir=config.plugins.mizou1984backup.backup_dir.value,
            selected_paths=chosen if chosen else None,
            protect_hardware=protect,
        )
        if not res.get("ok"):
            self.session.open(MessageBox, res.get("error", "Restore error"), MessageBox.TYPE_ERROR)
            return
        msg = tr("restore_restart_prompt") % (
            res["elapsed_sec"],
            res["restored_files"],
            res["merged_settings"],
        )
        self.session.openWithCallback(self._restart_after_restore, MessageBox, msg, MessageBox.TYPE_YESNO)

    def _restart_after_restore(self, answer):
        if answer:
            self.session.open(TryQuitMainloop, 3)


class Mizou1984InstallerScreen(Screen):
    skin = _load_screen_skin("Mizou1984InstallerScreen")

    def __init__(self, session):
        Screen.__init__(self, session)
        self.session = session
        self.plugins = load_favorite_plugins()
        self.log_lines = []

        self["inst_title"] = Label(tr("installing_title"))
        self["inst_banner"] = Label(tr("installing_banner"))
        self["inst_progress"] = ProgressBar()
        self["inst_log"] = Label("")
        self["key_red"] = Label(tr("key_back"))

        self["actions"] = ActionMap(
            ["OkCancelActions", "ColorActions"],
            {"cancel": self.close, "red": self.close},
            -1,
        )
        self.onLayoutFinish.append(self.start_install)

    def start_install(self):
        self["inst_progress"].setValue(10)
        self.batch_installer = BatchPluginInstaller(
            on_output=self._append_log,
            on_finished=self._on_done,
        )
        self.batch_installer.start(self.plugins)

    def _append_log(self, text):
        self.log_lines.append(text.strip())
        self["inst_log"].setText("\n".join(self.log_lines[-16:]))
        self["inst_progress"].setValue(60)

    def _on_done(self, retval):
        self["inst_progress"].setValue(100)
        self["inst_banner"].setText(tr("install_finished") % retval)


class Mizou1984MainScreen(Screen):
    skin = _load_screen_skin("Mizou1984MainScreen")

    def __init__(self, session):
        Screen.__init__(self, session)
        self.session = session
        self["header_title"] = Label("")
        self["version_label"] = Label("")
        self["status_banner"] = Label("")
        self["menu_list"] = MenuList([])
        self["detail_box"] = Label("")
        self["key_red"] = Label("")
        self["key_green"] = Label("")
        self["key_yellow"] = Label("")
        self["key_blue"] = Label("")
        self["key_autoupdate"] = Label("")

        self["actions"] = ActionMap(
            ["OkCancelActions", "ColorActions", "MenuActions", "NumberActions", "EPGSelectActions"],
            {
                "ok": self.run_selected,
                "cancel": self.close,
                "red": self.close,
                "green": self.do_smart_save,
                "yellow": self.do_instant_restore,
                "blue": self.do_install_favorites,
                "0": self.do_check_update,
                "info": self.do_check_update,
                "menu": self.open_setup,
            },
            -1,
        )
        self.refresh_ui()
        if config.plugins.mizou1984backup.auto_update.value:
            self.onLayoutFinish.append(self.silent_update_notice)

    def refresh_ui(self):
        bdir = resolve_backup_dir(config.plugins.mizou1984backup.backup_dir.value)
        free_mb = get_free_space_mb(bdir)
        py_ver = "Py%d" % sys.version_info[0]
        self["header_title"].setText(tr("app_title"))
        self["version_label"].setText("v%s | %s | %d MB Free" % (PLUGIN_VERSION, py_ver, free_mb))
        self["status_banner"].setText(tr("storage_banner") % bdir)

        entries = [
            (tr("menu_scan"), "scan"),
            (tr("menu_save"), "save"),
            (tr("menu_picker"), "picker"),
            (tr("menu_restore_fast"), "restore"),
            (tr("menu_install"), "install"),
            (tr("menu_update"), "update"),
            (tr("menu_setup"), "setup"),
        ]
        self["menu_list"].setList(entries)
        self["key_red"].setText(tr("key_red"))
        self["key_green"].setText(tr("key_green"))
        self["key_yellow"].setText(tr("key_yellow"))
        self["key_blue"].setText(tr("key_blue"))
        self["key_autoupdate"].setText(tr("key_autoupdate"))
        self["detail_box"].setText(self._overview_text())

    def _overview_text(self):
        archives = list_backups(config.plugins.mizou1984backup.backup_dir.value)
        latest = archives[0]["name"] if archives else "---"
        return (
            "mizou1984backup v%s\n\n"
            "Latest Backup: %s\n"
            "Saved Archives: %d\n"
            "Favorite Plugins Queue: %d\n\n"
            "- Full Backup: Tuner (Nims/satellites.xml), Network/WiFi, Root Passwords.\n"
            "- Scans ALL API keys, Xtreamity, EStalker, XKlass, oscam.server, SoftCam.Key & Channels."
        ) % (PLUGIN_VERSION, latest, len(archives), len(load_favorite_plugins()))

    def silent_update_notice(self):
        info = check_for_update()
        if info.get("ok") and info.get("has_update"):
            self["version_label"].setText("v%s -> v%s Available!" % (PLUGIN_VERSION, info["remote_version"]))

    def run_selected(self):
        cur = self["menu_list"].getCurrent()
        if not cur:
            return
        act = cur[1]
        if act == "scan":
            self.do_scan()
        elif act == "save":
            self.do_smart_save()
        elif act == "picker":
            self.session.open(Mizou1984BackupPickerScreen)
        elif act == "restore":
            self.do_instant_restore()
        elif act == "install":
            self.do_install_favorites()
        elif act == "update":
            self.do_check_update()
        elif act == "setup":
            self.open_setup()

    def open_setup(self):
        self.session.openWithCallback(lambda _saved: self.refresh_ui(), Mizou1984SetupScreen)

    def do_scan(self):
        items = scan_system(include_channels=config.plugins.mizou1984backup.backup_bouquets.value)
        summary = summarize_scan(items)
        cats = summary.get("by_category", {})
        cat_line = " | ".join(["%s:%d" % (k, v) for k, v in sorted(cats.items())])
        lines = [
            tr("scan_done") % (summary["total_files"], summary["total_bytes"] // 1024),
            cat_line,
            "----------------------------------------",
        ]
        for item in items[:14]:
            lines.append("[%s] %s" % (item["category"], item["path"]))
        self["detail_box"].setText("\n".join(lines))

    def do_smart_save(self):
        res = smart_save(
            backup_dir=config.plugins.mizou1984backup.backup_dir.value,
            include_channels=config.plugins.mizou1984backup.backup_bouquets.value,
            protect_hardware=config.plugins.mizou1984backup.preserve_tuner_network.value,
        )
        self["detail_box"].setText(
            tr("save_done")
            % (
                res["elapsed_sec"],
                res["archive_path"],
                res["files_count"],
                res["settings_exported"],
                res.get("api_keys_exported", 0),
            )
        )

    def do_instant_restore(self):
        protect = config.plugins.mizou1984backup.preserve_tuner_network.value
        res = instant_restore(
            backup_dir=config.plugins.mizou1984backup.backup_dir.value,
            protect_hardware=protect,
        )
        if not res.get("ok"):
            self.session.open(MessageBox, res.get("error", "Restore error"), MessageBox.TYPE_ERROR)
            return
        self["detail_box"].setText(
            tr("restore_done")
            % (
                res["elapsed_sec"],
                res["restored_files"],
                res["merged_settings"],
                res["preserved_settings"],
            )
        )
        if not protect:
            prompt = tr("restore_restart_prompt") % (
                res["elapsed_sec"],
                res["restored_files"],
                res["merged_settings"],
            )
            self.session.openWithCallback(self._restart_gui, MessageBox, prompt, MessageBox.TYPE_YESNO)

    def do_install_favorites(self):
        self.session.open(Mizou1984InstallerScreen)

    def do_check_update(self):
        info = check_for_update()
        if not info.get("ok"):
            self["detail_box"].setText("GitHub Error: %s" % info.get("error"))
            return
        if not info.get("has_update"):
            self["detail_box"].setText(tr("update_up_to_date") % info["current_version"])
            return
        self._pending_update = info
        prompt = tr("update_available") % (info["remote_version"], info.get("changelog", ""))
        self.session.openWithCallback(self._confirm_update, MessageBox, prompt, MessageBox.TYPE_YESNO)

    def _confirm_update(self, answer):
        if answer and hasattr(self, "_pending_update"):
            res = apply_update(self._pending_update)
            if res.get("ok"):
                self.session.openWithCallback(
                    self._restart_gui,
                    MessageBox,
                    tr("restart_prompt") % res.get("version"),
                    MessageBox.TYPE_YESNO,
                )
            else:
                self.session.open(MessageBox, "Update failed: %s" % res.get("error"), MessageBox.TYPE_ERROR)

    def _restart_gui(self, answer):
        if answer:
            self.session.open(TryQuitMainloop, 3)


def main(session, **kwargs):
    session.open(Mizou1984MainScreen)


def Plugins(**kwargs):
    return [
        PluginDescriptor(
            name=PLUGIN_NAME,
            description="Smart Backup, 2s Key/Playlist Restore & Favorite Plugin Installer (v%s)" % PLUGIN_VERSION,
            where=[PluginDescriptor.WHERE_PLUGINMENU, PluginDescriptor.WHERE_EXTENSIONSMENU],
            icon="plugin.png",
            fnc=main,
        )
    ]
