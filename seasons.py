"""Download full Tennis-Data season files when the provider permits it."""
from contextlib import closing
from urllib.error import HTTPError
from urllib.request import urlopen

from openpyxl import load_workbook


def download(folder):
    for year in range(2022, 2027):
        for prefix, tour in (("", "ATP"), ("w", "WTA")):
            name = f"{prefix}{year}"
            target = folder / (name + ".xlsx")
            url = f"https://www.tennis-data.co.uk/{name}/{name}.xlsx"
            print("Fetching", url, flush=True)
            try:
                with urlopen(url, timeout=40) as response:
                    target.write_bytes(response.read())
            except HTTPError as exc:
                raise ValueError(
                    f"Download failed (HTTP {exc.code}). Select a folder of season files instead."
                ) from exc
            with closing(load_workbook(target, read_only=True, data_only=True)) as book:
                headers = next(book.active.values)
                if not {tour, "Date", "Winner", "Loser"}.issubset(headers):
                    raise ValueError(f"Unexpected workbook format in {name}")
