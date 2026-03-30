"""
Article fetcher service for Django.
Manages the Playwright subprocess lifecycle and database integration.
Also handles YouTube video transcription via yt-dlp + Whisper.

Architecture:
- get_or_start_fetch(url) checks cache, then spawns a daemon thread
- The thread runs subprocess.run() on fetch_article.py (process isolation)
- get_or_start_transcription(url) does the same for YouTube videos
- Results are stored in ArticleFetch model rows
- Views poll the DB row for status
"""
import json
import logging
import os
import subprocess
import sys
import tempfile
import threading

from django.conf import settings
from .models import ArticleFetch

logger = logging.getLogger('officials')

# Path to the standalone fetcher script
FETCHER_SCRIPT = os.path.join(os.path.dirname(__file__), 'fetch_article.py')

# Python executable — use sys.executable (works on both local and Railway)
# Falls back to Indiana env for legacy local setups
PYTHON_EXE = sys.executable
_indiana_python = os.path.join(os.path.dirname(settings.BASE_DIR), 'Indiana', 'env', 'bin', 'python')
if os.path.exists(_indiana_python):
    PYTHON_EXE = _indiana_python

# Max concurrent fetches (each Chromium ~200-400MB)
MAX_CONCURRENT_FETCHES = 3

# Subprocess timeout in seconds (5 min — allows direct + archive.org + archive.ph waterfall)
FETCH_TIMEOUT = 300

# Whisper transcription timeout (10 min — long videos take time on CPU)
TRANSCRIBE_TIMEOUT = 600

# Whisper model size (tiny=39M, base=74M, small=244M — tradeoff speed vs accuracy)
WHISPER_MODEL = 'base'


def get_cached_fetch(url):
    """
    Check for a recent successful fetch of this URL.
    Cache valid for 24 hours. Returns ArticleFetch or None.
    """
    from django.utils import timezone
    from datetime import timedelta
    cutoff = timezone.now() - timedelta(hours=24)
    return ArticleFetch.objects.filter(
        url=url,
        status='done',
        created_at__gte=cutoff,
    ).first()


def get_or_start_fetch(url):
    """
    Returns (ArticleFetch, started: bool).
    Checks cache first, then in-progress fetches, then starts new one.
    """
    # Check cache
    cached = get_cached_fetch(url)
    if cached:
        logger.debug(f'Article fetch cache hit: {url[:80]}')
        return cached, False

    # Check if there's already an in-progress fetch for this URL
    in_progress = ArticleFetch.objects.filter(
        url=url,
        status__in=['pending', 'fetching'],
    ).first()
    if in_progress:
        logger.debug(f'Article fetch already in progress: {url[:80]}')
        return in_progress, False

    # Check concurrent limit
    active_count = ArticleFetch.objects.filter(
        status__in=['pending', 'fetching'],
    ).count()
    if active_count >= MAX_CONCURRENT_FETCHES:
        logger.warning(f'Article fetch rejected — {active_count} concurrent fetches: {url[:80]}')
        fetch = ArticleFetch.objects.create(
            url=url,
            status='failed',
            error_message='Server busy — too many concurrent fetches. Try again in a moment.',
        )
        return fetch, False

    # Create new fetch job
    fetch = ArticleFetch.objects.create(url=url, status='pending')
    logger.debug(f'Article fetch started: pk={fetch.pk} url={url[:80]}')

    # Spawn daemon thread (won't block Django shutdown)
    thread = threading.Thread(
        target=_run_fetch,
        args=(fetch.pk, url),
        daemon=True,
    )
    thread.start()

    return fetch, True


def _is_safe_url(url):
    """Block internal/private URLs to prevent SSRF."""
    import urllib.parse
    try:
        parsed = urllib.parse.urlparse(url)
        if parsed.scheme not in ('http', 'https'):
            return False
        hostname = parsed.hostname or ''
        if hostname in ('localhost', '127.0.0.1', '0.0.0.0', '::1'):
            return False
        if hostname.startswith(('10.', '192.168.', '172.')):
            return False
        return True
    except Exception:
        return False


def _fetch_with_requests(url):
    """
    Lightweight article fetch using requests + BeautifulSoup.
    No browser needed — works on Railway and any server.
    Returns dict with success, text, title, final_url, method, error.
    """
    if not _is_safe_url(url):
        return {'success': False, 'text': '', 'title': '', 'final_url': url, 'method': 'requests', 'error': 'URL blocked (internal/private)'}

    import requests as _req
    from bs4 import BeautifulSoup
    import re as _re

    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.5',
        'Accept-Encoding': 'gzip, deflate',
        'Sec-Fetch-Dest': 'document',
        'Sec-Fetch-Mode': 'navigate',
        'Sec-Fetch-Site': 'none',
        'Sec-Fetch-User': '?1',
        'Upgrade-Insecure-Requests': '1',
        'Connection': 'keep-alive',
    }
    try:
        resp = _req.get(url, headers=headers, timeout=15, allow_redirects=True)
        resp.raise_for_status()
    except Exception as e:
        return {'success': False, 'text': '', 'title': '', 'final_url': url, 'method': 'requests', 'error': str(e)[:300]}

    soup = BeautifulSoup(resp.text, 'html.parser')

    # Remove nav chrome, social widgets, subscription prompts, comments
    for tag in soup.find_all(['nav', 'header', 'footer', 'aside', 'script', 'style', 'noscript', 'svg']):
        tag.decompose()
    chrome_selectors = [
        '.sidebar', '.menu', '.navigation', '.ad', '.advertisement',
        '.social-share', '.comments', '.comment-section',
        '.subscribe-widget', '.subscription-widget', '.paywall',
        '.share-buttons', '.social-buttons', '.related-posts',
        '.newsletter-signup', '.cta-box', '.promo',
        '.post-meta', '.byline-wrapper',
    ]
    for sel in chrome_selectors:
        for el in soup.select(sel):
            # Don't remove elements that contain substantial article content
            if len(el.get_text()) < 500:
                el.decompose()

    title = ''
    title_tag = soup.find('title')
    if title_tag:
        title = title_tag.get_text(strip=True)

    def _clean_article_text(raw):
        """Remove short junk lines (button text, counts, nav debris)."""
        lines = raw.split('\n')
        cleaned = []
        for line in lines:
            line = line.strip()
            if not line:
                if cleaned and cleaned[-1] != '':
                    cleaned.append('')
                continue
            # Skip very short lines that are likely UI elements
            if len(line) < 25 and not line.endswith(('.', '!', '?', ':', '"', '\u201d', '\u2019')):
                # Skip lines that are just numbers, "Share", "Paid", button text, etc.
                if _re.match(r'^[\d,.\s]+$', line) or line.lower() in (
                    'share', 'paid', 'free', 'like', 'comment', 'restack',
                    'subscribe', 'sign in', 'sign up', 'follow', 'bookmark',
                    'copy link', 'first draft', 'top', 'more', 'menu',
                    'facebook', 'twitter', 'whatsapp', 'sms', 'email',
                    'print', 'save', 'copy article link', 'featured',
                    'linkedin', 'reddit', 'pinterest', 'telegram',
                    'close', 'next', 'previous', 'trending',
                ):
                    continue
            cleaned.append(line)
        text = '\n'.join(cleaned).strip()
        while '\n\n\n' in text:
            text = text.replace('\n\n\n', '\n\n')
        return text

    # Strategy 0: Substack/newsletter-specific selectors (before generic <article>)
    for sel in ['.available-content', '.body.markup', '.post-content .body',
                '.entry-content .body', '[class*="post-content-body"]']:
        el = soup.select_one(sel)
        if el:
            text = _clean_article_text(el.get_text('\n', strip=True))
            if len(text) > 200:
                return {'success': True, 'text': text, 'title': title, 'final_url': str(resp.url), 'method': 'requests', 'error': ''}

    # Strategy 1: <article> tag (with cleaning)
    article = soup.find('article')
    if article:
        text = _clean_article_text(article.get_text('\n', strip=True))
        if len(text) > 200:
            return {'success': True, 'text': text, 'title': title, 'final_url': str(resp.url), 'method': 'requests', 'error': ''}

    # Strategy 2: common article body selectors
    for sel in ['[class*="article-body"]', '[class*="article__body"]', '[class*="story-body"]',
                '[class*="entry-content"]', '[class*="post-content"]', '[itemprop="articleBody"]',
                '.article-content', '.story-content', '#article-body', 'main']:
        el = soup.select_one(sel)
        if el:
            text = _clean_article_text(el.get_text('\n', strip=True))
            if len(text) > 200:
                return {'success': True, 'text': text, 'title': title, 'final_url': str(resp.url), 'method': 'requests', 'error': ''}

    # Strategy 3: all <p> tags with substantial text
    paragraphs = [p.get_text(strip=True) for p in soup.find_all('p') if len(p.get_text(strip=True)) > 40]
    if len(paragraphs) >= 3:
        text = '\n\n'.join(paragraphs)
        return {'success': True, 'text': text, 'title': title, 'final_url': str(resp.url), 'method': 'requests', 'error': ''}

    # Strategy 4: body text
    body = soup.find('body')
    if body:
        text = _clean_article_text(body.get_text('\n', strip=True))
        if len(text) > 200:
            return {'success': True, 'text': text, 'title': title, 'final_url': str(resp.url), 'method': 'requests', 'error': ''}

    return {'success': False, 'text': '', 'title': title, 'final_url': str(resp.url), 'method': 'requests', 'error': 'No article text extracted'}


def _decode_google_news_url(url):
    """
    Decode a Google News redirect URL to the real article URL.
    Google News RSS links are JS-redirect wrappers — this unwraps them
    so we can fetch the actual article with plain requests.

    Uses BeautifulSoup (already installed) instead of selectolax to avoid
    missing dependency issues on Railway.

    Returns the real URL or None if not a Google News URL or decoding fails.
    """
    if 'news.google.com/' not in url:
        return None

    import json as _json
    import re as _re
    from urllib.parse import urlparse, quote
    import requests as _req
    from bs4 import BeautifulSoup

    try:
        # Extract the base64 article ID from the URL
        parsed = urlparse(url)
        path_parts = parsed.path.split('/')
        if len(path_parts) < 2 or path_parts[-2] not in ('articles', 'read'):
            return None
        base64_str = path_parts[-1]

        # Fetch the Google News article page to get signature + timestamp
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                          '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
        }
        page_url = f'https://news.google.com/articles/{base64_str}'
        resp = _req.get(page_url, headers=headers, timeout=10)
        resp.raise_for_status()

        soup = BeautifulSoup(resp.text, 'html.parser')
        # Find the div with data-n-a-sg and data-n-a-ts attributes
        data_el = soup.find(attrs={'data-n-a-sg': True, 'data-n-a-ts': True})
        if not data_el:
            logger.debug('Google News decode: no data-n-a-sg/ts element found')
            return None

        signature = data_el.get('data-n-a-sg')
        timestamp = data_el.get('data-n-a-ts')

        # Call batchexecute to decode
        payload = [
            'Fbv4je',
            f'["garturlreq",[["X","X",["X","X"],null,null,1,1,"US:en",null,1,null,null,null,null,null,0,1],'
            f'"X","X",1,[1,1,1],1,1,null,0,0,null,0],"{base64_str}",{timestamp},"{signature}"]',
        ]
        decode_resp = _req.post(
            'https://news.google.com/_/DotsSplashUi/data/batchexecute',
            headers={
                'Content-Type': 'application/x-www-form-urlencoded;charset=UTF-8',
                'User-Agent': headers['User-Agent'],
            },
            data=f'f.req={quote(_json.dumps([[payload]]))}',
            timeout=10,
        )
        decode_resp.raise_for_status()

        # Parse the response — URL is in the second element of the inner JSON
        parts = decode_resp.text.split('\n\n')
        if len(parts) >= 2:
            parsed_data = _json.loads(parts[1])[:-2]
            decoded_url = _json.loads(parsed_data[0][2])[1]
            if decoded_url and decoded_url.startswith('http'):
                logger.debug(f'Decoded Google News URL: {decoded_url[:100]}')
                return decoded_url

    except Exception as e:
        logger.debug(f'Google News URL decode failed: {e}')

    return None


def _fetch_with_jina_reader(url):
    """Use Jina Reader (free, no API key) to render JS and extract article text."""
    import re as _re
    import requests as _req
    try:
        jina_url = f'https://r.jina.ai/{url}'
        resp = _req.get(jina_url, timeout=30, headers={
            'Accept': 'text/plain',
            'User-Agent': 'Mozilla/5.0',
        })
        if resp.status_code == 200 and len(resp.text.strip()) > 200:
            text = resp.text.strip()
            text = _re.sub(r'!\[.*?\]\(.*?\)', '', text)
            text = _re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', text)
            return text
    except Exception:
        pass
    return None


def _fetch_with_screenshot_vision(url):
    """Last resort: screenshot page via free API, send to Gemini Vision."""
    import requests as _req
    try:
        screenshot_url = f'https://image.thum.io/get/width/1280/crop/1024/noanimate/{url}'
        resp = _req.get(screenshot_url, timeout=30)
        if resp.status_code != 200 or len(resp.content) < 5000:
            return None

        import base64
        keys = []
        try:
            keys = [k for k in [settings.GEMINI_UPLOAD_KEY, settings.GEMINI_API_KEY] if k]
        except AttributeError:
            for attr in ['GEMINI_UPLOAD_KEY', 'GEMINI_API_KEY']:
                k = getattr(settings, attr, '')
                if k:
                    keys.append(k)
        if not keys:
            return None

        image_b64 = base64.b64encode(resp.content).decode('utf-8')
        payload = {
            'contents': [{'parts': [
                {'text': 'Extract ALL text content from this screenshot of a web page. '
                         'Focus on the main article content — headline, body text, dates, names. '
                         'Return as plain text.'},
                {'inline_data': {'mime_type': 'image/png', 'data': image_b64}},
            ]}],
            'generationConfig': {'temperature': 0.1, 'maxOutputTokens': 4096,
                                 'thinkingConfig': {'thinkingBudget': 0}},
        }
        for api_key in keys:
            gemini_url = f'https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}'
            gresp = _req.post(gemini_url, json=payload, timeout=60)
            if gresp.status_code == 429:
                continue
            gresp.raise_for_status()
            text = gresp.json().get('candidates', [{}])[0].get('content', {}).get('parts', [{}])[0].get('text', '')
            if text and len(text.strip()) > 100:
                return text.strip()
            break
    except Exception:
        pass
    return None


def _run_fetch(fetch_pk, url):
    """
    Background thread: tries requests+BeautifulSoup first (fast, works everywhere),
    falls back to Jina Reader, then Playwright subprocess, then screenshot+vision.
    """
    try:
        fetch = ArticleFetch.objects.get(pk=fetch_pk)
        fetch.status = 'fetching'
        fetch.save(update_fields=['status', 'updated_at'])
    except ArticleFetch.DoesNotExist:
        return

    # Step 0: Decode Google News URLs to real article URLs
    real_url = _decode_google_news_url(url)
    if real_url:
        url = real_url
        fetch.final_url = real_url[:2000]
        fetch.save(update_fields=['final_url', 'updated_at'])

    # Step 1: Try lightweight requests+BS4 fetch
    data = None
    try:
        data = _fetch_with_requests(url)
        if data.get('success') and len(data.get('text', '').strip()) > 200:
            fetch.status = 'done'
            fetch.article_text = data['text']
            fetch.article_title = data.get('title', '')[:500]
            fetch.final_url = data.get('final_url', '')[:2000]
            fetch.fetch_method = 'requests'
            fetch.save()
            logger.debug(f'Fetch done (requests) pk={fetch_pk}: {len(fetch.article_text)} chars')
            return
    except Exception as e:
        logger.debug(f'Requests fetch failed pk={fetch_pk}: {e}')

    # Step 2: Try Jina Reader (free, no API key, handles JS + paywalls, works on Railway)
    try:
        jina_text = _fetch_with_jina_reader(url)
        if jina_text and len(jina_text.strip()) > 200:
            fetch.status = 'done'
            fetch.article_text = jina_text
            fetch.article_title = data.get('title', '')[:500] if data else ''
            fetch.final_url = url[:2000]
            fetch.fetch_method = 'jina'
            fetch.save()
            logger.debug(f'Fetch done (jina) pk={fetch_pk}: {len(fetch.article_text)} chars')
            return
    except Exception as e:
        logger.debug(f'Jina Reader failed pk={fetch_pk}: {e}')

    # Step 3: Fall back to Playwright subprocess (only works where Playwright is installed)
    if not os.path.exists(PYTHON_EXE):
        # No virtualenv with Playwright — try screenshot+vision last resort
        screenshot_text = _fetch_with_screenshot_vision(url)
        if screenshot_text and len(screenshot_text.strip()) > 200:
            fetch.status = 'done'
            fetch.article_text = screenshot_text
            fetch.article_title = data.get('title', '')[:500] if data else ''
            fetch.final_url = url[:2000]
            fetch.fetch_method = 'screenshot'
            fetch.save()
            logger.debug(f'Fetch done (screenshot) pk={fetch_pk}: {len(fetch.article_text)} chars')
            return
        # Use requests result even if thin
        if data and data.get('text'):
            fetch.status = 'done'
            fetch.article_text = data['text']
            fetch.article_title = data.get('title', '')[:500]
            fetch.final_url = data.get('final_url', '')[:2000]
            fetch.fetch_method = 'requests'
            fetch.save()
            return
        fetch.status = 'failed'
        fetch.error_message = (data.get('error', '') if data else '') or 'Could not extract article text'
        fetch.final_url = (data.get('final_url', '') if data else '')[:2000]
        fetch.save(update_fields=['status', 'error_message', 'final_url', 'updated_at'])
        return

    fd, output_path = tempfile.mkstemp(suffix='.json', prefix='article_fetch_')
    os.close(fd)

    try:
        result = subprocess.run(
            [PYTHON_EXE, FETCHER_SCRIPT, url, output_path],
            capture_output=True,
            text=True,
            timeout=FETCH_TIMEOUT,
            cwd=str(settings.BASE_DIR),
        )

        if result.returncode != 0:
            logger.warning(f'Fetch subprocess failed pk={fetch_pk}: {result.stderr[:200]}')
            fetch.status = 'failed'
            fetch.error_message = f'Subprocess error: {result.stderr[:300]}'
            fetch.save(update_fields=['status', 'error_message', 'updated_at'])
            return

        with open(output_path, 'r') as f:
            pw_data = json.load(f)

        if pw_data.get('success'):
            fetch.status = 'done'
            fetch.article_text = pw_data.get('text', '')
            fetch.article_title = pw_data.get('title', '')[:500]
            fetch.final_url = pw_data.get('final_url', '')[:2000]
            fetch.fetch_method = pw_data.get('method', 'direct')
            logger.debug(f'Fetch done (playwright) pk={fetch_pk}: {len(fetch.article_text)} chars')
        else:
            fetch.status = 'failed'
            fetch.error_message = pw_data.get('error', 'Unknown error')[:500]
            fetch.final_url = pw_data.get('final_url', '')[:2000]

        fetch.save()

    except subprocess.TimeoutExpired:
        logger.warning(f'Fetch subprocess timed out pk={fetch_pk}: {url[:80]}')
        fetch.status = 'failed'
        fetch.error_message = 'Fetch timed out. Site may be too slow or blocked.'
        fetch.save(update_fields=['status', 'error_message', 'updated_at'])

    except Exception as e:
        logger.error(f'Fetch thread error pk={fetch_pk}: {e}')
        fetch.status = 'failed'
        fetch.error_message = str(e)[:500]
        fetch.save(update_fields=['status', 'error_message', 'updated_at'])

    finally:
        try:
            os.unlink(output_path)
        except OSError:
            pass


def _transcribe_audio(audio_path):
    """
    Transcribe an audio file using faster-whisper (CTranslate2 backend).
    Returns timestamped transcript string.
    Falls back to openai-whisper if faster-whisper not available.
    """
    try:
        from faster_whisper import WhisperModel
        model = WhisperModel(WHISPER_MODEL, device='cpu', compute_type='int8')
        segments, info = model.transcribe(audio_path, language='en')
        lines = []
        for segment in segments:
            mins = int(segment.start // 60)
            secs = int(segment.start % 60)
            text = segment.text.strip()
            if text:
                lines.append(f'[{mins}:{secs:02d}] {text}')
        transcript = '\n'.join(lines)
        logger.debug(f'Transcribed {len(lines)} segments, {len(transcript)} chars')
        return transcript
    except ImportError:
        pass

    # Fallback to openai-whisper
    try:
        import whisper
        model = whisper.load_model(WHISPER_MODEL)
        result = model.transcribe(audio_path, language='en')
        lines = []
        for segment in result.get('segments', []):
            start = segment['start']
            mins = int(start // 60)
            secs = int(start % 60)
            text = segment['text'].strip()
            if text:
                lines.append(f'[{mins}:{secs:02d}] {text}')
        transcript = '\n'.join(lines)
        if not transcript:
            transcript = result.get('text', '')
        return transcript
    except ImportError:
        logger.error('Neither faster-whisper nor openai-whisper installed')
        return ''


def is_youtube_url(url):
    """Check if a URL is a YouTube video."""
    import re
    return bool(re.match(
        r'https?://(www\.)?(youtube\.com/(watch\?|shorts/|live/)|youtu\.be/)',
        url
    ))


def get_or_start_transcription(url):
    """
    Like get_or_start_fetch but for YouTube videos.
    Downloads audio via yt-dlp, transcribes via Whisper.
    Returns (ArticleFetch, started: bool).
    """
    # Check cache (transcripts cached longer — 7 days, videos don't change)
    from django.utils import timezone
    from datetime import timedelta
    cutoff = timezone.now() - timedelta(days=7)
    cached = ArticleFetch.objects.filter(
        url=url,
        status='done',
        fetch_method='whisper',
        created_at__gte=cutoff,
    ).first()
    if cached:
        logger.debug(f'Transcript cache hit: {url[:80]}')
        return cached, False

    # Check in-progress
    in_progress = ArticleFetch.objects.filter(
        url=url,
        status__in=['pending', 'fetching'],
    ).first()
    if in_progress:
        return in_progress, False

    # Concurrent limit (shared with article fetches)
    active_count = ArticleFetch.objects.filter(
        status__in=['pending', 'fetching'],
    ).count()
    if active_count >= MAX_CONCURRENT_FETCHES:
        fetch = ArticleFetch.objects.create(
            url=url,
            status='failed',
            error_message='Server busy — try again in a moment.',
            fetch_method='whisper',
        )
        return fetch, False

    fetch = ArticleFetch.objects.create(url=url, status='pending', fetch_method='whisper')
    logger.debug(f'Transcription started: pk={fetch.pk} url={url[:80]}')

    thread = threading.Thread(
        target=_run_transcription,
        args=(fetch.pk, url),
        daemon=True,
    )
    thread.start()

    return fetch, True


def _extract_youtube_captions(url):
    """
    Extract auto-generated or manual captions from YouTube via yt-dlp.
    Uses json3 format (clean segments, no progressive-reveal duplicates).
    Returns timestamped transcript string, or empty string if no captions.
    """
    import yt_dlp
    import html
    work_dir = tempfile.mkdtemp(prefix='yt_subs_')
    try:
        ydl_opts = {
            'quiet': True,
            'no_warnings': True,
            'skip_download': True,
            'writeautomaticsub': True,
            'writesubtitles': True,
            'subtitleslangs': ['en'],
            'subtitlesformat': 'json3',
            'outtmpl': os.path.join(work_dir, 'subs'),
        }
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])

        # Find the .json3 file
        sub_path = None
        for f in os.listdir(work_dir):
            if f.endswith('.json3'):
                sub_path = os.path.join(work_dir, f)
                break

        if not sub_path:
            return ''

        with open(sub_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        events = data.get('events', [])
        lines = []
        prev_text = ''
        for event in events:
            # Each event has tStartMs and segs (segments with text)
            segs = event.get('segs')
            if not segs:
                continue
            text = ''.join(s.get('utf8', '') for s in segs).strip()
            text = html.unescape(text)
            text = text.replace('\n', ' ').strip()
            if not text or text == prev_text:
                continue
            prev_text = text
            start_ms = event.get('tStartMs', 0)
            total_secs = start_ms // 1000
            mins = total_secs // 60
            secs = total_secs % 60
            lines.append(f'[{mins}:{secs:02d}] {text}')

        return '\n'.join(lines)
    finally:
        import shutil
        shutil.rmtree(work_dir, ignore_errors=True)


def _run_transcription(fetch_pk, url):
    """
    Background thread: transcribes YouTube video.
    Strategy: try YouTube captions first (fast, no whisper needed),
    fall back to audio download + whisper if available.
    """
    try:
        fetch = ArticleFetch.objects.get(pk=fetch_pk)
        fetch.status = 'fetching'
        fetch.save(update_fields=['status', 'updated_at'])
    except ArticleFetch.DoesNotExist:
        return

    audio_path = None
    try:
        # Step 1: Get video title + duration via yt-dlp
        import yt_dlp
        ydl_opts = {
            'quiet': True,
            'no_warnings': True,
            'skip_download': True,
        }
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            video_title = info.get('title', 'YouTube Video')
            duration = info.get('duration', 0)

        fetch.article_title = video_title[:500]
        fetch.save(update_fields=['article_title', 'updated_at'])

        # Step 2: Try YouTube captions (fast, works on Railway — no length limit)
        transcript = _extract_youtube_captions(url)
        if transcript:
            fetch.status = 'done'
            fetch.article_text = transcript
            fetch.final_url = url
            fetch.fetch_method = 'whisper'
            logger.debug(f'Caption extraction done pk={fetch_pk}: {len(transcript)} chars')
            fetch.save()
            return

        # Step 3: Fall back to audio download + whisper (local only)
        if duration and duration > 1800:
            fetch.status = 'failed'
            fetch.error_message = f'No captions available and video too long for whisper ({duration // 60} min).'
            fetch.save(update_fields=['status', 'error_message', 'updated_at'])
            return

        audio_dir = tempfile.mkdtemp(prefix='yt_audio_')
        audio_path = os.path.join(audio_dir, 'audio.wav')
        ydl_opts = {
            'format': 'bestaudio/best',
            'outtmpl': os.path.join(audio_dir, 'audio.%(ext)s'),
            'postprocessors': [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'wav',
                'preferredquality': '16',
            }],
            'quiet': True,
            'no_warnings': True,
        }
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])

        if not os.path.exists(audio_path):
            for f in os.listdir(audio_dir):
                if f.endswith('.wav'):
                    audio_path = os.path.join(audio_dir, f)
                    break
            else:
                fetch.status = 'failed'
                fetch.error_message = 'No captions available and audio download failed.'
                fetch.save(update_fields=['status', 'error_message', 'updated_at'])
                return

        transcript = _transcribe_audio(audio_path)

        fetch.status = 'done'
        fetch.article_text = transcript
        fetch.final_url = url
        fetch.fetch_method = 'whisper'
        logger.debug(f'Whisper transcription done pk={fetch_pk}: {len(transcript)} chars')
        fetch.save()

    except Exception as e:
        logger.error(f'Transcription error pk={fetch_pk}: {e}')
        try:
            fetch = ArticleFetch.objects.get(pk=fetch_pk)
            fetch.status = 'failed'
            fetch.error_message = str(e)[:500]
            fetch.save(update_fields=['status', 'error_message', 'updated_at'])
        except ArticleFetch.DoesNotExist:
            pass

    finally:
        if audio_path:
            audio_dir = os.path.dirname(audio_path)
            try:
                import shutil
                shutil.rmtree(audio_dir, ignore_errors=True)
            except Exception:
                pass


def download_video_clip(media_item_pk, url, start_seconds, duration=30):
    """
    Background: downloads a short clip from a YouTube video and attaches
    it to the MediaItem's file field. Uses yt-dlp + ffmpeg.
    """
    from .models import MediaItem
    import shutil

    try:
        item = MediaItem.objects.get(pk=media_item_pk)
    except MediaItem.DoesNotExist:
        return

    work_dir = tempfile.mkdtemp(prefix='yt_clip_')
    try:
        import yt_dlp

        # Pad start by 2 seconds earlier for context, clamp to 0
        clip_start = max(0, start_seconds - 2)
        clip_end = clip_start + duration + 2

        # Download just the segment we need
        output_template = os.path.join(work_dir, 'clip.%(ext)s')
        ydl_opts = {
            'format': 'best[height<=720][ext=mp4]/best[height<=720]/best',
            'outtmpl': output_template,
            'download_ranges': lambda info, ydl: [{'start_time': clip_start, 'end_time': clip_end}],
            'force_keyframes_at_cuts': True,
            'quiet': True,
            'no_warnings': True,
        }

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])

        # Find the downloaded file
        clip_file = None
        for f in os.listdir(work_dir):
            if f.startswith('clip') and not f.endswith('.part'):
                clip_file = os.path.join(work_dir, f)
                break

        if not clip_file or not os.path.exists(clip_file):
            logger.warning(f'Clip download produced no file for MediaItem pk={media_item_pk}')
            return

        file_size = os.path.getsize(clip_file)
        logger.debug(f'Clip downloaded: {file_size} bytes for MediaItem pk={media_item_pk}')

        # Save to MediaItem.file field
        from django.core.files import File
        ext = os.path.splitext(clip_file)[1] or '.mp4'
        filename = f'clip_{media_item_pk}_{start_seconds}s{ext}'
        with open(clip_file, 'rb') as f:
            item.file.save(filename, File(f), save=True)

        logger.debug(f'Clip saved to MediaItem pk={media_item_pk}: {item.file.name}')

    except Exception as e:
        logger.error(f'Clip download error for MediaItem pk={media_item_pk}: {e}')

    finally:
        try:
            shutil.rmtree(work_dir, ignore_errors=True)
        except Exception:
            pass


def start_clip_download(media_item_pk, url, start_seconds, duration=30):
    """Spawn a background thread to download a video clip."""
    thread = threading.Thread(
        target=download_video_clip,
        args=(media_item_pk, url, start_seconds, duration),
        daemon=True,
    )
    thread.start()


def process_video_item(media_item_pk, url=None):
    """
    Background: processes a video submission from quick-submit.
    Two modes:
      - url provided: download full video via yt-dlp, then transcribe
      - url is None: MediaItem already has a file (uploaded from phone), just transcribe
    Saves video file + transcript to the MediaItem.
    """
    from .models import MediaItem
    from django.core.files import File
    import shutil

    try:
        item = MediaItem.objects.get(pk=media_item_pk)
    except MediaItem.DoesNotExist:
        return

    work_dir = tempfile.mkdtemp(prefix='vid_process_')
    audio_path = None

    try:
        import yt_dlp

        if url:
            # --- MODE 1: Download video from URL (YouTube, TikTok, etc.) ---
            # Get info first
            ydl_opts = {'quiet': True, 'no_warnings': True, 'skip_download': True}
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
                video_title = info.get('title', '')
                duration = info.get('duration', 0)

            if video_title and not item.title:
                item.title = video_title[:500]
                item.save(update_fields=['title'])

            # Reject >30 min
            if duration and duration > 1800:
                logger.warning(f'Video too long ({duration//60}min) for MediaItem pk={media_item_pk}')
                return

            # Download video file (720p max, mp4 preferred)
            video_template = os.path.join(work_dir, 'video.%(ext)s')
            ydl_opts = {
                'format': 'best[height<=720][ext=mp4]/best[height<=720]/best',
                'outtmpl': video_template,
                'quiet': True,
                'no_warnings': True,
            }
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([url])

            # Find downloaded video
            video_file = None
            for f in os.listdir(work_dir):
                if f.startswith('video') and not f.endswith('.part'):
                    video_file = os.path.join(work_dir, f)
                    break

            if video_file and os.path.exists(video_file):
                ext = os.path.splitext(video_file)[1] or '.mp4'
                filename = f'video_{media_item_pk}{ext}'
                with open(video_file, 'rb') as f:
                    item.file.save(filename, File(f), save=True)
                item.media_type = 'video'
                item.save(update_fields=['media_type'])
                logger.debug(f'Video saved: {os.path.getsize(video_file)} bytes for pk={media_item_pk}')

            # Extract audio for transcription
            audio_path = os.path.join(work_dir, 'audio.wav')
            ydl_opts = {
                'format': 'bestaudio/best',
                'outtmpl': os.path.join(work_dir, 'audio.%(ext)s'),
                'postprocessors': [{
                    'key': 'FFmpegExtractAudio',
                    'preferredcodec': 'wav',
                    'preferredquality': '16',
                }],
                'quiet': True,
                'no_warnings': True,
            }
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([url])

        else:
            # --- MODE 2: Uploaded video file, extract audio with ffmpeg ---
            if not item.file:
                logger.warning(f'No file on MediaItem pk={media_item_pk}, nothing to transcribe')
                return

            source_path = item.file.path
            audio_path = os.path.join(work_dir, 'audio.wav')
            result = subprocess.run(
                ['ffmpeg', '-i', source_path, '-vn', '-acodec', 'pcm_s16le',
                 '-ar', '16000', '-ac', '1', audio_path],
                capture_output=True, timeout=120,
            )
            if result.returncode != 0:
                logger.error(f'FFmpeg audio extract failed for pk={media_item_pk}: {result.stderr[:500]}')
                return

        # --- TRANSCRIBE ---
        if not audio_path:
            return

        # Find the actual wav file (yt-dlp might name it differently)
        if not os.path.exists(audio_path):
            for f in os.listdir(work_dir):
                if f.endswith('.wav'):
                    audio_path = os.path.join(work_dir, f)
                    break
            else:
                logger.warning(f'No WAV file found for transcription pk={media_item_pk}')
                return

        transcript = _transcribe_audio(audio_path)

        if transcript:
            item.content_text = transcript
            item.save(update_fields=['content_text'])
            logger.debug(f'Transcript saved for pk={media_item_pk}: {len(transcript)} chars')

    except Exception as e:
        logger.error(f'Video processing error for pk={media_item_pk}: {e}')

    finally:
        try:
            shutil.rmtree(work_dir, ignore_errors=True)
        except Exception:
            pass


def start_video_processing(media_item_pk, url=None):
    """Spawn background thread to download + transcribe a video submission."""
    thread = threading.Thread(
        target=process_video_item,
        args=(media_item_pk, url),
        daemon=True,
    )
    thread.start()
    logger.debug(f'Video processing thread started for pk={media_item_pk} url={url or "uploaded file"}')
