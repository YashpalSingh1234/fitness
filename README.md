# FIT60 – The Comeback

FIT60 is an offline 60-day fitness tracker built with Kivy, KivyMD, and SQLite. It includes a calendar that follows the device’s local date, nine training phases, individual recovery check-ins, guided cardio and lifting sessions, an Indian food library, and private progress tracking.

## Windows desktop

From the project folder in PowerShell, use Python 3.10–3.12.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe main.py
```

Start on Today after completing onboarding. Enter training equipment and a recent gym break to tailor the plan. Preferred times, goals, theme, and local data tools are in Profile. Steps and running distance are entered manually. When a rest day is recommended, mark recovery complete or finish its optional gentle session to record adherence.

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m scripts.smoke_desktop
```

The smoke test opens a real Kivy window, uses a disposable local database, and exercises onboarding, readiness, workout logging and pause/resume, meal and water logging, calendar navigation, measurements, and preferences. Screenshots from the smoke test are saved in `.fit60-smoke/`. KivyMD 1.2.0 is the pinned stable release and currently emits an upstream deprecation warning.

## Build the Android APK with WSL2

On the development machine, `wsl --list --verbose` reported that no Linux distribution was installed. The Android APK and device-side notifications, vibration, and file pickers remain unverified until an Ubuntu build and device test are available.

Open PowerShell as administrator and install Ubuntu 24.04 LTS as a WSL2 distribution. Complete any restart or Ubuntu first-run username prompts before continuing. The version column should say `2`.

```powershell
wsl --set-default-version 2
wsl --install -d Ubuntu-24.04
wsl --list --verbose
wsl -d Ubuntu-24.04
```

If a distribution already exists with version `1`, run `wsl --set-version Ubuntu-24.04 2` in PowerShell. [Ubuntu’s WSL2 installation guide](https://documentation.ubuntu.com/wsl/latest/howto/install-ubuntu-wsl2/)

Inside the Ubuntu terminal, install the build dependencies and copy the project into the Linux filesystem.

```bash
sudo apt update
sudo apt install -y build-essential git zip unzip rsync openjdk-17-jdk python3-venv \
  autoconf automake autopoint gettext libtool pkg-config zlib1g-dev \
  libncurses-dev libtinfo6 cmake libffi-dev libssl-dev liblzma-dev
mkdir -p "$HOME/fit60"
rsync -a --exclude .venv --exclude .git --exclude .fit60-smoke --exclude .pytest_cache \
  --exclude .buildozer --exclude __pycache__ --exclude bin \
  /mnt/c/Users/Phibonacci/Desktop/gym_app/ "$HOME/fit60/"
python3 -m venv "$HOME/.venvs/fit60-android"
source "$HOME/.venvs/fit60-android/bin/activate"
python -m pip install 'buildozer==1.6.0' 'Cython==0.29.37' setuptools wheel
cd "$HOME/fit60"
buildozer -v android debug
```

The first build downloads the Android toolchain and may prompt for SDK license acceptance. The configuration pins python-for-Android `v2026.05.09`, targets SDK 35 with NDK r28c, and builds one portrait `arm64-v8a` APK for Android 7.0 and newer. You can run `bash scripts/build_android.sh` in the same environment to build and print the actual APK path. [Buildozer installation guide](https://github.com/kivy/buildozer/blob/master/docs/source/installation.rst) · [python-for-Android release](https://github.com/kivy/python-for-android/releases/tag/v2026.05.09)

After a successful build, copy the APK back to Windows.

```bash
ls -lh bin/*.apk
mkdir -p /mnt/c/Users/Phibonacci/Desktop/gym_app/bin
cp -v bin/*.apk /mnt/c/Users/Phibonacci/Desktop/gym_app/bin/
```

Transfer the debug APK to an ARM64 phone and open it with Android’s package installer. With Android Platform Tools and USB debugging enabled, you can also run `adb install -r` followed by the path to the APK. Verify launch in airplane mode, resuming a set or timer, file picker import/export, and reminder delivery with the app closed. [Android Platform Tools](https://developer.android.com/tools/releases/platform-tools)

## On-device behavior

- Reminders are off by default. Enable them in Profile and grant notifications on Android 13 or later. Workout reminders skip Sunday and dates marked Red. They use inexact Android alarms, so Android can delay delivery during idle. Reopen the app after an Android force stop to reschedule alarms. [Android alarm scheduling](https://developer.android.com/develop/background-work/services/alarms) · [Android notification permission](https://developer.android.com/develop/ui/compose/notifications/notification-permission)
- Completed sets save immediately. The workout timer derives elapsed time from saved timestamps. It can catch up after suspension or restart. Confirm the completed cardio session in the app. Timer chimes and vibration are produced by the live app, so an interval can finish silently while Android suspends it.
- SQLite and resized progress photos live in the app’s private data directory. Export CSV workouts or measurements and an unencrypted JSON backup through Profile. Backups include personal data, photos, and in-progress sessions. Choose an on-device directory in the system picker to keep an export local. Restoring replaces the current app data after confirming and validating the selected backup. [Android Storage Access Framework](https://developer.android.com/training/data-storage/shared/documents-files)
- Nutrition targets are optional. FIT60 uses the Mifflin–St Jeor equation when the necessary profile data and opt-in are present. Its deficit rules conservatively gate weight-loss estimates and use maintenance when a deficit would cross the app’s energy guardrails. Food entries are approximate per 100 g, and prepared-dish values vary with recipes and portions. [Mifflin–St Jeor study](https://pubmed.ncbi.nlm.nih.gov/2305711/) · [ISSN position stand on protein and exercise](https://pubmed.ncbi.nlm.nih.gov/28642676/)

## Project layout

- `app/catalog.py` contains the weekly schedule, phase parameters, and exercise library. `data/foods.json` contains the local food estimates.
- `app/services/` holds the training rules, workout state machine, timer, nutrition, reports, reminders, and private file handling.
- `app/database/` holds the versioned SQLite schema and repository. `app/screens/` and `app/widgets/` implement the interface.
- `android/` contains the native reminder receiver, document bridge, and Android resources. `scripts/make_assets.py` regenerates the original launcher icon, splash, and timer sound.
