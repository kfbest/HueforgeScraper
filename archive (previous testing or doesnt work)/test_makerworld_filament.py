
import asyncio
from playwright.async_api import async_playwright

async def test_makerworld_filament_scrape(url):
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        await page.goto(url, timeout=60000)
        await page.wait_for_load_state("networkidle")

        # Try to find the section starting with 'This print uses'
        try:
            pre = await page.locator("text=This print uses").first.locator("..").text_content()
            print("\n[✓] Found filament section:")
            print(pre)
        except Exception as e:
            print("\n[!] Filament section not found.")
            print("Error:", e)

        await browser.close()

# Example usage:
if __name__ == "__main__":
    test_url = "https://makerworld.com/en/models/1001007-mystic-beauty"
    asyncio.run(test_makerworld_filament_scrape(test_url))
