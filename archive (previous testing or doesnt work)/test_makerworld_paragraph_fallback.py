
import asyncio
from playwright.async_api import async_playwright

async def extract_makerworld_all_paragraphs(url):
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        await page.goto(url, timeout=60000)
        await page.wait_for_timeout(5000)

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

            print("\n[Raw Result Returned from Browser]")
            print(result)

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

if __name__ == "__main__":
    test_url = "https://makerworld.com/en/models/1001007-mystic-beauty"
    asyncio.run(extract_makerworld_all_paragraphs(test_url))
