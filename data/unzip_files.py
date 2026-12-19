"""
unzip_files.py

Unzips all files in raw/zipped_raw and outputs unzipped files into
raw/unzipped_raw.

Organization:
    Purdue Northwest

Authors:
    Jesse Dance
    Wei Dai

Date:
    2026-05-01
"""

import gzip
import shutil
from pathlib import Path
import os

os.chdir(Path(__file__).resolve().parent)

def unzip_all_gz_files(directory, overwrite=False):
    """
    Unzips all .gz files in the given directory (non-recursive).

    Args:
        directory (str or Path): Path to the folder containing .gz files.
        overwrite (bool): If True, overwrite existing unzipped files.
    """
    directory = Path(directory)
    gz_files = list(directory.glob("*.gz"))

    if not gz_files:
        print(f"No .gz files found in {directory}")
        return

    print(f"Found {len(gz_files)} .gz files in '{directory}'. Starting decompression...")

    for gz_path in gz_files:
        output_path = gz_path.with_suffix('')  # Remove .gz

        if output_path.exists() and not overwrite:
            print(f"Skipping existing file: {output_path.name}")
            continue

        try:
            with gzip.open(gz_path, 'rb') as f_in, open(output_path, 'wb') as f_out:
                shutil.copyfileobj(f_in, f_out)
            print(f"Unzipped: {gz_path.name} → {output_path.name}")
        except Exception as e:
            print(f"Error unzipping {gz_path.name}: {e}")

# RUN SCRIPT

if __name__ == "__main__":
    # Change this to your actual download directory
    DOWNLOAD_DIR = "raw/zipped_raw"

    unzip_all_gz_files(DOWNLOAD_DIR)

