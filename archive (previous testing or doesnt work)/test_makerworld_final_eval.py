
import asyncio
from playwright.async_api import async_playwright

async def extract_makerworld_via_eval(url):
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        await page.goto(url, timeout=60000)
        await page.wait_for_timeout(5000)

        try:
            lines = await page.evaluate("""
            () => {
                const container = document.querySelector('div.rich_text_show');
                if (!container) return null;
                const ps = container.querySelectorAll('p');
                for (let p of ps) {
                    if (p.innerHTML.includes("This print uses")) {
                        return p.innerHTML.split('<br>').map(line => line.trim());
                    }
                }
                return null;
            }
            """)
            if lines:
                print("\n[✓] Extracted Filament Lines:")
                for line in lines:
                    print("-", line)
            else:
                print("\n[!] No matching filament block found.")

        except Exception as e:
            print("\n[!] Error during evaluation.")
            print("Error:", e)

        await browser.close()

if __name__ == "__main__":
    test_url = "https://makerworld.com/en/models/1001007-mystic-beauty"
    asyncio.run(extract_makerworld_via_eval(test_url))
