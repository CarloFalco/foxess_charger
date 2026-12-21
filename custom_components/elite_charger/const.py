"""Constants for the Elite Charger integration."""

from datetime import timedelta

DOMAIN = "elite_charger"

CONF_HOST = "host"
SCAN_INTERVAL = timedelta(seconds=60)

# Gun states in which a charging session is open (the switch shows "on").
SESSION_STATES = {"start", "charge", "car_pause", "pile_pause", "delay_start"}
# Gun states with the cable plugged into the car.
PLUGGED_STATES = SESSION_STATES | {"insert_gun", "stop", "reservation"}

# Work mode: settings "chargingMode" (PileParamsPo.getWorkModeValue / WsHandler.setWorkModel).
# Only in "Controlled" the charger accepts start/stop from the app (and from HA);
# otherwise the app answers "Note in controlled mode" (NOT_CONTROL_MODEL).
WORK_MODE_CONTROLLED = "Controlled"
WORK_MODE_LOCKED = "Locked"
WORK_MODES = {
    "controlled": "Controlled",
    "plug_and_play": "DirectCharging",
    "locked": "Locked",
}
# The app lets the work mode change only with the gun in these states, or when
# the current mode is Locked (UIUtils.workModelState). None = state not known yet.
WORK_MODE_CHANGE_STATUSES = {"free", "fault", None}
