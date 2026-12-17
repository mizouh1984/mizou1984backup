# -*- coding: utf-8 -*-
import hashlib
import json
import os
import shutil
import subprocess
import tarfile
import tempfile
import urllib.error
import urllib.request
import uuid

# إعدادات الخادم السحابي (مطابقة تماماً لـ worker.js)
CLOUD_API_URL = "https://e2store-vault-api.hamouzmizou1984.workers.dev"
API_SECRET = "MIZOU_E2STORE_SECRET_2026"
MAX_SIZE_BYTES = 20 * 1024 * 1024  # 20 MB


def get_device_id():
    """توليد بصمة فريدة وثابتة للرسيفر (16 خانة hex)"""
    try:
        # قراءة MAC Address مباشرة من النظام لضمان الثبات حتى بعد تغيير الصورة
        for iface in ("eth0", "wlan0", "end0"):
            path = f"/sys/class/net/{iface}/address"
            if os.path.exists(path):
                with open(path, "r") as f:
                    mac = f.read().strip()
                if mac and mac != "00:00:00:00:00:00":
                    return hashlib.sha256(mac.encode("utf-8")).hexdigest()[:16]
    except Exception:
        pass
    # بديل احتياطي عبر uuid
    return hashlib.sha256(str(uuid.getnode()).encode("utf-8")).hexdigest()[:16]


def get_installed_plugins():
    """استخراج قائمة البلوجنات المثبتة فقط (لإعادة تثبيتها تلقائياً لاحقاً)"""
    plugins = []
    ext_dir = "/usr/lib/enigma2/python/Plugins/Extensions"
    if os.path.isdir(ext_dir):
        for name in sorted(os.listdir(ext_dir)):
            if os.path.isdir(os.path.join(ext_dir, name)) and not name.startswith("__"):
                plugins.append(name)
    return plugins


def extract_filtered_settings(output_path):
    """عزل الإعدادات الأساسية فقط (التونير، الشبكة، اللغة) لمنع الشاشة الخضراء عند الاستعادة"""
    settings_file = "/etc/enigma2/settings"
    if not os.path.exists(settings_file):
        return False

    keep_prefixes = (
        "config.Nims.",
        "config.misc.languages",
        "config.osd.language",
        "config.timezone.",
        "config.av.",
    )
    try:
        with open(settings_file, "r", encoding="utf-8", errors="ignore") as src, open(
            output_path, "w", encoding="utf-8"
        ) as dst:
            for line in src:
                if line.startswith(keep_prefixes):
                    dst.write(line)
        return True
    except Exception:
        return False


def create_vault_archive(work_dir):
    """تجميع القنوات والسوفتكام والإعدادات المعزولة وقائمة البلوجنات في ملف tar.gz"""
    archive_path = os.path.join(work_dir, "vault_raw.tar.gz")
    meta_dir = os.path.join(work_dir, "meta")
    os.makedirs(meta_dir, exist_ok=True)

    # 1. حفظ قائمة البلوجنات ومعلومات الجهاز في manifest.json
    manifest = {
        "device_id": get_device_id(),
        "plugins": get_installed_plugins(),
    }
    manifest_path = os.path.join(meta_dir, "manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)

    # 2. حفظ الإعدادات المعزولة
    filtered_settings = os.path.join(meta_dir, "settings_filtered")
    extract_filtered_settings(filtered_settings)

    # 3. ضغط الملفات في أرشيف tar.gz
    with tarfile.open(archive_path, "w:gz") as tar:
        tar.add(manifest_path, arcname="meta/manifest.json")
        if os.path.exists(filtered_settings):
            tar.add(filtered_settings, arcname="meta/settings_filtered")

        # القنوات والمفضلة
        e2_dir = "/etc/enigma2"
        if os.path.isdir(e2_dir):
            for fname in os.listdir(e2_dir):
                if (
                    fname in ("lamedb", "lamedb5", "blacklist", "whitelist")
                    or fname.endswith(".tv")
                    or fname.endswith(".radio")
                ):
                    full_p = os.path.join(e2_dir, fname)
                    if os.path.isfile(full_p):
                        tar.add(full_p, arcname=f"etc/enigma2/{fname}")

        # ملفات السوفتكام (إن وجدت)
        softcam_dir = "/etc/tuxbox/config"
        if os.path.isdir(softcam_dir):
            tar.add(softcam_dir, arcname="etc/tuxbox/config")

    return archive_path


def encrypt_file(input_path, output_path, pin_code):
    """تشفير الأرشيف محلياً باستخدام AES-256-CBC و PBKDF2"""
    cmd = [
        "openssl",
        "enc",
        "-aes-256-cbc",
        "-salt",
        "-pbkdf2",
        "-in",
        input_path,
        "-out",
        output_path,
        "-pass",
        f"pass:{pin_code}",
    ]
    res = subprocess.run(cmd, capture_output=True)
    return res.returncode == 0 and os.path.exists(output_path)


def upload_to_cloud(pin_code, progress_cb=None):
    """
    الدالة الرئيسية للاستدعاء من واجهة mizou1984backup:
    1. تجمع الملفات -> 2. تشفرها بالـ PIN -> 3. ترفعها إلى Cloudflare R2
    ترجع قاموس: {"ok": bool, "message": str, "device_id": str, "size": int}
    """
    if not pin_code or len(str(pin_code).strip()) < 4:
        return {"ok": False, "message": "كود الـ PIN يجب أن يكون 4 أرقام/أحرف على الأقل"}

    device_id = get_device_id()
    work_dir = tempfile.mkdtemp(prefix="mizou_vault_")

    try:
        if progress_cb:
            progress_cb("جاري تجميع القنوات والإعدادات...")
        raw_tar = create_vault_archive(work_dir)

        if progress_cb:
            progress_cb("جاري تشفير النسخة بكود الـ PIN...")
        enc_path = os.path.join(work_dir, f"{device_id}.enc")
        if not encrypt_file(raw_tar, enc_path, str(pin_code).strip()):
            return {"ok": False, "message": "فشل التشفير: تأكد من توفر أداة openssl"}

        file_size = os.path.getsize(enc_path)
        if file_size > MAX_SIZE_BYTES:
            return {
                "ok": False,
                "message": f"حجم النسخة ({file_size // (1024*1024)}MB) يتجاوز الحد الأقصى 20MB",
            }

        if progress_cb:
            progress_cb("جاري الرفع إلى سحابة E2Store...")
        with open(enc_path, "rb") as f:
            payload = f.read()

        url = f"{CLOUD_API_URL}/api/vault/upload?id={device_id}"
        req = urllib.request.Request(
            url,
            data=payload,
            method="POST",
            headers={
                "Content-Type": "application/octet-stream",
                "X-E2Store-Key": API_SECRET,
                "Content-Length": str(len(payload)),
                "User-Agent": "mizou1984backup/1.3.0",
            },
        )

        with urllib.request.urlopen(req, timeout=60) as resp:
            result = json.loads(resp.read().decode("utf-8"))
            if result.get("ok"):
                return {
                    "ok": True,
                    "message": "تم رفع النسخة السحابية المشفرة بنجاح!",
                    "device_id": device_id,
                    "size": file_size,
                }
            return {"ok": False, "message": result.get("error", "خطأ غير معروف من الخادم")}

    except urllib.error.HTTPError as e:
        return {"ok": False, "message": f"خطأ من الخادم (HTTP {e.code})"}
    except Exception as e:
        return {"ok": False, "message": f"حدث خطأ: {str(e)}"}
    finally:
        # تنظيف الملفات المؤقتة فوراً لحماية خصوصية المستخدم والمساحة
        shutil.rmtree(work_dir, ignore_errors=True)
