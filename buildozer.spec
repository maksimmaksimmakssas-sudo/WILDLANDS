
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

android.api = 35
android.minapi = 24
android.archs = arm64-v8a
android.accept_sdk_license = True
p4a.bootstrap = sdl2

[buildozer]
log_level = 2
warn_on_root = 1
