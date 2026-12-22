"""Short deterministic Vite browser tests. No dataset or model required."""

import csv

from playwright.sync_api import expect, sync_playwright


CLIENT = """
async () => {
  const url = performance.getEntriesByType('resource').find(r => r.name.includes('/data/demoRun.ts')).name
  const {demoClient} = await import(url)
  const original = Element.prototype.scrollIntoView
  window.scrolls = []
  Element.prototype.scrollIntoView = function(opts) {
    if (this.id === 'evaluation') scrolls.push(opts.behavior)
    return original.call(this, opts)
  }
  window.starts = 0
  demoClient.startRun = async source_id => ({
    source_id, run_id: 'run'+(++starts), width: 52, height: 52, total_frames: 2, fps: 5,
    model_name: 'Test', tracker_name: 'Test', evaluation_ious: source_id === 'A' ? [0.5,0.75] : [0.5]
  })
  demoClient.subscribe = (run_id, emit) => {
    const source_id = document.querySelector('h1').innerText
    window.frame = i => emit({run_id, source_id, type:'frame', frame_index:i,
      timestamp_s:(i-1)/5, image_url:'/favicon.svg', tracked_count:0, observations:[]})
    window.end = () => emit({run_id, type:'end', status:'completed', partial:false, error:null})
    window.cancel = () => emit({run_id, type:'end', status:'stopped', partial:true, error:null})
    window.subscribed = starts
    return () => {}
  }
  demoClient.stopRun = async () => cancel()
  const realFetch = window.fetch
  window.requests = []
  window.fetch = (url, opts) => {
    if (!String(url).includes('/evaluation-')) return realFetch(url,opts)
    return new Promise(resolve => requests.push({resolve,signal:opts.signal}))
  }
  window.answer = (i,source_id,iou,state='ready') => {
    const m = {tp:1,fp:0,fn:0,precision:1,recall:1,f1:iou,mean_iou:null}
    requests[i].resolve(Response.json({source_id,iou,state,series:[],summary:null,
      overall:m,by_class:[0,1,2,3].map(class_id=>({...m,class_id}))}))
  }
}
"""


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(reduced_motion="reduce")
        page.set_default_timeout(5000)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        items = [
            dict(
                source_id=name,
                thumbnail_url="/favicon.svg",
                total_frames=2,
                fps=5,
                available=len(name) == 1,
                reason=None if len(name) == 1 else "Missing frames",
            )
            for name in ["A", "B", "MVI_39051", "MVI_39211", "MVI_39271"]
        ]
        page.route("**/demo/catalog.json", lambda route: route.fulfill(json=items))
        page.goto("http://127.0.0.1:5173", wait_until="networkidle")
        page.evaluate(CLIENT)
        cards = page.locator("#library button[aria-pressed]:not([aria-label])")
        export = page.get_by_role("button", name="Export CSV")
        iou = page.get_by_role("combobox")
        js = page.evaluate
        wait = page.wait_for_function

        def select(index, number):
            cards.nth(index).evaluate("b => b.click()")
            wait(
                f"subscribed === {number}" if number > 1 else "window.subscribed === 1"
            )

        select(0, 1)
        for i in range(2, 5):
            expect(cards.nth(i)).to_be_disabled()
            expect(cards.nth(i)).to_contain_text("Missing frames")
            cards.nth(i).evaluate("b => b.click()")
        js("frame(1)")
        expect(page.locator("aside strong")).to_have_text("00")
        expect(page.locator("figure [data-layer=trails] path")).to_have_count(0)
        page.get_by_role("button", name="Pause", exact=True).click()
        js("frame(2); end(); end()")
        wait("requests.length === 1")
        assert js("scrolls.length") == 0
        page.get_by_role("button", name="Resume").click()
        wait("scrolls.length === 1")
        assert js("scrolls") == ["instant"]
        js("answer(0,'A',0.5)")
        expect(export).to_be_enabled()
        page.set_viewport_size({"width": 390, "height": 844})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.set_viewport_size({"width": 1280, "height": 800})
        iou.select_option("0.75")
        expect(export).to_be_disabled()
        wait("requests.length === 2")
        iou.select_option("0.5")
        wait("requests.length === 3")
        js("answer(2,'A',0.5); answer(1,'A',0.75)")
        expect(page.locator("dd").nth(2)).to_have_text("50.0%")
        assert js("requests[1].signal.aborted")
        iou.select_option("0.75")
        wait("requests.length === 4")
        js("answer(3,'A',0.75,'pending')")
        expect(export).to_be_disabled()
        wait("requests.length === 5")
        js("answer(4,'A',0.75)")
        with page.expect_download() as download:
            export.click()
        with download.value.path().open(newline="") as file:
            rows = list(csv.DictReader(file))
        assert len(rows) == 5 and all(
            r["iou_threshold"] == "0.75" and r["mean_iou_0_1"] == "" for r in rows
        )
        page.get_by_role("button", name="Replay processed video").click()
        expect(page.locator("figure img")).to_have_attribute(
            "alt", "Traffic in A, frame 1"
        )
        expect(page.locator("figure img")).to_have_attribute(
            "alt", "Traffic in A, frame 2"
        )
        assert js("[starts,scrolls.length,requests.length]") == [1, 1, 5]
        iou.select_option("0.5")
        wait("requests.length === 6")
        select(1, 2)
        js("frame(1);frame(2)")
        expect(page.locator("figure img")).to_have_attribute(
            "alt", "Traffic in B, frame 2"
        )
        assert js("scrolls.length") == 1
        js("end()")
        wait("requests.length === 7 && scrolls.length === 2")
        js("answer(6,'B',0.5,'unavailable'); answer(5,'A',0.5)")
        expect(export).to_be_disabled()
        expect(iou.locator("option")).to_have_count(1)
        expect(page.get_by_text("Run summary")).to_be_visible()
        expect(page.locator("#evaluation svg[role=img]")).to_be_visible()
        select(0, 3)
        js("frame(1); cancel(); end()")
        expect(page.get_by_text("No evaluation for an incomplete run.")).to_be_visible()
        assert js("[scrolls.length, requests.length]") == [2, 7]
        assert not errors, errors
        browser.close()
        print(
            "PASS finish order, replay, cancellation, zero detections, missing frames, late responses, polling and CSV"
        )


if __name__ == "__main__":
    main()
