"""Download the WFP Nigeria food-price CSV to dataset/resource.csv.   python load_data.py
Source: https://data.humdata.org/dataset/wfp-food-prices-for-nigeria  (check the licence and date range)."""

import os

import requests

from core import DATA_CSV

DOWNLOAD_URL = (
    "https://data.humdata.org/dataset/42db041f-7aaf-4ab4-961f-2a12096861e7"
    "/resource/12b51155-0cd3-4806-9924-61ede4077591/download/wfp_food_prices_nga.csv"
)


def download_data(url: str = DOWNLOAD_URL, path: str = str(DATA_CSV)) -> str:
    response = requests.get(url, timeout=60)
    response.raise_for_status()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(response.content)
    return path


if __name__ == "__main__":
    print("saved to", download_data())
