
import asyncio
from playwright.async_api import async_playwright

async def test_makerworld_filament_scrape(url):
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        await page.goto(url, timeout=60000)

        try:
            await page.wait_for_selector("text='This print uses'", timeout=15000)
            section = await page.locator("text='This print uses'").first.locator("..").text_content()
            print("\n[✓] Found filament section:")
            print(section)
        except Exception as e:
            print("\n[!] Filament section not found or page too slow.")
            print("Error:", e)

        await browser.close()

# Example usage:
if __name__ == "__main__":
    test_url = "https://makerworld.com/en/models/1001007-mystic-beauty"
    asyncio.run(test_makerworld_filament_scrape(test_url))
