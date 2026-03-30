#!/usr/bin/env python3
"""
Standalone Playwright article fetcher.
No Django imports — runs as a subprocess for process isolation.

Usage: python fetch_article.py <url> <output_json_path>

Writes JSON to output_json_path:
{
    "success": true/false,
    "text": "extracted article text...",
    "title": "page title",
    "final_url": "https://actual-article-url.com/...",
    "method": "direct",
    "error": ""
}
"""
import sys
import json


def clean_text(raw):
    """Remove excessive whitespace, short nav-debris lines."""
    lines = raw.split('\n')
    cleaned = []
    for line in lines:
        line = line.strip()
        if not line:
            if cleaned and cleaned[-1] != '':
                cleaned.append('')
            continue
        # Skip very short lines likely nav/button text,
        # but keep short lines that end with punctuation (real sentences)
        if len(line) < 30 and not line.endswith(('.', '!', '?', ':', '"', '\u201d', '\u2019')):
            continue
        cleaned.append(line)
    # Strip leading/trailing blank lines
    text = '\n'.join(cleaned).strip()
    # Collapse runs of 3+ blank lines into 2
    while '\n\n\n' in text:
        text = text.replace('\n\n\n', '\n\n')
    return text


def extract_article_text(page):
    """
    Extract main article content from a rendered page.
    Strategy order:
    1. <article> tag
    2. Common article body CSS selectors
    3. All <p> tags with substantial text
    4. Body text minus navigation chrome
    """
    # Strategy 1: <article> element
    article_el = page.query_selector('article')
    if article_el:
        text = article_el.inner_text()
        if len(text.strip()) > 200:
            return clean_text(text)

    # Strategy 2: common CSS selectors for article bodies
    selectors = [
        '[class*="article-body"]',
        '[class*="article__body"]',
        '[class*="story-body"]',
        '[class*="entry-content"]',
        '[class*="post-content"]',
        '[itemprop="articleBody"]',
        '.article-content',
        '.story-content',
        '#article-body',
        'main [role="main"]',
        'main',
    ]
    for sel in selectors:
        try:
            el = page.query_selector(sel)
            if el:
                text = el.inner_text()
                if len(text.strip()) > 200:
                    return clean_text(text)
        except Exception:
            continue

    # Strategy 3: collect all <p> tags with substantial text
    try:
        paragraphs = page.query_selector_all('p')
        texts = []
        for p in paragraphs:
            t = p.inner_text().strip()
            if len(t) > 40:
                texts.append(t)
        if len(texts) >= 3:
            return '\n\n'.join(texts)
    except Exception:
        pass

    # Strategy 4: body text minus nav chrome
    try:
        for tag in ['nav', 'header', 'footer', 'aside', '.sidebar', '.menu', '.navigation']:
            for el in page.query_selector_all(tag):
                try:
                    el.evaluate('el => el.remove()')
                except Exception:
                    pass
        body = page.query_selector('body')
        if body:
            return clean_text(body.inner_text())
    except Exception:
        pass

    return ''


def dismiss_popups(page):
    """Best-effort dismissal of cookie banners, overlays, etc."""
    dismiss_selectors = [
        '[class*="cookie"] button[class*="accept"]',
        '[class*="cookie"] button[class*="agree"]',
        '[class*="consent"] button[class*="accept"]',
        '[id*="cookie"] button',
        'button[class*="close-button"]',
        '[class*="modal"] button[class*="close"]',
        '[aria-label="Close"]',
        '[class*="paywall"] button[class*="close"]',
        '[class*="banner"] button[class*="dismiss"]',
        '[class*="gdpr"] button',
    ]
    for sel in dismiss_selectors:
        try:
            btn = page.query_selector(sel)
            if btn and btn.is_visible():
                btn.click()
                page.wait_for_timeout(500)
        except Exception:
            pass


def make_stealth_browser_and_page(playwright_instance):
    """
    Create a stealth-configured browser, context, and page.
    Applies playwright-stealth evasions to defeat bot detection:
    - Masks navigator.webdriver
    - Fakes chrome.runtime, chrome.app, chrome.csi
    - Spoofs WebGL vendor/renderer, plugins, permissions
    - Fixes iframe contentWindow leak
    - Sets realistic sec-ch-ua headers
    Returns (browser, context, page).
    """
    from playwright_stealth import Stealth

    browser = playwright_instance.chromium.launch(
        headless=True,
        args=[
            '--no-sandbox',
            '--disable-dev-shm-usage',
            '--disable-gpu',
            '--disable-extensions',
            '--disable-background-networking',
            '--disable-default-apps',
            '--disable-blink-features=AutomationControlled',
        ]
    )

    stealth = Stealth(
        navigator_webdriver=True,
        chrome_app=True,
        chrome_csi=True,
        chrome_load_times=True,
        chrome_runtime=True,
        iframe_content_window=True,
        media_codecs=True,
        navigator_hardware_concurrency=True,
        navigator_languages=True,
        navigator_permissions=True,
        navigator_platform=True,
        navigator_plugins=True,
        navigator_user_agent=True,
        navigator_vendor=True,
        webgl_vendor=True,
        error_prototype=True,
        sec_ch_ua=True,
    )

    context = browser.new_context(
        user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
        viewport={'width': 1280, 'height': 900},
        locale='en-US',
        timezone_id='America/New_York',
    )

    stealth.apply_stealth_sync(context)
    page = context.new_page()

    return browser, context, page


CAPTCHA_INDICATORS = [
    'complete the captcha',
    'press & hold',
    'press and hold',
    'verify you are a human',
    'verify you are human',
    'security check',
    'checking your browser',
    'please verify',
    'are you a robot',
    'not a robot',
    'just a moment',
    'access denied',
    'blocked your ip',
    'human verification',
    'challenge-platform',
]


def is_captcha_page(title, text):
    """Detect if the rendered page is a CAPTCHA/bot challenge."""
    combined = ((title or '') + ' ' + (text or '')[:500]).lower()
    return any(ind in combined for ind in CAPTCHA_INDICATORS)


def wait_for_challenge(page, max_wait=20, poll_interval=2):
    """
    Wait for Cloudflare/bot challenge to auto-resolve.
    Polls page content every poll_interval seconds, up to max_wait seconds.
    Returns True if challenge resolved, False if still stuck.
    """
    import time
    waited = 0
    while waited < max_wait:
        title = page.title() or ''
        # Check if page has navigated past the challenge
        try:
            body_text = page.query_selector('body').inner_text()[:500]
        except Exception:
            body_text = ''
        if not is_captcha_page(title, body_text):
            return True
        page.wait_for_timeout(poll_interval * 1000)
        waited += poll_interval
    return False


def fetch_direct(url):
    """Fetch article directly with stealth Playwright headless Chromium."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser, context, page = make_stealth_browser_and_page(p)

        try:
            # Navigate — follows HTTP and JS redirects (handles Google News wrappers)
            page.goto(url, wait_until='domcontentloaded', timeout=60000)

            # Wait for JS-rendered content to settle
            page.wait_for_timeout(3000)

            # Check if we hit a Cloudflare/bot challenge — wait for it to resolve
            title = page.title() or ''
            try:
                early_text = page.query_selector('body').inner_text()[:500]
            except Exception:
                early_text = ''
            if is_captcha_page(title, early_text):
                resolved = wait_for_challenge(page, max_wait=20, poll_interval=2)
                if not resolved:
                    final_url = page.url
                    return {
                        'success': False,
                        'captcha': True,
                        'text': '',
                        'title': page.title(),
                        'final_url': final_url,
                        'method': 'direct',
                        'error': 'captcha',
                    }
                # Challenge resolved — wait a bit more for content to render
                page.wait_for_timeout(2000)

            # Try to dismiss cookie/paywall popups
            dismiss_popups(page)

            # Brief wait after dismissals
            page.wait_for_timeout(1000)

            title = page.title()
            final_url = page.url
            text = extract_article_text(page)

            # Final CAPTCHA check
            if is_captcha_page(title, text):
                return {
                    'success': False,
                    'captcha': True,
                    'text': '',
                    'title': title,
                    'final_url': final_url,
                    'method': 'direct',
                    'error': 'captcha',
                }

            return {
                'success': bool(text and len(text.strip()) > 100),
                'text': text,
                'title': title,
                'final_url': final_url,
                'method': 'direct',
                'error': '' if text else 'No article text extracted',
            }
        except Exception as e:
            final = ''
            try:
                final = page.url
            except Exception:
                pass
            return {
                'success': False,
                'text': '',
                'title': '',
                'final_url': final,
                'method': 'direct',
                'error': str(e)[:300],
            }
        finally:
            context.close()
            browser.close()


def fetch_via_archive(url, archive_base):
    """
    Fetch article through an archive service (archive.org or archive.ph).
    Same stealth Playwright approach but navigates to archive_base + url.
    """
    from playwright.sync_api import sync_playwright

    archive_url = archive_base + url
    method = 'archive_org' if 'archive.org' in archive_base else 'archive_ph'

    with sync_playwright() as p:
        browser, context, page = make_stealth_browser_and_page(p)

        try:
            page.goto(archive_url, wait_until='domcontentloaded', timeout=90000)
            page.wait_for_timeout(5000)

            # Remove archive.org UI chrome (Wayback Machine banner)
            if 'archive.org' in archive_base:
                for sel in ['#wm-ib-open', '#wm-ib', '#donato', '.donate', '#wm-expand']:
                    try:
                        el = page.query_selector(sel)
                        if el:
                            el.evaluate('el => el.remove()')
                    except Exception:
                        pass

            dismiss_popups(page)
            page.wait_for_timeout(1000)

            title = page.title()
            text = extract_article_text(page)

            return {
                'success': bool(text and len(text.strip()) > 100),
                'text': text,
                'title': title,
                'final_url': page.url,
                'method': method,
                'error': '' if text else 'No text extracted from archive',
            }
        except Exception as e:
            final = ''
            try:
                final = page.url
            except Exception:
                pass
            return {
                'success': False,
                'text': '',
                'title': '',
                'final_url': final,
                'method': method,
                'error': str(e)[:300],
            }
        finally:
            context.close()
            browser.close()


# Minimum chars to consider a direct fetch "good enough" (below = likely paywall)
PAYWALL_THRESHOLD = 200

# Titles/text that indicate we fetched the archive service UI, not an actual article
ARCHIVE_UI_INDICATORS = [
    'wayback machine',
    'just a moment',
    'security check',
    'complete the captcha',
    'please verify you are a human',
    'archive.ph',
    'archive.org',
    'page not found',
    'page cannot be crawled',
    'hreftnotfound',
    'this url has not been archived',
    'no cached version',
]


def is_valid_archive_result(result):
    """Reject results that are just the archive service's own UI, not the actual article."""
    if not result.get('success'):
        return False
    title_lower = result.get('title', '').lower()
    text_lower = result.get('text', '')[:500].lower()
    for indicator in ARCHIVE_UI_INDICATORS:
        if indicator in title_lower or indicator in text_lower:
            return False
    return len(result.get('text', '').strip()) > PAYWALL_THRESHOLD


def main():
    if len(sys.argv) != 3:
        print("Usage: python fetch_article.py <url> <output_json_path>", file=sys.stderr)
        sys.exit(1)

    url = sys.argv[1]
    output_path = sys.argv[2]

    # Attempt 1: direct fetch
    result = fetch_direct(url)
    direct_len = len(result.get('text', '').strip())

    # If direct failed or got very little text (paywall), try archive.org
    if not result['success'] or direct_len < PAYWALL_THRESHOLD:
        archive_result = fetch_via_archive(url, 'https://web.archive.org/web/')
        if is_valid_archive_result(archive_result) and len(archive_result['text'].strip()) > direct_len:
            result = archive_result

    # If still not enough, try archive.ph
    if not result['success'] or len(result.get('text', '').strip()) < PAYWALL_THRESHOLD:
        archive_result = fetch_via_archive(url, 'https://archive.ph/newest/')
        if is_valid_archive_result(archive_result) and len(archive_result['text'].strip()) > len(result.get('text', '').strip()):
            result = archive_result

    with open(output_path, 'w') as f:
        json.dump(result, f)


if __name__ == '__main__':
    main()
