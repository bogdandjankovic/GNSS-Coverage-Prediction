"""Shared motor transport and interactive console helpers."""

import re

import requests

DEFAULT_HEADERS = {"Content-Type": "application/x-www-form-urlencoded"}


def send_motor_command(url, x, y, *, timeout=5):
    """Send one pan/tilt command and return the successful HTTP response."""
    command = f'base -c {{"T":133,"X":{x},"Y":{y},"SPD":0,"ACC":0}}'
    response = requests.post(
        url,
        data={"command": command},
        headers=DEFAULT_HEADERS,
        timeout=timeout,
    )
    response.raise_for_status()
    print(f"Sent X={x}, Y={y} -> Status: {response.status_code}")
    print("Response:", response.text)
    print()
    return response


def manual_motor_control(send_command):
    """Run the shared WASD/absolute-coordinate motor control console."""
    current_az = 0.0
    current_el = 0.0

    print("\nManual Motor Control Mode")
    print("w/s/a/d = relative move")
    print("Examples:")
    print("  w")
    print("  2s")
    print("  5a")
    print("  10d")
    print("Or enter absolute coordinates: az el")
    print("Type 'done' to finish\n")

    while True:
        line = input("Motor >>> ").strip().lower()

        if line == "done":
            return current_az, current_el

        match = re.fullmatch(r"(\d*)([wasd])", line)
        if match:
            amount_text, direction = match.groups()
            amount = int(amount_text) if amount_text else 1

            if direction == "w":
                current_el -= amount
            elif direction == "s":
                current_el += amount
            elif direction == "a":
                current_az += amount
            elif direction == "d":
                current_az -= amount

            send_command(current_az, current_el)
            print(f"Current Position: AZ={current_az:.1f} EL={current_el:.1f}")
            continue

        try:
            current_az, current_el = map(float, line.split())
        except ValueError:
            print("Invalid input.")
            print("Examples: w, 2s, 5a, 10d, 120 45")
            continue

        send_command(current_az, current_el)
        print(f"Moved to: AZ={current_az:.1f} EL={current_el:.1f}")
