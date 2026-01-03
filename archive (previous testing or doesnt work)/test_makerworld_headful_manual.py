
import asyncio
from playwright.async_api import async_playwright

async def extract_after_manual_challenge(url):
    async with async_playwright() as p:
        # Launch in headful mode
        browser = await p.chromium.launch(headless=False)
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

if __name__ == "__main__":
    test_url = "https://makerworld.com/en/models/1001007-mystic-beauty"
    asyncio.run(extract_after_manual_challenge(test_url))
