"""
sp3_to_az_el.py

Converts an sp3 file containing cartesian satellite coordinates into a CSV file
containing spherical satellite coordinates using Java Orekit.

Organization:
    Purdue Northwest

Authors:
    Jesse Dance
    Wei Dai

Date:
    2026-05-01
"""

import subprocess
from pathlib import Path
import re
from datetime import datetime, timedelta
import os

os.chdir(Path(__file__).resolve().parent)

def extract_date_from_sp3(filename: str):
    """
    Try to extract YYYY-MM-DD or YYYYDDD style dates from SP3 filename.
    Returns YYYY-MM-DD string or None if it fails.
    """

    name = filename.upper()

    match = re.search(r"(20\d{2}-\d{2}-\d{2})", name)
    if match:
        return match.group(1)

    match = re.search(r"(20\d{2})(\d{3})", name)
    if match:
        year = int(match.group(1))
        doy = int(match.group(2))

        date = datetime(year, 1, 1) + timedelta(days=doy - 1)
        return date.strftime("%Y-%m-%d")

    return None

def is_valid_date(date_str: str) -> bool:
    """
    Validates YYYY-MM-DD format strictly.
    """
    return bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", date_str))

def main():

    base_dir = Path(__file__).resolve().parent.parent.parent
    sp3_dir = (base_dir / "data/raw/unzipped_raw").resolve()
    java_dir = (base_dir / "java_orekit/src").resolve()

    sp3_files = sorted(sp3_dir.glob("*.SP3"))

    if not sp3_files:
        print("No SP3 files found.")
        return

    print("\nAvailable SP3 files:\n")

    for i, file in enumerate(sp3_files):
       print(f"[{i}] {file.name}")

    while True:
        choice = input("\nSelect file number: ").strip()

        if not choice.isdigit():
            print("Invalid input. Please enter a number.")
            continue

        idx = int(choice)

        if 0 <= idx < len(sp3_files):
            selected_file = sp3_files[idx]
            break
        else:
            print(f"Please enter a number between 0 and {len(sp3_files) - 1}")

    parsed_date = extract_date_from_sp3(selected_file.name)

    if parsed_date:
        date_str = parsed_date
        print(f"\nDetected date from filename: {date_str}")
    else:
        print("\nCould not parse date from filename.")

        while True:
            date_str = input("Enter date (YYYY-MM-DD): ").strip()

            if is_valid_date(date_str):
                break
            else:
                print("Invalid format. Please use YYYY-MM-DD (e.g., 2025-01-01)")

    print("\nObserver options:")
    print("1. Choose city")
    print("2. Enter coordinates")

    while True:
        location_mode = input("\nSelection: ").strip()
        if (location_mode == "1" or location_mode == "2"):
            break
        else:
            print("Invalid selection.")

    if location_mode == "1":

        cities = [
            "Chicago",
            "Boston",
            "Tokyo",
            "Rio",
            "Honolulu"
        ]

        print("\nAvailable cities:\n")
        for i, city in enumerate(cities):
            print(f"[{i}] {city}")

        while True:
            try:
                city_choice = input("\nSelect city number: ").strip()

                idx = int(city_choice)

                if 0 <= idx < len(cities):
                    observer_arg = cities[idx]
                    break
                else:
                    print(f"Please enter a number between 0 and {len(cities)-1}")

            except ValueError:
                print("Invalid input. Please enter a number corresponding to a city.")

    elif location_mode == "2":

        while True:
            raw = input("Enter latitude and longitude: ").strip()

            parts = raw.split()

            if len(parts) != 2:
                print("Invalid format. Please enter exactly: <lat> <lon> separated by a space.")
                continue

            try:
                lat = float(parts[0])
                lon = float(parts[1])
            except ValueError:
                print("Invalid numbers. Latitude and longitude must be valid floats.")
                continue
    
            if not (-90 <= lat <= 90):
                print("Latitude must be between -90 and 90.")
                continue

            if not (-180 <= lon <= 180):
                print("Longitude must be between -180 and 180.")
                continue

            observer_arg = f"{lat} {lon}"
            break

    else:
        print("Invalid selection.")
        return

    selected_file = selected_file.resolve()

    classpath = os.pathsep.join([
        ".",
        "./../libs/*"
    ])

    subprocess.run(
        [
            "javac",
            "-cp",
            classpath,
            "ConvertSP3_to_AzEl_V3.java"
        ],
        cwd=java_dir,
        check=True
    )


    subprocess.run(
        [
            "java",
            "-cp",
            classpath,
            "ConvertSP3_to_AzEl_V3",
            date_str,
            str(selected_file),
            observer_arg
        ],
        cwd=java_dir,
        check=True
    )


if __name__ == "__main__":
    main()