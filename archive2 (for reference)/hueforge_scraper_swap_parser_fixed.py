
import csv
import re
import time
import undetected_chromedriver as uc
from selenium.webdriver.common.by import By

# URLs to scrape
urls = [
    "https://makerworld.com/en/models/1001007-mystic-beauty",
    "https://makerworld.com/en/models/1004033-portrait-of-scarlet-witch-marvel-hueforge",
    "https://makerworld.com/en/models/1004120-ash-and-pikachu-pokemon-hueforge",
    "https://makerworld.com/en/models/1004528-texas-longhorns-ncaa-hueforge",
    "https://makerworld.com/en/models/1032774-obi-wan-kenobi-star-wars-hueforge",
    "https://makerworld.com/en/models/1033389-kansas-city-chiefs-series-2-nfl-hueforge"
]

# Function to parse and clean swap instructions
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
            height, color = rest.strip().split("swap to", 1)
            height = height.strip()
            color = color.replace("for the rest", "").strip()
            return (height, color)
        except ValueError:
            return ("", "")
    return ("", "")

# Start Chrome driver
driver = uc.Chrome(headless=False)
results = []

for url in urls:
    print(f"🔍 Scraping: {url}")
    driver.get(url)
    time.sleep(5)

    body_text = driver.find_element(By.TAG_NAME, "body").text
    swap_block = ""
    for indicator in ["Swap Instructions:", "Swap instructions:", "swap instructions:"]:
        if indicator in body_text:
            swap_block = body_text.split(indicator)[-1].strip()
            break

    swap_lines = [line for line in swap_block.splitlines() if line.strip()]
    swap_data = [parse_swap_line(line) for line in swap_lines[:8]]

    row = {"Source URL": url}
    for i, (height, color) in enumerate(swap_data):
        row[f"Swap Height {i+1}"] = height
        row[f"Swap Color {i+1}"] = color

    results.append(row)

driver.quit()

# Export to CSV and XLSX
csv_file = "filament_scrape_results.csv"
xlsx_file = "filament_scrape_results.xlsx"

# Write CSV
with open(csv_file, "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=results[0].keys())
    writer.writeheader()
    writer.writerows(results)

# Write XLSX
import pandas as pd
df = pd.DataFrame(results)
df.to_excel(xlsx_file, index=False)
print(f"✅ Done! Exported to {csv_file} and {xlsx_file}")
