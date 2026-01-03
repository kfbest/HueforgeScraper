{\rtf1\ansi\ansicpg1252\cocoartf2822
\cocoatextscaling0\cocoaplatform0{\fonttbl\f0\fswiss\fcharset0 Helvetica;}
{\colortbl;\red255\green255\blue255;}
{\*\expandedcolortbl;;}
\margl1440\margr1440\vieww11520\viewh8400\viewkind0
\pard\tx720\tx1440\tx2160\tx2880\tx3600\tx4320\tx5040\tx5760\tx6480\tx7200\tx7920\tx8640\pardirnatural\partightenfactor0

\f0\fs24 \cf0 import os\
import json\
import csv\
import re\
import time\
import random\
import requests\
from bs4 import BeautifulSoup\
from selenium import webdriver\
from selenium.webdriver.chrome.options import Options\
from selenium.webdriver.common.by import By\
from openpyxl import Workbook\
\
MODEL_TRACK_FILE = "model_urls.json"\
OUTPUT_CSV = "filament_scrape_results.csv"\
OUTPUT_XLSX = "filament_scrape_results.xlsx"\
CREATORS = ["BusyKikiBee", "grecdel"]  # Add more creators here\
ADDITIONAL_URLS = [\
    # Add full model URLs here manually\
]\
\
# -------------------------------------\
# Utility Functions\
# -------------------------------------\
\
def save_json(data, filename):\
    with open(filename, "w") as f:\
        json.dump(data, f, indent=2)\
\
def load_json(filename):\
    if not os.path.exists(filename):\
        return \{\}\
    with open(filename, "r") as f:\
        return json.load(f)\
\
def get_driver():\
    options = Options()\
    options.add_argument("--headless=new")\
    options.add_argument("--disable-blink-features=AutomationControlled")\
    return webdriver.Chrome(options=options)\
\
# -------------------------------------\
# JSON-backed URL Collector\
# -------------------------------------\
\
def get_all_model_urls_from_creator(creator, existing_urls):\
    print(f"\uc0\u55356 \u57104  Scanning creator: \{creator\}")\
    driver = get_driver()\
    new_urls = []\
\
    base_url = f"https://makerworld.com/en/@\{creator\}/upload"\
    driver.get(base_url)\
\
    prev_height = 0\
    dup_count = 0\
    seen = set(existing_urls)\
\
    while True:\
        time.sleep(2)\
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")\
        time.sleep(2)\
        cards = driver.find_elements(By.CSS_SELECTOR, "h3.translated-text a")\
\
        for card in cards:\
            href = card.get_attribute("href")\
            if href and href.startswith("/en/models/"):\
                full_url = "https://makerworld.com" + href\
                if full_url not in seen:\
                    seen.add(full_url)\
                    new_urls.append(full_url)\
                else:\
                    dup_count += 1\
                    if dup_count >= 3:\
                        break\
\
        curr_height = driver.execute_script("return document.body.scrollHeight")\
        if curr_height == prev_height or dup_count >= 3:\
            break\
        prev_height = curr_height\
\
    driver.quit()\
    return new_urls\
\
# -------------------------------------\
# Swap Parsing\
# -------------------------------------\
\
def clean_line(text):\
    return text.replace("\\xa0", " ").strip()\
\
def parse_swap_lines(lines):\
    swaps = []\
    swap_distances = []\
    for line in lines:\
        original = line.strip()\
        if not original:\
            continue\
\
        match = re.search(\
            r"(?i)(?:at layer\\s+#\\d+\\s+\\((?P<mm1>[\\d.]+)mm\\)|at\\s+(?P<mm2>[\\d.]+)mm)\\s+swap to\\s+(?P<color>.+?)(?:\\s+for the rest)?[.\\n]?$",\
            original,\
        )\
        if match:\
            distance = match.group("mm1") or match.group("mm2")\
            color = match.group("color").strip()\
            swaps.append(clean_line(color))\
            swap_distances.append(f"\{distance\} mm")\
        else:\
            print(f"[!] No match found for line: \{original\}")\
    return swaps, swap_distances\
\
# -------------------------------------\
# Main Scraper Logic\
# -------------------------------------\
\
def scrape_model(url):\
    print(f"\uc0\u55357 \u56589  Scraping: \{url\}")\
    try:\
        r = requests.get(url, timeout=10)\
        soup = BeautifulSoup(r.text, "html.parser")\
\
        title = soup.find("h1", class_="title-for-share")\
        creator = soup.find("span", class_="user_name")\
        instructions_tag = soup.find("div", class_="instruction translated-text")\
        if not instructions_tag:\
            raise ValueError("No instruction section found")\
\
        instructions = instructions_tag.text.strip()\
        lines = instructions.splitlines()\
\
        filament_lines = []\
        swap_lines = []\
        mode = None\
        for line in lines:\
            line = line.strip()\
            if "Filament list" in line:\
                mode = "filament"\
                continue\
            elif "Swap Instructions" in line:\
                mode = "swap"\
                continue\
\
            if mode == "filament":\
                filament_lines.append(clean_line(line))\
            elif mode == "swap":\
                swap_lines.append(clean_line(line))\
\
        swaps, swap_distances = parse_swap_lines(swap_lines)\
        row = \{\
            "Title": title.text.strip() if title else "",\
            "Creator": creator.text.strip() if creator else "",\
        \}\
        for i, filament in enumerate(filament_lines[:8]):\
            row[f"Filament \{i+1\}"] = filament\
        for i, swap in enumerate(swaps[:8]):\
            row[f"Swap \{i+1\}"] = swap\
        for i, dist in enumerate(swap_distances[:8]):\
            row[f"Swap Dist \{i+1\}"] = dist\
\
        return row\
\
    except Exception as e:\
        print(f"[!] Error scraping \{url\}: \{e\}")\
        return None\
\
# -------------------------------------\
# Export Functions\
# -------------------------------------\
\
def export_to_csv_and_xlsx(rows):\
    if not rows:\
        print("[!] No results to export.")\
        return\
\
    keys = list(rows[0].keys())\
    with open(OUTPUT_CSV, "w", newline="") as f:\
        writer = csv.DictWriter(f, fieldnames=keys)\
        writer.writeheader()\
        writer.writerows(rows)\
\
    wb = Workbook()\
    ws = wb.active\
    ws.append(keys)\
    for row in rows:\
        ws.append([row.get(k, "") for k in keys])\
    wb.save(OUTPUT_XLSX)\
    print(f"\uc0\u9989  Done! Exported \{len\
}