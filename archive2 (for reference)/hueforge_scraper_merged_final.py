
import csv
import re
import time
import pandas as pd
import undetected_chromedriver as uc
from selenium.webdriver.common.by import By

# ----------------------------
# Config
# ----------------------------

URLS = [
    "https://makerworld.com/en/models/1001007-mystic-beauty",
    "https://makerworld.com/en/models/1004033-portrait-of-scarlet-witch-marvel-hueforge",
    "https://makerworld.com/en/models/1004120-ash-and-pikachu-pokemon-hueforge",
    "https://makerworld.com/en/models/1004528-texas-longhorns-ncaa-hueforge",
    "https://makerworld.com/en/models/1032774-obi-wan-kenobi-star-wars-hueforge",
    "https://makerworld.com/en/models/1033389-kansas-city-chiefs-series-2-nfl-hueforge"
]

OUTPUT_CSV = "filament_scrape_results.csv"
OUTPUT_XLSX = "filament_scrape_results.xlsx"
MAX_FILAMENTS = 8
MAX_SWAPS = 8

# ----------------------------
# Helpers
# ----------------------------

def parse_swap_line(line):
    line = line.lower().strip()
    if not line:
        return ("", "")
    if "start with" in line:
        color = line.split("start with", 1)[-1].strip()
        return ("0.0 mm", color)
    elif "at" in line and "swap to" in line:
        try:
            _, rest = line.split("at", 1)
            mm_part, color_part = rest.strip().split("swap to", 1)
            return (mm_part.strip(), color_part.strip())
        except:
            return ("", "")
    elif "→" in line:
        parts = line.split("→")
        swaps = []
        for i, color in enumerate(parts):
            swaps.append((f"{i}.0 mm", color.strip()))
        return swaps
    return ("", "")

# ----------------------------
# Main Scraper
# ----------------------------

def scrape():
    driver = uc.Chrome(headless=False)
    results = []

    for url in URLS:
        print(f"🔍 Scraping: {url}")
        driver.get(url)
        time.sleep(6)

        try:
            # Filament list extraction
            page_source = driver.page_source
            filament_lines = re.findall(r'(This print uses.*?)</p>', page_source, re.DOTALL | re.IGNORECASE)
            if not filament_lines:
                filament_lines = re.findall(r'(Filaments Used.*?)</p>', page_source, re.DOTALL | re.IGNORECASE)

            filaments = []
            if filament_lines:
                block = filament_lines[0]
                filaments = [re.sub(r"&nbsp;?", "", line).strip() for line in block.split("<br>") if "filament" not in line.lower()]

            # Swap instructions
            swap_lines_match = re.findall(r'Swap Instructions.*?<p>(.*?)</p>', page_source, re.DOTALL | re.IGNORECASE)
            swap_lines = []
            if len(swap_lines_match) >= 2:
                swap_text = swap_lines_match[1]
                raw_lines = swap_text.split("<br>")
                for line in raw_lines:
                    parsed = parse_swap_line(line)
                    if isinstance(parsed, list):
                        swap_lines.extend(parsed)
                    else:
                        swap_lines.append(parsed)

            result = {
                "url": url,
            }

            # Add filament data
            for i in range(MAX_FILAMENTS):
                result[f"filament_{i+1}"] = filaments[i] if i < len(filaments) else ""

            # Add swap data
            for i in range(MAX_SWAPS):
                result[f"swap_height_{i+1}"] = swap_lines[i][0] if i < len(swap_lines) else ""
                result[f"swap_color_{i+1}"] = swap_lines[i][1] if i < len(swap_lines) else ""

            results.append(result)

        except Exception as e:
            print(f"[!] Error scraping {url}: {e}")
            continue

    driver.quit()

    # Export
    keys = results[0].keys() if results else []
    with open(OUTPUT_CSV, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=keys)
        writer.writeheader()
        writer.writerows(results)

    pd.DataFrame(results).to_excel(OUTPUT_XLSX, index=False)
    print(f"✅ Done! Exported {len(results)} results to {OUTPUT_CSV} and {OUTPUT_XLSX}")

# Run
if __name__ == "__main__":
    scrape()
