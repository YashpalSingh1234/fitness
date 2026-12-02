[app]
title = FIT60
package.name = fit60
package.domain = org.fit60
version = 1.0.0
source.dir = .
source.include_exts = py,json,png,wav
source.exclude_dirs = .git,.venv,.fit60-smoke,.pytest_cache,.buildozer,build,bin,tests,scripts,android,__pycache__
requirements = python3==3.12.12,hostpython3==3.12.12,sqlite3,kivy==2.3.1,kivymd==1.2.0,pillow==11.3.0,pyjnius==1.7.0
orientation = portrait
fullscreen = 0
icon.filename = %(source.dir)s/assets/icon.png
presplash.filename = %(source.dir)s/assets/splash.png
android.presplash_color = #0F1117

android.api = 35
android.minapi = 24
android.ndk = 28c
android.ndk_api = 24
android.archs = arm64-v8a
android.debug_artifact = apk
android.allow_backup = False
android.permissions = POST_NOTIFICATIONS,RECEIVE_BOOT_COMPLETED,VIBRATE
android.add_src = android/src
android.extra_manifest_application_arguments = android/manifest_application.xml
android.apptheme = @style/Fit60Theme
android.add_resources = android/res/values/styles.xml:values/styles.xml,android/res/values-v35/styles.xml:values-v35/styles.xml,android/res/drawable/ic_fit60_notification.xml:drawable/ic_fit60_notification.xml
android.enable_androidx = True
android.display_cutout = never

p4a.bootstrap = sdl2
p4a.branch = v2026.05.09

[buildozer]
log_level = 2
warn_on_root = 1
