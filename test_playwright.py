from playwright.sync_api import sync_playwright
url = "https://alphamindsacademy.com/chess/"

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True, args=["--no-sandbox"])
    page    = browser.new_page()
    page.goto(url, timeout=60000)              # 60 s
    page.wait_for_load_state("networkidle")    # wait until JS is idle
    html = page.content()
    browser.close()

print("HTML length:", len(html))
print("Snippet with 'Age Group':")
import re, textwrap
m = re.search(r'Age Group.*?(Grade|PreK).*', html, re.I)
print(textwrap.shorten(m.group(0), width=140) if m else "⛔  NOT FOUND")