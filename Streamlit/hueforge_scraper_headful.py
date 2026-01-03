
import streamlit as st
import pandas as pd
import re
import json
import asyncio
from playwright.async_api import async_playwright
from io import BytesIO

# Load platform-specific rules
with open("scraper_config.json") as f:
    CONFIG = json.load(f)

st.title("HueForge & Patreon Filament Scraper")

st.markdown("Paste your model URLs below (one per line):")
url_input = st.text_area("Model URLs", height=200)

uploaded_file = st.file_uploader("Or upload a text file with URLs", type=["txt"])

# Extract URL list
if uploaded_file:
    urls = uploaded_file.read().decode("utf-8").splitlines()
else:
    urls = [line.strip() for line in url_input.splitlines() if line.strip()]

def identify_platform(url):
    for name, rule in CONFIG["platforms"].items():
        if any(keyword in url for keyword in rule["url_keywords"]):
            return name
    return None

async def fetch_page_content(url):
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=false)
        context = await browser.new_context()
        page = await context.new_page()
        await page.goto(url, timeout=60000)

        print("\n🔔 Please complete any CAPTCHA or human verification in the browser window...")
        print("   Once the page finishes loading and shows the filament data, press ENTER here to continue.")
        input()

        try:
            result = await page.evaluate("""
            () => {
                const ps = Array.from(document.querySelectorAll('p'));
                const debug = ps.map((p, i) => ({ index: i, text: p.textContent.trim() }));

                for (let i = 0; i < ps.length; i++) {
                    const text = ps[i].textContent || "";
                    if (/this print uses/i.test(text)) {
                        const html = ps[i].innerHTML;
                        const lines = html.split('<br>').map(s => s.trim()).filter(Boolean);
                        return { match: lines, debug };
                    }
                }

                return { match: null, debug };
            }
            """)

            if result.get("match"):
                print("\n[✓] Extracted Filament Lines:")
                for line in result["match"]:
                    print("-", line)
            else:
                print("\n[!] No matching filament block found.")
                if "debug" in result:
                    print("\n[Debug Paragraphs]")
                    for d in result["debug"]:
                        print(f"[{d['index']}] {d['text']}")

        except Exception as e:
            print("\n[!] Exception during evaluation.")
            print("Error:", e)
        await browser.close()
    return content

def extract_block(content, anchor, occurrence=1):
    try:
        matches = [m.start() for m in re.finditer(re.escape(anchor), content)]
        if len(matches) < occurrence:
            return []
        start_idx = matches[occurrence - 1]
        sub = content[start_idx:]
        lines = re.findall(r">(.*?)<", sub)
        return [line.strip() for line in lines if line.strip()]
    except Exception:
        return []

def clean_filaments(lines, exclude, delimiter=None):
    if delimiter:
        line = next((l for l in lines if delimiter in l), "")
        cleaned = [c.strip() for c in line.split(delimiter)]
    else:
        cleaned = []
        for line in lines:
            if any(x in line for x in exclude):
                parts = re.split(r'PLA |PETG ', line)
                color = parts[-1].strip()
                if color:
                    cleaned.append(color)
    return cleaned[:CONFIG["output_fields"]["filaments"]] + [""] * (CONFIG["output_fields"]["filaments"] - len(cleaned))

def clean_swaps(lines):
    cleaned = []
    for line in lines:
        line = re.sub(r"(Start with |At [\d\.]+mm swap to |swap to |for the rest)", "", line).strip()
        if line:
            cleaned.append(line)
    return cleaned[:CONFIG["output_fields"]["swaps"]] + [""] * (CONFIG["output_fields"]["swaps"] - len(cleaned))

results = []

if st.button("Scrape & Process"):
    if not urls:
        st.warning("Please enter or upload at least one URL.")
    else:
        with st.spinner("Scraping and processing..."):
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            contents = loop.run_until_complete(asyncio.gather(*(fetch_page_content(url) for url in urls)))

            for url, html in zip(urls, contents):
                row = {"URL": url}
                platform = identify_platform(url)
                if not platform or "ERROR" in html:
                    row.update({f"Filament_{i+1}": "" for i in range(CONFIG["output_fields"]["filaments"])})
                    row.update({f"Swap_{i+1}": "" for i in range(CONFIG["output_fields"]["swaps"])})
                    results.append(row)
                    continue

                rule = CONFIG["platforms"][platform]
                swap_index = rule.get("swap_index", 1)
                delimiter = rule.get("delimiter", None)

                fil_lines = extract_block(html, rule["filament_anchor"])
                filaments = clean_filaments(fil_lines, rule["exclude_keywords"], delimiter=delimiter)
                for i, f in enumerate(filaments):
                    row[f"Filament_{i+1}"] = f

                if rule["parse_swaps"] and rule.get("swap_anchor"):
                    swap_lines = extract_block(html, rule["swap_anchor"], occurrence=swap_index)
                    swaps = clean_swaps(swap_lines)
                else:
                    swaps = [""] * CONFIG["output_fields"]["swaps"]

                for i, s in enumerate(swaps):
                    row[f"Swap_{i+1}"] = s

                results.append(row)

        df = pd.DataFrame(results)

        # Display result
        st.success("Scraping complete!")
        st.dataframe(df)

        # Download buttons
        csv_data = df.to_csv(index=False).encode("utf-8")
        st.download_button("Download CSV", data=csv_data, file_name="hueforge_output.csv", mime="text/csv")

        xlsx_io = BytesIO()
        df.to_excel(xlsx_io, index=False, engine="openpyxl")
        st.download_button("Download Excel", data=xlsx_io.getvalue(), file_name="hueforge_output.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
