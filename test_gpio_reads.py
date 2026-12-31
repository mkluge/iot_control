"""Exercise multi-pin reads without a Raspberry Pi."""

import sys
import unittest
from unittest.mock import Mock, call, patch

from iot_control.iotfactory import IoTFactory


class GPIOReadTest(unittest.TestCase):
    def setUp(self):
        pi = Mock()
        self.gpio = pi.GPIO
        modules = {"RPi": pi, "RPi.GPIO": self.gpio}
        with patch.dict(sys.modules, modules), patch.dict(IoTFactory.device_registry):
            from iot_control.iot_devices.iotraspibinarysensor import (
                IoTraspibinarysensor,
            )
            from iot_control.iot_devices.iotraspigpio import IoTraspigpio

            pins = {"first": {"pin": 4}, "bad": {"pin": 5}, "last": {"pin": 6}}
            config = {"payload_on": "on", "payload_off": "off"}
            with patch.object(IoTraspibinarysensor, "sensors", {}):
                self.sensor = IoTraspibinarysensor(
                    config={"binary-sensors": pins, **config}
                )
                self.sensor.sensors = self.sensor.sensors.copy()
            with patch.object(IoTraspigpio, "switches", {}):
                self.switch = IoTraspigpio(config={"switches": pins, **config})
                self.switch.switches = self.switch.switches.copy()

    def test_one_failed_pin_does_not_discard_other_readings(self):
        for device in (self.sensor, self.switch):
            with self.subTest(device=type(device).__name__):
                self.gpio.input.reset_mock()
                self.gpio.input.side_effect = [0, RuntimeError("unavailable"), 1]
                with self.assertLogs("iot_control", level="ERROR") as logs:
                    result = device.read_data()
                self.assertEqual(result, {"first": "off", "last": "on"})
                self.assertEqual(
                    self.gpio.input.call_args_list, [call(4), call(5), call(6)]
                )
                self.assertIn("bad", logs.output[0])

    def test_all_pins_fail_then_recover(self):
        self.gpio.input.side_effect = OSError("read failed")
        with self.assertLogs("iot_control", level="ERROR"):
            self.assertEqual(self.sensor.read_data(), {})
        self.gpio.input.side_effect = [1, 0, 1]
        self.assertEqual(
            self.sensor.read_data(), {"first": "on", "bad": "off", "last": "on"}
        )

    def test_event_schedules_a_read_without_sampling_the_pin_twice(self):
        self.sensor.give_runtime_reference(Mock())
        callback = self.gpio.add_event_detect.call_args[1]["callback"]
        self.gpio.input.side_effect = RuntimeError("unavailable")
        callback(6)
        self.sensor.runtime.trigger_for_device.assert_called_once_with(self.sensor)
        self.gpio.input.assert_not_called()
