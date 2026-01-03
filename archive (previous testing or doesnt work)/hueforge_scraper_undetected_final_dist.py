#lost a lot of the logic. Everything below line 45 in previous scripts is gone. 
import time
import re
import csv
import pandas as pd
from selenium.webdriver.common.by import By
import undetected_chromedriver as uc


# ----------------------------
# Config
# ----------------------------

URLS = [
    "https://makerworld.com/en/models/1001007-mystic-beauty",
    "https://www.patreon.com/posts/patreon-x-wing-133223957",
    "https://www.patreon.com/BusyKikiBee/shop/link-legend-of-zelda-1890206",
    "https://www.patreon.com/CanadianGamer3DPrintsEDM/shop/ghost-rider-chibi-edition-marvel-1890309",
]

OUTPUT_CSV = "filament_scrape_results.csv"
OUTPUT_XLSX = "filament_scrape_results.xlsx"
MAX_FILAMENTS = 8
MAX_SWAPS = 8


# ----------------------------
# Helpers
# ----------------------------


import html

def clean_line(text):
    # Convert HTML entities like &nbsp; to real characters
    decoded = html.unescape(text)

    # Remove material type like PLA, PETG, etc.
    no_material = re.sub(r"(PLA|PETG|ABS|ASA)?\s*-?\s*", "", decoded, flags=re.IGNORECASE)

    # Insert space before capital letters that follow lowercase (e.g., MatteLemon → Matte Lemon)
    spaced = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", no_material)

    return spaced.strip("  ")
