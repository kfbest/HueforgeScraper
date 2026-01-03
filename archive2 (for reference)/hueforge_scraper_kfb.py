#My attempt at getting it working. Started with "hueforge_scraper_undetected_main_fixed_v14" and modified
#compared to hueforge_scraper_undetected_main_final_v9 and added what I thought might be the good stuff from there. Otherwise that file is broken. 
#although - the scrape_page function in _v9 might be worth looking into if I can't get it to scrape properly. But I think its more likely that the parse_swap_lines in this script is where I should focus. 
import time
import re
import csv
import undetected_chromedriver as uc
import pandas as pd
from selenium.webdriver.common.by import By
import html


# ----------------------------
# Config
# ----------------------------

URLS = [
"https://makerworld.com/en/models/1001007-mystic-beauty",
"https://makerworld.com/en/models/1004033-portrait-of-scarlet-witch-marvel-hueforge",
"https://makerworld.com/en/models/1004120-ash-and-pikachu-pokemon-hueforge",
"https://makerworld.com/en/models/1004528-texas-longhorns-ncaa-hueforge",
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
    # Convert HTML entities like &nbsp; to real characters
    decoded = html.unescape(text)

    # Remove material type like PLA, PETG, etc. as well as the trailing "for the rest."
    no_material = re.sub(r"(PLA|PETG|ABS|ASA|for the rest.)?\s*-?\s*", "", decoded, flags=re.IGNORECASE)

    # Insert space before capital letters that follow lowercase (e.g., MatteLemon → Matte Lemon)
    spaced = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", no_material)

    return spaced.strip("  ")
    return spaced.strip("\xa0 ") #was a different version in hueforge_scraper_undetected_main_final_v9. Adding in here just in case.

def parse_swap_lines(lines):
    swaps = []
    swap_distances = []

    for line in lines:
        original = line.strip()
        lower = original.lower()

        if "start with" in lower:
            color = re.sub(r"(?i)start\s*with\s*", "", original).strip() #one version of this used \\s instead of \s each of the 4 times it existed. I believe that is incorrect, but commenting here to document in case I need to add it. 
            swaps.append(clean_line(color))
            swap_distances.append("0.0mm")

        elif "at " in lower and "swap to" in lower:
            match = re.search(r"(?i)at\s*([0-9.]+\s*mm)\s*swap to\s*(.+)", original) #one version of this used \\s instead of \s each of the 4 times it existed. I believe that is incorrect, but commenting here to document in case I need to add it. 
            if match:
                distance = match.group(1).strip()
                color = match.group(2).strip()
                swaps.append(clean_line(color))
                swap_distances.append(distance)

        # elif "for the rest." in lower or "fortherest." in lower:
        #     color = re.sub(r"(?i)for the rest.", "", original).strip()
        #     color = re.sub(r"(?i)fortherest.", "", original).strip()
        #     swaps.append(clean_line(color))

    return swaps[:MAX_SWAPS], swap_distances[:MAX_SWAPS]

def extract_swap_instructions(text_block): #this is never called - what is it used for?
    swaps = []
    lines = text_block.split("\n")
    for line in lines:
        line = line.strip().replace('\xa0', ' ')
        lower = line.lower()
        if "start with" in lower:
            color = re.sub(r"(?i)start with\s*", "", line).strip()
            swaps.append(("0.0 mm", color))
        elif lower.startswith("at ") and " swap to " in lower:
            match = re.match(r"at\s+(\d+(\.\d+)?)\s*mm\s+swap to\s+(.+)", line, re.IGNORECASE)
            if match:
                depth = match.group(1).strip() + " mm"
                color = match.group(3).strip()
                swaps.append((depth, color))
        elif "for the rest" in lower:
            continue
    return swaps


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
    swap_lines = []
    filaments = []

    content_blocks = driver.find_elements(By.TAG_NAME, "p")
    html_blocks = [b.get_attribute("innerHTML").strip() for b in content_blocks if b.text.strip()]

    if "makerworld.com" in url:
        for block in html_blocks:
            if "this print uses" in block.lower() or "filaments used" in block.lower():
                filaments = [l.strip() for l in block.split("<br>") if l.strip()]
            if "swap instructions" in block.lower():
                swap_lines = [l.strip() for l in block.split("<br>") if l.strip()]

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
        **{f"Swap Dist {i+1}": parsed_distances[i] if i < len(parsed_distances) else "" for i in range(MAX_SWAPS)}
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

    if all_results:
        df = pd.DataFrame(all_results)
        df.to_csv(OUTPUT_CSV, index=False)
        df.to_excel(OUTPUT_XLSX, index=False)
        print(f"✅ Done! Exported {len(all_results)} results to {OUTPUT_CSV} and {OUTPUT_XLSX}")
    else:
        print("[!] No results to export.")

if __name__ == "__main__":
    main()



