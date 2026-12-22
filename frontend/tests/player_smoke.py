"""Run against the local Vite server with the MVI_20062 demo installed."""

import json
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


def main():
    demo = Path(__file__).resolve().parents[1] / "public/demo/MVI_20062"
    frames = json.loads((demo / "frames.json").read_text(encoding="utf-8"))
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1366, "height": 800})
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto("http://127.0.0.1:5173")
        slider = page.get_by_role("slider")
        overlay = page.locator('figure svg[viewBox="0 0 960 540"]')

        def click(label):
            page.get_by_role("button", name=label, exact=True).click()

        def check(index):
            frame = frames[index - 1]
            expect(page.locator("figure img")).to_have_attribute(
                "src", frame["image_url"]
            )
            expect(slider).to_have_value(str(index))
            assert (
                int(page.locator("aside strong").inner_text()) == frame["tracked_count"]
            )
            labels = overlay.locator("text").all_text_contents()
            assert [int(text.split("#")[1].split()[0]) for text in labels] == [
                obs["track_id"] for obs in frame["observations"]
            ]
            expect(page.locator("figcaption")).to_contain_text(
                f"00:{frame['timestamp_s']:05.2f} / 00:32.00"
            )

        page.locator("#library button").filter(has_text="MVI_20062").click()
        click("Pause")
        page.wait_for_function(
            """() => parseInt(document.querySelector("figure div:last-child > span")?.textContent) >= 32"""
        )
        slider.fill("30")
        check(30)
        panel = page.locator("aside")
        expect(panel.get_by_role("status")).to_have_text("Paused")
        expect(panel).to_contain_text(
            json.loads((demo / "run.json").read_text())["model_name"] + " + ByteTrack"
        )
        expect(panel.get_by_text("25", exact=True)).to_be_visible()
        chart = panel.get_by_role("img")
        expect(chart).to_have_attribute(
            "aria-label",
            "Tracks through frame 30, peak "
            + str(max(frame["tracked_count"] for frame in frames[:30])),
        )
        assert chart.locator("path[stroke]").get_attribute("d").count("H") + 1 == 30
        original = overlay.inner_html()
        for label, selector in [
            ("Bounding boxes", "[data-layer=boxes] rect"),
            ("ID labels", "text"),
            ("Trails", "[data-layer=trails] path"),
        ]:
            switch = panel.get_by_role("switch", name=label)
            expect(switch).to_be_checked()
            assert overlay.locator(selector).count() > 0
            switch.press("Space")
            expect(switch).not_to_be_checked()
            expect(overlay.locator(selector)).to_have_count(0)
            assert (
                int(panel.locator("strong").inner_text()) == frames[29]["tracked_count"]
            )
            if label == "Bounding boxes":
                check(30)
                assert overlay.locator("[data-layer=trails] path").count() > 0
            switch.press("Enter")
            assert overlay.inner_html() == original
        click("Next frame")
        check(31)
        assert chart.locator("path[stroke]").get_attribute("d").count("H") + 1 == 31
        slider.fill("30")
        check(30)
        assert overlay.inner_html() == original

        assert chart.locator("path[stroke]").get_attribute("d").count("H") + 1 == 30
        click("Enter fullscreen")
        page.wait_for_function("!!document.fullscreenElement")
        bounds = page.locator("figure img").bounding_box()
        assert bounds == overlay.bounding_box()
        assert abs(bounds["width"] / bounds["height"] - 16 / 9) < 0.01
        click("Exit fullscreen")

        page.route("**/*_img00032.jpg", lambda route: route.abort())
        slider.fill("32")
        expect(page.get_by_role("alert")).to_contain_text("Frame image unavailable")
        check(30)
        expect(panel.get_by_role("status")).to_have_text("Failed")
        click("Retry")
        click("Pause")
        click("Stop")
        expect(panel.get_by_role("status")).to_have_text("Stopped")
        page.set_viewport_size({"width": 390, "height": 844})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert not errors, errors
        browser.close()


if __name__ == "__main__":
    main()
