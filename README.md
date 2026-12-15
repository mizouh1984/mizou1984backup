# mizou1984backup (v1.2.0)

إضافة احترافية متكاملة لأجهزة **Enigma2** (متوافقة مع **Python 2.7 و Python 3.x** على صور OpenPLi، OpenATV، OpenBH، Egami، Pure2، VTi) تتيح لك عمل نسخ احتياطي ذكي وتثبيت جميع إضافاتك المفضلة بضغطة واحدة بعد تركيب صورة جديدة، مع استعادة مفاتيح API وقوائم التشغيل وملفات الإيمو في **ثانيتين فقط**.

---

## المميزات الرئيسية (Key Features)

1. **واجهة رسومية عصرية ثنائية اللغة (العربية / English)**:
   - شاشة FullHD (1920x1080) وتكيف تلقائي مع HD (1280x720).
   - شاشة اختيار ملفات النسخ الاحتياطي (`Mizou1984BackupPickerScreen`) لتحديد الأرشيف والملفات المطلوب استعادتها بضغطة زر.
2. **تثبيت الإضافات المفضلة بضغطة واحدة (~10 دقائق)**:
   - تثبيت تلقائي لـ (Xtreamity، EStalker، XKlass، JediMakerXtream، AJPanel، OSCam-Emu، NCam، SubsSupport، E2iPlayer) بعد تنصيب أي صورة جديدة عبر `eConsoleAppContainer` دون تجميد واجهة الرسيفر.
3. **نسخ احتياطي واستعادة شاملة في ثانيتين (Full Smart Save & 2s Restore)**:
   - حفظ واسترجاع **إعدادات التونر والأقمار** (`config.Nims.*`, `satellites.xml`, `unicable.xml`).
   - حفظ واسترجاع **إعدادات الشبكة والواي فاي** (`/etc/network/interfaces`, `wpa_supplicant`, `automounts.xml`).
   - حفظ واسترجاع **كلمات المرور ومفاتيح SSH و Samba** (`/etc/shadow`, `passwd`, `dropbear`, `smbpasswd`).
   - حفظ واسترجاع **جميع مفاتيح API**، قوائم التشغيل (`Xtreamity` / `XKlass` / `JediMakerXtream`)، البوابات (`EStalker`)، ملفات `oscam.server` و `SoftCam.Key` والباقات.
4. **الفحص التلقائي الشامل للنظام (Full Auto System Scan)**:
   - مسح عميق (مع تتبع الروابط الرمزية) لجميع مسارات `/etc/enigma2/` و `/etc/tuxbox/` و `/usr/keys/` و `/etc/network/` و `/etc/shadow` وملفات API داخل الإضافات.
5. **التعامل الذكي مع ملف الإعدادات (Intelligent Settings File Handling)**:
   - استعادة كاملة لملف `/etc/enigma2/settings` أو تفعيل خيار تخطي التونر والشبكة عند الانتقال إلى جهاز مختلف الهاردوير.
6. **تحديث تلقائي عبر GitHub (OTA Auto-Update)**:
   - فحص ملف `version.json` في المستودع `mizou1984/mizou1984backup` وتنزيل أحدث حزمة `.ipk` وتثبيتها تلقائياً عبر `opkg`.

---

## التثبيت للمستخدمين (User Installation)

### الطريقة الأولى: التثبيت بسطر واحد عبر Telnet / SSH

```sh
wget -q "--no-check-certificate" https://raw.githubusercontent.com/mizou1984/mizou1984backup/main/install.sh -O - | /bin/sh
```

### الطريقة الثانية: تثبيت ملف IPK يدوياً

1. انسخ ملف `enigma2-plugin-extensions-mizou1984backup_1.2.0_all.ipk` إلى مجلد `/tmp` على الرسيفر.
2. نفذ الأمر التالي عبر Telnet / SSH:

```sh
opkg install --force-overwrite /tmp/enigma2-plugin-extensions-mizou1984backup_1.2.0_all.ipk
killall -9 enigma2
```

---

## دليل الاستخدام السريع (Quick Usage Guide)

1. **قبل تغيير الصورة**: افتح الإضافة من قائمة الإضافات (`mizou1984backup`) واضغط **الزر الأخضر (حفظ ذكي)** لحفظ كل المفاتيح، القوائم، البوابات، ملفات OSCam، وإعدادات الإضافات على الفلاش أو الهارد.
2. **بعد تثبيت صورة جديدة**:
   - ثبّت إضافة `mizou1984backup` بأمر Telnet أعلاه.
   - افتح الإضافة واضغط **الزر الأزرق (تثبيت الإضافات)** لتثبيت جميع إضافاتك المفضلة تلقائياً (~10 دقائق).
   - اضغط **الزر الأصفر (استعادة 2 ث)** أو اختر الأرشيف من القائمة لاستعادة جميع مفاتيحك وقوائمك وإعداداتك في ثانيتين فقط دون المساس بإعدادات التونر أو الشبكة.
3. **الإعدادات واللغة**: اضغط زر `MENU` في الريموت للتبديل بين العربية والإنجليزية وتخصيص مسار الحفظ والتحديث التلقائي.

---

## هيكل المجلدات للمطورين (Developer Architecture)

```text
.
├── .github/workflows/release.yml     # بناء ونشر حزمة .ipk تلقائياً على GitHub Releases
├── build_ipk.sh                      # سكربت بناء حزمة opkg (.ipk)
├── install.sh                        # سكربت التثبيت السريع عبر Telnet
├── version.json                      # ملف رقم الإصدار للتحديث التلقائي
└── plugin/                           # المسار الفعلي داخل الرسيفر: /usr/lib/enigma2/python/Plugins/Extensions/Mizou1984Backup/
    ├── __init__.py                   # تهيئة الإعدادات ومتغيرات GitHub
    ├── i18n.py                       # نظام الترجمة الثنائي (العربية / الإنجليزية)
    ├── plugin.py                     # الشاشات الرئيسية، شاشة اختيار الباكاب، الإعدادات، وأزرار الريموت
    ├── scanner.py                    # محرك الفحص التلقائي لمفاتيح API والبوابات و OSCam
    ├── settings_handler.py           # المعالج الذكي لملف /etc/enigma2/settings وحماية الشبكة والتونر
    ├── backup_engine.py              # محرك الحفظ الذكي tar.gz والاستعادة الفورية في ثانيتين
    ├── installer.py                  # مثبت الإضافات المفضلة عبر eConsoleAppContainer
    ├── updater.py                    # محرك فحص وتطبيق التحديثات من GitHub
    ├── skin.xml                      # تصميم واجهة التلفاز FullHD / HD
    ├── favorite_plugins.json         # قائمة الإضافات المفضلة للتثبيت الدفعي
    └── locale/ar/LC_MESSAGES/mizou1984backup.po
```

---

## للمطورين: بناء الحزمة والرفع على GitHub

```sh
chmod +x build_ipk.sh
./build_ipk.sh
git add .
git commit -m "Release mizou1984backup v1.2.0"
git push origin main
```

عند الدفع إلى GitHub أو إنشاء Tag جديد، يقوم GitHub Actions تلقائياً ببناء ملف `.ipk` وإرفاقه في GitHub Releases لتلتقطه الإضافة عند فحص التحديثات.
