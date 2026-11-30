"""Synthetic browser regression: python tests/riferto-units-browser.py /path/to/unpatched-checkout.
Requires Python Playwright and Chromium; optional CHROMIUM_EXECUTABLE_PATH selects Chromium.
Uses a disposable context and localhost only. No real report, network account or vault is used.
"""

from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import os
import sys
from threading import Thread
from urllib.parse import urlparse

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
if len(sys.argv) != 2:
    raise SystemExit(__doc__)
baseline = Path(sys.argv[1]).resolve()
if not (baseline / 'riferto' / 'index.html').exists():
    raise SystemExit('Unpatched checkout does not contain riferto/index.html')
active = {'root': baseline, 'missing': None}


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(active['root']), **kwargs)

    def do_GET(self):
        if urlparse(self.path).path == active['missing']:
            self.send_error(503, 'Synthetic failed precache')
            return
        super().do_GET()

    def log_message(self, *args):
        pass


PIN = '385721'  # Deliberately synthetic; never used outside this test.


def unlock(page, *, onboarding=False):
    if onboarding:
        page.locator('#backupSetupPassword').fill('synthetic-backup-test-password')
        page.locator('#backupSetupConfirm').fill('synthetic-backup-test-password')
        page.locator('#backupSetupHint').fill('Temporary test')
        page.locator('#backupSetupContinue').click()
        page.locator('#pinInput').fill(PIN)
        page.locator('#pinConfirmInput').fill(PIN)
        page.locator('#unlockBtn').click()
    else:
        expect(page.locator('#pinConfirmField')).to_be_hidden()
        page.locator('#pinInput').fill(PIN)
        # Existing-vault PIN entry auto-submits after the sixth digit.
    expect(page.locator('#lockScreen')).to_be_hidden()
    expect(page.locator('#appShell')).to_be_visible()


def add_report(page, date, value, unit, lo, hi, count):
    page.locator('[data-app-section="reports"]').click()
    page.locator('#newReportBtn').click()
    # The report editor captures its pristine state after a 220 ms setup timer.
    page.wait_for_timeout(270)
    page.locator('#reportDate').fill(date)
    page.locator('#laboratory').fill('Synthetic fixture')
    page.locator('.test-search').fill('2345-7 — Glucosio')
    page.locator('.test-value').fill(value)
    page.locator('.test-unit').fill(unit)
    page.locator('.test-range-min').fill(lo)
    page.locator('.test-range-max').fill(hi)
    page.locator('#reportForm button[type="submit"]').click()
    expect(page.locator('#reportDialog')).to_be_hidden()
    expect(page.locator('#reportsList .report-card')).to_have_count(count)


def chart(page):
    page.locator('[data-app-section="trend"]').click()
    page.locator('#trendPeriod').select_option('all')
    page.locator('[data-view="chart"]').click()


def encrypted_report_snapshot(page):
    return page.evaluate("""() => new Promise((resolve, reject) => {
      const open = indexedDB.open('riferto-db');
      open.onerror = () => reject(open.error);
      open.onsuccess = () => {
        const db = open.result;
        const read = db.transaction('vault', 'readonly').objectStore('vault').getAll();
        read.onerror = () => {db.close(); reject(read.error)};
        read.onsuccess = () => {
          resolve(read.result.filter(row => row.kind === 'report'));
          db.close();
        };
      };
    })""")


def show_legacy_card(page):
    page.evaluate("""() => {
      const card = document.createElement('article');
      card.className = 'report-card';
      card.innerHTML = '<div class="report-top"><h3>6 marzo 2026</h3><div class="report-meta">Synthetic DOM legacy</div></div><div class="measurement-item"><span class="measurement-name">Glucosio</span><span class="measurement-code">LOINC 2345-7 · 4–6</span><span class="measurement-value">8 mmol/L</span></div>';
      document.querySelector('#reportsList').appendChild(card);
    }""")
    # This markup intentionally has neither source nor stored derived attributes.
    unit = page.locator('.measurement-item').filter(has_text='8 mmol/L')
    expect(unit).to_have_attribute('data-canonical-unit', 'mmol/L')
    expect(unit).to_have_attribute('data-canonical-value', '8')


def check_offline_assets(browser, base):
    context = browser.new_context()
    context.route('**/*', lambda route: route.continue_() if urlparse(route.request.url).netloc == urlparse(base).netloc else route.abort())
    context.add_init_script("Object.defineProperty(navigator,'standalone',{get:()=>true})")
    page = context.new_page()
    page.goto(base+'/riferto/')
    page.wait_for_function("() => navigator.serviceWorker.controller !== null")
    assert page.evaluate("async () => Boolean(await caches.match('./measurement-units.js'))")
    assert page.evaluate("async () => Boolean(await caches.match('./index.html'))")
    context.set_offline(True)
    page.reload()
    expect(page.locator('#backupSetupPassword')).to_be_visible()
    expect(page.locator('#trendPeriod')).to_be_attached()
    context.close()

def upgrade_context(browser, base):
    active.update(root=baseline, missing=None)
    context = browser.new_context()
    context.route('**/*', lambda route: route.continue_() if urlparse(route.request.url).netloc == urlparse(base).netloc else route.abort())
    context.add_init_script("Object.defineProperty(navigator,'standalone',{get:()=>true})")
    page = context.new_page()
    page.set_default_timeout(12000)
    page.goto(base+'/riferto/')
    page.wait_for_function("() => navigator.serviceWorker.controller !== null")
    # The old worker only fills the navigation cache after a controlled visit.
    page.reload()
    page.evaluate("""async () => {
        for (let i=0; i<80; i++) {
            if (await (await caches.open('riferto-v0.13.15')).match('./index.html')) return;
            await new Promise(resolve => setTimeout(resolve, 50));
        }
        throw new Error('The baseline worker did not cache its shell');
    }""")
    return context, page


def check_upgrade(browser, base):
    context, page = upgrade_context(browser, base)
    unlock(page, onboarding=True)
    add_report(page, '2026-03-04', '12', 'mg/dL', '10', '14', 1)
    add_report(page, '2026-03-05', '7', 'mmol/L', '4', '6', 2)
    before = encrypted_report_snapshot(page)
    page.evaluate("(url) => localStorage.setItem('riferto-update-source-url', url)", base+'/riferto/')
    page.locator('[data-app-section="settings"]').click()
    active['root'] = ROOT
    page.locator('details:has(#forceUpdateBtn) > summary').click()
    page.locator('#forceUpdateBtn').click()
    page.wait_for_url('**/riferto/?release=0.13.16&*')
    page.wait_for_function("() => navigator.serviceWorker.controller?.scriptURL.includes('0.13.16')")
    snapshot = page.evaluate("""async () => {
        const cache = await caches.open('riferto.pwa-v0.13.16');
        const shell = await cache.match('./index.html');
        return {url: location.href, keys: (await cache.keys()).map(r=>r.url),
                asset: shell && (await shell.text()).match(/bootstrap[.]js[?]v=[0-9.]+/)?.[0]};
    }""")
    assert snapshot['asset'] == 'bootstrap.js?v=0.13.16', snapshot
    context.set_offline(True)
    offline = context.new_page()
    offline.goto(base+'/riferto/?offline-first=1')
    expect(offline.locator('#lockScreen .version-badge')).to_have_text('v0.13.16')
    expect(offline.locator('#unlockBtn')).to_have_text('Sblocca archivio')
    unlock(offline)
    chart(offline)
    expect(offline.locator('#trendOutput .trend-series')).to_have_count(2)
    assert encrypted_report_snapshot(offline) == before
    context.close()


def check_failed_background_install(browser, base):
    context, page = upgrade_context(browser, base)
    unlock(page, onboarding=True)
    active.update(root=ROOT, missing='/riferto/measurement-units.js')
    state = page.evaluate("""async () => {
        const reg = await navigator.serviceWorker.getRegistration();
        await reg.update();
        const worker = reg.installing;
        if (!worker) throw Error('Expected a candidate worker');
        return await new Promise(resolve => {
            const done = () => {
                if (['redundant', 'activated'].includes(worker.state)) resolve(worker.state);
            };
            worker.addEventListener('statechange', done);
            done();
        });
    }""")
    assert state == 'redundant'
    context.set_offline(True)
    page.reload()
    expect(page.locator('#lockScreen .version-badge')).to_have_text('v0.13.15')
    expect(page.locator('#unlockBtn')).to_have_text('Sblocca archivio')
    unlock(page)
    context.close()
    active.update(root=ROOT, missing=None)


def main():
    with ThreadingHTTPServer(('127.0.0.1', 0), Handler) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        base = f'http://127.0.0.1:{server.server_port}'
        with sync_playwright() as p:
            options = {'executable_path': os.environ['CHROMIUM_EXECUTABLE_PATH']} if os.environ.get('CHROMIUM_EXECUTABLE_PATH') else {}
            browser = p.chromium.launch(args=['--no-sandbox'], **options)
            context = browser.new_context(service_workers='block')
            context.route('**/*', lambda route: route.continue_() if urlparse(route.request.url).netloc == urlparse(base).netloc else route.abort())
            # Exercise the app's standalone bootstrap in a new test context without OS installation.
            context.add_init_script("Object.defineProperty(navigator,'standalone',{get:()=>true})")
            page = context.new_page()
            page.set_default_timeout(7000)
            page.goto(base+'/riferto/')
            unlock(page, onboarding=True)
            add_report(page, '2026-03-04', '12', 'mg/dL', '10', '14', 1)
            add_report(page, '2026-03-05', '7', 'mmol/L', '4', '6', 2)
            chart(page)
            expect(page.locator('#trendOutput .trend-unit')).to_contain_text('mg/dL')
            expect(page.locator('#trendOutput .trend-point')).to_have_count(2)
            assert '7' in page.locator('#trendOutput .trend-value-label').all_text_contents()
            before = encrypted_report_snapshot(page)
            assert len(before) == 2

            active['root'] = ROOT
            page.reload()
            unlock(page)
            expect(page.locator('#reportsList .report-card')).to_have_count(2)
            chart(page)
            mg = page.locator('#trendOutput .trend-series').filter(has=page.get_by_text('mg/dL', exact=True))
            mmol = page.locator('#trendOutput .trend-series').filter(has=page.get_by_text('mmol/L', exact=True))
            expect(mg.locator('.trend-value-label')).to_have_text('12')
            expect(mmol.locator('.trend-value-label')).to_have_text('7')
            assert encrypted_report_snapshot(page) == before, 'Opening the patched app rewrote report ciphertext'
            show_legacy_card(page)
            expect(mmol.locator('.trend-point')).to_have_count(2)
            page.locator('[data-view="detail"]').click()
            row = page.locator('#trendOutput tbody tr').filter(has_text='05/03/2026')
            expect(row.locator('td').nth(2)).to_contain_text('7 mmol/L')
            expect(row.locator('td').nth(4)).to_have_text('4–6 mmol/L')

            add_report(page, '2026-03-05', '130', 'mg/L', '100', '140', 3)
            page.locator('[data-app-section="trend"]').click()
            page.locator('[data-view="matrix"]').click()
            expect(page.locator('#trendOutput tbody tr')).to_have_count(2)
            expect(page.locator('#trendOutput tbody tr').filter(has_text='mg/dL')).to_contain_text('13 mg/dL')
            expect(page.locator('#trendOutput tbody tr').filter(has_text='mmol/L')).to_contain_text('7 mmol/L')
            saved_after = encrypted_report_snapshot(page)
            assert len(saved_after) == 3 and all(row in saved_after for row in before)
            context.close()
            check_offline_assets(browser, base)
            check_upgrade(browser, base)
            check_failed_background_install(browser, base)
            browser.close()
        server.shutdown()
    print('Browser regression passed: old-vault read, legacy DOM, new save, chart, detail, matrix, in-app upgrade, offline startup and failed background install.')


if __name__ == '__main__':
    main()
