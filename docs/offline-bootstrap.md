# Offline profile bootstrap

The standalone desktop prototype opens the checked-in catalog manifest and stores local profiles, characters and orientation progress using the [v1 save contract](offline-data-model.md). Its interface and orientation are original. The prototype runs independently of the stock Adobe AIR client.

## Run the desktop prototype

The launcher uses Python 3.10 or later with Tk and SQLite support. From the repository root on Windows, run:

```powershell
py -3 -B -m offline_bootstrap
```

On Linux or macOS, run:

```bash
python3 -B -m offline_bootstrap
```

Create a profile, enter a character name, and choose **New character**. The selection shows the saved character's level, XP and orientation progress. **Finish orientation** saves that progress immediately. Close the window and reopen the application to load the same save. Character lists are scoped to their selected profiles.

Choose **Training Ring** from the selected character after orientation to start the [local battle encounter](local-battle.md).
Choose **Progression** to spend attribute points, start a rank trial, or manage a division and advanced studies. See the [progression rules](local-progression.md).
Choose **Mission Room** for [story and daily missions](local-missions.md).

The default save is `Offline Character Workspace/save.sqlite3` under the operating system's local application-data directory. Use `--save <path>` to open a specific database or test with a fresh one. The launcher reads the manifest locally before opening a save. A populated database with unsupported metadata or a mismatched catalog revision is rejected and preserved.

## Verification and scope

On Linux, two separate GUI launches under Xvfb exercised profile creation, character creation, orientation, closing, reopening and selection. A process-level socket filter blocked IPv4, IPv6 and packet sockets while allowing the Unix socket used by Xvfb. The syscall trace showed only the two deliberately blocked Internet-socket probes from the test harness. Separate SQLite checks covered concurrent initialization, cross-profile isolation, Unicode names and preservation of a save with a newer schema.

Windows execution remains unverified. The prototype uses its own startup and orientation.
