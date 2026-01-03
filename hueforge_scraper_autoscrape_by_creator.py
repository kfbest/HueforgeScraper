# Originally from hueforge_scraper_kfb.py, with new functionality added. 
# Supports scraping all Makerworld models from a single creator. 
# Adds publication date for additional sorting / filtering once converted to a table.

import time
import os, re, shutil, subprocess
import csv
import html
import undetected_chromedriver as uc
import pandas as pd
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys


# ----------------------------
# Config
# ----------------------------


creator_username = "BusyKikiBee"

Manual_URLs = [

]

OUTPUT_CSV = f"{creator_username} filament_scrape_results.csv"
OUTPUT_XLSX = f"{creator_username} filament_scrape_results.xlsx"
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
            match = re.search(r"(?i)(?:at layer\s+#\d+\s+\((?P<mm1>[\d.]+\s*mm)\)|at\s+(?P<mm2>[\d.]+\s*mm)|at\s+\((?P<mm3>[\d.]+\s*mm)\))\s+swap to\s+(?P<color>.+?)(?:\s+for the rest)?[.\n]?$",original)
#alternate option??           r"(?i)at\s*(?:layer\s*#\d+\s*)?\(?\s*(?P<mm>[\d.]+\s*mm)\)?                                                 \s*swap to\s*(?P<color>.+?)(?:\s+for the rest)?[.\n]?$"

            if match:
                distance = match.group("mm1") or match.group("mm2") or match.group("mm3")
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

def get_all_model_urls_from_creator(driver, creator_username):
    creator_url = f"https://makerworld.com/en/@{creator_username}/upload?asc=false"
    driver.get(creator_url)
    time.sleep(3)

    # Scroll until "No more data" appears
    last_height = driver.execute_script("return document.body.scrollHeight")
    while True:
        #driver.find_element(By.TAG_NAME, "body").send_keys(Keys.END)
        driver.execute_script("window.scrollTo(0, window.scrollY + 2000)")
        time.sleep(4)  # Wait for new content to load
        driver.execute_script("window.scrollTo(0, window.scrollY + 2000)")

        new_height = driver.execute_script("return document.body.scrollHeight")
        if new_height == last_height:
            break
        last_height = new_height

    # Extract model URLs
    links = driver.find_elements(By.CSS_SELECTOR, "h3.translated-text.mw-css-7n37g7 a")
    urls = []
    for link in links:
        href = link.get_attribute("href")
        if href and "/en/models/" in href:
            # Make full URL if needed
            if href.startswith("/"):
                href = "https://makerworld.com" + href
            urls.append(href)
            print(f"Found {href}. Adding to the scraping list.")

    return list(dict.fromkeys(urls))  # Remove duplicates


def scrape_page(driver, url):
    driver.get(url)
    time.sleep(5)
    swap_lines = []
    filaments = []
    title = []
    creator = []
    only_date = []
    released_date = []

    content_blocks = driver.find_elements(By.TAG_NAME, "p")
    html_blocks = [b.get_attribute("innerHTML").strip() for b in content_blocks if b.text.strip()]

    if "makerworld.com" in url:
        title = driver.find_element(By.CSS_SELECTOR, "h1.title-for-share").text.strip()
        creator = driver.find_element(By.CSS_SELECTOR, "span.user_name").text.strip()
        released_date = driver.find_element(By.CSS_SELECTOR, "div.mw-css-m3gxdg").text.strip()

        if released_date:
            m = re.search(r"(\d{4}-\d{2}-\d{2})", released_date)
            if m:
                only_date = m.group(1)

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
        "Date Published": only_date,
        "Source URL": url,
        **{f"Filament {i+1}": parsed_filaments[i] if i < len(parsed_filaments) else "" for i in range(MAX_FILAMENTS)},
        **{f"Swap {i+1}": parsed_swaps[i] if i < len(parsed_swaps) else "" for i in range(MAX_SWAPS)},
        **{f"Swap Dist {i+1}": parsed_distances[i] if i < len(parsed_distances) else "" for i in range(MAX_SWAPS)}
    }
    return entry

def make_uc_driver(headless=False, chrome_path="/Applications/Chromium.app/Contents/MacOS/Chromium"):
    # Find Chrome binary
    if not os.path.exists(chrome_path):
        # Try common locations / PATH fallbacks
        chrome_path = shutil.which("google-chrome") or shutil.which("chromium") or uc.find_chrome_executable()

    # Read Chrome version and extract major (e.g., 138 from "Google Chrome 138.0.7204.183")
    out = subprocess.run([chrome_path, "--version"], capture_output=True, text=True)
    m = re.search(r"\b(\d+)\.", out.stdout)
    major = int(m.group(1)) if m else None

    opts = uc.ChromeOptions()
    if headless:
        opts.add_argument("--headless=new")
    opts.add_argument("--disable-blink-features=AutomationControlled")

    # Pin driver to the installed Chrome major version
    driver = uc.Chrome(
        version_main=major,                      # <-- critical line
        options=opts,
        browser_executable_path=chrome_path
    )
    return driver

def main():
    driver = make_uc_driver(headless=False)
    all_results = []

    if creator_username.strip():
        URLS = get_all_model_urls_from_creator(driver, creator_username)
    else:
        URLS = Manual_URLs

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



