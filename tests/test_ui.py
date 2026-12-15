import json
import os
from pathlib import Path
import sys

import pytest
from playwright.sync_api import sync_playwright

pytestmark = pytest.mark.ui
ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def browser():
    channel = os.getenv("BROWSER_CHANNEL", "msedge" if sys.platform=="win32" else "")
    with sync_playwright() as p:
        b = p.chromium.launch(channel=channel or None)
        yield b
        b.close()


@pytest.fixture
def page(browser):
    p = browser.new_page(viewport={"width":1440,"height":940})
    errors = []
    p.on("pageerror", lambda error: errors.append(str(error)))
    p.goto((ROOT/"report/index.html").as_uri())
    try:
        yield p
        assert not errors
    finally:
        p.close()


def test_evidence(page):
    assert "9901 分" in page.locator("#right").inner_text()
    assert "9900 分" in page.locator(".diff").inner_text()
    if os.getenv("SAVE_PREVIEW")=="1":
        page.screenshot(path=str(ROOT/"docs/overview.png"),full_page=True)
    page.locator('[data-fault="replay"]').click()
    page.locator("#switch").select_option("ST07")
    assert "两个会话" in page.locator("#right").inner_text()


def test_search(page):
    page.get_by_text("业务回归",exact=True).click()
    page.locator("#search").fill("NL01")
    assert page.locator("#cases button").count() == 1
    assert "反问" in page.locator("#right").inner_text()
    page.locator("#search").fill("ZZZ")
    assert "没有符合" in page.locator("#right").inner_text()


def test_probe_filter(page):
    page.get_by_text("意图评测",exact=True).click()
    assert page.locator("tbody tr").count()==24
    page.get_by_text("只看误判").click()
    assert page.locator("tbody tr").count()==page.locator("tbody .bad").count()
    page.get_by_text("查看全部").click()
    assert page.locator("tbody tr").count()==24


def test_export(page):
    with page.expect_download() as pending:
        page.locator("#download").click()
    assert json.loads(pending.value.path().read_text(encoding="utf8")) == json.loads(
        (ROOT/"report/results.json").read_text(encoding="utf8"))


def test_mobile(page):
    page.set_viewport_size({"width":375,"height":820})
    for label in ("故障注入","业务回归","意图评测"):
        page.get_by_text(label,exact=True).click()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
