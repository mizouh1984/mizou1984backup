# -*- coding: utf-8 -*-
from __future__ import print_function
from Components.config import config

TRANSLATIONS = {
    "ar": {
        "app_title": "mizou1984backup — النسخ الاحتياطي الذكي الشامل",
        "menu_scan": "1. الفحص التلقائي الشامل (التونر، الشبكة، الباسورد، API، الإيمو)",
        "menu_save": "2. الحفظ الشامل بضغطة واحدة (Smart Save)",
        "menu_picker": "3. اختيار ملف الباكاب والمحتوى (2 ثانية)",
        "menu_restore_fast": "4. استعادة آخر نسخة فوراً (ثانيتين)",
        "menu_install": "5. تثبيت الإضافات المفضلة (~10 دقائق)",
        "menu_update": "6. فحص التحديث التلقائي من GitHub",
        "menu_setup": "7. إعدادات الإضافة واللغة (Menu)",
        "key_red": "خروج",
        "key_green": "حفظ شامل",
        "key_yellow": "استعادة 2 ث",
        "key_blue": "تثبيت الإضافات",
        "key_autoupdate": "تحديث تلقائي [0]",
        "key_back": "رجوع",
        "key_restore_sel": "استعادة المحدد",
        "key_toggle": "تحديد / إلغاء",
        "key_save_cfg": "حفظ الإعدادات",
        "picker_title": "اختيار ملف النسخة الاحتياطية والمحتوى",
        "pane_left_label": "1. الأرشيفات المحفوظة (يمين ► للاختيار)",
        "pane_right_label": "2. التونر، الشبكة، الباسورد، المفاتيح والإيمو (OK للتحديد)",
        "picker_hint_left": "اختر الأرشيف ثم اضغط يمين (►) أو OK للانتقال إلى القائمة اليمنى",
        "picker_hint_right": "القائمة اليمنى: حدد الملفات بـ OK أو الأصفر، واضغط الأخضر للاستعادة | يسار (◄) للرجوع",
        "no_backups": "لا توجد نسخ احتياطية محفوظة في المسار المحدد.",
        "scan_done": "اكتمل الفحص الشامل: %d ملف (%d كيلوبايت)",
        "save_done": "تم الحفظ الشامل في %s ثانية!\nالأرشيف: %s\nالملفات (تونر/شبكة/باسورد/API/إيمو/قنوات): %d\nإعدادات settings المحفوظة: %d (API/مفاتيح: %d)",
        "restore_done": "اكتملت الاستعادة في %s ثانية!\nالملفات المستعادة: %d\nإعدادات settings المدمجة: %d\nالمفاتيح المتخطاة: %d",
        "restore_restart_prompt": "اكتملت الاستعادة في %s ثانية!\nالملفات: %d | الإعدادات المدمجة: %d\n\nهل تريد إعادة تشغيل واجهة Enigma2 الآن لتطبيق إعدادات التونر والشبكة فوراً؟",
        "installing_title": "تثبيت الإضافات المفضلة بضغطة واحدة",
        "installing_banner": "جاري التثبيت عبر opkg... الوقت المتوقع على صورة جديدة ~10 دقائق",
        "install_finished": "اكتمل تثبيت الإضافات (رمز %s). اضغط الأصفر لاستعادة المفاتيح الآن.",
        "setup_title": "إعدادات إضافة mizou1984backup",
        "cfg_lang": "لغة واجهة الإضافة",
        "cfg_dir": "مسار حفظ النسخ الاحتياطية",
        "cfg_autoupdate": "فحص تحديثات GitHub تلقائياً عند الفتح",
        "cfg_protect": "تخطي التونر والشبكة (فقط عند النقل لجهاز آخر)",
        "cfg_bouquets": "تضمين الباقات وملف القنوات (lamedb)",
        "update_up_to_date": "إضافة mizou1984backup محدثة بالكامل!\nالإصدار الحالي: v%s",
        "update_available": "يتوفر إصدار جديد v%s على GitHub!\n\n%s\n\nهل تريد التحديث الآن؟",
        "restart_prompt": "تم التحديث إلى v%s! هل تريد إعادة تشغيل واجهة Enigma2 الآن؟",
        "storage_banner": "المسار: %s | النسخ الشامل: تونر + شبكة + باسورد + API + إيمو",
    },
    "en": {
        "app_title": "mizou1984backup — Full Smart Backup & Restore",
        "menu_scan": "1. Full System Scan (Tuner, Network, Passwords, API, Emu)",
        "menu_save": "2. Smart Save — 1-Click Full System Backup",
        "menu_picker": "3. Select Backup Archive & Files (2s Restore)",
        "menu_restore_fast": "4. Instant Restore Latest Backup (2 Seconds)",
        "menu_install": "5. Install Favorite Plugins (~10m Fresh Image)",
        "menu_update": "6. Check GitHub Auto-Update",
        "menu_setup": "7. Plugin Settings & Language (Menu)",
        "key_red": "Exit",
        "key_green": "Full Save",
        "key_yellow": "2s Restore",
        "key_blue": "Install Plugins",
        "key_autoupdate": "Auto-Update [0]",
        "key_back": "Back",
        "key_restore_sel": "Restore Selected",
        "key_toggle": "Toggle Item",
        "key_save_cfg": "Save Config",
        "picker_title": "Select Backup Archive & Files",
        "pane_left_label": "1. Saved Archives (Right ► for files)",
        "pane_right_label": "2. Tuner, Network, Passwords, Keys & Emus (OK toggle)",
        "picker_hint_left": "Left Pane: Choose archive then press Right (►) or OK to switch to file list",
        "picker_hint_right": "Right Pane: Up/Down & OK/Yellow to toggle files, Green to restore | Left (◄) back",
        "no_backups": "No backup archives found in the configured directory.",
        "scan_done": "Full Auto-Scan Complete: %d files (%d KB)",
        "save_done": "Full Smart Save Completed in %ss!\nArchive: %s\nFiles (Tuner/Net/Pass/API/Emu/Ch): %d\nSettings Saved: %d (API/Token Keys: %d)",
        "restore_done": "2-Second Instant Restore Complete (%ss)!\nRestored Files: %d\nMerged Settings: %d\nSkipped Hardware Keys: %d",
        "restore_restart_prompt": "2s Restore Complete (%ss)!\nFiles: %d | Merged Settings: %d\n\nRestart Enigma2 GUI now so Tuner & Network configs take effect?",
        "installing_title": "1-Click Favorite Plugins Batch Installer",
        "installing_banner": "Installing via opkg... Estimated duration on fresh image: ~10 minutes",
        "install_finished": "Batch installation finished (code %s). Ready for 2s Restore!",
        "setup_title": "mizou1984backup Setup & Preferences",
        "cfg_lang": "Plugin Interface Language",
        "cfg_dir": "Backup Storage Directory",
        "cfg_autoupdate": "Auto-Check GitHub Updates on Open",
        "cfg_protect": "Skip Tuner & Network (Only for Different Box)",
        "cfg_bouquets": "Include Bouquets & lamedb Channel List",
        "update_up_to_date": "mizou1984backup is up to date!\nCurrent version: v%s",
        "update_available": "New version v%s available on GitHub!\n\n%s\n\nInstall update now?",
        "restart_prompt": "Updated to v%s! Restart Enigma2 GUI now?",
        "storage_banner": "Storage: %s | Full Backup: Tuner + Network + Passwords + API + Emu",
    },
}


def get_lang():
    try:
        val = config.plugins.mizou1984backup.language.value
        if val in TRANSLATIONS:
            return val
    except Exception:
        pass
    return "ar"


def tr(key):
    lang = get_lang()
    return TRANSLATIONS.get(lang, TRANSLATIONS["en"]).get(key, TRANSLATIONS["en"].get(key, key))
