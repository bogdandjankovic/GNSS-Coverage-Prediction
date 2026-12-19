"""
live_cmd.py

Allows free control of the connected motor for testing purposes.

Organization:
    Purdue Northwest
    
Authors:
    Jesse Dance
    Amadeo Kincaid
    Wei Dai

Date:
    2026-07-08
"""

import os
import sys
from functools import partial
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from gps_common.motor import manual_motor_control, send_motor_command  # noqa: E402

os.chdir(Path(__file__).resolve().parent)

# Configuration
url = "http://192.168.1.14:5000/send_command"  # Change if needed
send_command = partial(send_motor_command, url)

def main():
    send_command(0.0, 0.0)
    print("Pan-Tilt Control Console")

    manual_motor_control(send_command)

if __name__ == "__main__":
    main()
