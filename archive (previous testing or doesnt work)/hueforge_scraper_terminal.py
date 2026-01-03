#fails with SyntaxError: invalid syntax - line 85
#    filaments = block.split('<br>').map(line => line.strip())
#                                              ^

import asyncio
import csv
import os
from pathlib import Path
import re

import pandas as pd
from playwright.async_api import async_playwright


# ----------------------------
# Config
# ----------------------------

HEADLESS_MODE = False  # Set to False so user can manually pass CAPTCHA
OUTPUT_CSV = "filament_scrape_results.csv"
OUTPUT_XLSX = "filament_scrape_results.xlsx"
INPUT_URLS = [
    "https://makerworld.com/en/models/1001007-mystic-beauty",
    "https://www.patreon.com/posts/patreon-x-wing-133223957",
    "https://www.patreon.com/BusyKikiBee/shop/link-legend-of-zelda-1890206",
    "https://www.patreon.com/CanadianGamer3DPrintsEDM/shop/ghost-rider-chibi-edition-marvel-1890309",
]


# ----------------------------
# Utility Functions
# ----------------------------

def clean_line(text):
    return re.sub(r"(PLA|PETG|ABS|ASA)?\s*-?\s*", "", text, flags=re.IGNORECASE).strip("  ")


def parse_patron_arrow(text):
    return [clean_line(t) for t in text.split("→") if t.strip()]


def parse_swap_lines(lines):
    swaps = []
    for line in lines:
        if line.lower().startswith("start with "):
            swaps.append(clean_line(line.replace("start with", "")))
        elif line.lower().startswith("at "):
            parts = re.split(r"at|swap to|for the rest", line, flags=re.IGNORECASE)
            swaps.append(clean_line(parts[-1]))
    return swaps[:8]


def parse_filaments_block(lines):
    return [clean_line(line) for line in lines[1:9]]


# ----------------------------
# Main Scraper
# ----------------------------

async def scrape_all_urls():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=HEADLESS_MODE)
        context = await browser.new_context()
        page = await context.new_page()

        print("\n🔔 Solve any CAPTCHA if prompted. The browser will stay open.")
        print("   Press ENTER in the terminal once a page fully loads.\n")

        results = []

        for url in INPUT_URLS:
            print(f"🌐 Loading: {url}")
            await page.goto(url, timeout=60000)
            input("   ↪️ Press ENTER once the page finishes loading...")

            content_blocks = await page.evaluate("""
            () => {
                const ps = Array.from(document.querySelectorAll('p'));
                return ps.map(p => p.innerHTML.trim());
            }
            """)

            filaments, swaps = [], []
            if "makerworld.com" in url:
                for block in content_blocks:
                    if "this print uses" in block.lower():
                        filaments = block.split('<br>').map(line => line.strip())
                    if "swap instructions" in block.lower():
                        swaps = block.split('<br>').map(line => line.strip())
            elif "patreon.com" in url:
                for block in content_blocks:
                    text = block.lower()
                    if "colors used" in text and "→" in block:
                        filaments = parse_patron_arrow(block)
                    elif "this print uses" in text or "filaments used:" in text:
                        filaments = block.split('<br>')
                        filaments = [line.strip() for line in filaments]

            parsed_filaments = parse_filaments_block(filaments) if filaments else []
            parsed_swaps = parse_swap_lines(swaps) if swaps else []

            entry = {
                "Source URL": url,
                **{f"Filament {i+1}": parsed_filaments[i] if i < len(parsed_filaments) else "" for i in range(8)},
                **{f"Swap {i+1}": parsed_swaps[i] if i < len(parsed_swaps) else "" for i in range(8)},
            }
            results.append(entry)

        await browser.close()

        df = pd.DataFrame(results)
        df.to_csv(OUTPUT_CSV, index=False)
        df.to_excel(OUTPUT_XLSX, index=False)
        print(f"\n✅ Saved {len(results)} entries to {OUTPUT_CSV} and {OUTPUT_XLSX}")


if __name__ == "__main__":
    asyncio.run(scrape_all_urls())
