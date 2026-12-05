"""Run with Playwright and installed Chrome. Requires local ports 3000, 8000 and 8010."""
import os
import socket
import subprocess
import sys
import time
from urllib.request import urlopen
from contextlib import ExitStack
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


def main():
    root = Path(__file__).resolve().parents[1]
    env = dict(os.environ, DATABASE_URL="sqlite:///:memory:", CRITIC_URL="http://localhost:8010",
               REDIS_URL="", AGENTICOPS_URL="")
    commands = {
        3000: ["http.server", "3000", "--directory", "services/ui", "--bind", "127.0.0.1"],
        8000: ["uvicorn", "app.main:app", "--app-dir", "services/api", "--port", "8000"],
        8010: ["uvicorn", "app.main:app", "--app-dir", "services/critic", "--port", "8010"],
    }
    with ExitStack() as stack:
        for port in commands:
            with socket.socket() as probe:
                probe.bind(("127.0.0.1", port))
        for args in commands.values():
            process = subprocess.Popen([sys.executable, "-m", *args], cwd=root, env=env)
            stack.callback(process.wait)
            stack.callback(process.terminate)
        browser = stack.enter_context(sync_playwright()).chromium.launch(channel="chrome")
        stack.callback(browser.close)
        page = browser.new_page()
        for port in commands:
            for attempt in range(50):
                try:
                    with urlopen(f"http://127.0.0.1:{port}/" + ("" if port == 3000 else "health"), timeout=1):
                        break
                except OSError:
                    if attempt == 49:
                        raise
                    time.sleep(0.1)
        page.goto("http://localhost:3000")
        expect(page.locator("#api-state")).to_contain_text("API online")
        for field in page.locator("#score-inputs input").all():
            field.fill("3.5")
        page.locator("#submit-button").click()
        expect(page.locator(".verdict").first).to_have_text("GO")
        page.locator("#challenge-objection").select_option("low_confidence")
        page.locator('[data-action="challenge"]').click()
        expect(page.locator("#verdict-action-result")).to_contain_text("Rejected")
        page.locator("#challenge-objection").select_option("single_card")
        page.locator('[data-action="challenge"]').click()
        expect(page.locator(".verdict").first).to_have_text("PIVOT")
        page.locator('[data-tab="history"]').click()
        rows = page.locator("#history-list input")
        expect(rows).to_have_count(2)
        for row in rows.all():
            row.check()
        page.locator("#compare-button").click()
        for label in ["Version 1 · GO 70/100", "Version 2 · PIVOT 69/100"]:
            expect(page.locator("#compare-result")).to_contain_text(label)
        print("Challenge and history comparison passed in Chrome")


if __name__ == "__main__":
    main()
