#My attempt at getting it working. Started with "hueforge_scraper_undetected_main_fixed_v14" and modified
#compared to hueforge_scraper_undetected_main_final_v9 and added what I thought might be the good stuff from there. Otherwise that file is broken. 
#although - the scrape_page function in _v9 might be worth looking into if I can't get it to scrape properly. But I think its more likely that the parse_swap_lines in this script is where I should focus. 

#Has been replaced by hueforge_scraper_autoscrape_by_creator.py which still retains the ability to use the URLS list below if uncommented. 
#New functionality was added to that file, so this is now obsolete. 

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
#"https://makerworld.com/en/models/1001007-mystic-beauty",
#"https://makerworld.com/en/models/1004033-portrait-of-scarlet-witch-marvel-hueforge",
#"https://makerworld.com/en/models/1004120-ash-and-pikachu-pokemon-hueforge",
"https://makerworld.com/en/models/1004528-texas-longhorns-ncaa-hueforge",
"https://makerworld.com/en/models/1032774-obi-wan-kenobi-star-wars-hueforge",
#"https://makerworld.com/en/models/1033389-kansas-city-chiefs-series-2-nfl-hueforge",
#"https://makerworld.com/en/models/1512360-mickey-and-minnie-sunset-field-of-flowers ",
"https://makerworld.com/en/models/1512241-totoro-night",
"https://makerworld.com/en/models/1390668-black-widow-yelena-belova",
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
    no_layer = re.sub(r"layer #\d{1,2} \(|for the rest.|\)", "", decoded, flags=re.IGNORECASE)

    # Remove material type like PLA, PETG, etc
    no_material = re.sub(r"(PLA|PETG|ABS|ASA)?\s*-?\s*", "", no_layer, flags=re.IGNORECASE)

    # Insert space before capital letters that follow lowercase (e.g., MatteLemon → Matte Lemon)
    spaced = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", no_material)

    return spaced.strip("  ") #In a different version (hueforge_scraper_undetected_main_final_v9) it used 'return spaced.strip("\xa0 ")' instead. Noting in here just in case need to implement.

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

        elif "swap to" in lower: # this was originally at the beginning, but not needed??? - "at " in lower and 
            # Original version - match = re.search(r"(?i)at\s*([0-9.]+\s*mm)\s*swap to\s*(.+)", original)
            #alternative version from GPT - match = re.search(r"(?:At layer\s+#\d+\s+\(([\d.]+)mm\)|At\s+([\d.]+)mm)\s+swap to\s+(.+?)(?:\s+for the rest)?[.\n]?$", original)

            match = re.search(r"(?i)(?:at layer\s+#\d+\s+\((?P<mm1>[\d.]+mm)\)|at\s+(?P<mm2>[\d.]+mm))\s+swap to\s+(?P<color>.+?)(?:\s+for the rest)?[.\n]?$",original)

            if match:
                distance = match.group("mm1") or match.group("mm2")
                color = match.group("color").strip()
                swaps.append(clean_line(color))
                swap_distances.append(distance)
            else:
                print(f"[!] No match found for line: {original}")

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
    swap_lines = []
    filaments = []
    title = []
    creator = []

    content_blocks = driver.find_elements(By.TAG_NAME, "p")
    html_blocks = [b.get_attribute("innerHTML").strip() for b in content_blocks if b.text.strip()]

    if "makerworld.com" in url:
        title = driver.find_element(By.CSS_SELECTOR, "h1.title-for-share").text.strip()
        creator = driver.find_element(By.CSS_SELECTOR, "span.user_name").text.strip()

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
        "Title": title,
        "Creator": creator,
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



