import os
import json
import csv
import re
import time
import random
import requests
import logging
import undetected_chromedriver as uc
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from openpyxl import Workbook
from concurrent.futures import ThreadPoolExecutor, as_completed

MODEL_TRACK_FILE = "model_sources.json"
OUTPUT_CSV = "filament_scrape_results.csv"
OUTPUT_XLSX = "filament_scrape_results.xlsx"
FAILED_URLS_FILE = "failed_urls.json"
LOG_FILE = "scraper.log"
CREATORS = ["BusyKikiBee", "CanadianGamer"]
ADDITIONAL_URLS = []

# -------------------------------------
# Logging Setup
# -------------------------------------
logging.basicConfig(
    filename=LOG_FILE,
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

# -------------------------------------
# Utility Functions
# -------------------------------------

def save_json(data, filename):
    with open(filename, "w") as f:
        json.dump(data, f, indent=2)

def load_json(filename):
    """
    Safely load JSON data from file, handling missing or malformed content.
    """
    if not os.path.exists(filename):
        logging.warning(f"JSON file not found: {filename}. Initializing empty data.")
        return {}
    try:
        with open(filename, "r") as f:
            return json.load(f)
    except json.JSONDecodeError as e:
        logging.error(f"JSON decode error in {filename}: {e}. Backing up and reinitializing.")
        # Backup the malformed file
        backup_name = filename + ".backup"
        try:
            os.rename(filename, backup_name)
            logging.info(f"Backed up malformed JSON to {backup_name}")
        except Exception as backup_err:
            logging.error(f"Failed to backup malformed JSON file: {backup_err}")
        return {}


# -------------------------------------
# JSON-backed URL Collector
# -------------------------------------

def get_all_model_urls_from_creator(creator, existing_urls):
    logging.info(f"Scanning creator: {creator}")
    driver = uc.Chrome(headless=False)
    new_urls = []
    base_url = f"https://makerworld.com/en/@{creator}/upload"
    driver.get(base_url)
    prev_height = 0
    dup_count = 0
    seen = set(existing_urls)

    while True:
        time.sleep(2)
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(2)
        cards = driver.find_elements(By.CSS_SELECTOR, "h3.translated-text a")

        for card in cards:
            href = card.get_attribute("href")
            if href and href.startswith("/en/models/"):
                full_url = "https://makerworld.com" + href
                if full_url not in seen:
                    seen.add(full_url)
                    new_urls.append(full_url)
                else:
                    dup_count += 1
                    if dup_count >= 3:
                        break

        curr_height = driver.execute_script("return document.body.scrollHeight")
        if curr_height == prev_height or dup_count >= 3:
            break
        prev_height = curr_height

    driver.quit()
    return new_urls

# -------------------------------------
# Swap Parsing
# -------------------------------------

def clean_line(text):
    return text.replace("\xa0", " ").strip()

def parse_swap_lines(lines):
    swaps = []
    swap_distances = []
    for line in lines:
        original = line.strip()
        if not original:
            continue

        match = re.search(
            r"(?i)(?:at layer\s+#\d+\s+\((?P<mm1>[\d.]+)mm\)|at\s+(?P<mm2>[\d.]+)mm)\s+swap to\s+(?P<color>.+?)(?:\s+for the rest)?[.\n]?$",
            original,
        )
        if match:
            distance = match.group("mm1") or match.group("mm2")
            color = match.group("color").strip()
            swaps.append(clean_line(color))
            swap_distances.append(f"{distance} mm")
        else:
            logging.warning(f"No match found for line: {original}")
    return swaps, swap_distances

# -------------------------------------
# Main Scraper Logic
# -------------------------------------

def scrape_model(url):
    logging.info(f"Scraping: {url}")
    try:
        r = requests.get(url, timeout=10)
        soup = BeautifulSoup(r.text, "html.parser")

        title = soup.find("h1", class_="title-for-share")
        creator = soup.find("span", class_="user_name")
        instructions_tag = soup.find("div", class_="instruction translated-text")
        if not instructions_tag:
            raise ValueError("No instruction section found")

        instructions = instructions_tag.text.strip()
        lines = instructions.splitlines()

        filament_lines = []
        swap_lines = []
        mode = None
        for line in lines:
            line = line.strip()
            if "Filament list" in line:
                mode = "filament"
                continue
            elif "Swap Instructions" in line:
                mode = "swap"
                continue

            if mode == "filament":
                filament_lines.append(clean_line(line))
            elif mode == "swap":
                swap_lines.append(clean_line(line))

        swaps, swap_distances = parse_swap_lines(swap_lines)
        row = {
            "Title": title.text.strip() if title else "",
            "Creator": creator.text.strip() if creator else "",
        }
        for i, filament in enumerate(filament_lines[:8]):
            row[f"Filament {i+1}"] = filament
        for i, swap in enumerate(swaps[:8]):
            row[f"Swap {i+1}"] = swap
        for i, dist in enumerate(swap_distances[:8]):
            row[f"Swap Dist {i+1}"] = dist

        return row

    except Exception as e:
        logging.error(f"Error scraping {url}: {e}")
        return {"url": url, "error": str(e)}

# -------------------------------------
# Export Functions
# -------------------------------------

def export_to_csv_and_xlsx(rows):
    if not rows:
        logging.warning("No results to export.")
        return

    keys = list(rows[0].keys())
    with open(OUTPUT_CSV, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=keys)
        writer.writeheader()
        writer.writerows(rows)

    wb = Workbook()
    ws = wb.active
    ws.append(keys)
    for row in rows:
        ws.append([row.get(k, "") for k in keys])
    wb.save(OUTPUT_XLSX)
    logging.info(f"Exported {len(rows)} rows to CSV and XLSX")

# -------------------------------------
# Entry Point
# -------------------------------------

def main():
    scraped_data = load_json(MODEL_TRACK_FILE)
    failed_urls = []

    all_urls = set(scraped_data.keys())
    for creator in CREATORS:
        new_urls = get_all_model_urls_from_creator(creator, all_urls)
        for url in new_urls:
            scraped_data[url] = {"scraped": False}
            all_urls.add(url)

    all_urls.update(ADDITIONAL_URLS)

    rows = []
    to_scrape = [url for url, meta in scraped_data.items() if not meta.get("scraped")]

    with ThreadPoolExecutor(max_workers=5) as executor:
        future_to_url = {executor.submit(scrape_model, url): url for url in to_scrape}
        for future in as_completed(future_to_url):
            url = future_to_url[future]
            result = future.result()
            if "error" in result:
                failed_urls.append(url)
                logging.warning(f"Failed: {url}")
            else:
                scraped_data[url]["scraped"] = True
                rows.append(result)

    save_json(scraped_data, MODEL_TRACK_FILE)
    save_json(failed_urls, FAILED_URLS_FILE)
    export_to_csv_and_xlsx(rows)

if __name__ == "__main__":
    main()
