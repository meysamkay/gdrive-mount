"""Simulate power and network events without affecting the desktop."""

import runpy
from unittest.mock import Mock, patch

from gi.repository import Gio, GLib

g = runpy.run_path("gdrive")["watch_shutdown"].__globals__
bus = Mock()
fds = Mock()
fds.get.return_value = 42
bus.call_with_unix_fd_list_sync.return_value = (GLib.Variant("(h)", (0,)), fds)
monitor = Mock()
monitor.get_network_available.return_value = False
with (
    patch.object(Gio, "bus_get_sync", return_value=bus),
    patch.object(GLib, "MainLoop"),
    patch.object(Gio.NetworkMonitor, "get_default", return_value=monitor),
):
    g.update(
        pending_uploads=Mock(side_effect=[1, 0]),
        write_state=Mock(),
        sp=Mock(),
        os=Mock(environ={"XDG_RUNTIME_DIR": "/tmp"}),
    )
    g["watch_shutdown"]("probe")
    notify = bus.signal_subscribe.call_args.args[-1]
    notify(None, None, None, None, None, GLib.Variant("(b)", (True,)))
    g["os"].close.assert_called_once_with(42)
    g["sp"].Popen.assert_called_once()
    notify(None, None, None, None, None, GLib.Variant("(b)", (False,)))
    assert fds.get.call_count == 2
    change = monitor.connect.call_args.args[-1]
    change(monitor, True)
    change(monitor, True)
    g["sp"].run.assert_called_once_with(
        ["systemctl", "--user", "kill", "--signal=HUP", "gdrive-mount@probe.service"]
    )
print("Simulated shutdown, cancellation and reconnect passed")
