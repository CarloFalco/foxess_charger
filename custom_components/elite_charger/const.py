"""Constants for the Elite Charger integration."""

from datetime import timedelta

DOMAIN = "elite_charger"

CONF_HOST = "host"
SCAN_INTERVAL = timedelta(seconds=60)

# Gun states in which a charging session is open (the switch shows "on").
SESSION_STATES = {"start", "charge", "car_pause", "pile_pause", "delay_start"}
# Gun states with the cable plugged into the car.
PLUGGED_STATES = SESSION_STATES | {"insert_gun", "stop", "reservation"}
