"""Exercise the two live excerpts in the submission build using a real browser."""
import argparse
import csv
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


def exercise(page, url, output, source, model):
    page.locator("#library button").filter(has_text=source).click()
    page.get_by_role("radio", name=f"YOLO11n {model}").click()
    with page.expect_response(lambda r: r.request.method == "POST" and r.url.endswith("/api/runs")) as response:
        page.get_by_role("button", name="Start processing").click()
    run = response.value.json()
    assert (run["mode"], run["source_id"], run["model_id"]) == ("live", source, model.lower())
    page.get_by_role("button", name="Pause", exact=True).click()
    page.wait_for_function(r"""() => Number(document.querySelector('figure').innerText
        .match(/(\d+) \/ \d+ frames received/)?.[1]) >= 12""")
    page.get_by_role("slider").fill("10")
    frame = page.locator("figure img")
    expect(frame).to_have_attribute("alt", f"Traffic in {source}, frame 10")
    page.get_by_role("button", name="Next frame").click()
    expect(frame).to_have_attribute("alt", f"Traffic in {source}, frame 11")
    data = frame.evaluate("async img => Array.from(new Uint8Array(await (await fetch(img.src)).arrayBuffer()))")
    assert bytes(data) == page.request.get(f"{url}/api/videos/{source}/frames/11").body()
    for layer in ("Bounding boxes", "ID labels", "Trails"):
        switch = page.get_by_role("switch", name=layer)
        switch.click()
        expect(switch).not_to_be_checked()
        switch.click()
    assert page.locator("figure svg text").count() > 0
    page.screenshot(path=output / f"{model}_live.png")
    page.get_by_role("button", name="Resume", exact=True).click()
    export = page.get_by_role("button", name="Export CSV")
    for threshold in ("0.50", "0.75"):
        page.get_by_role("combobox", name="IoU").select_option(threshold)
        expect(export).to_be_enabled(timeout=120000)
        with page.expect_download() as downloaded:
            export.click()
        path = output / f"{model}_{threshold}.csv"
        downloaded.value.save_as(path)
        with path.open(newline="") as stream:
            rows = list(csv.DictReader(stream))
        assert len(rows) == 5
        assert all(row["run_id"] == run["run_id"] and float(row["iou_threshold"]) == float(threshold) for row in rows)
    page.locator("#evaluation").screenshot(path=output / f"{model}_evaluation.png")
    page.get_by_role("button", name="Replay processed video").click()
    expect(page.get_by_role("button", name="Pause", exact=True)).to_be_enabled()
    return run["run_id"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1360, "height": 900})
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(args.url)
        invalid = page.locator("#library button").filter(has_text="MVI_39051")
        expect(invalid).to_be_disabled()
        expect(invalid).to_contain_text("Missing frames")
        first = exercise(page, args.url, args.output, "MVI_39031", "V0")
        second = exercise(page, args.url, args.output, "MVI_39311", "V1")
        assert first != second
        page.locator("#library button").filter(has_text="MVI_39031").click()
        page.get_by_role("button", name="Start processing").click()
        page.get_by_role("button", name="Stop", exact=True).click()
        expect(page.locator("aside [data-state]")).to_have_text("Stopped")
        page.route("**/api/videos?split=test", lambda route: route.abort())
        page.reload()
        expect(page.get_by_role("alert")).to_contain_text("Could not load the video library")
        assert not errors, errors
        print(first, second)
        browser.close()


if __name__ == "__main__":
    main()
