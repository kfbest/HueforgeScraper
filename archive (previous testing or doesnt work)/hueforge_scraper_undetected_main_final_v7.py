# Identical to v6, but fixes indent error. However, this new error occurs on each site - [!] Error scraping <URL>: name 'swap_lines' is not defined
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
"https://makerworld.com/en/models/1004033-portrait-of-scarlet-witch-marvel-hueforge",
"https://makerworld.com/en/models/1004120-ash-and-pikachu-pokemon-hueforge",
"https://makerworld.com/en/models/1004528-texas-longhorns-ncaa-hueforge",
"https://makerworld.com/en/models/1006377-between-two-cities-capitals-organizer",
"https://makerworld.com/en/models/1008843-detroit-red-wings-series-2-nhl-hueforge",
"https://makerworld.com/en/models/1009053-invisible-woman-marvel-rivals",
"https://makerworld.com/en/models/1009117-peni-parker-marvel-rivals-hueforge",
"https://makerworld.com/en/models/1009316-he-man-masters-of-the-universe-hueforge",
"https://makerworld.com/en/models/1009364-he-man-vs-skeletor-masters-of-the-universe",
"https://makerworld.com/en/models/1009889-magik-marvel-rivals-hueforge",
"https://makerworld.com/en/models/1014456-hummingbird-in-flight",
"https://makerworld.com/en/models/1014561-spider-man-vs-the-spot-marvel-comics-hueforge",
"https://makerworld.com/en/models/1017755-stitch-hearts-you",
"https://makerworld.com/en/models/1017893-blue-butterfly",
"https://makerworld.com/en/models/1022859-moana-disney-hueforge",
"https://makerworld.com/en/models/1026304-night-owl-bookmarks-and-hueforge",
"https://makerworld.com/en/models/1030333-puppy-love",
"https://makerworld.com/en/models/1032774-obi-wan-kenobi-star-wars-hueforge",
"https://makerworld.com/en/models/1033389-kansas-city-chiefs-series-2-nfl-hueforge",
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

def parse_swap_lines(lines):
    swaps = []
    swap_distances = []
    for line in lines:
        original = line.strip()
        lower = original.lower()

        if "start with" in lower:
            color = re.sub(r"(?i)start\s*with\s*", "", original).strip()
            swaps.append(clean_line(color))
            swap_distances.append("0.0 mm")

        elif "at " in lower and "swap to" in lower:
            match = re.search(r"(?i)at\s*([0-9.]+\s*mm)\s*swap to\s*(.+)", original)
            if match:
                distance = match.group(1).strip()
                color = match.group(2).strip()
                swaps.append(clean_line(color))
                swap_distances.append(distance)

        elif "for the rest" in lower:
            color = re.sub(r"(?i)for the rest", "", original).strip()
            swaps.append(clean_line(color))

    return swaps[:MAX_SWAPS], swap_distances[:MAX_SWAPS]
    if "start with" in lower:
        color = re.sub(r"(?i)start\\s*with\\s*", "", original).strip()
        swaps.append(clean_line(color))
        swap_distances.append("0.0 mm")

    elif "at " in lower and "swap to" in lower:
        match = re.search(r"(?i)at\\s*([0-9.]+\\s*mm)\\s*swap to\\s*(.+)", original)
        if match:
            distance = match.group(1).strip()
            color = match.group(2).strip()
            swaps.append(clean_line(color))
            swap_distances.append(distance)

    elif "for the rest" in lower:
        color = re.sub(r"(?i)for the rest", "", original).strip()
        swaps.append(clean_line(color))
        # skip distance for "for the rest"

    return swaps[:MAX_SWAPS], swap_distances[:MAX_SWAPS]

def parse_filaments_block(lines):
    return [clean_line(line) for line in lines[1:MAX_FILAMENTS+1]]


def parse_arrow_format(line):
    return [clean_line(t) for t in line.split("→") if t.strip()]


# ----------------------------
# Main Scraper Logic
# ----------------------------

def scrape_page(driver, url):
    driver.get(url)
    time.sleep(5)

    content_blocks = driver.find_elements(By.TAG_NAME, "p")
    html_blocks = [b.get_attribute("innerHTML").strip() for b in content_blocks if b.text.strip()]

    filaments, swaps = [], []

    if "makerworld.com" in url:
        for block in html_blocks:
            if "this print uses" in block.lower():
                filaments = [l.strip() for l in block.split("<br>") if l.strip()]
            if "swap instructions" in block.lower():
                swaps = [l.strip() for l in block.split("<br>") if l.strip()]

    elif "patreon.com" in url:
        for block in html_blocks:
            text = block.lower()
            if "colors used" in text and "→" in block:
                filaments = parse_arrow_format(block)
            elif "this print uses" in text or "filaments used" in text:
                filaments = [l.strip() for l in block.split("<br>") if l.strip()]

    parsed_filaments = parse_filaments_block(filaments) if filaments else []
    parsed_swaps, parsed_distances = parse_swap_lines(swap_lines) if swap_lines else ([], [])

    entry = {
        "Source URL": url,
        **{f"Filament {i+1}": parsed_filaments[i] if i < len(parsed_filaments) else "" for i in range(MAX_FILAMENTS)},
        **{f"Swap {i+1}": parsed_swaps[i] if i < len(parsed_swaps) else "" for i in range(MAX_SWAPS)},
    }
    return entry


def main():
    driver = uc.Chrome(headless=False)
    all_results = []

    for url in URLS:
        print(f"🔍 Scraping: {url}")
        try:
            result = scrape_page(driver, url)
            all_results.append(result)
        except Exception as e:
            print(f"[!] Error scraping {url}: {e}")

    driver.quit()

    df = pd.DataFrame(all_results)
    df.to_csv(OUTPUT_CSV, index=False)
    df.to_excel(OUTPUT_XLSX, index=False)
    print(f"✅ Done! Exported {len(all_results)} results to {OUTPUT_CSV} and {OUTPUT_XLSX}")


if __name__ == "__main__":
    main()
