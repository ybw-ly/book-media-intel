# -*- coding: utf-8 -*-
"""Real Chrome UI check (Playwright, channel=chrome) for 书影 · 出版物情报站."""
import json, sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8792"
ROOT = Path(r"<WORKSPACE>\agentworkplace3\bookscreen-intel")
SHOTS = ROOT / "docs" / "screenshots"
SHOTS.mkdir(parents=True, exist_ok=True)
report = {"checks": [], "console_errors": [], "page_errors": [], "failed_requests": []}


def check(name, ok, detail=""):
    report["checks"].append({"name": name, "ok": bool(ok), "detail": str(detail)[:300]})
    print(("PASS " if ok else "FAIL ") + name + (" | " + str(detail)[:160] if detail else ""), flush=True)


def attach(page):
    page.on("console", lambda m: report["console_errors"].append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: report["page_errors"].append(str(e)))
    page.on("requestfailed", lambda r: report["failed_requests"].append({"url": r.url, "err": r.failure}))


with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)
    ctx = browser.new_context(viewport={"width": 1440, "height": 960}, locale="zh-CN")
    page = ctx.new_page(); attach(page)
    page.goto(BASE + "/", wait_until="domcontentloaded")
    page.wait_for_selector(".chain-card", timeout=20000)
    page.wait_for_timeout(700)
    check("desktop feed cards rendered", page.locator(".chain-card").count() >= 10, page.locator(".chain-card").count())
    overflow = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
    check("desktop no horizontal overflow", overflow <= 1, overflow)
    kpi = page.locator("#kpi-articles").inner_text()
    check("desktop KPI loaded", kpi not in ("–", "", "0"), "articles=" + kpi)
    page.screenshot(path=str(SHOTS / "desktop-main.png"))
    page.screenshot(path=str(SHOTS / "desktop-main-full.png"), full_page=True)

    # expand first chain if present
    toggles = page.locator(".chain-toggle")
    if toggles.count() > 0:
        toggles.first.click()
        page.wait_for_timeout(250)
        check("chain expand works", page.locator(".chain-members").first.is_visible(), page.locator(".chain-members").first.inner_text()[:80])
        page.screenshot(path=str(SHOTS / "desktop-chain-expanded.png"))

    # desk filter
    page.locator('#desk-filter button[data-desk="books"]').click()
    page.wait_for_timeout(900)
    check("desk filter books active", "active" in (page.locator('#desk-filter button[data-desk="books"]').get_attribute("class") or ""))
    info = page.locator("#results-info").inner_text()
    check("desk filter updates results", "情报链" in info and page.locator(".chain-card").count() > 0, info)
    page.screenshot(path=str(SHOTS / "desktop-filter-books.png"))
    page.locator('#desk-filter button[data-desk=""]').click()
    page.wait_for_timeout(700)

    # region filter
    region_btn = page.locator('#region-filter button[data-region="europe"]')
    if region_btn.count() > 0:
        region_btn.click()
        page.wait_for_timeout(1000)
        check("region filter europe active", "active" in (product_class := (page.locator('#region-filter button[data-region="europe"]').get_attribute("class") or "")), product_class)
        rinfo = page.locator("#results-info").inner_text()
        check("region filter updates results", "情报链" in rinfo and page.locator(".chain-card").count() > 0, rinfo)
        active_chip = page.locator("#active-filters").inner_text()
        check("region active chip shown", "欧洲" in active_chip, active_chip.replace("\n", " "))
        page.screenshot(path=str(SHOTS / "desktop-region-europe.png"))
        page.locator('#region-filter button[data-region=""]').click()
        page.wait_for_timeout(800)

    # search
    page.locator("#search").fill("Netflix")
    page.locator("#search").press("Enter")
    page.wait_for_timeout(1000)
    check("search summary visible", page.locator("#search-summary").is_visible(), page.locator("#search-summary").inner_text()[:80].replace("\n", " "))
    check("search has hits", page.locator(".chain-card").count() > 0, page.locator(".chain-card").count())
    page.screenshot(path=str(SHOTS / "desktop-search.png"))
    page.locator("#search").fill("")
    page.locator("#search").press("Enter")
    page.wait_for_timeout(900)

    # manual translate on first English books card
    tr_btn = page.locator('.card[data-desk="books"] .tr-btn').first
    if tr_btn.count() > 0:
        card = tr_btn.locator("xpath=ancestor::article")
        orig_title = card.locator(".card-title").inner_text()
        tr_btn.click()
        try:
            card.locator(".translation:not([hidden]) .tr-line").wait_for(timeout=20000)
            tr_text = card.locator(".translation:not([hidden]) .tr-line").inner_text()
            check("manual translate works", bool(tr_text) and tr_text != orig_title and ("中译" in tr_text), tr_text[:90])
        except Exception as e:
            check("manual translate works", False, str(e)[:120])
        page.screenshot(path=str(SHOTS / "desktop-translated.png"))

    # watchlist flow
    page.locator("#watch-input").fill("Netflix")
    page.locator("#watch-form button").click()
    page.wait_for_timeout(1200)
    check("watchlist add works", "Netflix" in page.locator("#watch-terms").inner_text(), page.locator("#watch-terms").inner_text()[:80])
    page.locator("#watch-only-btn").click()
    page.wait_for_timeout(900)
    wh = page.locator("#results-info").inner_text()
    check("watch-only filter works", "情报链" in wh, wh)
    page.locator("#watch-terms [data-remove-term]").first.click()
    page.wait_for_timeout(1000)
    if "active" in (page.locator("#watch-only-btn").get_attribute("class") or ""):
        page.locator("#watch-only-btn").click()
        page.wait_for_timeout(800)

    # auto translate toggle quick check
    page.locator("#auto-translate-toggle").click()
    page.wait_for_timeout(3500)
    check("auto translate produced title", page.locator('.translation[data-mode="auto"]:not([hidden])').count() > 0, page.locator('.translation[data-mode="auto"]:not([hidden])').count())
    page.screenshot(path=str(SHOTS / "desktop-auto-translate.png"))
    page.locator("#auto-translate-toggle").click()

    # briefing
    page.goto(BASE + "/briefing.html", wait_until="domcontentloaded")
    page.wait_for_selector(".brief-section", timeout=15000)
    page.wait_for_timeout(500)
    secs = page.locator(".brief-section").count()
    check("briefing has 4 sections", secs == 4, secs)
    names = page.locator(".brief-sec-head h2").all_inner_texts()
    check("briefing section titles", all(n in names for n in ["出版业", "新书与书评", "剧集与改编", "桌面出版与印艺"]), names)
    items = page.locator(".brief-item").count()
    check("briefing has items", items >= 10, items)
    overflow = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
    check("briefing no horizontal overflow", overflow <= 1, overflow)
    page.screenshot(path=str(SHOTS / "desktop-briefing.png"), full_page=True)
    page.pdf(path=str(SHOTS / "briefing-sample.pdf"), format="A4", print_background=True)
    check("briefing PDF generated", (SHOTS / "briefing-sample.pdf").stat().st_size > 10000, (SHOTS / "briefing-sample.pdf").stat().st_size)

    # sources
    page.goto(BASE + "/sources.html", wait_until="domcontentloaded")
    page.wait_for_selector("#src-tbody tr", timeout=15000)
    page.wait_for_timeout(500)
    rows = page.locator("#src-tbody tr").count()
    check("sources table rows", rows >= 80, rows)
    overflow = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
    check("sources no horizontal overflow", overflow <= 1, overflow)
    page.screenshot(path=str(SHOTS / "desktop-sources.png"))

    # mobile
    mctx = browser.new_context(viewport={"width": 390, "height": 844}, locale="zh-CN", is_mobile=True, has_touch=True)
    mp = mctx.new_page(); attach(mp)
    mp.goto(BASE + "/", wait_until="domcontentloaded")
    mp.wait_for_selector(".chain-card", timeout=20000)
    mp.wait_for_timeout(700)
    overflow = mp.evaluate("document.documentElement.scrollWidth - window.innerWidth")
    check("mobile no horizontal overflow", overflow <= 1, overflow)
    mp.screenshot(path=str(SHOTS / "mobile-main.png"))
    mp.locator("#rail-toggle").click()
    mp.wait_for_timeout(350)
    rail_box = mp.locator("#rail").bounding_box()
    check("mobile filter drawer opens", rail_box is not None and rail_box["x"] >= -2, rail_box)
    mp.screenshot(path=str(SHOTS / "mobile-rail.png"))
    mp.locator("#rail-close").click()
    mp.wait_for_timeout(300)
    mp.goto(BASE + "/briefing.html", wait_until="domcontentloaded")
    mp.wait_for_selector(".brief-section", timeout=15000)
    mp.wait_for_timeout(400)
    overflow = mp.evaluate("document.documentElement.scrollWidth - window.innerWidth")
    check("mobile briefing no horizontal overflow", overflow <= 1, overflow)
    mp.screenshot(path=str(SHOTS / "mobile-briefing.png"))
    mp.goto(BASE + "/sources.html", wait_until="domcontentloaded")
    mp.wait_for_selector("#src-tbody tr", timeout=15000)
    mp.wait_for_timeout(400)
    overflow = mp.evaluate("document.documentElement.scrollWidth - window.innerWidth")
    check("mobile sources no horizontal overflow", overflow <= 1, overflow)
    mp.screenshot(path=str(SHOTS / "mobile-sources.png"))

    browser.close()

report["console_errors"] = list(dict.fromkeys(report["console_errors"]))
report["page_errors"] = list(dict.fromkeys(report["page_errors"]))
report["failed_requests"] = [r for r in report["failed_requests"] if "/translate" not in r["url"]]
report["passed"] = sum(1 for c in report["checks"] if c["ok"])
report["failed"] = sum(1 for c in report["checks"] if not c["ok"])
(ROOT / "docs" / "ui-check.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
print("SUMMARY passed=%d failed=%d console_errors=%d page_errors=%d failed_requests=%d" % (
    report["passed"], report["failed"], len(report["console_errors"]), len(report["page_errors"]), len(report["failed_requests"])))
for e in report["console_errors"][:8]: print("CONSOLE:", e[:220])
for e in report["page_errors"][:8]: print("PAGEERR:", e[:220])
for r in report["failed_requests"][:8]: print("REQFAIL:", r)
