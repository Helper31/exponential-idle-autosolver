import unittest

from device_diagnostics import parse_devices


class TestDiagnostics(unittest.TestCase):
    def test_empty_devices(self):
        self.assertEqual(parse_devices("List of devices attached\n\n"), [])

    def test_ready_and_unauthorized_devices(self):
        output = (
            "* daemon not running; starting now at tcp:5037\n"
            "List of devices attached\n"
            "SCYBER0001       device product:M22GS model:Phone transport_id:3\n"
            "emulator-5554    unauthorized transport_id:4\n"
        )
        devices = parse_devices(output)
        self.assertEqual(len(devices), 2)
        self.assertEqual(devices[0].serial, "SCYBER0001")
        self.assertEqual(devices[0].state, "device")
        self.assertEqual(devices[1].state, "unauthorized")

    def test_offline_state(self):
        devices = parse_devices("List of devices attached\nABC\toffline\n")
        self.assertEqual(len(devices), 1)
        self.assertEqual((devices[0].serial, devices[0].state), ("ABC", "offline"))


if __name__ == "__main__":
    unittest.main()
