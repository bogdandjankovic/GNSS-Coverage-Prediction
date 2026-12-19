"""
fetch_sp3.py

Downloads GNSS satellite products through NASA depending on user input

Organization:
    Purdue Northwest

Authors:
    Jesse Dance
    Amadeo Kincaid Rivadeneyra
    Wei Dai

Date:
    2026-07-08
"""

from pathlib import Path
import os
import requests
from datetime import datetime, date, timedelta
import argparse
import logging
from time import sleep
import gzip
import shutil
import sys
import io

os.chdir(Path(__file__).resolve().parent)

# EARTHDATA CREDENTIALS

EARTHDATA_USERNAME = os.getenv("EARTHDATA_USERNAME")
EARTHDATA_PASSWORD = os.getenv("EARTHDATA_PASSWORD")

if not EARTHDATA_USERNAME or not EARTHDATA_PASSWORD:
    raise RuntimeError(
        "Please set EARTHDATA_USERNAME and EARTHDATA_PASSWORD "
        "environment variables."
    )

session = requests.Session()
session.auth = (EARTHDATA_USERNAME, EARTHDATA_PASSWORD)

# CONFIGURATION

CDDIS_BASE_URL = "https://cddis.nasa.gov/archive/gnss/products"
DATASET = "igs"
PRODUCT_TYPE = "opsult"
INTERVAL = "15M"
FILE_TYPE = "ORB"
FILE_EXT = "SP3.gz"

ZIPPED_DIR = Path("./../raw/zipped_raw")
UNZIPPED_DIR = Path("./../raw/unzipped_raw")
LAST_DATE_FILE = Path("./last_downloaded_date.txt")



def create_netrc(username, password):

    if os.name == "nt":
        netrc_path = Path.home() / "_netrc"
    else:
        netrc_path = Path.home() / ".netrc"

    content = f"""machine urs.earthdata.nasa.gov
                login {username}
                password {password}
                """
    netrc_path.write_text(content)

    try:
        netrc_path.chmod(0o600)
    except Exception:
        pass

    print(f"netrc created at {netrc_path}")


def setup_weekly_logger(target_date_str):
    gps_week = get_gps_week(target_date_str)
    log_dir = Path("./../logs/data_fetch_logs")
    log_dir.mkdir(parents=True, exist_ok=True)

    log_path = log_dir / f"sp3_downloader_week_{gps_week}.log"

    logging.basicConfig(
        filename=log_path,
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
        filemode='a'  # append mode
    )

# HELPER FUNCTIONS

def get_gps_week(date_str):
    dt = datetime.strptime(date_str, "%Y-%m-%d")
    gps_week = (dt - datetime(1980, 1, 6)).days // 7
    return gps_week

def date_to_ydoy_seconds(date_str):
    date_obj = datetime.strptime(date_str, "%Y-%m-%d")
    year = date_obj.year
    doy = date_obj.timetuple().tm_yday
    return year, doy, 0

def build_igs_filename(date_str, interval="15M", file_type="ORB", product="OPSULT"):
    year, doy, seconds = date_to_ydoy_seconds(date_str)
    date_code = f"{year}{doy:03d}{seconds:04d}"
    return f"IGS0{product.upper()}_{date_code}_02D_{interval}_{file_type}.{FILE_EXT}"

def build_igs_url(filename, date_str):
    date_obj = datetime.strptime(date_str, "%Y-%m-%d")
    gps_week = (date_obj - datetime(1980, 1, 6)).days // 7
    return f"{CDDIS_BASE_URL}/{gps_week}/{filename}"

def download_file(url, local_path, retries=3, delay=5):
    if os.path.exists(local_path):
        logging.info(f"File already exists: {local_path}. Skipping download.")
        print(f"File already exists: {local_path}. Skipping download.")
        return True

    for attempt in range(1, retries + 1):
        try:
            logging.info(f"Attempt {attempt}: Downloading {url}")
            print(f"Attempt {attempt}: Downloading {url}")
            with session.get(
                url,
                stream=True,
                allow_redirects=True,
                timeout=30
            ) as r:

                if r.status_code == 401 or r.status_code == 403:
                    raise RuntimeError(
                        "Earthdata authentication failed. "
                        "Verify your username and password."
                    )
                if r.status_code == 200:
                    os.makedirs(os.path.dirname(local_path), exist_ok=True)
                    with open(local_path, "wb") as f:
                        for chunk in r.iter_content(chunk_size=8192):
                            f.write(chunk)
                    logging.info(f"Downloaded: {url} → {local_path}")
                    print(f"Downloaded: {url} → {local_path}")
                    return True
                else:
                    logging.warning(f"HTTP {r.status_code}: {r.reason} for URL: {url}")

                if r.content is None: 
                    raise Exception("Empty response received (likely auth failure or broken download)")
                try:
                    with gzip.GzipFile(fileobj=io.BytesIO(r.content)) as f:
                        sp3_data = f.read()
                except Exception as e:
                    raise Exception(f"Failed to decompress gzip: {e}")

                if len(sp3_data) == 0:
                    raise Exception("Decompressed SP3 is empty (auth failure or corrupted file)")

                if not sp3_data.startswith((b"*", b"#", b"+", b"%")):
                    raise Exception("Invalid SP3 format after decompression")
                if "text/html" in r.headers.get("Content-Type", ""):
                    raise Exception("HTML response detected")

                if b"<html" in r.content[:500].lower():
                    raise Exception("HTML body detected")

                if not (r.content.startswith(b"*") or r.content.startswith(b"#")):
                    raise Exception("Invalid SP3 format")
        except Exception as e:
            logging.error(f"Download error on attempt {attempt}: {e}")
        sleep(delay)

    logging.error(f"Failed to download after {retries} attempts: {url}")
    print(f"Failed to download after {retries} attempts: {url}")
    return False

def find_latest_available_product():
    now = datetime.utcnow()

    # search back 3 days in 6-hour steps
    for hours_back in range(0, 72, 6):

        candidate = now - timedelta(hours=hours_back)

        year = candidate.year
        doy = candidate.timetuple().tm_yday
        hour = (candidate.hour // 6) * 6

        epoch = f"{year}{doy:03d}{hour:02d}00"

        filename = f"IGS0OPSULT_{epoch}_02D_15M_ORB.SP3.gz"

        gps_week = get_gps_week(candidate.strftime("%Y-%m-%d"))
        url = f"{CDDIS_BASE_URL}/{gps_week}/{filename}"

        try:
            r = session.head(
                url,
                allow_redirects=True,
                timeout=10
            )

            print(
                candidate.strftime("%Y-%m-%d"),
                r.status_code,
                r.url
            )
            if r.status_code == 200:
                return candidate.strftime("%Y-%m-%d"), filename
        except requests.exceptions.ConnectionError as e:
            print("Connection failed (network unreachable / DNS / firewall):")
            print(e)
            sys.exit(1)
        except requests.exceptions.Timeout:
            print("Request timed out")
            sys.exit(1)
        except requests.exceptions.RequestException as e:
            print("Other request error:")
            print(e)
            sys.exit(1)
        except Exception as e:
            print(e)
            continue

    return None, None

def download_latest_product():
    date_str, filename = find_latest_available_product()

    if date_str is None:
        logging.error("Could not find latest SP3 product.")
        return False, None

    logging.info(f"Latest product resolved: {filename} ({date_str})")
    print(f"Latest product resolved: {filename} ({date_str})")
    url = build_igs_url(filename, date_str)

    local_gz_path = ZIPPED_DIR / filename
    ZIPPED_DIR.mkdir(parents=True, exist_ok=True)

    success = download_file(url, str(local_gz_path))

    if success:
        UNZIPPED_DIR.mkdir(parents=True, exist_ok=True)
        unzip_gz_file(local_gz_path, UNZIPPED_DIR)

        save_last_downloaded_date(datetime.strptime(date_str, "%Y-%m-%d").date())

    return success, date_str

def unzip_gz_file(gz_path, output_dir):
    """Unzips a .gz file to a given output directory. Keeps the .gz file."""
    gz_path = Path(gz_path)
    if not gz_path.exists() or gz_path.suffix != ".gz":
        logging.warning(f"File does not exist or is not a .gz file: {gz_path}")
        return False

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    output_path = output_dir / gz_path.with_suffix('').name  # e.g. IGS0...sp3

    try:
        # decompress
        with gzip.open(gz_path, 'rb') as f_in:
            with open(output_path, 'wb') as f_out:
                shutil.copyfileobj(f_in, f_out)

        # empty output
        if not output_path.exists():
            logging.error("Output file was not created")
            return False

        size = output_path.stat().st_size
        print(size)
        if size == 0:
            logging.error(f"Decompressed file is EMPTY: {output_path}")
            output_path.unlink(missing_ok=True)  # delete bad file
            return False

        # optional stronger sanity check 
        if size < 100:  # SP3 will NEVER be this small
            logging.error(f"Decompressed file too small ({size} bytes): {output_path}")
            output_path.unlink(missing_ok=True)
            return False

        logging.info(f"Unzipped {gz_path.name} to {output_path} ({size} bytes)")
        return True
    except Exception as e:
        logging.error(f"Failed to unzip {gz_path}: {e}")
        print(f"Failed to unzip {gz_path}: {e}")
        output_path.unlink(missing_ok=True)
        gz_path.unlink(missing_ok=True)
        print("Likely cause: Invalid Earth Data credentials. Please make sure you are using the correct username and password.")
        return False

def download_igs_product(date_str, interval="15M", file_type="ORB", product="OPSULT"):
    filename = build_igs_filename(date_str, interval, file_type, product)
    url = build_igs_url(filename, date_str)

    local_gz_path = ZIPPED_DIR / filename
    ZIPPED_DIR.mkdir(parents=True, exist_ok=True)

    success = download_file(url, str(local_gz_path))

    if success:
        UNZIPPED_DIR.mkdir(parents=True, exist_ok=True)
        unzip_success = unzip_gz_file(local_gz_path, UNZIPPED_DIR)
        if not unzip_success:
            logging.warning(f"Downloaded {filename} but failed to unzip it.")
            print(f"Downloaded {filename} but failed to unzip it.")

    return success

def get_filename_for_date(date_str):
    return build_igs_filename(date_str, interval=INTERVAL, file_type=FILE_TYPE, product=PRODUCT_TYPE)

def is_file_downloaded(date_str):
    filename = get_filename_for_date(date_str)
    return (UNZIPPED_DIR / filename.replace(".gz", "")).exists()

def daterange(start_date, end_date):
    for n in range(int((end_date - start_date).days) + 1):
        yield start_date + timedelta(n)

def get_last_downloaded_date():
    if LAST_DATE_FILE.exists():
        with open(LAST_DATE_FILE, "r") as f:
            date_str = f.read().strip()
            try:
                return datetime.strptime(date_str, "%Y-%m-%d").date()
            except Exception as e:
                logging.warning(f"Invalid last downloaded date in file: {e}")
                print(f"Invalid last downloaded date in file: {e}")
    return None

def save_last_downloaded_date(date_obj):
    LAST_DATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(LAST_DATE_FILE, "w") as f:
        f.write(date_obj.strftime("%Y-%m-%d"))

def download_missing_days(start_date, end_date):
    for single_date in daterange(start_date, end_date):
        date_str = single_date.strftime("%Y-%m-%d")
        if not is_file_downloaded(date_str):
            logging.info(f"Missing data for {date_str}, downloading...")
            print(f"Missing data for {date_str}, downloading...")
            success = download_igs_product(date_str)
            if success:
                save_last_downloaded_date(single_date)
            else:
                logging.error(f"Failed to download data for {date_str}. Stopping catch-up.")
                print(f"Failed to download data for {date_str}. Stopping catch-up.")
                break
        else:
            logging.info(f"Data for {date_str} already exists, skipping.")

def validate_date_input(date_str):
    if date_str is None:
        return False, "Date input is None."

    date_str = date_str.strip()

    if date_str == "":
        return False, "Date input is empty."

    try:
        parsed = datetime.strptime(date_str, "%Y-%m-%d")
        return True, parsed.strftime("%Y-%m-%d")
    except ValueError:
        return False, "Invalid date format. Expected YYYY-MM-DD (e.g. 2026-01-01)."

# MAIN EXECUTION

def parse_args():
    parser = argparse.ArgumentParser(description="Download IGS SP3 orbit files from CDDIS with catch-up")
    parser.add_argument("--date", type=str, help="Target date in YYYY-MM-DD (downloads only this day)")
    parser.add_argument("--today", action="store_true", help="Use today's date")
    parser.add_argument("--catchup", action="store_true", help="Download missing days since last run")
    parser.add_argument("--latest", action="store_true", help="Use latest available data")
    return parser.parse_args()

if __name__ == "__main__":
    args = parse_args()
    create_netrc(EARTHDATA_USERNAME, EARTHDATA_PASSWORD)

    if args.latest:
        target_date = None

    elif args.today:
        target_date = date.today().strftime("%Y-%m-%d")

    elif args.date is not None:
        is_valid, result = validate_date_input(args.date)

        if not is_valid:
            print(f"Invalid date provided: {result}")
            exit(1)

        target_date = result

    else:
        print("Error: Please provide a date with --date or use --today or --latest")
        exit(1)

    log_key = target_date if not args.latest else date.today().strftime("%Y-%m-%d")
    setup_weekly_logger(log_key)

    logging.info("Starting SP3 download script")

    if args.latest:
        # Latest available mode

        success, date_str = download_latest_product()

        if success:
            product_date = datetime.strptime(date_str, "%Y-%m-%d").date()
            save_last_downloaded_date(product_date)

        logging.info("SP3 latest download finished.")
    else: 
        target_date_obj = datetime.strptime(target_date, "%Y-%m-%d").date()

        if args.catchup:
            # Catch-up mode: download all missing days since last downloaded date up to target_date
            last_downloaded = get_last_downloaded_date()

            if last_downloaded is None:
                logging.info("No previous download record found, downloading only the target date")
                download_missing_days(target_date_obj, target_date_obj)
            else:
                start_date = last_downloaded + timedelta(days=1)
                if start_date <= target_date_obj:
                    logging.info(f"Catch-up mode: Downloading missing days from {start_date} to {target_date_obj}")
                    download_missing_days(start_date, target_date_obj)
                else:
                    logging.info("No missing days to download in catch-up mode.")
        else:
            # Single-day download mode
            logging.info(f"Downloading SP3 product for date: {target_date}")
            success = download_igs_product(target_date)
            if success:
                save_last_downloaded_date(datetime.strptime(target_date, "%Y-%m-%d").date())

    logging.info("SP3 download script finished.")
