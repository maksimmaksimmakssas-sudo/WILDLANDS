[app]
title = WILDLANDS: Последний приют
package.name = wildlands
package.domain = org.openai.wildlands
source.dir = .
source.include_exts = py,json,png,jpg,ttf,txt
version = 1.0.0
requirements = python3,pygame
orientation = landscape
fullscreen = 1

[buildozer]
log_level = 2
warn_on_root = 1

[app:android]
android.api = 33
android.minapi = 23
android.ndk = 28c
android.archs = arm64-v8a
android.accept_sdk_license = True
p4a.bootstrap = sdl2
