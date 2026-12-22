"""Exercise the full local MVI_20062 replay and verify the downloaded CSV."""

import csv
import json
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


def verify(page, threshold):
    fixture = Path(__file__).resolve().parents[1] / "public/demo/MVI_20062"
    data = json.loads((fixture / f"evaluation-{threshold:.2f}.json").read_text())
    expect(page.locator("#evaluation dd")).to_have_text(
        [
            f"{data['overall'][key]*100:.1f}%"
            for key in ("precision", "recall", "f1", "mean_iou")
        ]
    )
    with page.expect_download() as download:
        page.get_by_role("button", name="Export CSV").click()
    with download.value.path().open(newline="") as file:
        rows = list(csv.DictReader(file))
    assert len(rows) == 5
    assert len({row["run_id"] for row in rows}) == 1 and rows[0]["run_id"]
    assert [row["class"] for row in rows] == ["Overall", "Car", "Bus", "Van", "Other"]
    for index, (row, expected) in enumerate(
        zip(rows, [data["overall"], *data["by_class"]])
    ):
        assert (
            row["source_id"] == "MVI_20062" and float(row["iou_threshold"]) == threshold
        )
        for key in ("tp", "fp", "fn", "precision", "recall", "f1", "mean_iou"):
            field = key if key in ("tp", "fp", "fn") else key + "_0_1"
            value = expected[key]
            assert (float(row[field]) if row[field] else None) == value
        if index:
            cells = (
                page.locator("tbody tr")
                .nth(index - 1)
                .locator("td")
                .all_text_contents()
            )
            assert [v.replace(",", "") for v in cells[:3]] == [
                row[key] for key in ("tp", "fp", "fn")
            ]
            assert cells[3:] == [
                "—" if expected[key] is None else f"{expected[key]*100:.1f}%"
                for key in ("precision", "recall", "f1", "mean_iou")
            ]
    print(threshold, rows[0], flush=True)
    return rows[0]["run_id"]


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 1050})
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto("http://127.0.0.1:5173")
        page.locator("#library button").filter(has_text="MVI_20062").click()
        page.get_by_role("button", name="Pause", exact=True).click()
        page.get_by_role("switch", name="ID labels").click()
        expect(page.locator("figure svg text")).to_have_count(0)
        page.get_by_role("button", name="Resume").click()
        page.wait_for_url("**/#evaluation", timeout=100000)
        expect(page.locator("aside strong")).to_have_text("03")
        run = verify(page, 0.5)
        page.get_by_role("combobox", name="IoU").select_option("0.75")
        assert verify(page, 0.75) == run
        page.set_viewport_size({"width": 390, "height": 844})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert not errors, errors
        browser.close()


if __name__ == "__main__":
    main()
