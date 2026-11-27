# Couch TV static download site

The landing page installs the **official Couch TV app from the upstream GitHub release** as its
main download. The Agseyl-signed home app is a separate companion build; its `update.json` feed
and APK must stay on the same host for existing Agseyl installations. Do not replace the Agseyl
APK or feed with the upstream APK, because Android treats their package IDs and signing keys as
different apps.

This folder contains the download page, version-matched release notes, high-resolution scene preview,
and pinned catalog for optional Android TV apps, including the Aurora Store alternative app store.
Brand and app artwork on the page uses the raster PNG files in `media/app-icons/`; keep the supplied
app marks and do not replace them with inline SVG placeholders.
The package script makes a complete staging folder with the matching Couch TV APK, `news.json`,
the scene preview and Inter font, the optional APK downloads, their license texts, and update metadata:

    UPDATE_REPO=https://app.agseyl.ir/couch-tv/update.json sh scripts/build-apk.sh
    python3 scripts/package-update-site.py dist/couch-tv-home.apk

The staging folder is dist/tv-agseyl-site. Upload its contents, keeping the releases, licenses,
and JSON files intact, to https://app.agseyl.ir/couch-tv/. The page reads update.json and
apps.json. The TV app checks update.json when its update setting is enabled. The feed includes the
matching version title, summary and highlights so the TV can show what changed in Home settings,
Updates; the same release notes are bundled with the installed app for offline viewing.

Optional APK versions and SHA-256/size pins are in apps.json. For apps without a local cache, the
packager downloads only from the allow-listed GitHub, F-Droid and Agseyl hosts into the ignored
dist/upstream-apks cache, verifies both values, then copies the assets and license texts into the
site. Custom Agseyl apps such as Saturn Browser can pin the published APK URL as `asset_url` and
keep a local `local_apk` cache for repeatable packaging. Update versions, URLs, hashes, sizes, and
licenses together only after checking each release. Aurora Store 4.8.4 is the F-Droid
build: its signing certificate is different from Aurora's own APK, so updates must keep using the
F-Droid-signed build. Its SHA-256 signing-certificate fingerprint is
`5c:83:c7:67:2b:92:99:55:dc:0a:1d:b8:9a:5e:6a:e4:38:9e:2e:ae:7e:c9:39:95:60:41:69:4e:58:15:f5:32`.

A new release needs a higher versionCode and versionName in
tv-home/android/app/build.gradle.kts. Build every release with the same signing key. Android checks
the package, version, signing key, file length and SHA-256 before it offers an APK to the installer.
Android shows its own confirmation screen; regular Android apps cannot install updates silently.

The required Agseyl APK signing certificate fingerprint is pinned in `signing-cert.sha256`.
The packager checks the APK's package ID, version code, version name and signing certificate
before it writes a staging folder. It needs Android SDK build-tools (`aapt` and `apksigner`); set
`ANDROID_HOME` if the SDK is not in a standard location.
Gradle keeps its private key at `%USERPROFILE%\\.android\\debug.keystore` on Windows or
`~/.android/debug.keystore` on macOS/Linux. Back up that file securely and never commit or upload
it. If you build on another computer, set `COUCHTV_KEYSTORE` to a private copy of this same file
before building; a different key cannot update the installed Agseyl app. The build accepts this
keystore with the standard Android debug alias and password.

The Agseyl build uses package ID `app.couchtv.launcher.agseyl` and installs beside the official
GitHub app (`app.couchtv.launcher`). Its updater accepts only later APKs with the same custom package
ID and signing key. Keep the custom signing key backed up: losing it prevents future updates over
that install. Do not publish an Agseyl APK as an update to the official package.

The website is static and needs no account, database, analytics or paid service. The TV update feed
and APK must remain on the same HTTPS host.

`site.webmanifest` and the favicon/touch icons are PNG-only derivatives of the Couch TV app mark.
Keep the declared sizes in `index.html` aligned with the actual raster files.

The page also links to **Option C** in the upstream GitHub release. Keep those links separate from
the Agseyl-signed TV-home APK: `couch-tv-ontv.apk` is the on-TV app, while
`couch-tv-ontv-watch.apk` adds the Home-button watcher needed on some Sony/Google TVs. The watcher
build is installed once from a computer; Couch TV home watch is then enabled on the TV in
Settings > Accessibility. Do not copy either upstream APK into the Agseyl `update.json` feed: it
uses a different package and signing key. The TV's original launcher must stay installed and
enabled.

When a Couch TV version changes, update `news.json` to the same `versionName` before packaging. The
packager checks that the release notes match the APK version so the site cannot show stale notes.
The download page reads the release feed and notes at runtime; keep `update.json`, `news.json`,
`apps.json`, `media/`, `licenses/` and `releases/` together when uploading the staged site.

Installed older Agseyl versions check `https://tv.agseyl.ir/update.json` and require the APK URL
to remain on that host. Publish a matching legacy feed and APK there until those installations have
updated; a redirect to the new host is rejected by their updater. The APK must keep the same signing key.

