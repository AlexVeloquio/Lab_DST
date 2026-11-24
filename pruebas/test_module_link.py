"""Protocol tests with a fake serial device. Never opens a hardware port."""
from pathlib import Path
import sys
import time
import unittest
import tempfile
from unittest.mock import patch
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pc"))
from core.module_link import ModuleLink, PATTERNS


class Device:
    def __init__(self):
        self.commands = []
        self.armed = False
        self.response = b""
        self.fail = False
        self.q = [0.0, 0.0]

    def reset_input_buffer(self):
        pass

    def write(self, data):
        if self.fail:
            raise OSError("simulated disconnect")
        cmd = data.decode().strip()
        self.commands.append(cmd)
        if cmd == "ARM":
            self.armed = True
        if cmd == "OFF":
            self.armed = False
        if cmd.startswith("MOVE "):
            self.q = [float(v) for v in cmd.split()[1:]]
        self.response = (f"OK health=1 armed={int(self.armed)} busy=0 q1={self.q[0]} q2={self.q[1]} proto=SOFIA_TRACK1 stream=0\n"
                         if cmd == "STATUS" else "OK\n").encode()

    def readline(self):
        out, self.response = self.response, b""
        return out

    def close(self):
        pass


def wait_for(predicate, seconds=3):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(0.01)
    raise AssertionError("Timed out waiting for worker")


class Tests(unittest.TestCase):
    def test_csv_lock_does_not_disconnect_or_repeat_arm(self):
        link, device = self.make_link()
        original = Path.open
        def locked_csv(path, *args, **kwargs):
            if path.suffix == ".csv":
                raise PermissionError("simulated locked log")
            return original(path, *args, **kwargs)
        with patch.object(Path, "open", locked_csv):
            link.control("ARM")
            wait_for(lambda: link.enabled)
            self.assertTrue(link.connected)
            self.assertEqual(device.commands.count("ARM"), 1)
            self.assertTrue(link._record_buffer)
            self.assertTrue(link.move(1, 0))
            wait_for(lambda: "MOVE 1.00 0.00" in device.commands)
            self.assertTrue(link.connected)
            self.assertEqual(device.commands.count("ARM"), 1)
        wait_for(lambda: not link._record_buffer)

    def test_csv_lock_uses_local_fallback(self):
        link, device = self.make_link()
        primary = link.evidence
        original = Path.open
        def lock_primary(path, *args, **kwargs):
            if path == primary:
                raise PermissionError("simulated cloud file lock")
            return original(path, *args, **kwargs)
        with patch.object(Path, "open", lock_primary):
            link.control("ARM")
            wait_for(lambda: link.enabled)
            self.assertEqual(link.evidence, link._local_evidence)
            self.assertTrue(link.connected)
            self.assertEqual(device.commands.count("ARM"), 1)

    def test_usb_only_and_stable_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            link = ModuleLink("COM7", centers_path=Path(directory) / "centros.json")
            with patch("serial.tools.list_ports.comports", return_value=[SimpleNamespace(
                    device="COM7", vid=None, pid=None, serial_number=None)]):
                with self.assertRaises(ValueError):
                    link._usb_identity()
            with patch("serial.tools.list_ports.comports", return_value=[SimpleNamespace(
                    device="COM7", vid=0x10C4, pid=0xEA60, serial_number="0001")]):
                self.assertEqual(link._usb_identity(), "USB:10C4:EA60:0001")

    def test_status_does_not_cancel_and_center_requires_idle(self):
        link, device = self.make_link()
        link._cancel.clear()
        link.control("STATUS")
        self.assertFalse(link._cancel.is_set())
        self.assertFalse(link.save_center())  # Not enabled yet.
        link.control("ARM")
        wait_for(lambda: link.enabled)
        link._cancel.clear()
        link.control("ARM")
        self.assertFalse(link._cancel.is_set())
        device_busy = dict(health="1", armed="1", busy="1", stream="0", q1="2", q2="3")
        with patch.object(link, "_status", return_value=device_busy):
            with self.assertRaises(ValueError):
                link._save_center()
        self.assertFalse(link.centers.path.exists())

    def test_manual_destination_and_return(self):
        link, device = self.make_link()
        self.assertFalse(link.move(1, 0))
        for value in (6, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                link.move(value, 0)
        link.control("ARM")
        wait_for(lambda: link.enabled)
        self.assertTrue(link.move(1, 0))
        wait_for(lambda: "MOVE 1.00 0.00" in device.commands)
        self.assertTrue(link.move(0, 0))
        wait_for(lambda: "MOVE 0.00 0.00" in device.commands)

    def make_link(self, factory=None, centers_path=None):
        device = Device()
        if centers_path is None:
            temporary = tempfile.TemporaryDirectory()
            self.addCleanup(temporary.cleanup)
            centers_path = Path(temporary.name) / "centros.json"
        link = ModuleLink("SIMULATED_ONLY", serial_factory=factory or (lambda *a, **k: device),
                          startup_delay=0, reconnect_delay=0.02, centers_path=centers_path)
        self.addCleanup(lambda: (link.close(), link._thread.join(3)))
        link.start()
        wait_for(lambda: link.connected)
        return link, device

    def test_persistent_center_relative_moves_and_pattern_return(self):
        link, device = self.make_link()
        link.control("ARM")
        wait_for(lambda: link.enabled)
        link.move(2, -1)
        wait_for(lambda: device.q == [2, -1] and not link._executing)
        count = len(device.commands)
        self.assertTrue(link.save_center())
        wait_for(lambda: link.center_saved)
        self.assertEqual(link.center, (2, -1))
        self.assertFalse(any(c.startswith("MOVE") for c in device.commands[count:]))
        link.move(1, 0)
        wait_for(lambda: "MOVE 3.00 -1.00" in device.commands)
        link.move(0, 0)
        wait_for(lambda: "MOVE 2.00 -1.00" in device.commands[count:])
        count = len(device.commands)
        link.gesture("SALUDO")
        wait_for(lambda: len([c for c in device.commands[count:] if c.startswith("MOVE")]) == 4)
        self.assertEqual([c for c in device.commands[count:] if c.startswith("MOVE")][-1], "MOVE 2.00 -1.00")
        link.close()
        link._thread.join(3)
        restored, fresh = self.make_link(centers_path=link.centers.path)
        self.assertTrue(restored.center_saved)
        self.assertEqual(restored.center, (2, -1))
        self.assertNotIn("ARM", fresh.commands)
        self.assertFalse(any(c.startswith("MOVE") for c in fresh.commands))

    def test_route_limits_and_other_module_isolation(self):
        from core.centers import Centers
        link, device = self.make_link()
        link.control("ARM")
        wait_for(lambda: link.enabled)
        link.center = (19, 0)
        count = len(device.commands)
        with self.assertRaises(ValueError):
            link.gesture("SALUDO")
        self.assertFalse(any(c.startswith("MOVE") for c in device.commands[count:]))
        store = Centers(link.centers.path)
        store.save("OTHER_MODULE", (3, 4))
        self.assertIsNone(store.load(link.identity))
        with self.assertRaises(ValueError):
            store.save("OTHER_MODULE", (float("nan"), 0))

    def test_manual_arm_and_five_patterns(self):
        link, device = self.make_link()
        self.assertFalse(link.gesture("SALUDO"))
        self.assertNotIn("ARM", device.commands)
        link.control("ARM")
        wait_for(lambda: link.enabled)
        for name, pattern in PATTERNS.items():
            begin = len([c for c in device.commands if c.startswith("MOVE")])
            self.assertTrue(link.gesture(name))
            wait_for(lambda: len([c for c in device.commands if c.startswith("MOVE")]) == begin + len(pattern))
        link.control("STOP")
        wait_for(lambda: not link.enabled)
        self.assertFalse(link.gesture("PUNO"))

    def test_recovery_discards_arm_and_pending_motion(self):
        devices = []
        def factory(*a, **k):
            dev = Device()
            devices.append(dev)
            return dev
        link, _ = self.make_link(factory)
        link.control("ARM")
        wait_for(lambda: link.enabled)
        devices[0].fail = True
        wait_for(lambda: len(devices) >= 2 and link.connected)
        self.assertFalse(link.enabled)
        self.assertFalse(link.gesture("PAZ"))
        self.assertNotIn("ARM", devices[-1].commands)
        self.assertFalse(any(c.startswith("MOVE") for c in devices[-1].commands))


if __name__ == "__main__":
    unittest.main()
