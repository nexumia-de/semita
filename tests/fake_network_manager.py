"""A stand-in for NetworkManager on a private D-Bus, with the parts
semita.position reads. All networks are invented."""

from gi.repository import Gio, GLib

from semita.position.access_points import boottime

NM = "org.freedesktop.NetworkManager"
ROOT = "/org/freedesktop/NetworkManager"
WLAN = f"{ROOT}/Devices/2"
PROPERTIES = "org.freedesktop.DBus.Properties"
_XML = """
<node>
  <interface name="org.freedesktop.DBus.Properties">
    <method name="GetAll">
      <arg type="s" direction="in"/><arg type="a{sv}" direction="out"/>
    </method>
    <signal name="PropertiesChanged">
      <arg type="s"/><arg type="a{sv}"/><arg type="as"/>
    </signal>
  </interface>
  <interface name="org.freedesktop.NetworkManager.Device.Wireless">
    <method name="RequestScan"><arg type="a{sv}" direction="in"/></method>
    <method name="GetAllAccessPoints"><arg type="ao" direction="out"/></method>
  </interface>
</node>"""


def connect(address):
    flags = (
        Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT
        | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION
    )
    return Gio.DBusConnection.new_for_address_sync(address, flags, None, None)


class FakeNetworkManager:
    """`client` is the connection for the WifiScanner. `errors` maps a
    method to the D-Bus error name it answers with. A requested scan ends
    at once, or with finish_scan() when `slow`."""

    def __init__(self, address):
        self.client = connect(address)
        self._bus = connect(address)
        self._interfaces = Gio.DBusNodeInfo.new_for_xml(_XML).interfaces
        self.calls = []
        self.errors = {}
        self.slow = False
        self.objects = {}
        self.add(ROOT, NM, WirelessEnabled=("b", True), Devices=("ao", []))
        self._request_name()

    def _request_name(self):
        self._bus.call_sync(
            "org.freedesktop.DBus",
            "/org/freedesktop/DBus",
            "org.freedesktop.DBus",
            "RequestName",
            GLib.Variant("(su)", (NM, 0)),
            None,
            Gio.DBusCallFlags.NONE,
            -1,
            None,
        )

    def close(self):
        for connection in (self.client, self._bus):
            connection.set_exit_on_close(False)
            connection.close_sync(None)

    def add(self, path, interface, **properties):
        """Properties as (signature, value)."""
        if path not in self.objects:
            self.objects[path] = {}
            for each in self._interfaces:
                self._bus.register_object(path, each, self._on_call, None, None)
        values = {name: GLib.Variant(*value) for name, value in properties.items()}
        self.objects[path].setdefault(interface, {}).update(values)

    def add_device(self, path=WLAN, kind=2, state=100):
        self.add(path, f"{NM}.Device", DeviceType=("u", kind), State=("u", state))
        self.add(path, f"{NM}.Device.Wireless", LastScan=("x", -1), ActiveAccessPoint=("o", "/"))
        self.add(ROOT, NM, Devices=("ao", [p for p in self.objects if "/Devices/" in p]))

    def add_access_point(self, number, ssid, strength=50, age=0, connected=False):
        path = f"{ROOT}/AccessPoint/{number}"
        self.add(
            path,
            f"{NM}.AccessPoint",
            HwAddress=("s", f"02:00:00:00:00:{number:02X}"),
            Ssid=("ay", ssid.encode()),
            Strength=("y", strength),
            Frequency=("u", 5180),
            LastSeen=("i", int(boottime()) - age),
        )
        if connected:
            self.add(WLAN, f"{NM}.Device.Wireless", ActiveAccessPoint=("o", path))
        return path

    def finish_scan(self):
        now = GLib.Variant("x", int(boottime() * 1000))
        self.objects[WLAN][f"{NM}.Device.Wireless"]["LastScan"] = now
        changed = GLib.Variant("(sa{sv}as)", (f"{NM}.Device.Wireless", {"LastScan": now}, []))
        self._bus.emit_signal(None, WLAN, PROPERTIES, "PropertiesChanged", changed)

    def _on_call(self, _bus, _sender, path, _interface, method, arguments, invocation):
        self.calls.append(method)
        if method in self.errors:
            invocation.return_dbus_error(self.errors[method], "no")
        elif method == "GetAll":
            properties = self.objects[path].get(arguments.unpack()[0], {})
            invocation.return_value(GLib.Variant("(a{sv})", (properties,)))
        elif method == "GetAllAccessPoints":
            paths = [p for p in self.objects if "/AccessPoint/" in p]
            # The last one went out of reach before it is read.
            invocation.return_value(GLib.Variant("(ao)", ([*paths, f"{ROOT}/AccessPoint/99"],)))
        else:
            invocation.return_value(None)
            if not self.slow:
                self.finish_scan()
