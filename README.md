# Google Drive Mount 0.6.1 for Linux

Google Drive Mount streams My Drive into a private FUSE folder under ~/Google Drive. This is an independent development build for x86-64 Linux with a systemd user session and an unlocked Secret Service keyring. It includes a custom engine built from rclone v1.76.0 and an optional Omarchy bar widget. No Google account, client credentials or private signing key ship with the packages.

[Download the signed preview](https://github.com/meysamkay/gdrive-mount/releases/latest) · [Omarchy widget](https://github.com/meysamkay/omarchy-gdrive)

**Preview release.** Bring your own Google Desktop OAuth client. Start with a test account. Public Google verification is not included. This project is independent of Google and Omarchy.

## Install and verify

Use one installation method. Avoid mixing a user installation with a distribution package. For an existing trusted installation, verify a new archive before unpacking it.

```sh
gdrive verify gdrive-omarchy.tar.gz SHA256SUMS
```

Keep SHA256SUMS.sig beside SHA256SUMS. The command checks the Ed25519 signature using the previously installed public key, rejects older versions and compares the artifact digest. For a first installation obtain the public key independently from the maintainer. Never rely on a verification program or public key obtained only from the archive being checked. The detached signature covers the manifest and its listed package digests. It does not confer distribution approval or package-manager trust.

For an Omarchy user installation, run the following from the verified archive.

```sh
sudo pacman -S --needed gocryptfs libnotify fuse3 libsecret python-gobject python-cryptography libadwaita zenity python xdg-utils
./install.sh
~/.local/bin/gdrive
```

For a source rebuild, install Go and patch, then run engine/build.sh before installing. The bundled helper is used if present. The Arch recipe uses the adjacent verified local archive. Put a copy beside aur/PKGBUILD and run makepkg --verifysource in that directory. There is no AUR listing. To opt into signed release checks, set GDRIVE_UPDATE_FEED to https://github.com/meysamkay/gdrive-mount/releases/latest/download in your application environment.

## Connect and manage

Choose **Add account** and a short local name such as work. The first connection on a new installation requires your Google Desktop OAuth client ID and secret in local prompts. Enable Drive API and allow your user in Google Auth Platform. Additional accounts can reuse a local desktop client. Sign in using Google's browser page. The application requests full Drive access. Google Workspace policy may restrict it. OAuth grants in external testing can expire after seven days. Publishing and verification are separate processes. Review Google's [Drive authorization guidance](https://developers.google.com/workspace/drive/api/guides/api-specific-auth) before distribution.

Expand an account to open files, add a GTK bookmark, refresh listings, renew authorization or set limits. Renewed sign-in must match the account originally registered for that cache. Settings apply at next mount. The default cache target is 10 GiB, network rate is unlimited and writeback starts five seconds after close. Remote changes are polled every 15 seconds and directory caching can add latency. The bar indicates when updates are stale or the upload count is unavailable. The per-user installer includes the widget by default. Pass `--app-only` to leave the widget to the Omarchy plugin manager. Enable it with `omarchy-plugin-enable meysam.gdrive --section right`.

- **Normal mount** supports reading, writing, renaming and deletion. Deletion requests Drive Trash where available. Never put local files into a disconnected mount path.
- **Read-only views** let you browse Shared with me, a Shared Drive where available, or My Drive with Google-native documents represented by browser links. Each view has a separate mount, cache and login service. Disconnect views separately.
- **Offline folders** are opt-in. Choose a subfolder while connected. Open the encrypted local copy from the dashboard and use Sync now after reconnecting. Keep the encrypted volume mounted. Offline copies are separate from cache eviction. The bisync policy requests zero deletions and preserves conflicting changes under different names. Review paused transfers manually. Removing a selection archives its local files under offline/retired inside the vault. No whole-drive offline mirror is enabled.
- **Conflict handling** compares cached and current fingerprints. Ordinary mounted file replacements use a conditional Drive v2 upload with If-Match. A stale version causes a separate local conflict copy. New uploads use create-only semantics. Google can store duplicate names if two clients create a file together. Existing file replacements use a single request and may restart from the beginning after an interruption. This guard does not make renames, deletes, offline bisync, partial writes or multi-file saves atomic. Keep separate backups and avoid simultaneous writers.

## Recovery and privacy

Run `gdrive status work` before disconnecting. Pending files and unreadable cache metadata block normal disconnection. Close open handles first. The shutdown watcher requests a bounded delay. Power failures or forced unmounts can still interrupt uploads. Reconnect the same account and verify important changes online. After an upgrade, close open files, check pending uploads and restart each active mount so the running binary matches the installed build.

Credentials live in Secret Service. OAuth uses PKCE and a loopback callback with state verification. Configuration reaches the helper through a private pipe and stays in memory. gocryptfs encrypts the cache and offline files. The unlocked files, logs, application temporary files, swap and other processes under the same user remain part of the local trust boundary. Log entries can contain filenames. Account labels, identifiers derived from the Google user ID, preferences and activity counts are stored outside the vault. The keyring and application state must be backed up securely. Losing the vault key can lose pending edits. No secure erasure of SSD blocks or prior snapshots is implied by migration.

## Releases and tests

The dashboard checks for signed release metadata only when GDRIVE_UPDATE_FEED is set to an HTTPS directory holding SHA256SUMS and SHA256SUMS.sig. It never executes downloaded code. This development build has no automatic installer. Local releases use a dedicated key in Secret Service. A public publisher must establish an independently trusted signing identity, hosting, licensing, OAuth verification and an update policy before distribution.

Run bash test.sh, python test-watch.py, python test-offline.py, python test-conflicts.py and bash live-test.sh after installation. The last command mounts a disposable encrypted local backend. Run python test-dashboard.py and python test-dashboard.py folders for UI checks. Test-views and verify-refresh use the test account and require authorization. Do not run against personal or production data.

Run bash package.sh in a trusted checkout to rebuild the packages. Packaging needs the local signing identity matching release.pub. Never replace a trusted public key silently. The bundled Go dependency notices are in build/NOTICES.

## Removal

Close files, sync offline work and verify uploads. Disconnect accounts and views in the dashboard. Disable the Omarchy widget. Remove the installed package or user launcher, ~/.local/bin/gdrive, ~/.local/lib/gdrive-mount, the three gdrive-*.service templates in ~/.config/systemd/user and the meysam.gdrive widget directory. Run systemctl --user daemon-reload. The cache and keyring entries are retained deliberately. Confirm backups before retiring any account, deleting either keyring entry or revoking access in Google Account settings.


## License

The original project code is available under the [MIT license](LICENSE). The engine incorporates [rclone](https://github.com/rclone/rclone) under its [own MIT notice](engine/COPYING). See the release notices for dependencies. Trademarks belong to their respective owners.
