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
try:
    from enigma import getDesktop, eTimer
except Exception:
    from enigma import getDesktop
    eTimer = None

try:
    from Tools import Notifications
except Exception:
    Notifications = None

try:
    from Screens.VirtualKeyBoard import VirtualKeyBoard
except Exception:
    VirtualKeyBoard = None

from . import PLUGIN_NAME, PLUGIN_VERSION, CLOUD_WORKER_URL
from .i18n import tr
from .scanner import (
    scan_system,
    summarize_scan,
    discover_installed_plugins,
    discover_installed_skins,
    format_size,
    save_backup_selection,
)
from .backup_engine import (
    smart_save,
    instant_restore,
    resolve_backup_dir,
    list_backups,
    inspect_archive,
    get_free_space_mb,
    read_last_log,
)
from .installer import load_favorite_plugins, BatchPluginInstaller
from .updater import check_for_update, apply_update
from .e2store_sync import sync_with_e2store
from .cloud_vault import (
    _normalize_worker_url,
    get_device_id,
    short_device_id,
    upload_encrypted_backup,
    check_cloud_backup,
    restore_from_cloud,
)

_ACTIVE_CLOUD_TIMERS = []


def _smart_notify(session, text, kind="info"):
    """Non-blocking toast notification during live TV viewing."""
    try:
        msg_type = MessageBox.TYPE_ERROR if kind == "error" else MessageBox.TYPE_INFO
        if Notifications is not None:
            Notifications.AddPopup(text, msg_type, 5, "mizou1984backup_popup")
            return
    except Exception:
        pass
    try:
        if session is not None:
            session.open(MessageBox, text, MessageBox.TYPE_INFO, timeout=4)
    except Exception:
        pass


_SKIN_XML_CACHE = None


def _get_effective_skin_res():
    mode = "auto"
    try:
        mode = config.plugins.mizou1984backup.skin_mode.value
    except Exception:
        pass
    if mode in ("fhd", "wqhd"):
        return mode
    try:
        if getDesktop(0).size().width() >= 2200:
            return "wqhd"
    except Exception:
        pass
    return "fhd"


def _load_screen_skin(screen_name):
    global _SKIN_XML_CACHE
    if _SKIN_XML_CACHE is None:
        skin_path = os.path.join(os.path.dirname(__file__), "skin.xml")
        if os.path.isfile(skin_path):
            with open(skin_path, "r") as f:
                _SKIN_XML_CACHE = f.read()
        else:
            _SKIN_XML_CACHE = ""
    content = _SKIN_XML_CACHE
    if content:
        res_mode = _get_effective_skin_res()
        target_name = screen_name
        if res_mode == "wqhd" and ('<screen name="%s_WQHD"' % screen_name) in content:
            target_name = "%s_WQHD" % screen_name

        marker = '<screen name="%s"' % target_name
        start = content.find(marker)
        if start != -1:
            end = content.find("</screen>", start) + len("</screen>")
            raw_skin = content[start:end]
            if target_name != screen_name:
                raw_skin = raw_skin.replace('name="%s"' % target_name, 'name="%s"' % screen_name, 1)
            return raw_skin
    return '<screen name="%s" position="center,center" size="1100,640" title="mizou1984backup"></screen>' % screen_name


class Mizou1984PinScreen(Screen):
    """
    Native Enigma2 remote-friendly 0-9 PIN entry dialog.
    Replaces InputBox(type=Input.PIN) which can silently close empty on OpenATV/OpenPLi/OpenBH.
    """
    def __init__(self, session, prompt_text=""):
        self.skin = _load_screen_skin("Mizou1984PinScreen")
        Screen.__init__(self, session)
        self.session = session
        self.pin_value = ""

        self["pin_title"] = Label(tr("pin_screen_title"))
        self["pin_prompt"] = Label(prompt_text or tr("cloud_pin_upload_prompt"))
        self["pin_display"] = Label("- - - -")
        self["pin_error"] = Label("")
        self["pin_hint"] = Label(tr("pin_hint"))
        self["key_red"] = Label(tr("key_back"))
        self["key_green"] = Label(tr("pin_key_confirm"))
        self["key_yellow"] = Label(tr("pin_key_del"))
        self["key_blue"] = Label(tr("pin_kbd_btn"))

        self["actions"] = ActionMap(
            ["OkCancelActions", "ColorActions", "NumberActions", "DirectionActions"],
            {
                "ok": self._confirm,
                "green": self._confirm,
                "cancel": self._cancel,
                "red": self._cancel,
                "yellow": self._backspace,
                "left": self._backspace,
                "blue": self._open_vkbd,
                "0": lambda: self._add_digit("0"),
                "1": lambda: self._add_digit("1"),
                "2": lambda: self._add_digit("2"),
                "3": lambda: self._add_digit("3"),
                "4": lambda: self._add_digit("4"),
                "5": lambda: self._add_digit("5"),
                "6": lambda: self._add_digit("6"),
                "7": lambda: self._add_digit("7"),
                "8": lambda: self._add_digit("8"),
                "9": lambda: self._add_digit("9"),
            },
            -1,
        )
        self._refresh_display()

    def _refresh_display(self):
        if self.pin_value:
            masked = " ".join(["*"] * len(self.pin_value))
            self["pin_display"].setText(tr("pin_digits_fmt") % (masked, len(self.pin_value)))
        else:
            self["pin_display"].setText("- - - -")

    def _add_digit(self, ch):
        if len(self.pin_value) < 16:
            self.pin_value += ch
            self["pin_error"].setText("")
            self._refresh_display()

    def _backspace(self):
        if self.pin_value:
            self.pin_value = self.pin_value[:-1]
            self["pin_error"].setText("")
            self._refresh_display()

    def _open_vkbd(self):
        if VirtualKeyBoard is not None:
            self.session.openWithCallback(
                self._on_vkbd_done,
                VirtualKeyBoard,
                title=tr("pin_screen_title"),
                text=self.pin_value,
            )

    def _on_vkbd_done(self, text):
        if text is not None:
            clean = str(text).strip()
            if clean:
                self.pin_value = clean[:16]
                self["pin_error"].setText("")
                self._refresh_display()

    def _confirm(self):
        clean = self.pin_value.strip()
        if len(clean) < 4:
            self["pin_error"].setText(tr("cloud_pin_short"))
            return
        self.close(clean)

    def _cancel(self):
        self.close(None)


class Mizou1984LogScreen(Screen):
    def __init__(self, session):
        self.skin = _load_screen_skin("Mizou1984LogScreen")
        Screen.__init__(self, session)
        self["log_title"] = Label(tr("logs_title"))
        self["log_text"] = Label("")
        self["key_red"] = Label(tr("key_back"))
        self["key_green"] = Label(tr("key_refresh"))

        self["actions"] = ActionMap(
            ["OkCancelActions", "ColorActions"],
            {
                "cancel": self.close,
                "red": self.close,
                "green": self.refresh_log,
            },
            -1,
        )
        self.refresh_log()

    def refresh_log(self):
        txt = read_last_log(config.plugins.mizou1984backup.backup_dir.value)
        self["log_text"].setText(txt if txt else tr("logs_empty"))


class Mizou1984SetupScreen(ConfigListScreen, Screen):
    def __init__(self, session):
        self.skin = _load_screen_skin("Mizou1984SetupScreen")
        Screen.__init__(self, session)
        self["setup_title"] = Label(tr("setup_title"))
        self["key_red"] = Label(tr("key_back"))
        self["key_green"] = Label(tr("key_save_cfg"))

        entries = [
            getConfigListEntry(tr("cfg_lang"), config.plugins.mizou1984backup.language),
            getConfigListEntry(tr("cfg_skin_mode"), config.plugins.mizou1984backup.skin_mode),
            getConfigListEntry(tr("cfg_preset"), config.plugins.mizou1984backup.backup_preset),
            getConfigListEntry(tr("cfg_dir"), config.plugins.mizou1984backup.backup_dir),
            getConfigListEntry(tr("cfg_format"), config.plugins.mizou1984backup.compression_format),
            getConfigListEntry(tr("cfg_epg"), config.plugins.mizou1984backup.safe_epg),
            getConfigListEntry(tr("cfg_autorestart"), config.plugins.mizou1984backup.auto_restart_gui),
            getConfigListEntry(tr("cfg_protect"), config.plugins.mizou1984backup.preserve_tuner_network),
            getConfigListEntry(tr("cfg_bouquets"), config.plugins.mizou1984backup.backup_bouquets),
            getConfigListEntry(tr("cfg_backup_plugins_ext"), config.plugins.mizou1984backup.backup_plugins_ext),
            getConfigListEntry(tr("cfg_backup_skins"), config.plugins.mizou1984backup.backup_skins),
            getConfigListEntry(tr("cfg_backup_softcams_full"), config.plugins.mizou1984backup.backup_softcams_full),
            getConfigListEntry(tr("cfg_autoupdate"), config.plugins.mizou1984backup.auto_update),
            getConfigListEntry(tr("cfg_e2store"), config.plugins.mizou1984backup.e2store_enabled),
            getConfigListEntry(tr("cfg_cdn"), config.plugins.mizou1984backup.use_jsdelivr_cdn),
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
        preset = config.plugins.mizou1984backup.backup_preset.value
        if preset != "custom":
            config.plugins.mizou1984backup.backup_dir.value = preset
        for x in self["config"].list:
            x[1].save()
        self.close(True)

    def key_cancel(self):
        for x in self["config"].list:
            x[1].cancel()
        self.close(False)


class Mizou1984PluginSelectorScreen(Screen):
    """
    Dynamic Plugins & Skins Selector (PluginSelectorScreen).
    OK: Toggle [✓]/[ ] | Blue: Select All / Unselect All | Yellow: Filter | Green: Save & Backup.
    """
    def __init__(self, session):
        self.skin = _load_screen_skin("Mizou1984PluginSelectorScreen")
        Screen.__init__(self, session)
        self.session = session
        self.filter_mode = "all"
        self.plugin_items = discover_installed_plugins()
        self.skin_items = discover_installed_skins()
        self.visible_items = []

        self["ps_title"] = Label(tr("ps_title"))
        self["ps_summary"] = Label("")
        self["ps_hint"] = Label(tr("ps_hint"))
        self["ps_list"] = MenuList([])
        self["key_red"] = Label(tr("key_back"))
        self["key_green"] = Label(tr("ps_save_backup"))
        self["key_yellow"] = Label("")
        self["key_blue"] = Label(tr("ps_toggle_all"))

        self["actions"] = ActionMap(
            ["OkCancelActions", "ColorActions", "DirectionActions"],
            {
                "ok": self.toggle_current,
                "cancel": self.exit_and_save,
                "red": self.exit_and_save,
                "green": self.save_and_start_backup,
                "yellow": self.cycle_filter,
                "blue": self.toggle_all_visible,
            },
            -1,
        )
        self._refresh_list()

    def _persist(self):
        p_map = {p["name"]: bool(p["selected"]) for p in self.plugin_items}
        s_map = {s["name"]: bool(s["selected"]) for s in self.skin_items}
        save_backup_selection(p_map, s_map, include_skin_extras=True)

    def _refresh_list(self, keep_idx=0):
        all_items = []
        if self.filter_mode in ("all", "plugin"):
            all_items.extend(self.plugin_items)
        if self.filter_mode in ("all", "skin"):
            all_items.extend(self.skin_items)
        self.visible_items = all_items

        entries = []
        for idx, item in enumerate(self.visible_items):
            mark = "[✓]" if item.get("selected") else "[ ]"
            if item.get("kind") == "skin":
                tag = "Skin"
            elif item.get("is_system"):
                tag = "System"
            else:
                tag = "Plugin"
            size_label = item.get("size_str") or format_size(item.get("size_bytes", 0))
            entries.append(("%s [%s] %s [%s]" % (mark, tag, item["name"], size_label), idx))
        if not entries:
            entries = [(tr("ps_empty"), None)]
        self["ps_list"].setList(entries)
        try:
            if keep_idx >= 0 and keep_idx < len(entries):
                self["ps_list"].moveToIndex(keep_idx)
        except Exception:
            pass

        p_cnt = sum(1 for p in self.plugin_items if p.get("selected"))
        s_cnt = sum(1 for s in self.skin_items if s.get("selected"))
        sel_bytes = (
            sum(p.get("size_bytes", 0) for p in self.plugin_items if p.get("selected"))
            + sum(s.get("size_bytes", 0) for s in self.skin_items if s.get("selected"))
        )
        base_summary = tr("ps_summary_fmt") % (p_cnt, s_cnt, self.filter_mode.upper())
        self["ps_summary"].setText("%s | %s" % (base_summary, format_size(sel_bytes)))
        self["key_yellow"].setText(tr("ps_filter_btn") % self.filter_mode.upper())

    def toggle_current(self):
        cur = self["ps_list"].getCurrent()
        if not cur or cur[1] is None:
            return
        idx = cur[1]
        self.visible_items[idx]["selected"] = not self.visible_items[idx]["selected"]
        self._persist()
        try:
            pos = self["ps_list"].getSelectionIndex()
        except Exception:
            pos = idx
        self._refresh_list(keep_idx=pos)

    def toggle_all_visible(self):
        if not self.visible_items:
            return
        any_unchecked = any(not item.get("selected") for item in self.visible_items)
        target_state = True if any_unchecked else False
        for item in self.visible_items:
            item["selected"] = target_state
        self._persist()
        self._refresh_list()

    def cycle_filter(self):
        order = ("all", "plugin", "skin")
        nxt = order[(order.index(self.filter_mode) + 1) % len(order)]
        self.filter_mode = nxt
        self._refresh_list()

    def save_and_start_backup(self):
        self._persist()
        self.close("backup")

    def exit_and_save(self):
        self._persist()
        self.close(None)


PluginSelectorScreen = Mizou1984PluginSelectorScreen


class Mizou1984BackupPickerScreen(Screen):
    def __init__(self, session):
        self.skin = _load_screen_skin("Mizou1984BackupPickerScreen")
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
        self["archive_info"] = Label("")
        self["key_red"] = Label(tr("key_back"))
        self["key_green"] = Label(tr("key_restore_sel"))
        self["key_yellow"] = Label(tr("key_toggle"))

        archive_entries = [
            ("%s (%s | %d KB)" % (a["name"], a["created_human"], a["size_kb"]), a) for a in self.archives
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
            self["archive_info"].setText(tr("no_backups"))
            return
        meta = cur[1]
        self.selected_archive = meta["path"]
        self["archive_info"].setText(
            tr("archive_card_fmt")
            % (
                meta.get("created_human", "---"),
                meta.get("image_info", "---"),
                meta.get("channels_count", 0),
                meta.get("format", "tar.gz"),
                "ON" if meta.get("epg_included") else "OFF",
                meta.get("raw_kb", meta.get("size_kb", 0)),
                meta.get("size_kb", 0),
                meta.get("ratio_pct", 0),
            )
        )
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
            _smart_notify(self.session, res.get("error", "Restore error"), "error")
            return
        _smart_notify(self.session, tr("notify_restore_ok") % (res["restored_files"], res["elapsed_sec"]))
        if config.plugins.mizou1984backup.auto_restart_gui.value:
            msg = tr("restore_restart_prompt") % (res["elapsed_sec"], res["restored_files"])
            self.session.openWithCallback(self._restart_after_restore, MessageBox, msg, MessageBox.TYPE_YESNO)

    def _restart_after_restore(self, answer):
        if answer:
            self.session.open(TryQuitMainloop, 3)


class Mizou1984InstallerScreen(Screen):
    def __init__(self, session):
        self.skin = _load_screen_skin("Mizou1984InstallerScreen")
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
    def __init__(self, session):
        self.skin = _load_screen_skin("Mizou1984MainScreen")
        Screen.__init__(self, session)
        self.session = session
        self["header_title"] = Label("")
        self["version_label"] = Label("")
        self["status_banner"] = Label("")
        self["op_progress"] = ProgressBar()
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
                "yellow": self.do_install_favorites,
                "blue": self.do_check_update,
                "0": self.do_check_update,
                "info": self.open_logs,
                "menu": self.open_setup,
            },
            -1,
        )
        self._update_prompt_shown = False
        self.refresh_ui()
        if config.plugins.mizou1984backup.auto_update.value:
            self.onLayoutFinish.append(self._schedule_startup_update_check)

    def _schedule_startup_update_check(self):
        if eTimer is not None:
            try:
                self._autoupdate_timer = eTimer()
                try:
                    self._autoupdate_timer.callback.append(self.silent_update_notice)
                except Exception:
                    self._autoupdate_timer_conn = self._autoupdate_timer.timeout.connect(self.silent_update_notice)
                self._autoupdate_timer.start(180, True)
                return
            except Exception:
                pass
        self.silent_update_notice()

    def refresh_ui(self):
        bdir = resolve_backup_dir(config.plugins.mizou1984backup.backup_dir.value)
        free_mb = get_free_space_mb(bdir)
        py_ver = "Py%d.%d" % (sys.version_info[0], sys.version_info[1])
        fmt = config.plugins.mizou1984backup.compression_format.value.upper()
        res_label = "WQHD" if _get_effective_skin_res() == "wqhd" else "Full-HD"

        self["header_title"].setText(tr("app_title"))
        self["version_label"].setText("v%s | %s | %d MB Free" % (PLUGIN_VERSION, py_ver, free_mb))
        self["status_banner"].setText(tr("storage_banner") % (bdir, free_mb, fmt, res_label))
        self["op_progress"].setValue(0)

        entries = [
            (tr("menu_scan"), "scan"),
            (tr("menu_save"), "save"),
            (tr("menu_plugin_selector"), "plugin_selector"),
            (tr("menu_picker"), "picker"),
            (tr("menu_restore_fast"), "restore"),
            (tr("menu_install"), "install"),
            (tr("menu_logs"), "logs"),
            (tr("menu_e2store"), "e2store"),
            (tr("menu_update"), "update"),
            (tr("menu_setup"), "setup"),
            (tr("menu_cloud_upload"), "cloud_upload"),
            (tr("menu_cloud_0h"), "cloud_0h"),
            (tr("menu_skin_mode") % res_label, "toggle_skin"),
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
        latest_meta = (
            "%s (%d KB, -%s%% | %d ch)"
            % (archives[0]["created_human"], archives[0]["size_kb"], archives[0]["ratio_pct"], archives[0]["channels_count"])
            if archives
            else "---"
        )
        res_label = "WQHD 4K" if _get_effective_skin_res() == "wqhd" else "Full-HD 1080p"
        return (
            "mizou1984backup v%s (Python 3 · %s)\n\n"
            "Device ID: %s\n"
            "Latest Archive: %s\n"
            "Info: %s\n"
            "Saved Archives: %d | Plugins Queue: %d\n\n"
            "- Item 10: OpenSSL PIN Encrypt & Cloud Upload.\n"
            "- 0H Cloud Restore: Auto-detect Hardware Device ID & decrypt locally."
        ) % (PLUGIN_VERSION, res_label, short_device_id(), latest, latest_meta, len(archives), len(load_favorite_plugins()))

    def silent_update_notice(self):
        if getattr(self, "_update_prompt_shown", False):
            return
        info = check_for_update()
        if info.get("ok") and info.get("has_update"):
            self._update_prompt_shown = True
            self._pending_update = info
            self["version_label"].setText("v%s -> v%s" % (PLUGIN_VERSION, info["remote_version"]))
            prompt = tr("update_available") % (info["remote_version"], info.get("changelog", ""))
            self["detail_box"].setText(prompt)
            self.session.openWithCallback(self._confirm_update, MessageBox, prompt, MessageBox.TYPE_YESNO)

    def run_selected(self):
        cur = self["menu_list"].getCurrent()
        if not cur:
            return
        act = cur[1]
        if act == "scan":
            self.do_scan()
        elif act == "save":
            self.do_smart_save()
        elif act == "plugin_selector":
            self.open_plugin_selector()
        elif act == "picker":
            self.session.open(Mizou1984BackupPickerScreen)
        elif act == "restore":
            self.do_instant_restore()
        elif act == "install":
            self.do_install_favorites()
        elif act == "logs":
            self.open_logs()
        elif act == "e2store":
            self.do_e2store_sync()
        elif act == "update":
            self.do_check_update()
        elif act == "setup":
            self.open_setup()
        elif act == "cloud_upload":
            self.do_cloud_upload()
        elif act == "cloud_0h":
            self.do_cloud_0h_restore()
        elif act == "toggle_skin":
            self.do_toggle_skin_mode()

    def do_toggle_skin_mode(self):
        cur = _get_effective_skin_res()
        next_mode = "fhd" if cur == "wqhd" else "wqhd"
        config.plugins.mizou1984backup.skin_mode.value = next_mode
        config.plugins.mizou1984backup.skin_mode.save()
        label = "WQHD" if next_mode == "wqhd" else "Full-HD"
        _smart_notify(self.session, tr("skin_switched_fmt") % label)
        self.close("reopen_skin")

    def open_plugin_selector(self):
        self.session.openWithCallback(self._on_plugin_selector_done, Mizou1984PluginSelectorScreen)

    def _on_plugin_selector_done(self, action):
        self.refresh_ui()
        if action == "backup":
            self.do_smart_save()

    def open_setup(self):
        self.session.openWithCallback(lambda _saved: self.refresh_ui(), Mizou1984SetupScreen)

    def open_logs(self):
        self.session.open(Mizou1984LogScreen)

    def do_scan(self):
        self["op_progress"].setValue(35)
        items = scan_system(
            include_channels=config.plugins.mizou1984backup.backup_bouquets.value,
            include_plugins=config.plugins.mizou1984backup.backup_plugins_ext.value,
            include_skins=config.plugins.mizou1984backup.backup_skins.value,
            include_softcams=config.plugins.mizou1984backup.backup_softcams_full.value,
        )
        summary = summarize_scan(items)
        self["op_progress"].setValue(100)
        cats = summary.get("by_category", {})
        cat_line = " | ".join(["%s:%d" % (k, v) for k, v in sorted(cats.items())])
        lines = [
            tr("scan_done") % (summary["total_files"], summary["total_bytes"] // 1024),
            cat_line,
            "----------------------------------------",
        ]
        for item in items[:13]:
            lines.append("[%s] %s" % (item["category"], item["path"]))
        self["detail_box"].setText("\n".join(lines))

    def do_smart_save(self):
        self["op_progress"].setValue(25)
        res = smart_save(
            backup_dir=config.plugins.mizou1984backup.backup_dir.value,
            include_channels=config.plugins.mizou1984backup.backup_bouquets.value,
            protect_hardware=config.plugins.mizou1984backup.preserve_tuner_network.value,
            compression_format=config.plugins.mizou1984backup.compression_format.value,
            include_epg=config.plugins.mizou1984backup.safe_epg.value,
            include_plugins=config.plugins.mizou1984backup.backup_plugins_ext.value,
            include_skins=config.plugins.mizou1984backup.backup_skins.value,
            include_softcams=config.plugins.mizou1984backup.backup_softcams_full.value,
        )
        if not res.get("ok"):
            self["op_progress"].setValue(0)
            err = res.get("error", "Unknown error")
            self["detail_box"].setText("ERROR: %s" % err)
            _smart_notify(self.session, tr("notify_save_fail") % err, "error")
            return

        self["op_progress"].setValue(100)
        self["detail_box"].setText(
            tr("save_done")
            % (
                res["format"].upper(),
                res["elapsed_sec"],
                res["archive_path"],
                res["raw_kb"],
                res["compressed_kb"],
                res["ratio_pct"],
                res["files_count"],
                res["channels_count"],
                "ON" if res["epg_included"] else "OFF",
            )
        )
        _smart_notify(self.session, tr("notify_save_ok") % (res["format"].upper(), res["compressed_kb"], res["files_count"]))

    def do_instant_restore(self):
        self["op_progress"].setValue(35)
        protect = config.plugins.mizou1984backup.preserve_tuner_network.value
        res = instant_restore(
            backup_dir=config.plugins.mizou1984backup.backup_dir.value,
            protect_hardware=protect,
        )
        if not res.get("ok"):
            self["op_progress"].setValue(0)
            _smart_notify(self.session, res.get("error", "Restore error"), "error")
            return

        self["op_progress"].setValue(100)
        self["detail_box"].setText(
            tr("restore_done")
            % (
                res["elapsed_sec"],
                res["restored_files"],
                res["merged_settings"],
                "YES" if res.get("epg_loaded") else "NO",
                res["preserved_settings"],
            )
        )
        _smart_notify(self.session, tr("notify_restore_ok") % (res["restored_files"], res["elapsed_sec"]))
        if config.plugins.mizou1984backup.auto_restart_gui.value:
            prompt = tr("restore_restart_prompt") % (res["elapsed_sec"], res["restored_files"])
            self.session.openWithCallback(self._restart_gui, MessageBox, prompt, MessageBox.TYPE_YESNO)

    def do_install_favorites(self):
        self.session.open(Mizou1984InstallerScreen)

    def do_e2store_sync(self):
        self["op_progress"].setValue(50)
        res = sync_with_e2store(config.plugins.mizou1984backup.backup_dir.value)
        self["op_progress"].setValue(100)
        self["detail_box"].setText(tr("e2store_done") % res.get("status", ""))

    def do_check_update(self):
        self["op_progress"].setValue(35)
        info = check_for_update()
        if not info.get("ok"):
            self["op_progress"].setValue(0)
            err_msg = "Update Error: %s" % info.get("error")
            self["detail_box"].setText(err_msg)
            self.session.open(MessageBox, err_msg, MessageBox.TYPE_ERROR)
            return
        self["op_progress"].setValue(100)
        if not info.get("has_update"):
            up_msg = tr("update_up_to_date") % info["current_version"]
            self["detail_box"].setText(up_msg)
            self.session.open(MessageBox, up_msg, MessageBox.TYPE_INFO)
            return
        self._pending_update = info
        prompt = tr("update_available") % (info["remote_version"], info.get("changelog", ""))
        self["detail_box"].setText(prompt)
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

    def _prompt_pin(self, title_text, callback):
        self.session.openWithCallback(callback, Mizou1984PinScreen, prompt_text=title_text)

    def do_cloud_upload(self):
        bdir = config.plugins.mizou1984backup.backup_dir.value
        archives = list_backups(bdir)
        if not archives:
            self["detail_box"].setText(tr("cloud_no_local_archive"))
            self.do_smart_save()
            archives = list_backups(bdir)
            if not archives:
                self.session.open(MessageBox, tr("notify_save_fail") % "No local backup created", MessageBox.TYPE_ERROR)
                return
        self._pending_cloud_archive = archives[0]
        self._prompt_pin(tr("cloud_pin_upload_prompt"), self._on_upload_pin_entered)

    def _on_upload_pin_entered(self, pin):
        if pin is None or not str(pin).strip():
            self["op_progress"].setValue(0)
            self["detail_box"].setText(tr("pin_cancelled"))
            return
        clean_pin = str(pin).strip()
        if len(clean_pin) < 4:
            self.session.open(MessageBox, tr("cloud_pin_short"), MessageBox.TYPE_ERROR)
            return

        self["op_progress"].setValue(45)
        self["detail_box"].setText(tr("cloud_uploading_wait"))

        if eTimer is not None:
            try:
                self._cloud_timer = eTimer()
                try:
                    self._cloud_timer.callback.append(lambda: self._execute_cloud_upload(clean_pin))
                except Exception:
                    self._cloud_timer_conn = self._cloud_timer.timeout.connect(lambda: self._execute_cloud_upload(clean_pin))
                self._cloud_timer.start(60, True)
                return
            except Exception:
                pass
        self._execute_cloud_upload(clean_pin)

    def _execute_cloud_upload(self, clean_pin):
        worker_url = _normalize_worker_url(CLOUD_WORKER_URL)
        arch = getattr(self, "_pending_cloud_archive", None)
        res = upload_encrypted_backup(
            worker_url=worker_url,
            archive_path=arch["path"] if arch else None,
            pin=clean_pin,
            backup_dir=config.plugins.mizou1984backup.backup_dir.value,
            image_info=arch.get("image_info", "") if arch else "",
        )
        if not res.get("ok"):
            self["op_progress"].setValue(0)
            err_msg = tr("cloud_upload_fail") % res.get("error", "Upload error")
            self["detail_box"].setText(err_msg)
            _smart_notify(self.session, err_msg, "error")
            self.session.open(MessageBox, err_msg, MessageBox.TYPE_ERROR)
            return

        self["op_progress"].setValue(100)
        ok_msg = tr("cloud_upload_ok") % (res["short_id"], res["size_kb"])
        if res.get("size_mb") is not None and res.get("transport"):
            ok_msg += "\n%.2f MB (%s · 300s)" % (res["size_mb"], res["transport"])
        self["detail_box"].setText(ok_msg)
        _smart_notify(self.session, ok_msg)
        self.session.open(MessageBox, ok_msg, MessageBox.TYPE_INFO)

    def do_cloud_0h_restore(self):
        run_cloud_0h_restore_flow(self.session, on_done_text=self["detail_box"].setText, progress_bar=self["op_progress"])

    def _restart_gui(self, answer):
        if answer:
            self.session.open(TryQuitMainloop, 3)


def run_cloud_0h_restore_flow(session, worker_url=None, on_done_text=None, progress_bar=None):
    wurl = _normalize_worker_url(worker_url or CLOUD_WORKER_URL)
    if progress_bar is not None:
        progress_bar.setValue(25)
    check = check_cloud_backup(wurl)
    if not check.get("ok") or not check.get("found"):
        if progress_bar is not None:
            progress_bar.setValue(0)
        msg = check.get("error") or (tr("cloud_not_found") % check.get("short_id", "---"))
        if on_done_text:
            on_done_text(msg)
        _smart_notify(session, msg, "error")
        session.open(MessageBox, msg, MessageBox.TYPE_ERROR)
        return

    def _run_restore(clean_pin):
        res = restore_from_cloud(
            worker_url=wurl,
            pin=clean_pin,
            backup_dir=config.plugins.mizou1984backup.backup_dir.value,
            protect_hardware=config.plugins.mizou1984backup.preserve_tuner_network.value,
            archive_meta=check,
        )
        if not res.get("ok"):
            if progress_bar is not None:
                progress_bar.setValue(0)
            err = res.get("error", "Decrypt/Restore failed")
            if on_done_text:
                on_done_text(err)
            _smart_notify(session, err, "error")
            session.open(MessageBox, err, MessageBox.TYPE_ERROR)
            return
        if progress_bar is not None:
            progress_bar.setValue(100)
        ok_txt = tr("cloud_restore_ok") % (res["restored_files"], res["elapsed_sec"])
        if on_done_text:
            on_done_text(ok_txt)
        _smart_notify(session, ok_txt)
        prompt = tr("restore_restart_prompt") % (res["elapsed_sec"], res["restored_files"])
        session.openWithCallback(lambda ans: session.open(TryQuitMainloop, 3) if ans else None, MessageBox, prompt, MessageBox.TYPE_YESNO)

    def _on_pin(pin):
        if pin is None or not str(pin).strip():
            if progress_bar is not None:
                progress_bar.setValue(0)
            if on_done_text:
                on_done_text(tr("pin_cancelled"))
            return
        clean_pin = str(pin).strip()
        if len(clean_pin) < 4:
            session.open(MessageBox, tr("cloud_pin_short"), MessageBox.TYPE_ERROR)
            return
        if progress_bar is not None:
            progress_bar.setValue(65)
        if on_done_text:
            on_done_text(tr("cloud_restoring_wait"))

        if eTimer is not None:
            try:
                t = eTimer()
                _ACTIVE_CLOUD_TIMERS.append(t)
                def _fire():
                    try:
                        if t in _ACTIVE_CLOUD_TIMERS:
                            _ACTIVE_CLOUD_TIMERS.remove(t)
                    except Exception:
                        pass
                    _run_restore(clean_pin)
                try:
                    t.callback.append(_fire)
                except Exception:
                    t._conn = t.timeout.connect(_fire)
                t.start(60, True)
                return
            except Exception:
                pass
        _run_restore(clean_pin)

    prompt_txt = tr("cloud_pin_restore_prompt") % check.get("size_kb", 0)
    session.openWithCallback(_on_pin, Mizou1984PinScreen, prompt_text=prompt_txt)


def main(session, **kwargs):
    def _on_close(action=None):
        if action == "reopen_skin":
            main(session)
    session.openWithCallback(_on_close, Mizou1984MainScreen)


def Plugins(**kwargs):
    return [
        PluginDescriptor(
            name=PLUGIN_NAME,
            description="E2Store Smart Backup & Cloud Vault (Py3 · FHD/4K · R2 · PIN) v%s" % PLUGIN_VERSION,
            where=[PluginDescriptor.WHERE_PLUGINMENU, PluginDescriptor.WHERE_EXTENSIONSMENU],
            icon="plugin.png",
            fnc=main,
        )
    ]
