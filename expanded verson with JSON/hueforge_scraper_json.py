import json
import os
import re
import time
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
from urllib.parse import urljoin

# ========== CONFIGURATION ========== #
JSON_FILE = "creator_model_urls.json"
DUPLICATE_THRESHOLD = 3
SCROLL_PAUSE_TIME = 2

# ========== UTILITY FUNCTIONS ========== #
def load_url_data():
    if os.path.exists(JSON_FILE):
        with open(JSON_FILE, 'r') as f:
            return json.load(f)
    return {"creators": {}, "manual_urls": []}

def save_url_data(data):
    with open(JSON_FILE, 'w') as f:
        json.dump(data, f, indent=4)

def add_creator_urls(creator, new_urls, data):
    if creator not in data["creators"]:
        data["creators"][creator] = []

    existing_urls = set(data["creators"][creator])
    duplicates = 0

    for url in new_urls:
        if url in existing_urls:
            duplicates += 1
            if duplicates >= DUPLICATE_THRESHOLD:
                print(f"[!] Reached {DUPLICATE_THRESHOLD} duplicates. Stopping scraping for {creator}.")
                break
        else:
            data["creators"][creator].append(url)
            existing_urls.add(url)

    return data

def add_manual_urls(manual_urls, data):
    existing_urls = set(data["manual_urls"])
    for url in manual_urls:
        if url not in existing_urls:
            data["manual_urls"].append(url)

    return data

# ========== SELENIUM SCRAPING ========== #
def get_all_model_urls_from_creator(creator_name):
    url = f"https://makerworld.com/en/@{creator_name}/upload"
    print(f"🔍 Scraping model URLs for: {creator_name}")

    chrome_options = Options()
    chrome_options.add_argument("--headless=new")
    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=chrome_options)
    driver.get(url)

    last_height = driver.execute_script("return document.body.scrollHeight")
    retries = 0
    while retries < 5:
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(SCROLL_PAUSE_TIME)
        new_height = driver.execute_script("return document.body.scrollHeight")
        if new_height == last_height:
            retries += 1
        else:
            retries = 0
            last_height = new_height

    links = driver.find_elements(By.CSS_SELECTOR, "h3.translated-text a")
    model_urls = [urljoin("https://makerworld.com", link.get_attribute("href")) for link in links if link.get_attribute("href")]

    driver.quit()
    return model_urls

# ========== MAIN EXECUTION ========== #
if __name__ == "__main__":
    # Define creators and manual URLs to include
    creators_to_scrape = ["BusyKikiBee", "grecdel"]  # Add as needed
    manual_urls_to_add = [
        "https://makerworld.com/en/models/1001007-mystic-beauty",
        "https://makerworld.com/en/models/1390668-black-widow-yelena-belova"
    ]

    url_data = load_url_data()

    # Scrape new URLs for each creator
    for creator in creators_to_scrape:
        new_urls = get_all_model_urls_from_creator(creator)
        url_data = add_creator_urls(creator, new_urls, url_data)

    # Add manual URLs
    url_data = add_manual_urls(manual_urls_to_add, url_data)

    # Save to JSON
    save_url_data(url_data)

    print("✅ All creator and manual URLs updated in", JSON_FILE)
