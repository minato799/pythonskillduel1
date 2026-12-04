[app]
title = Random Skill Duel
package.name = randomskillduel
package.domain = org.duelgame
source.dir = .
source.include_exts = py,png,jpg,kv,atlas,ttf,otf,wav,json
version = 1.0.0
requirements = hostpython3==3.11.9,python3==3.11.9,kivy==2.3.0
orientation = landscape
fullscreen = 1
android.permissions = INTERNET,ACCESS_NETWORK_STATE
android.api = 33
android.minapi = 24
android.ndk = 25b
android.accept_sdk_license = True
android.archs = arm64-v8a
icon.filename = %(source.dir)s/icon.png
presplash.filename = %(source.dir)s/presplash.png

[buildozer]
log_level = 2
warn_on_root = 1
