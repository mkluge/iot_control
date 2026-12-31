#!/usr/bin/python
# -*- coding: utf-8 -*-

""" definitions for GPIO pins on a raspberry pi as binary sensors
"""

from typing import Dict
import RPi.GPIO as GPIO
import logging
from iot_control.iotdevicebase import IoTDeviceBase
from iot_control.iotfactory import IoTFactory


@IoTFactory.register_device("raspi-binary-sensor")
class IoTraspibinarysensor(IoTDeviceBase):
    """ binary sensor class to act upon an input GPIO pin on a Raspi
    """

    # stores mapping of binary sensors to pins
    sensors = {}
    
    # handle for a pending autooff event
    handle = None

    def __init__(self, **kwargs):
        super().__init__()
        setupdata = kwargs.get("config")
        self.conf = setupdata
        GPIO.setmode(GPIO.BCM)  # GPIO Nummern statt Board Nummern
        GPIO.setwarnings(False)

        sensors_cfg = setupdata["binary-sensors"]

        def callback(pin):
            # Let read_data handle a failed pin without losing other readings.
            self.runtime.trigger_for_device(self)

        for sensor in sensors_cfg:
            cfg = sensors_cfg[sensor]
            pin = cfg["pin"]
            if "device_class" in cfg:
                self.device_class = cfg["device_class"]
            else:
                self.device_class = None

            GPIO.setup(pin, GPIO.IN, pull_up_down=GPIO.PUD_UP)  # GPIO Modus zuweisen
            self.sensors[sensor] = pin

            GPIO.add_event_detect( pin, GPIO.BOTH, callback= callback, bouncetime=100 )

    def read_data(self) -> Dict:
        """ read data """
        val = {}
        for sensor in self.sensors:
            pin = self.sensors[sensor]
            try:
                state = GPIO.input(pin)
            except (OSError, RuntimeError) as error:
                logging.getLogger("iot_control").error(
                    "Error reading %s on GPIO %s: %s", sensor, pin, error
                )
                continue
            val[sensor] = self.conf["payload_on" if state else "payload_off"]
        return val

    def sensor_list(self) -> list:
        return self.sensors.keys()

    def set_state(self, messages: Dict) -> bool:
        """ should not happen because this device won't accept a state change """
        return False 

    def shutdown(self, _) -> None:
        """ Don't need to clean up for input pins """
        for sensor in self.sensors:
            pin = self.sensors[sensor]
            #GPIO.output(pin, GPIO.LOW)
