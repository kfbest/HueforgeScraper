
import asyncio
from playwright.async_api import async_playwright

async def extract_makerworld_filaments(url):
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        await page.goto(url, timeout=60000)
        await page.wait_for_timeout(5000)  # Allow lazy content to render

        try:
            # Get all <p> blocks inside the content area
            paragraphs = page.locator("div.rich_text_show p")
            count = await paragraphs.count()

            for i in range(count):
                html = await paragraphs.nth(i).inner_html()
                if "This print uses" in html:
                    print("\n[✓] Found filament block:")
                    # Split on <br> and clean each line
                    lines = [line.strip().strip('"') for line in html.split("<br>") if line.strip()]
                    for line in lines:
                        print("-", line)
                    break
            else:
                print("\n[!] 'This print uses' not found in any <p>.")

        except Exception as e:
            print("\n[!] Error occurred while scraping.")
            print("Error:", e)

        await browser.close()

if __name__ == "__main__":
    test_url = "https://makerworld.com/en/models/1001007-mystic-beauty"
    asyncio.run(extract_makerworld_filaments(test_url))
