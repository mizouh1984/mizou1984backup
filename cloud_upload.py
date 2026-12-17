# -*- coding: utf-8 -*-
import os
import json
import hashlib
import subprocess
import uuid

try:
    from urllib.request import Request, urlopen
    from urllib.error import URLError, HTTPError
except ImportError:
    from urllib2 import Request, urlopen, URLError, HTTPError

# غيّر هذا الرابط إلى رابط الـ Cloudflare Worker الخاص بك
CLOUD_VAULT_UPLOAD_URL = "https://e2store-vault-api.hamouzmizou1984.workers.dev/upload"


def get_device_id():
    """توليد معرّف ثابت وفريد للرسيفر (مبني على MAC address) ليطابق cloud_restore.py"""
    try:
        # قراءة عنوان الشبكة eth0
        if os.path.exists("/sys/class/net/eth0/address"):
            with open("/sys/class/net/eth0/address", "r") as f:
                mac = f.read().strip().lower()
                if mac:
                    return hashlib.sha256(mac.encode("utf-8")).hexdigest()[:16]
    except Exception:
        pass
    # بديل في حال عدم وجود eth0
    return hashlib.sha256(str(uuid.getnode()).encode("utf-8")).hexdigest()[:16]


def encrypt_backup_file(input_path, output_path, pin):
    """
    تشفير ملف النسخة الاحتياطية باستخدام AES-256-CBC عبر openssl المدمج في Enigma2
    متوافق مع Python 2 و 3
    """
    if not os.path.exists(input_path):
        return False, "ملف النسخة الاحتياطية غير موجود."

    try:
        cmd = [
            "openssl", "enc", "-aes-256-cbc", "-salt",
            "-pbkdf2", "-iter", "10000",
            "-in", input_path,
            "-out", output_path,
            "-pass", "pass:%s" % str(pin)
        ]
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        _, stderr = proc.communicate()

        if proc.returncode == 0 and os.path.exists(output_path) and os.path.getsize(output_path) > 0:
            return True, "تم التشفير بنجاح."

        # محاولة بدون -pbkdf2 للصور القديمة التي تحتوي على OpenSSL 1.0.x
        cmd_legacy = [
            "openssl", "enc", "-aes-256-cbc", "-salt",
            "-in", input_path,
            "-out", output_path,
            "-pass", "pass:%s" % str(pin)
        ]
        proc2 = subprocess.Popen(cmd_legacy, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        _, stderr2 = proc2.communicate()

        if proc2.returncode == 0 and os.path.exists(output_path):
            return True, "تم التشفير بنجاح (الوضع المتوافق)."

        err_msg = (stderr2 or stderr).decode("utf-8", errors="ignore")
        return False, "فشل التشفير: %s" % err_msg[:120]

    except Exception as e:
        return False, "خطأ في تشغيل openssl: %s" % str(e)


def upload_encrypted_backup(encrypted_path, pin, filename="backup.enc"):
    """
    رفع الملف المشفر إلى خادم Cloudflare Worker عبر طلب HTTP POST
    """
    device_id = get_device_id()
    pin_hash = hashlib.sha256(str(pin).encode("utf-8")).hexdigest()

    try:
        with open(encrypted_path, "rb") as f:
            file_data = f.read()

        headers = {
            "Content-Type": "application/octet-stream",
            "X-Device-ID": device_id,
            "X-Pin-Hash": pin_hash,
            "X-File-Name": filename,
            "User-Agent": "mizou1984backup/1.3.0"
        }

        req = Request(CLOUD_VAULT_UPLOAD_URL, data=file_data, headers=headers, method="POST")
        resp = urlopen(req, timeout=45)
        body = resp.read().decode("utf-8", errors="ignore")

        try:
            data = json.loads(body)
            if data.get("ok") or data.get("success"):
                return True, "تم رفع النسخة السحابية بنجاح!\nمعرّف الجهاز: %s" % device_id
            return False, data.get("error", "استجابة غير متوقعة من السحابة.")
        except Exception:
            if resp.getcode() in (200, 201):
                return True, "تم رفع النسخة السحابية بنجاح!\nمعرّف الجهاز: %s" % device_id
            return False, "كود الاستجابة: %s" % str(resp.getcode())

    except HTTPError as e:
        return False, "خطأ من الخادم (%s): %s" % (e.code, str(e.reason))
    except URLError as e:
        return False, "تعذر الاتصال بالسحابة: %s" % str(e.reason)
    except Exception as e:
        return False, "خطأ أثناء الرفع: %s" % str(e)


def encrypt_and_upload_backup(archive_path, pin):
    """دالة شاملة: تشفر الملف، ترفعه للسحابة، ثم تحذف الملف المؤقت"""
    tmp_enc_path = "/tmp/mizou_cloud_upload.enc"
    if os.path.exists(tmp_enc_path):
        try:
            os.remove(tmp_enc_path)
        except Exception:
            pass

    ok, msg = encrypt_backup_file(archive_path, tmp_enc_path, pin)
    if not ok:
        return False, msg

    filename = os.path.basename(archive_path) + ".enc"
    up_ok, up_msg = upload_encrypted_backup(tmp_enc_path, pin, filename=filename)

    # تنظيف الملف المشفر المؤقت بعد الرفع
    try:
        if os.path.exists(tmp_enc_path):
            os.remove(tmp_enc_path)
    except Exception:
        pass

    return up_ok, up_msg
