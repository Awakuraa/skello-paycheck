<p align="center"><img src="assets/logo.png" width="160" alt="Skello Money logo"></p>
<h1 align="center">Skello Money</h1>
<p align="center">Ton planning. Tes heures. Une estimation claire de ton salaire.<br>Your schedule. Your hours. A clear estimate of your earnings.</p>
<p align="center">Windows x64 · Python · Tkinter · Données locales / Local data</p>

[Français](#français) · [English](#english)

## Français

**Skello Money transforme ton calendrier Skello en estimation de salaire.** Consulte tes heures payées, anticipe tes prochaines journées et retrouve ton net estimé avec le brut juste en dessous, dans une interface sombre et simple.

### Fonctionnalités

- Lecture de ton lien personnel Skello ou import d’un fichier `.ics`.
- Choix de la période et détail des heures et du brut par journée.
- Déduction des pauses proportionnellement aux heures planifiées.
- Majoration du dimanche de **30 %**, y compris pour les shifts passant minuit.
- Ajout et suppression de créneaux prévisionnels, avec détection des chevauchements.
- Affichage du **net estimé avant impôt**, puis du brut en dessous.
- Sauvegarde et restauration de session, même hors ligne.

### Démarrer

1. Récupère `SkelloMoney.exe` auprès de la personne qui partage l’application, ou dans les Releases du dépôt lorsqu’une version y est publiée.
2. Double-clique dessus : **Python et les bibliothèques sont embarqués**.
3. Colle ton propre lien Skello, vérifie ton taux et les pauses, puis clique sur **Actualiser le planning**.
4. Utilise **+ Journées / Mes ajouts** pour prolonger l’estimation et **Sauvegarder la session** pour la retrouver au prochain lancement.

Le lien d’abonnement est disponible dans les emails de publication du planning : [guide Skello](https://help.skello.io/fr/articles/3508037-comment-synchroniser-votre-planning-skello-avec-votre-smartphone). Windows x64 requis ; exécutable non signé numériquement.

### Comprendre les chiffres

Les valeurs préremplies sont des exemples à adapter : **12,31 €/h brut**, **3 minutes de pause par heure** et **net estimé = 78 % du brut**. Le pourcentage net est réglable. La majoration du dimanche de 30 % est actuellement fixe : elle ne convient qu’aux personnes auxquelles cette règle s’applique.

Exemple fictif : 8 h planifiées, avec 3 min de pause par heure, donnent 7 h 36 payées. Les shifts sont séparés à minuit pour majorer uniquement les heures du dimanche. Mets les pauses à zéro si elles sont déjà exclues du planning. Le filtre de titre concerne le calendrier ; les ajouts manuels sont toujours inclus dans la période et marqués d’un astérisque.

**Ce n’est pas un bulletin de paie.** Cotisations réelles, impôt, mensualisation, heures supplémentaires et autres primes ne sont pas calculés. Les absences horaires doivent être exclues avec le filtre si nécessaire. Le flux Skello peut omettre une partie de l’historique : une période vide ne signifie pas que tu n’as pas travaillé. [Convertisseur brut/net Urssaf](https://mon-entreprise.urssaf.fr/simulateurs/salaire-brut-net).

### Confidentialité

Le lien, les réglages, le calendrier et les ajouts sont conservés dans **`%LOCALAPPDATA%\SkelloMoney`**, séparément du programme et des sources. La restauration utilise cette copie locale ; l’actualisation contacte le lien que tu as renseigné. Aucun compte ni serveur propre à cette application n’est nécessaire. Les ajouts ne sont jamais envoyés à Skello.

Garde ton lien privé et ne partage pas le dossier de données. L’archive de publication est préparée à partir d’une liste explicite de fichiers publics, sans `.env`, session, planning personnel, environnement Python ni historique `.git`. Une seule dernière session est conservée : utilise une seule fenêtre à la fois.

## English

**Skello Money turns your Skello calendar into an earnings estimate.** Track paid hours, plan upcoming shifts and see estimated net pay before income tax, with gross earnings underneath, in a clean dark desktop interface.

### Features

- Load a personal Skello calendar subscription or import an `.ics` file.
- Pick a date range and review daily hours and gross earnings.
- Deduct unpaid breaks proportionally to scheduled hours.
- Include a **30% Sunday premium**, including overnight shifts.
- Add or remove planned shifts, with overlap detection to prevent double counting.
- Display estimated net pay before tax, with gross pay underneath.
- Save and restore the last session offline.

### Quick start

1. Get `SkelloMoney.exe` from the person sharing the app, or from this repository’s Releases when a build is published.
2. Double-click it. **Python and all required libraries are bundled.**
3. Enter your own calendar link, review your hourly rate and breaks, then click **Actualiser le planning**.
4. Use **+ Journées / Mes ajouts** to add shifts and **Sauvegarder la session** to save your session.

The interface is currently in French. Windows x64 is required. The executable is not digitally signed.

### Estimates, not payslips

Initial values are examples: **€12.31 gross/hour**, **3 minutes of unpaid break per hour**, and **estimated net = 78% of gross**. Adjust them to your situation. The Sunday premium is currently fixed at 30%; only use this calculation if it applies to your employment. Overnight shifts are split at midnight.

Actual deductions, income tax, overtime, monthly salary rules and other bonuses are not calculated. Hourly absence events may need to be filtered out. The calendar may omit older shifts: missing data does not mean zero work. Manual shifts are included independently of the title filter.

### Privacy

Personal settings, calendar copies and manual shifts stay in **`%LOCALAPPDATA%\SkelloMoney`**, outside the source repository and executable. Refreshes contact the URL you provide. There is no application account, telemetry service or application backend. Manual shifts are never sent to Skello.

Keep your calendar link private. Do not share your local data folder. The release archive excludes private settings, sessions, calendars, development environments and Git history. Use one application window at a time.

## Development / Développement

Python 3.13 is used for the Windows build. Keep development tools outside the repository.

```powershell
$dev = Join-Path $env:LOCALAPPDATA 'SkelloMoney-Dev'
py -3.13 -m venv "$dev\.venv"
& "$dev\.venv\Scripts\python.exe" -m pip install -r requirements-build.txt
& "$dev\.venv\Scripts\python.exe" -B interface.py
# Tests
& "$dev\.venv\Scripts\python.exe" -B -m unittest test_calcul test_manual
# Windows executable
powershell -ExecutionPolicy Bypass -File build.ps1
# Public source + executable archive
& "$dev\.venv\Scripts\python.exe" -B prepare_release.py
```

The CLI remains available through `skello_money.py --help` and reads the local data folder. `.env.example` contains empty/example settings only. Build output goes to `dist/`; temporary build files remain outside the project.

### Android (APK)

`android/` contient une version Android autonome : interface web locale dans une WebView, même moteur de calcul porté en JavaScript (`android/app/src/main/assets/www/calc.js`, lecture ICS via [ical.js](https://github.com/kewisch/ical.js), MPL-2.0). Le lien Skello est téléchargé nativement en HTTPS ; un lien `webcal://` touché dans un email ou un fichier `.ics` ouvert avec l’application est pris en charge. Réglages, session et ajouts restent dans le stockage privé de l’application. Le fuseau est fixé à Europe/Paris.

Requires JDK 17+ and the Android SDK (platform 35). Set `sdk.dir` in `android/local.properties` or `ANDROID_HOME`.

```bash
cd android
./gradlew assembleRelease          # app/build/outputs/apk/release/app-release.apk
node --test tests/calc.test.js     # mêmes cas que test_calcul.py / test_manual.py
```

Without `SKELLO_KEYSTORE` (+ `SKELLO_KEYSTORE_PASSWORD`, `SKELLO_KEY_ALIAS`, `SKELLO_KEY_PASSWORD`), the release APK is signed with the local debug key: fine for sideloading, but an update built on another machine must be uninstalled first.

## Project notes / À propos

Independent community project; not affiliated with or endorsed by Skello. The supplied character illustration is used as the project icon. No ownership of the character or third-party artwork is claimed. No blanket license is granted for that artwork; dependencies retain their respective licenses.
