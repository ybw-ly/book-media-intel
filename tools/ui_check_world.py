# -*- coding: utf-8 -*-
"""Real Chrome UI check for /world.html (国际消息)."""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8792"
ROOT = Path(r"<WORKSPACE>\agentworkplace3\bookscreen-intel")
SHOTS = ROOT / "docs" / "screenshots"
SHOTS.mkdir(parents=True, exist_ok=True)
report = {"checks": [], "console_errors": [], "page_errors": [], "failed_requests": []}


def check(name, ok, detail=""):
    report["checks"].append({"name": name, "ok": bool(ok), "detail": str(detail)[:300]})
    print(("PASS " if ok else "FAIL ") + name + (" | " + str(detail)[:150] if detail else ""), flush=True)


def attach(page):
    page.on("console", lambda m: report["console_errors"].append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: report["page_errors"].append(str(e)))
    page.on("requestfailed", lambda r: report["failed_requests"].append({"url": r.url, "err": r.failure}))


with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)
    ctx = browser.new_context(viewport={"width": 1440, "height": 960}, locale="zh-CN")
    page = ctx.new_page(); attach(page)
    page.goto(BASE + "/world.html", wait_until="domcontentloaded")
    page.wait_for_selector(".world-card", timeout=20000)
    page.wait_for_timeout(800)
    check("world cards rendered", page.locator(".world-card").count() >= 10, page.locator(".world-card").count())
    overflow = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
    check("world desktop no horizontal overflow", overflow <= 1, overflow)
    tabs = page.locator(".region-tab").count()
    check("region tabs rendered", tabs >= 10, tabs)
    note = page.locator("#region-note").inner_text()
    check("region note mentions regions/sources", "国际信源" in note and "不含中国大陆" in note, note)
    page.screenshot(path=str(SHOTS / "world-main.png"))
    page.screenshot(path=str(SHOTS / "world-main-full.png"), full_page=True)

    # region switch: Europe
    page.locator('.region-tab[data-region="europe"]').click()
    page.wait_for_timeout(1000)
    check("europe tab active", "active" in (page.locator('.region-tab[data-region="europe"]').get_attribute("class") or ""))
    info = page.locator("#world-results").inner_text()
    check("europe results loaded", "欧洲" in info and page.locator(".world-card").count() > 0, info)
    region_pills = page.locator(".world-card .region-pill").all_inner_texts()
    check("europe cards show 欧洲 region pill", len(region_pills) > 0 and all(x == "欧洲" for x in region_pills), region_pills[:4])
    page.screenshot(path=str(SHOTS / "world-europe.png"))

    # search within world
    page.locator("#search").fill("Netflix")
    page.locator("#search").press("Enter")
    page.wait_for_timeout(1100)
    check("world search summary visible", page.locator("#world-summary").is_visible(), page.locator("#world-summary").inner_text()[:80].replace("\n", " "))
    page.screenshot(path=str(SHOTS / "world-search.png"))
    page.locator("#search").fill("")
    page.locator("#search").press("Enter")
    page.wait_for_timeout(900)

    # South Asia
    page.locator('.region-tab[data-region="south-asia"]').click()
    page.wait_for_timeout(1000)
    info = page.locator("#world-results").inner_text()
    check("south asia results loaded", "南亚" in info and page.locator(".world-card").count() > 0, info)
    pills = page.locator(".world-card .region-pill").all_inner_texts()
    check("south asia cards show 南亚", len(pills) > 0 and all(x == "南亚" for x in pills), pills[:3])

    # Southeast Asia empty state
    page.locator('.region-tab[data-region="southeast-asia"]').click()
    page.wait_for_timeout(900)
    empty = page.locator("#world-feed .empty-state").inner_text() if page.locator("#world-feed .empty-state").count() else ""
    check("southeast asia empty state explains gap", "东南亚暂缺稳定一手信源" in empty, empty[:90])
    page.screenshot(path=str(SHOTS / "world-sea-empty.png"))
    page.locator('#world-feed [data-action="reset-region"]').click()
    page.wait_for_timeout(1000)

    # hours switch
    page.locator('#world-hours [data-hours="72"]').click()
    page.wait_for_timeout(1000)
    info = page.locator("#world-results").inner_text()
    check("hours switch to 3 days", "3 天窗口" in info, info)
    page.locator('#world-hours [data-hours="168"]').click()
    page.wait_for_timeout(900)

    # manual translate on an English card
    tr_btn = page.locator('.world-card .tr-btn').first
    if tr_btn.count() > 0:
        card = tr_btn.locator("xpath=ancestor::article")
        orig = card.locator(".card-title").inner_text()
        tr_btn.click()
        try:
            card.locator(".translation:not([hidden]) .tr-line").wait_for(timeout=20000)
            tr = card.locator(".translation:not([hidden]) .tr-line").inner_text()
            check("world manual translate works", bool(tr) and tr != orig and "中译" in tr, tr[:80])
        except Exception as e:
            check("world manual translate works", False, str(e)[:100])
        page.screenshot(path=str(SHOTS / "world-translated.png"))
        page.locator('.world-card .tr-btn').first.click()
        page.wait_for_timeout(200)

    # save + unsave
    save_btn = page.locator('.world-card .save-btn').first
    if save_btn.count() > 0:
        sid = save_btn.get_attribute("data-id")
        save_btn.click(); page.wait_for_timeout(500)
        saved_ok = "saved" in (page.locator(f'.world-card .save-btn[data-id="{sid}"]').first.get_attribute("class") or "")
        check("world save works", saved_ok)
        page.locator(f'.world-card .save-btn[data-id="{sid}"]').first.click(); page.wait_for_timeout(500)
        unsaved_ok = "saved" not in (page.locator(f'.world-card .save-btn[data-id="{sid}"]').first.get_attribute("class") or "")
        check("world unsave works", unsaved_ok)

    # load more
    if page.locator("#world-more").is_visible():
        before = page.locator(".world-card").count()
        page.locator("#world-more").click(); page.wait_for_timeout(900)
        after = page.locator(".world-card").count()
        check("world load more works", after > before, f"{before}->{after}")

    # mobile
    mctx = browser.new_context(viewport={"width": 390, "height": 844}, locale="zh-CN", is_mobile=True, has_touch=True)
    mp = mctx.new_page(); attach(mp)
    mp.goto(BASE + "/world.html", wait_until="domcontentloaded")
    mp.wait_for_selector(".world-card", timeout=20000)
    mp.wait_for_timeout(700)
    overflow = mp.evaluate("document.documentElement.scrollWidth - window.innerWidth")
    check("world mobile no horizontal overflow", overflow <= 1, overflow)
    mp.screenshot(path=str(SHOTS / "world-mobile.png"))
    mp.locator('.region-tab[data-region="latin-america"]').click()
    mp.wait_for_timeout(1000)
    check("world mobile region switch", "拉美" in mp.locator("#world-results").inner_text(), mp.locator("#world-results").inner_text())
    mp.screenshot(path=str(SHOTS / "world-mobile-latam.png"))
    browser.close()

report["console_errors"] = list(dict.fromkeys(report["console_errors"]))
report["page_errors"] = list(dict.fromkeys(report["page_errors"]))
report["failed_requests"] = [r for r in report["failed_requests"] if "/translate" not in r["url"]]
report["passed"] = sum(1 for c in report["checks"] if c["ok"])
report["failed"] = sum(1 for c in report["checks"] if not c["ok"])
(ROOT / "docs" / "ui-check-world.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
print("SUMMARY passed=%d failed=%d console_errors=%d page_errors=%d failed_requests=%d" % (report["passed"], report["failed"], len(report["console_errors"]), len(report["page_errors"]), len(report["failed_requests"])))
for e in report["console_errors"][:5]: print("CONSOLE:", e[:200])
for e in report["page_errors"][:5]: print("PAGEERR:", e[:200])
for r in report["failed_requests"][:5]: print("REQFAIL:", r)
