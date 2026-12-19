"""Reusable command-line selection helpers."""

from pathlib import Path


def choose_csv_file(folder):
    """Prompt the user to select a CSV file, returning its path as a string."""
    folder = Path(folder)
    files = sorted(folder.glob("*.csv"))

    if not files:
        print(f"No CSV files found in {folder}")
        return None

    print("\nAvailable processed files:\n")
    for index, file_path in enumerate(files):
        print(f"[{index}] {file_path.name}")
    print()

    while True:
        choice = input("Select file number: ").strip()

        if not choice.isdigit():
            print("Please enter a valid number.")
            continue

        index = int(choice)
        if 0 <= index < len(files):
            return str(files[index])

        print("Invalid selection. Try again.")
