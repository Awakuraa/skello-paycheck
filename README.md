<p align="center"><img src="assets/logo.png" width="160" alt="Skello Money logo"></p>
<h1 align="center">Skello Money</h1>
<p align="center">Your schedule. Your hours. A clear estimate of your earnings.</p>
<p align="center">Windows x64 · Android · Python · Tkinter · Local data</p>

**Skello Money turns your Skello calendar into an earnings estimate.** Track paid hours, plan upcoming shifts and see estimated net pay before income tax, with gross earnings underneath, in a clean dark interface.

## Features

- Load a personal Skello calendar subscription or import an `.ics` file.
- Pick a date range and review daily hours and gross earnings.
- Deduct unpaid breaks proportionally to scheduled hours.
- Include a **30% Sunday premium**, including overnight shifts.
- Add or remove planned shifts, with overlap detection to prevent double counting.
- Display estimated net pay before tax, with gross pay underneath.
- Save and restore the last session offline.

## Quick start

1. Get `SkelloMoney.exe` from the person sharing the app, or from this repository’s Releases when a build is published.
2. Double-click it. **Python and all required libraries are bundled.**
3. Enter your own calendar link, review your hourly rate and breaks, then click **Actualiser le planning**.
4. Use **+ Journées / Mes ajouts** to add shifts and **Sauvegarder la session** to save your session.

The subscription link is available in Skello’s schedule publication emails: [Skello guide (French)](https://help.skello.io/fr/articles/3508037-comment-synchroniser-votre-planning-skello-avec-votre-smartphone). The interface is currently in French. Windows x64 is required. The executable is not digitally signed.

An Android version is also available as an APK (Android 7 or later); see [Android (APK)](#android-apk).

## Estimates, not payslips

Initial values are examples: **€12.31 gross/hour**, **3 minutes of unpaid break per hour**, and **estimated net = 78% of gross**. Adjust them to your situation. The Sunday premium is currently fixed at 30%; only use this calculation if it applies to your employment.

Example: 8 scheduled hours with 3 minutes of break per hour give 7 h 36 paid. Overnight shifts are split at midnight so that only Sunday hours get the premium. Set breaks to zero if they are already excluded from your schedule. The title filter applies to the calendar only; manual shifts are always included and marked with an asterisk.

Actual deductions, income tax, overtime, monthly salary rules and other bonuses are not calculated. Hourly absence events may need to be filtered out. The calendar may omit older shifts: missing data does not mean zero work. For a more precise gross-to-net conversion, see the [Urssaf simulator (French)](https://mon-entreprise.urssaf.fr/simulateurs/salaire-brut-net).

## Privacy

Personal settings, calendar copies and manual shifts stay in **`%LOCALAPPDATA%\SkelloMoney`**, outside the source repository and executable. Restoring a session uses this local copy; refreshes contact the URL you provide. There is no application account, telemetry service or application backend. Manual shifts are never sent to Skello.

Keep your calendar link private. Do not share your local data folder. The release archive is built from an explicit list of public files and excludes private settings, sessions, calendars, development environments and Git history. Only the last session is kept: use one application window at a time.

## Development

Python 3.13 is used for the Windows build. Keep development tools outside the repository.

```powershell
$dev = Join-Path $env:LOCALAPPDATA 'SkelloMoney-Dev'
py -3.13 -m venv "$dev\.venv"
& "$dev\.venv\Scripts\python.exe" -m pip install -r requirements-build.txt
& "$dev\.venv\Scripts\python.exe" -B interface.py
# Tests
& "$dev\.venv\Scripts\python.exe" -B -m unittest test_calculation test_manual_shifts
# Windows executable
powershell -ExecutionPolicy Bypass -File build.ps1
# Public source + executable archive
& "$dev\.venv\Scripts\python.exe" -B prepare_release.py
```

The CLI remains available through `skello_money.py --help` and reads the local data folder. `.env.example` contains empty/example settings only. Build output goes to `dist/`; temporary build files remain outside the project.

### Android (APK)

`android/` contains a standalone Android version: a local web interface in a WebView, with the same calculation engine ported to JavaScript (`android/app/src/main/assets/www/calc.js`, ICS parsing via [ical.js](https://github.com/kewisch/ical.js), MPL-2.0). The Skello link is downloaded natively over HTTPS; tapping a `webcal://` link in an email or opening an `.ics` file with the app is supported. Settings, session and manual shifts stay in the app’s private storage. The time zone is fixed to Europe/Paris.

Requires JDK 17+ and the Android SDK (platform 35). Set `sdk.dir` in `android/local.properties` or `ANDROID_HOME`.

```bash
cd android
./gradlew assembleRelease          # app/build/outputs/apk/release/app-release.apk
node --test tests/calc.test.js     # same cases as test_calculation.py / test_manual_shifts.py
```

Without `SKELLO_KEYSTORE` (+ `SKELLO_KEYSTORE_PASSWORD`, `SKELLO_KEY_ALIAS`, `SKELLO_KEY_PASSWORD`), the release APK is signed with the local debug key: fine for sideloading, but an update built on another machine must be uninstalled first.

## Project notes

Independent community project; not affiliated with or endorsed by Skello. The supplied character illustration is used as the project icon. No ownership of the character or third-party artwork is claimed. No blanket license is granted for that artwork; dependencies retain their respective licenses.
