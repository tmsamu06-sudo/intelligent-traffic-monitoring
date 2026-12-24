"""Exercise responsive views and keyboard interactions against the local demo."""

import os
from playwright.sync_api import expect, sync_playwright


def main():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=os.getenv("BROWSER_CHANNEL"))
        page = browser.new_page()
        url = "http://127.0.0.1:5173"
        page.goto(url)
        expect(page.locator("tbody")).to_contain_text("2,906")
        image = page.locator("figure img")
        overlay = page.locator("figure svg[viewBox='0 0 960 540']")
        for width, height in [(1536, 1024), (1280, 720), (390, 844)]:
            page.set_viewport_size(dict(width=width, height=height))
            # Read both rectangles in one layout pass while navigation may scroll.
            assert image.evaluate("""img => {
                const frame = img.getBoundingClientRect();
                const layer = img.parentElement.querySelector('svg').getBoundingClientRect();
                return ['x', 'y', 'width', 'height'].every(key => frame[key] === layer[key]);
            }""")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            panel = page.locator("aside").bounding_box()
            assert (panel["y"] > image.bounding_box()["y"] + 50) == (width == 390)
            for link in page.locator("nav a").all():
                link.focus()
                link.press("Enter")
                expect(link).to_have_attribute("aria-current", "location")
        for switch, layer in zip(
            page.get_by_role("switch").all(), ["boxes", "labels", "trails"]
        ):
            group = overlay.locator(f'[data-layer="{layer}"] > *')
            expect(group).to_have_count(8)
            switch.press("Space")
            expect(group).to_have_count(0)
            switch.press("Space")
            expect(group).to_have_count(8)

        items = page.request.get(url + "/demo/test_catalog.json").json()
        assert len(items) == 40 and sum(i["available"] for i in items) == 37
        assert all(page.request.get(url + i["thumbnail_url"]).ok for i in items)
        replay = page.request.get(url + "/demo/catalog.json").json()[0]
        items.insert(6, replay)
        page.route("**/demo/catalog.json", lambda route: route.fulfill(json=items))
        page.reload()
        expand = page.get_by_role("button", name="Show all")
        expand.press("Enter")
        cards = page.locator("#library button").filter(has_text="MVI_")
        expect(cards).to_have_count(41)
        toggle = page.get_by_role("button", name="Playable videos only")
        toggle.press("Space")
        expect(cards).to_have_count(38)
        target = cards.filter(has_text="MVI_20062")
        target.press("Enter")
        expect(page.get_by_role("button", name="Pause")).to_be_visible()
        page.get_by_role("button", name="Show less").press("Space")
        expect(cards).to_have_count(5)
        expand.press("Enter")
        expect(target).to_have_attribute("aria-pressed", "true")
        expect(page.get_by_role("button", name="Pause")).to_be_visible()
        browser.close()


if __name__ == "__main__":
    main()
