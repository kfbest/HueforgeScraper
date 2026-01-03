#breaks everything. However, it does have Filament 1-8, Swap 1-8, and Swap Dist 1-8
import time
import re
import csv
import pandas as pd
import html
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
def clean_line(text):
    decoded = html.unescape(text)
    no_material = re.sub(r"(PLA|PETG|ABS|ASA)?\s*-?\s*", "", decoded, flags=re.IGNORECASE)
    spaced = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", no_material)
    return spaced.strip("\xa0 ")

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

def parse_filaments_block(lines):
    return [clean_line(line) for line in lines[1:MAX_FILAMENTS+1]]

# ----------------------------
# Main Scraper
# ----------------------------
def scrape_page(driver, url):
    driver.get(url)
    time.sleep(4)
    paragraphs = driver.find_elements(By.TAG_NAME, "p")
    block = []
    swap_lines = []
    is_filament_block = False
    is_swap_block = False
    for p in paragraphs:
        txt = p.text.strip()
        if "this print uses" in txt.lower() or "filaments used" in txt.lower():
            is_filament_block = True
            block = [txt]
        elif is_filament_block and txt:
            block.append(txt)
        elif is_filament_block and not txt:
            break
        if "swap instructions" in txt.lower():
            is_swap_block = True
            swap_lines = []
        elif is_swap_block and txt:
            swap_lines.append(txt)
        elif is_swap_block and not txt:
            break
    parsed_filaments = parse_filaments_block(block) if block else []
    parsed_swaps, parsed_distances = parse_swap_lines(swap_lines) if swap_lines else ([], [])
    return parsed_filaments, parsed_swaps, parsed_distances

def main():
    driver = uc.Chrome(headless=False)
    results = []
    for url in URLS:
        print(f"Scraping {url}...")
        try:
            filaments, swaps, distances = scrape_page(driver, url)
            entry = {
                "Source URL": url,
                **{f"Filament {i+1}": filaments[i] if i < len(filaments) else "" for i in range(MAX_FILAMENTS)},
                **{f"Swap {i+1}": swaps[i] if i < len(swaps) else "" for i in range(MAX_SWAPS)},
                **{f"Swap Dist {i+1}": distances[i] if i < len(distances) else "" for i in range(MAX_SWAPS)}
            }
            results.append(entry)
        except Exception as e:
            print(f"[!] Error scraping {url}: {e}")

    if results:
        df = pd.DataFrame(results)
        df.to_csv(OUTPUT_CSV, index=False)
        df.to_excel(OUTPUT_XLSX, index=False)
        print(f"[✓] Exported to {OUTPUT_CSV} and {OUTPUT_XLSX}")
    else:
        print("[!] No results to export.")

if __name__ == "__main__":
    main()
