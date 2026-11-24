# Saturn Browser

Saturn Browser is Couch TV's Android TV browser, built from the open-source mBrowser project. It keeps the D-pad-friendly web view and native HLS/DASH player, while using Soheil's Saturn PNG icon, its own Android package, and the Agseyl update feed.

The upstream source is pinned in [UPSTREAM.md](UPSTREAM.md). The MIT license and third-party notices are retained in this directory. mBrowser remains credited as the upstream project; Saturn Browser is a local branded build.

## Build

On Windows, with JDK 17+ and Android SDK platforms 34 and 36 installed:

```powershell
$env:ANDROID_HOME = "$env:LOCALAPPDATA\Android\Sdk"
.\gradlew.bat :app:assembleDebug
```

Release builds require a private signing keystore and `keystore.properties` (ignored by Git). Keep that key for all Saturn Browser updates; do not reuse the Couch TV launcher key.

The app does not bypass DRM or guarantee access to any broadcaster. It plays only streams that the page itself exposes to the browser.

On first launch, Saturn offers a short setup path to its Android default-browser and Persian Keyboard settings. This is optional and can be opened again from Settings; Android requires the user to approve both choices.

To make Saturn the default browser, open **Settings → Browsing → Default browser**. Android
shows its own confirmation screen, and Saturn becomes the default only if the user chooses it.

To use Persian Keyboard, open **Settings → TV keyboard → Install** to download it. After
installing, the TV keyboard row shows whether it needs to be turned on, selected, or is ready.
Press it to open the next Android settings step. Android requires these choices from the user;
Saturn cannot change the default browser or input method on its own.
