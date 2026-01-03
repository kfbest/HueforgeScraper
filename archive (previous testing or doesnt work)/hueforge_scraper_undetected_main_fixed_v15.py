#breaks everything, but in a different way than v9. 
import time
import csv
import re
import pandas as pd
from selenium import webdriver
import undetected_chromedriver as uc
from bs4 import BeautifulSoup

# Set up headless Chrome with undetected_chromedriver
options = uc.ChromeOptions()
options.headless = False
driver = uc.Chrome(options=options)

def extract_filaments_and_swaps(soup):
    filaments = []
    swaps = []

    # Look for filament blocks
    filament_texts = soup.find_all(string=re.compile(r"(This print uses \d+ unique filaments|Filaments Used:)"))
    filament_lines = []
    for text in filament_texts:
        parent = text.find_parent()
        if parent:
            siblings = parent.find_next_siblings()
            for sib in siblings:
                if sib.name == 'p' or sib.name == 'div':
                    filament_lines.extend(sib.get_text(separator="\n").split("\n"))
                else:
                    filament_lines.append(sib.get_text())

    for line in filament_lines:
        cleaned = BeautifulSoup(line, "html.parser").text.strip().replace("\xa0", " ")
        if cleaned and "filament" not in cleaned.lower():
            filaments.append(cleaned)

    # Look for swap instructions
    swap_texts = soup.find_all(string=re.compile(r"swap instructions", re.I))
    if len(swap_texts) >= 2:
        target = swap_texts[1]
    elif swap_texts:
        target = swap_texts[0]
    else:
        target = None

    if target:
        parent = target.find_parent()
        if parent:
            swap_block = parent.find_next_sibling()
            if swap_block:
                swap_lines = swap_block.get_text(separator="\n").split("\n")
                for line in swap_lines:
                    line = line.strip().replace("\xa0", " ")
                    if not line:
                        continue
                    if re.search(r"start with", line, re.I):
                        color = line.split("start with",1)[-1].strip()
                        swaps.append(("0.0 mm", color))
                    elif "at" in line.lower() and "mm" in line.lower():
                        mm_match = re.search(r"(\d+\.?\d*)\s*mm", line, re.I)
                        color_match = re.search(r"swap to (.+?)(?: for the rest)?$", line, re.I)
                        if mm_match and color_match:
                            swaps.append((f"{mm_match.group(1)} mm", color_match.group(1).strip()))

    return filaments[:8], swaps[:8]

def main():
    urls = [
        "https://makerworld.com/en/models/1001007-mystic-beauty",
        "https://makerworld.com/en/models/1004033-portrait-of-scarlet-witch-marvel-hueforge",
        "https://makerworld.com/en/models/1004120-ash-and-pikachu-pokemon-hueforge",
        "https://makerworld.com/en/models/1004528-texas-longhorns-ncaa-hueforge",
        "https://makerworld.com/en/models/1032774-obi-wan-kenobi-star-wars-hueforge",
        "https://makerworld.com/en/models/1033389-kansas-city-chiefs-series-2-nfl-hueforge"
    ]

    rows = []

    for url in urls:
        print(f"🔍 Scraping: {url}")
        driver.get(url)
        time.sleep(5)
        soup = BeautifulSoup(driver.page_source, "html.parser")

        try:
            filaments, swaps = extract_filaments_and_swaps(soup)
            row = {"Source URL": url}
            for i, f in enumerate(filaments):
                row[f"Filament {i+1}"] = f
            for i, (mm, color) in enumerate(swaps):
                row[f"Swap {i+1} Height"] = mm
                row[f"Swap {i+1} Color"] = color
            rows.append(row)
        except Exception as e:
            print(f"[!] Error scraping {url}: {e}")

    # Export to CSV and XLSX
    df = pd.DataFrame(rows)
    df.to_csv("filament_scrape_results.csv", index=False)
    df.to_excel("filament_scrape_results.xlsx", index=False)
    print("✅ Done! Exported results to filament_scrape_results.csv and filament_scrape_results.xlsx")

if __name__ == "__main__":
    main()
