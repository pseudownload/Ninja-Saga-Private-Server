# Ninja Sage: Offline Kit

Runs the whole Ninja-Saga-Private-Server stack on your own Windows PC so the
game plays with no internet connection. You need internet once, during setup.

The kit has no game files in it. It runs against your own copy of the
repository.

## What it does

The client in `Custom Client\NS Custom Client V1` is already wired to call
`https://ninjasage.test`, `https://clan.ninjasage.id` and
`https://crew.ninjasage.id`. The kit:

1. Downloads portable copies of **PHP 8.4**, **MariaDB 11.4** and **Node 22**
   into `Offline Kit\runtime`. Nothing gets installed system-wide.
2. Creates a private local certificate authority, plus an HTTPS certificate for
   those hostnames. It trusts the authority on this PC only.
3. Points those hostnames at `127.0.0.1` in the hosts file.
4. Sets up the Laravel game server: writes `.env`, installs the PHP libraries,
   creates the tables and seeds the item, skill, pet, mission and enemy data.
5. On **Play**, it starts MariaDB, the PHP game server, an HTTPS gateway on
   port 443, and the chat and PvP servers. Then it opens the game. When you
   close the game, everything shuts down.

## Install

1. Clone or download the repository, e.g.
   `git clone https://github.com/pseudownload/Ninja-Saga-Private-Server`
2. Copy the **`Offline Kit`** folder into the repo root, next to `Database` and
   `Custom Client`:
   ```
   Ninja-Saga-Private-Server\
     Custom Client\
     Database\
     Offline Kit\      <- here
     QoL Tools\
   ```
3. Double-click **`Setup.bat`**. It asks for administrator rights and takes a
   few minutes.
4. Double-click **`Play.bat`**. Register a new account in the game's login
   screen and play.

## Everyday use

| File | Does |
|---|---|
| `Play.bat` | Starts the servers and the game. Closing the game stops the servers. Keep its window open. |
| `Start-Server-Only.bat` | Starts the servers without the game, e.g. for the admin panel. |
| `Stop.bat` | Stops all servers. |
| `Setup.bat -ResetDatabase` | Deletes every account and all progress, then reseeds a fresh database. Run it from a terminal. |
| `Uninstall.bat` | Removes the hosts entries and the trusted certificate. Delete the folder afterwards to remove everything else. |

**Admin panel** (while the servers run): https://ninjasage.test/admin.
Log in as `admin@admin.test` with password `admin`. Use it to grant items,
gold and so on. `Database\Laragon\ninjasage\Documentation\Commands.txt` has
tinker one-liners. Open a tinker shell with:
```
cd Database\Laragon\ninjasage
..\..\..\Offline Kit\runtime\php\php.exe artisan tinker
```

Save data lives in `Offline Kit\data`. Back up that folder to keep your
progress. Logs are in `Offline Kit\logs`.

## Already have the downloads? (fully offline install)

Put these files in `Offline Kit\runtime\downloads` before running Setup.
Setup will use them instead of downloading:

- `php-8.4.x-nts-Win32-vs17-x64.zip` (windows.php.net)
- `mariadb-11.4.x-winx64.zip` (archive.mariadb.org)
- `node-v22.x.x-win-x64.zip` (nodejs.org)
- `composer.phar` (getcomposer.org)

The PHP libraries (`vendor`) still come from Composer the first time. To set
up a PC with no internet at all, run Setup on a connected PC first. Then copy
the whole repo folder, including `Database\Laragon\ninjasage\vendor` and
`Offline Kit\runtime`, and run Setup on the offline PC.

## Ports used (local only, bound to 127.0.0.1)

80, 443 (HTTPS gateway) · 8000 (PHP) · 3307 (MariaDB) · 3000 (PvP) ·
3002 (chat) · 843 (Flash socket policy)

If Play says a port is busy, close IIS, Skype, Laragon, XAMPP or other web
servers first.

## Fixes it applies to the repo

- `game_events.image_url` becomes nullable. Otherwise a later seed migration
  aborts `migrate` on a fresh MySQL or MariaDB database.
- `public\game_data\*.json` gets copied to `storage\app\private\game_data`,
  where `GameDataSeeder` looks for it. Otherwise the shop and skills are empty.
- Sets `QUEUE_CONNECTION=sync` (no queue worker needed). Points
  `SKILL_SWF_PATH` and `ENEMY_SWF_PATH` at the client's `skills` and `enemy`
  folders.

## Notes

- While the hosts entries exist, `clan.ninjasage.id` and `crew.ninjasage.id`
  resolve to your PC, not to the real sites. Run `Uninstall.bat` to undo this.
- Windows only, because the client is a Windows Adobe AIR build.
