"""Constants of Salt Fiber."""

import datetime

DOMAIN = "salt_fiber"

# Salt's factory address for the Fiber Box.
DEFAULT_HOST = "192.168.1.1"
DEFAULT_USERNAME = "admin"

MANUFACTURER = "Arcadyan"
MODEL = "Salt Fiber Box"

# Five requests each time (login page, login, index, status, logout).  A drop
# shorter than this still shows: the box's uptime starts again at zero.
UPDATE_INTERVAL = datetime.timedelta(seconds=60)

# The uptime is read to the second and the poll takes a moment, so "connected
# since" wobbles by a second or two between reads.  A new start earlier than
# this after the last one is that wobble, not a drop.
SINCE_TOLERANCE = datetime.timedelta(seconds=30)
