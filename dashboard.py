"""Native Google Drive Mount account and transfer panel."""

import json
import os
import subprocess as sp
import threading
import time
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk


def button(icon, tip, callback):
    b = Gtk.Button(icon_name=icon, tooltip_text=tip, valign=Gtk.Align.CENTER)
    b.add_css_class("flat")
    b.connect("clicked", lambda *_: callback())
    return b


def human(size):
    for unit in ["B", "KiB", "MiB", "GiB", "TiB"]:
        if size < 1024 or unit == "TiB":
            return f"{size:.1f} {unit}"
        size /= 1024


def dashboard(g, smoke=False):
    app = Adw.Application(application_id="io.github.meysam.GDriveMount")

    def activate(app):
        if app.get_active_window():
            app.get_active_window().present()
            return
        win = Adw.ApplicationWindow(
            application=app,
            title="Google Drive Mount",
            default_width=660,
            default_height=610,
        )
        pane = Adw.ToolbarView()
        header = Adw.HeaderBar()
        pane.add_top_bar(header)
        overlay = Adw.ToastOverlay()
        overlay.set_child(pane)
        win.set_content(overlay)
        page = Adw.PreferencesPage()
        pane.set_content(page)
        group = Adw.PreferencesGroup(title="Accounts")
        page.add(group)
        cards = {}

        def message(text):
            overlay.add_toast(Adw.Toast(title=text, timeout=6))

        def command(args, success):
            def work():
                try:
                    p = sp.run(args, capture_output=True, text=True)
                    result = (
                        success
                        if p.returncode == 0
                        else "Operation failed. Check your connection and pending uploads."
                    )
                    if p.returncode and "Pending uploads detected" in p.stderr:
                        result = "Pending uploads detected. The drive is still mounted."
                    GLib.idle_add(message, result)
                except OSError:
                    GLib.idle_add(message, "Could not start the requested application.")

            threading.Thread(target=work, daemon=True).start()

        exe = str(g["prefix"] / "bin/gdrive")

        def connect():
            command([exe, "add"], "Account setup closed")

        add = Gtk.Button(label="Add account")
        add.add_css_class("suggested-action")
        add.connect("clicked", lambda *_: connect())
        header.pack_end(add)

        def check():
            def work():
                try:
                    p = sp.run(
                        [exe, "updates"], capture_output=True, text=True, timeout=45
                    )
                    text = p.stdout.strip() or "Update check failed."
                except (OSError, sp.SubprocessError):
                    text = "Update check failed. Check your connection."
                GLib.idle_add(message, text)

            threading.Thread(target=work, daemon=True).start()

        header.pack_end(
            button("system-software-update-symbolic", "Check for updates", check)
        )

        def settings(name):
            options = g["options"](name)
            alert = Adw.AlertDialog(
                heading="Transfer settings",
                body="Changes take effect on the next mount. A bandwidth of zero means unlimited.",
            )
            box = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
            box.add_css_class("boxed-list")
            controls = {}
            for key, label, low, high in [
                ("cache", "Cache target (GiB)", 1, 1024),
                ("rate", "Bandwidth (MiB/s)", 0, 10000),
                ("delay", "Upload delay (s)", 1, 300),
            ]:
                row = Adw.SpinRow.new_with_range(low, high, 1)
                row.set_title(label)
                row.set_value(options[key])
                box.append(row)
                controls[key] = row
            alert.set_extra_child(box)
            alert.add_response("cancel", "Cancel")
            alert.add_response("save", "Save")
            alert.set_response_appearance("save", Adw.ResponseAppearance.SUGGESTED)

            def respond(_, response):
                if response == "save":
                    g["save_options"](
                        name, {k: int(v.get_value()) for k, v in controls.items()}
                    )
                    message("Saved for the next mount")

            alert.connect("response", respond)
            alert.present(win)

        class Card:
            def __init__(self, name):
                self.name = name
                self.target = g["drives"] / name
                self.runtime = Path(os.environ["XDG_RUNTIME_DIR"]) / (
                    "gdrive-mount-" + name
                )
                self.busy = False
                self.prev = None
                self.quota = None
                self.updated = 0
                self.last = None
                self.row = Adw.ExpanderRow(title=name)
                group.add(self.row)
                self.row.add_prefix(
                    Gtk.Image(icon_name="drive-harddisk-symbolic", pixel_size=28)
                )
                self.open = button("folder-open-symbolic", "Open files", self.files)
                self.row.add_suffix(self.open)
                self.stats = Adw.ActionRow(title="Transfer activity")
                self.row.add_row(self.stats)
                self.bar = Gtk.ProgressBar(valign=Gtk.Align.CENTER, width_request=92)
                self.stats.add_suffix(self.bar)
                self.storage = Adw.ActionRow(title="Storage")
                self.row.add_row(self.storage)
                self.actions = Adw.ActionRow(title="Drive controls")
                self.actions.add_suffix(
                    button(
                        "emblem-system-symbolic",
                        "Transfer settings",
                        lambda: settings(name),
                    )
                )
                self.refresh = button(
                    "view-refresh-symbolic", "Refresh directory listings", self.reload
                )
                self.actions.add_suffix(self.refresh)
                self.toggle = Gtk.Button(valign=Gtk.Align.CENTER)
                self.toggle.connect("clicked", self.switch)
                self.actions.add_suffix(self.toggle)
                self.row.add_row(self.actions)
                self.folders = Adw.ActionRow(
                    title="Offline folders",
                    subtitle="Manage encrypted copies",
                    activatable=True,
                )
                self.folders.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
                self.folders.connect("activated", lambda *_: self.offline())
                self.row.add_row(self.folders)
                self.shared = Adw.ActionRow(
                    title="Add a read-only view",
                    subtitle="Shared drives, Shared with me or Google document links",
                    activatable=True,
                )
                self.shared.add_suffix(Gtk.Image(icon_name="list-add-symbolic"))
                self.shared.connect(
                    "activated",
                    lambda *_: command([exe, "view", self.name], "View setup closed"),
                )
                self.row.add_row(self.shared)
                self.favorite = button(
                    "bookmark-new-symbolic",
                    "Add to file manager sidebar",
                    self.bookmark,
                )
                self.actions.add_suffix(self.favorite)
                if (g["profile"](name) / "identity").is_file():
                    self.actions.add_suffix(
                        button(
                            "dialog-password-symbolic",
                            "Renew Google sign-in",
                            lambda: command(
                                [exe, "reconnect", name], "Sign-in dialog closed"
                            ),
                        )
                    )
                if self.target.is_mount():
                    self.row.set_expanded(True)
                self.tick()

            def bookmark(self):
                location = g["home"] / ".config/gtk-3.0/bookmarks"
                location.parent.mkdir(parents=True, exist_ok=True)
                uri = self.target.as_uri()
                old = location.read_text() if location.exists() else ""
                if not any(line.split(" ")[0] == uri for line in old.splitlines()):
                    with location.open("a") as out:
                        if old and not old.endswith("\n"):
                            out.write("\n")
                        out.write(uri + " Google Drive · " + self.name + "\n")
                message("Saved to GTK file manager bookmarks")

            def offline(self):
                import runpy

                lib = runpy.run_path(str(g["libdir"] / "offline.py"))
                try:
                    root = lib["locations"](g, self.name)
                    items = list(lib["records"](root))
                except (OSError, ValueError):
                    message("Offline folders require an unlocked encrypted cache.")
                    return
                dlg = Adw.AlertDialog(
                    heading="Offline folders",
                    body="Download a folder, edit its offline copy, then sync when online. Close files first. Deletions pause sync. Concurrent edits can produce conflict copies.",
                )
                box = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
                box.add_css_class("boxed-list")

                def remove(rel):
                    dlg.close()
                    confirm = Adw.AlertDialog(
                        heading="Stop syncing this folder?",
                        body="The offline copy and its history will stay in the encrypted archive. Cloud files stay in place.",
                    )
                    confirm.add_response("cancel", "Cancel")
                    confirm.add_response("stop", "Stop syncing")
                    confirm.connect(
                        "response",
                        lambda _, r: (
                            command(
                                [exe, "unpin", self.name, rel], "Archived offline copy"
                            )
                            if r == "stop"
                            else None
                        ),
                    )
                    confirm.present(win)

                for entry, rel in items:
                    stamp = entry / "synced"
                    status = (
                        "Paused · check sync"
                        if (entry / "paused").exists() or not stamp.exists()
                        else "Last sync "
                        + time.strftime(
                            "%d %b %H:%M", time.localtime(stamp.stat().st_mtime)
                        )
                    )
                    row = Adw.ActionRow(
                        title=GLib.markup_escape_text(rel), subtitle=status
                    )
                    row.add_suffix(
                        button(
                            "folder-open-symbolic",
                            "Open offline copy",
                            lambda *_, p=entry / "files": command(
                                ["xdg-open", str(p)], "Opened offline copy"
                            ),
                        )
                    )
                    row.add_suffix(
                        button(
                            "list-remove-symbolic",
                            "Stop syncing",
                            lambda *_, r=rel: remove(r),
                        )
                    )
                    box.append(row)
                if items:
                    dlg.set_extra_child(box)
                dlg.add_response("cancel", "Close")
                dlg.add_response("add", "Choose folder")
                if items:
                    dlg.add_response("sync", "Sync now")

                def respond(_, response):
                    if response == "add":
                        selector = Gtk.FileDialog(
                            title="Choose a folder inside " + self.name
                        )
                        from gi.repository import Gio

                        selector.set_initial_folder(
                            Gio.File.new_for_path(str(self.target))
                        )

                        def chosen(dialog, res):
                            try:
                                path = dialog.select_folder_finish(res).get_path()
                            except GLib.Error:
                                return
                            if path:
                                message("Downloading encrypted offline copy…")
                                command(
                                    [exe, "pin", self.name, path],
                                    "Offline download complete",
                                )

                        selector.select_folder(win, None, chosen)
                    if response == "sync":
                        message("Syncing offline folders…")
                        command([exe, "sync", self.name], "Offline folders synced")

                dlg.connect("response", respond)
                dlg.present(win)

            def files(self):
                if self.target.is_mount():
                    command(["xdg-open", str(self.target)], "Opened drive")

            def reload(self):
                self.updated = 0
                command(
                    [
                        "systemctl",
                        "--user",
                        "kill",
                        "-s",
                        "HUP",
                        "gdrive-mount@" + self.name + ".service",
                    ],
                    "Refreshing file list",
                )

            def switch(self, *_):
                if self.target.is_mount():
                    dlg = Adw.AlertDialog(
                        heading="Disconnect this drive?",
                        body="Close open files and verify important uploads first. This also turns off mounting at login.",
                    )
                    dlg.add_response("cancel", "Cancel")
                    dlg.add_response("off", "Disconnect")
                    dlg.connect(
                        "response",
                        lambda _, r: (
                            command([exe, "disable", self.name], "Disconnected")
                            if r == "off"
                            else None
                        ),
                    )
                    dlg.present(win)
                else:
                    command([exe, "enable", self.name], "Drive connected")

            def measure(self):
                try:
                    dirty = g["pending_uploads"](self.name)
                    if time.monotonic() - self.updated > 90:
                        fs = os.statvfs(self.target)
                        self.quota = (
                            fs.f_blocks * fs.f_frsize,
                            fs.f_bavail * fs.f_frsize,
                        )
                        self.updated = time.monotonic()
                except (OSError, ValueError):
                    dirty = None
                self.last = dirty
                self.busy = False

            def tick(self):
                on = self.target.is_mount()
                protected = (
                    self.name == "primary" and (g["base"] / "protected-id").exists()
                )
                self.open.set_sensitive(on)
                self.refresh.set_sensitive(on)
                self.toggle.set_label("Disconnect" if on else "Connect")
                self.toggle.set_sensitive(on or not protected)
                encrypted = (g["profile"](self.name) / "vault").exists()
                readonly = (g["profile"](self.name) / "view.json").exists()
                self.folders.set_visible(on and encrypted and not readonly)
                self.shared.set_visible(on and not readonly)
                self.favorite.set_sensitive(on)
                self.actions.set_subtitle(
                    "Encrypted cache" if encrypted else "Standard cache"
                )
                if not on:
                    self.row.set_subtitle(
                        "Protected · disconnected" if protected else "Disconnected"
                    )
                    self.stats.set_subtitle("No active mount")
                    self.storage.set_subtitle("Unavailable")
                    self.bar.set_visible(False)
                    self.updated = 0
                    return
                if not self.busy:
                    self.busy = True
                    threading.Thread(target=self.measure, daemon=True).start()
                try:
                    data = json.loads((self.runtime / "metrics").read_text())
                except (OSError, ValueError):
                    data = {}
                now = time.monotonic()
                count = data.get("bytes", 0)
                rate = (
                    max(0, (count - self.prev[1]) / (now - self.prev[0]))
                    if self.prev
                    else 0
                )
                self.prev = (now, count)
                total = data.get("total", 0)
                self.bar.set_visible(total > count)
                self.bar.set_fraction(min(1, count / max(1, total)))
                state = "Read-only" if readonly else "Mounted"
                if self.last:
                    state += f" · {self.last} pending"
                if rate:
                    state += " · " + human(rate) + "/s"
                if (self.runtime / "conflict").exists():
                    state += " · Conflict copy saved this session"
                self.row.set_subtitle(state)
                self.stats.set_subtitle(
                    f"{human(count)} this session · {data.get('errors', 0)} errors"
                )
                if self.quota and self.quota[0]:
                    total, free = self.quota
                    self.storage.set_subtitle(
                        f"{human(free)} available of {human(total)}"
                    )
                else:
                    self.storage.set_subtitle("Checking quota…")

        def update():
            for folder in sorted(g["base"].glob("*")):
                if (
                    folder.is_dir()
                    and not folder.is_symlink()
                    and folder.name not in cards
                ):
                    try:
                        g["profile"](folder.name)
                    except ValueError:
                        continue
                    cards[folder.name] = Card(folder.name)
            for card in cards.values():
                card.tick()
            try:
                g["write_state"]()
            except OSError:
                pass
            group.set_description(
                "Open a drive to browse its files. Expand an account to manage transfers."
                if cards
                else "Add an account to mount Google Drive."
            )
            return True

        update()
        GLib.timeout_add_seconds(3, update)

        def autocheck():
            def work():
                try:
                    p = sp.run(
                        [exe, "updates"], capture_output=True, text=True, timeout=45
                    )
                    out = p.stdout.strip()
                    if out.startswith("Update available"):
                        GLib.idle_add(message, out.replace("\n", " · "))
                except (OSError, sp.SubprocessError):
                    pass

            threading.Thread(target=work, daemon=True).start()

        autocheck()
        win.present()
        if smoke:
            if smoke == "folders" and "test" in cards:
                cards["test"].offline()
            elif cards:
                settings(next(iter(cards)))
            GLib.timeout_add(900, app.quit)

    app.connect("activate", activate)
    app.run([])
