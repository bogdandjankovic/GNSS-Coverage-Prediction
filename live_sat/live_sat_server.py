"""
live_sat_server.py

Recieves GPS ephemeris data through an NTRIP caster, calculates each
satellite's location using gps_solver, and streams the calculated location data
through a JSON server to be retrieved by live_passes.py

Organization:
    Purdue Northwest

Authors:
    Amadeo Kincaid Rivadeneyra
    Wei Dai

Date:
    2026-07-08
"""

from pyrtcm import RTCMReader
from gps_solver import gps_satellite_position
from pathlib import Path
import socket
import base64
import json
import time
import threading
import queue
import csv
import os

os.chdir(Path(__file__).resolve().parent)

# CONFIG

NTRIP_HOST = "products.igs-ip.net"
NTRIP_PORT = 2101
MOUNTPOINT = "BCEP00BKG0"

GPS_EPOCH = 315964800
OUTPUT_LOG_FILE = "live_satellite_orbit_log.csv"

# GLOBAL STATE

clients = set()
clients_lock = threading.Lock()

# Format: { prn: {"toe": float, "msg": RTCMMessage} }
ephemeris_db = {}
eph_lock = threading.Lock()

# Queue to ship data from engine loop safely over to the disk-writer thread
log_queue = queue.Queue()

# DATA LOGGER THREAD

def csv_logger_worker():
    """Consumes satellite records from the queue and writes them to a clean CSV."""
    print(f"[LOGGER] Writing orbital coordinates to {OUTPUT_LOG_FILE}")
    
    fields = ["unix_time", "gps_week", "gps_tow", "prn", "x_km", "y_km", "z_km", "clock_bias_us"]
    file_exists = os.path.isfile(OUTPUT_LOG_FILE)
    
    with open(OUTPUT_LOG_FILE, mode="a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        if not file_exists:
            writer.writeheader()
            
        while True:
            try:
                # Block until an entry arrives
                record = log_queue.get(timeout=1.0)
                writer.writerow(record)
                log_queue.task_done()
            except queue.Empty:
                continue

# CLIENT MANAGEMENT

def add_client(conn):
    with clients_lock:
        clients.add(conn)


def remove_client(conn):
    with clients_lock:
        clients.discard(conn)
    try:
        conn.close()
    except OSError :
        pass


def broadcast(data_bytes):
    dead = []
    with clients_lock:
        for client in clients:
            try:
                client.sendall(data_bytes)
            except OSError:
                dead.append(client)
    for client in dead:
        remove_client(client)


# NTRIP REQUEST

def get_credentials():
    username = os.getenv("EARTHDATA_USERNAME")
    password = os.getenv("EARTHDATA_PASSWORD")

    if not username or not password:
        raise RuntimeError(
            "Earthdata credentials not found.\n"
            "Please set EARTHDATA_USERNAME and EARTHDATA_PASSWORD environment variables."
        )

    return username, password

def build_request():
    username, password = get_credentials()

    auth = base64.b64encode(
        f"{username}:{password}".encode()
    ).decode()

    return (
        f"GET /{MOUNTPOINT} HTTP/1.0\r\n"
        f"User-Agent: NTRIP PythonClient\r\n"
        f"Authorization: Basic {auth}\r\n"
        f"\r\n"
    ).encode()


# JSON HUB SERVER

def client_server(host="0.0.0.0", port=9000):
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((host, port))
    server.listen()
    print(f"[JSON HUB] Listening on {port}")

    while True:
        conn, addr = server.accept()
        print(f"[CLIENT] Connected: {addr}")
        add_client(conn)


# NTRIP LOOP (Optimized Cache Implementation)

def ntrip_loop():
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.connect((NTRIP_HOST, NTRIP_PORT))
    sock.send(build_request())

    stream = sock.makefile("rb")
    rtk = RTCMReader(stream)

    print("[NTRIP] Connected and streaming")

    for _, msg in rtk:
        if msg is None or msg.identity != "1019":
            continue

        prn = getattr(msg, "DF009", None)
        toe = getattr(msg, "DF093", None)
        if prn is None or toe is None:
            continue

        # Check cache optimization layer
        with eph_lock:
            if prn in ephemeris_db and ephemeris_db[prn]["toe"] == toe:
                # Discard duplicate broadcast parameters
                continue
                
            # A new snapshot or a brand-new satellite has entered our range
            # print(f"[CACHE UPDATE] Fresh ephemeris cached for PRN {prn:02d} (TOE: {toe})")
            ephemeris_db[prn] = {
                "toe": toe,
                "msg": msg
            }


# CONSTELLATION ENGINE

def constellation_loop():
    print("[ENGINE] Constellation loop started")

    SECONDS_IN_WEEK = 604800
    HALF_WEEK = 302400
    LEAP_SECONDS = 18

    while True:
        unix_now = time.time()
        continuous_gps_time = unix_now - GPS_EPOCH + LEAP_SECONDS
        
        #gps_week = int(continuous_gps_time // SECONDS_IN_WEEK)
        gps_time = continuous_gps_time % SECONDS_IN_WEEK

        satellites = []
        with eph_lock:
            # Create a localized shallow copy of the data structures to keep locks brief
            current_ephemeris = dict(ephemeris_db)

        for prn, cache_item in current_ephemeris.items():
            try:
                eph = cache_item["msg"]
                toe = cache_item["toe"]
                tk = gps_time - toe

                if tk > HALF_WEEK:
                    tk -= SECONDS_IN_WEEK
                elif tk < -HALF_WEEK:
                    tk += SECONDS_IN_WEEK

                # Calculate coordinates using your optimized radian solver
                pos_m, _ = gps_satellite_position(eph, tk)
                
                # Convert from meters to kilometers for matching SP3 standard
                #x_km, y_km, z_km = pos_m / 1000.0
                
                # Convert clock correction seconds to microseconds for standard SP3 metrics
                #clock_bias_us = rel_corr_sec * 1e6

                # Push data to disk logger queue
                # log_queue.put({
                #     "unix_time": unix_now,
                #     "gps_week": gps_week,
                #     "gps_tow": gps_time,
                #     "prn": int(prn),
                #     "x_km": float(x_km),
                #     "y_km": float(y_km),
                #     "z_km": float(z_km),
                #     "clock_bias_us": float(clock_bias_us)
                # })

                satellites.append({
                    "prn": int(prn),
                    "ecef": {"x": float(pos_m[0]), "y": float(pos_m[1]), "z": float(pos_m[2])}
                })

            except Exception as e:
                print(f"[WARN] Failed PRN {prn}: {e}")

        packet = {
            "type": "constellation",
            "unix_time": unix_now,
            "gps_time": gps_time,
            "count": len(satellites),
            "satellites": satellites
        }

        broadcast((json.dumps(packet) + "\n").encode())
        time.sleep(1.0)


# MAIN

def main():
    print("[SYSTEM] Starting GPS hub...")

    threading.Thread(target=client_server, daemon=True).start()
    threading.Thread(target=constellation_loop, daemon=True).start()
    
    # Active local storage storage thread
    # threading.Thread(target=csv_logger_worker, daemon=True).start()

    ntrip_loop()


if __name__ == "__main__":
    main()