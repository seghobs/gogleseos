"""
SEO Bot Fast — %100 requests tabanlı, Playwright YOK.
CAPTCHA gelirse 2captcha API ile otomatik çözer.

Kullanım:
    $env:TWOCAPTCHA_API_KEY="YOUR_KEY"
    python seo_bot_fast.py "anahtar kelime" "hedefdomain.com" 5

Akış:
    curl_cffi ile Google arama → CAPTCHA gelirse 2captcha çözer →
    Hedef site bul → Siteyi ziyaret → İç sayfaları gez
"""

import json
import os
import random
import re
import sys
import time
import threading
import hashlib
from urllib.parse import urlparse, urlencode, urljoin, quote, parse_qs

from curl_cffi import requests as curl_requests
from bs4 import BeautifulSoup
from twocaptcha import TwoCaptcha

# ─── AYARLAR ─────────────────────────────────────────────
TWOCAPTCHA_API_KEY = os.environ.get("TWOCAPTCHA_API_KEY", "")
MAX_PAGES = 5                    # Google'da kaç sayfa taranacak
STAY_SECONDS_MIN = 30            # Sitede minimum kalma süresi
STAY_SECONDS_MAX = 90            # Sitede maximum kalma süresi
INTERNAL_PAGES = 3               # Kaç iç sayfa gezilecek
REQUEST_TIMEOUT = 20             # İstek timeout (sn)
PROXY_FILE = os.path.join(os.path.dirname(__file__), "proxies.txt")
# ──────────────────────────────────────────────────────────

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:123.0) Gecko/20100101 Firefox/123.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:122.0) Gecko/20100101 Firefox/122.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:123.0) Gecko/20100101 Firefox/123.0",
    "Mozilla/5.0 (X11; Linux x86_64; rv:123.0) Gecko/20100101 Firefox/123.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36 Edg/122.0.0.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36 Edg/121.0.0.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36 Edg/122.0.0.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.3 Safari/605.1.15",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
]


def get_random_ua() -> str:
    """Rastgele bir User-Agent döndürür."""
    return random.choice(USER_AGENTS)

SESSION_FILE = os.path.join(os.path.dirname(__file__), "session.json")

# Global stop event (GUI entegrasyonu için)
_stop_event: threading.Event | None = None


def set_stop_event(event: threading.Event):
    """Dışarıdan stop event ayarla."""
    global _stop_event
    _stop_event = event


def is_stopped() -> bool:
    """Stop event set edilmiş mi?"""
    return _stop_event is not None and _stop_event.is_set()


def interruptible_sleep(seconds: float):
    """Durdurulab ilir sleep — stop_event varsa onu kullanır."""
    if _stop_event is not None:
        _stop_event.wait(timeout=seconds)
    else:
        time.sleep(seconds)


def log(msg: str):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}")


# ═══════════════════════════════════════════════════════════
#  PROXY YÖNETİMİ
# ═══════════════════════════════════════════════════════════


def parse_proxy_line(line: str) -> dict | None:
    """
    Tüm proxy formatlarını otomatik algılar ve curl_cffi uyumlu dict döndürür.

    Desteklenen formatlar:
        ip:port
        ip:port:user:pass
        user:pass@ip:port
        user:pass:ip:port
        http://ip:port
        http://user:pass@ip:port
        socks5://user:pass@ip:port
        socks4://ip:port
        https://ip:port
    """
    line = line.strip()
    if not line or line.startswith("#"):
        return None

    # Protokol algıla (varsayılan http)
    protocol = "http"
    for proto in ("socks5h", "socks5", "socks4", "https", "http"):
        if line.lower().startswith(f"{proto}://"):
            protocol = proto
            line = line[len(proto) + 3:]  # :// kısmını kaldır
            break

    user, password, host, port = None, None, None, None

    # Format 1: user:pass@ip:port
    if "@" in line:
        auth_part, host_part = line.rsplit("@", 1)
        if ":" in auth_part:
            user, password = auth_part.split(":", 1)
        parts = host_part.split(":")
        host = parts[0]
        port = parts[1] if len(parts) > 1 else "8080"

    else:
        parts = line.split(":")

        if len(parts) == 2:
            # ip:port
            host, port = parts[0], parts[1]

        elif len(parts) == 4:
            # İki olasılık: ip:port:user:pass VEYA user:pass:ip:port
            # IP adresi olan kısmı bul
            if _is_ip(parts[0]):
                # ip:port:user:pass
                host, port, user, password = parts
            elif _is_ip(parts[2]):
                # user:pass:ip:port
                user, password, host, port = parts
            else:
                # Domain olabilir, ilk 2'yi host:port kabul et
                host, port, user, password = parts

        elif len(parts) == 3:
            # ip:port:user (nadiren) — veya hatalı format
            host, port = parts[0], parts[1]

        else:
            return None

    if not host or not port:
        return None

    # Proxy URL oluştur
    if user and password:
        proxy_url = f"{protocol}://{user}:{password}@{host}:{port}"
    else:
        proxy_url = f"{protocol}://{host}:{port}"

    return {
        "http": proxy_url,
        "https": proxy_url,
        "host": host,
        "port": port,
        "user": user,
        "protocol": protocol,
        "url": proxy_url,
    }


def _is_ip(s: str) -> bool:
    """Basit IP adresi kontrolü."""
    parts = s.split(".")
    if len(parts) == 4:
        return all(p.isdigit() and 0 <= int(p) <= 255 for p in parts)
    return False


def load_proxies() -> list[dict]:
    """proxies.txt dosyasından proxy listesi yükler."""
    if not os.path.exists(PROXY_FILE):
        return []

    proxies = []
    with open(PROXY_FILE, "r", encoding="utf-8") as f:
        for i, line in enumerate(f, 1):
            p = parse_proxy_line(line)
            if p:
                proxies.append(p)

    return proxies


_proxy_list: list[dict] = []
_last_proxy_index: int = -1


def get_next_proxy() -> dict | None:
    """Sıradaki proxy'i döndürür (round-robin, arka arkaya aynı proxy yok)."""
    global _proxy_list, _last_proxy_index

    if not _proxy_list:
        _proxy_list = load_proxies()
        if not _proxy_list:
            return None

    if len(_proxy_list) == 1:
        _last_proxy_index = 0
        return _proxy_list[0]

    # Round-robin + shuffle
    _last_proxy_index = (_last_proxy_index + 1) % len(_proxy_list)
    return _proxy_list[_last_proxy_index]


def shuffle_proxies():
    """Proxy listesini karıştırır."""
    global _proxy_list
    if not _proxy_list:
        _proxy_list = load_proxies()
    random.shuffle(_proxy_list)


# ═══════════════════════════════════════════════════════════
#  SESSION
# ═══════════════════════════════════════════════════════════


def create_session(proxy: dict = None, extra_cookies: dict = None) -> curl_requests.Session:
    """Chrome 120 TLS fingerprint ile session oluşturur. Proxy varsa kullanır."""
    kwargs = {"impersonate": "chrome120"}

    # Proxy ayarla
    if proxy:
        kwargs["proxy"] = proxy["url"]
        log(f"🌐 Proxy: {proxy['host']}:{proxy['port']} ({proxy['protocol']})"
            f"{' [auth]' if proxy.get('user') else ''}")

    ua = get_random_ua()
    s = curl_requests.Session(**kwargs)
    s.headers.update({
        "user-agent": ua,
        "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
        "accept-language": "tr-TR,tr;q=0.9,en-US;q=0.8,en;q=0.7",
        "accept-encoding": "gzip, deflate, br",
        "sec-ch-ua": '"Chromium";v="120", "Not:A-Brand";v="99"',
        "sec-ch-ua-mobile": "?0",
        "sec-ch-ua-platform": '"Windows"',
        "sec-fetch-dest": "document",
        "sec-fetch-mode": "navigate",
        "sec-fetch-site": "none",
        "sec-fetch-user": "?1",
        "upgrade-insecure-requests": "1",
    })

    # Kayıtlı cookie'leri yükle
    if os.path.exists(SESSION_FILE):
        try:
            with open(SESSION_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            cookies = data.get("cookies", {})
            if cookies:
                cookie_str = "; ".join(f"{k}={v}" for k, v in cookies.items())
                s.headers["cookie"] = cookie_str
                log(f"   {len(cookies)} kayıtlı cookie yüklendi")
        except Exception:
            pass

    if extra_cookies:
        existing = s.headers.get("cookie", "")
        extra = "; ".join(f"{k}={v}" for k, v in extra_cookies.items())
        s.headers["cookie"] = f"{existing}; {extra}" if existing else extra

    log(f"   UA: {ua[:60]}...")
    return s


def save_cookies_from_response(resp):
    """Response'taki cookie'leri session.json'a kaydeder."""
    try:
        new_cookies = {}
        # curl_cffi response cookies
        if hasattr(resp, 'cookies'):
            for k, v in resp.cookies.items():
                new_cookies[k] = v

        if not new_cookies:
            return

        # Mevcut cookie'lerle birleştir
        existing = {}
        if os.path.exists(SESSION_FILE):
            with open(SESSION_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                existing = data.get("cookies", {})

        existing.update(new_cookies)

        with open(SESSION_FILE, "w", encoding="utf-8") as f:
            json.dump({
                "cookies": existing,
                "headers": {},
            "user_agent": get_random_ua(),
                "captured_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            }, f, ensure_ascii=False, indent=2)

    except Exception:
        pass


# ═══════════════════════════════════════════════════════════
#  2CAPTCHA İLE CAPTCHA ÇÖZME (REQUESTS TABLANLI)
# ═══════════════════════════════════════════════════════════


def solve_google_captcha(session: curl_requests.Session, sorry_resp) -> curl_requests.Session | None:
    """
    Google /sorry/ sayfasındaki CAPTCHA'yı 2captcha ile çözer.
    Başarılı olursa güncellenmiş session döndürür, başarısız olursa None.
    """
    if not TWOCAPTCHA_API_KEY:
        log("❌ 2captcha API key yok! Ayarlayın: $env:TWOCAPTCHA_API_KEY='KEY'")
        return None

    sorry_url = str(sorry_resp.url)
    sorry_html = sorry_resp.text
    soup = BeautifulSoup(sorry_html, "html.parser")

    # 1) reCAPTCHA sitekey bul
    sitekey = None

    # data-sitekey attribute
    el = soup.find(attrs={"data-sitekey": True})
    if el:
        sitekey = el["data-sitekey"]

    # iframe'den bul
    if not sitekey:
        iframe = soup.find("iframe", src=re.compile(r"recaptcha"))
        if iframe:
            src = iframe.get("src", "")
            m = re.search(r"[?&]k=([^&]+)", src)
            if m:
                sitekey = m.group(1)

    # Script'lerden bul
    if not sitekey:
        for script in soup.find_all("script"):
            text = script.string or ""
            m = re.search(r'sitekey["\']?\s*[:=]\s*["\']([^"\']+)', text)
            if m:
                sitekey = m.group(1)
                break

    if not sitekey:
        log("⚠️  reCAPTCHA sitekey bulunamadı!")
        # Debug: HTML kaydet
        debug_path = os.path.join(os.path.dirname(__file__), "debug_sorry.html")
        with open(debug_path, "w", encoding="utf-8") as f:
            f.write(sorry_html)
        log(f"   HTML kaydedildi: {debug_path}")
        return None

    log(f"🔑 reCAPTCHA sitekey: {sitekey[:25]}...")
    log("🤖 2captcha'ya gönderiliyor (20-120sn)...")

    # 2) 2captcha ile çöz
    try:
        solver = TwoCaptcha(TWOCAPTCHA_API_KEY)
        solver.pollingInterval = 5

        start = time.time()
        result = solver.recaptcha(sitekey=sitekey, url=sorry_url)
        elapsed = time.time() - start

        # Token'ı al
        if isinstance(result, dict):
            token = result.get("code", "")
        else:
            token = str(result)

        if not token:
            log("❌ 2captcha'dan token alınamadı!")
            return None

        log(f"✅ CAPTCHA çözüldü! ({elapsed:.0f}sn) Token: {token[:35]}...")

    except Exception as e:
        log(f"❌ 2captcha hatası: {e}")
        return None

    # 3) Form bilgilerini bul ve submit et
    form = soup.find("form")
    if not form:
        log("⚠️  Form bulunamadı!")
        return None

    action = form.get("action", "")
    if action.startswith("/"):
        action = f"https://www.google.com{action}"
    elif not action.startswith("http"):
        action = sorry_url

    method = form.get("method", "GET").upper()

    # Hidden input'ları topla
    form_data = {}
    for inp in form.find_all("input"):
        name = inp.get("name")
        value = inp.get("value", "")
        if name:
            form_data[name] = value

    # reCAPTCHA token'ı ekle
    form_data["g-recaptcha-response"] = token

    log(f"📤 Form gönderiliyor: {action[:60]}...")

    # 4) Submit et
    try:
        headers = {
            "referer": sorry_url,
            "content-type": "application/x-www-form-urlencoded",
            "sec-fetch-site": "same-origin",
        }

        if method == "POST":
            resp = session.post(action, data=form_data, headers=headers,
                                timeout=REQUEST_TIMEOUT, allow_redirects=True)
        else:
            resp = session.get(action, params=form_data, headers=headers,
                               timeout=REQUEST_TIMEOUT, allow_redirects=True)

        final_url = str(resp.url)
        save_cookies_from_response(resp)

        if "sorry" not in final_url.lower():
            log(f"✅ CAPTCHA geçildi! → {final_url[:60]}")
            return session
        else:
            log(f"⚠️  Hala sorry sayfasında: {final_url[:60]}")
            return None

    except Exception as e:
        log(f"❌ Form submit hatası: {e}")
        return None


def handle_captcha_if_needed(session, resp, max_retries=3):
    """
    Response CAPTCHA ise çözer, temiz response döndürür.
    CAPTCHA yoksa response'u olduğu gibi döndürür.
    """
    for attempt in range(max_retries):
        if is_stopped():
            return resp

        final_url = str(resp.url)
        if "sorry" not in final_url.lower() and resp.status_code != 429:
            return resp  # CAPTCHA yok, geç

        log(f"⚠️  CAPTCHA algılandı (deneme {attempt + 1}/{max_retries})")

        result_session = solve_google_captcha(session, resp)
        if result_session is None:
            if attempt < max_retries - 1:
                wait = random.randint(5, 15)
                log(f"   {wait}sn bekleniyor...")
                interruptible_sleep(wait)
            continue

        # CAPTCHA çözüldü, original URL'e tekrar git
        # continue parametresinden orijinal URL'i çıkar
        parsed = urlparse(final_url)
        qs = parse_qs(parsed.query)
        continue_url = qs.get("continue", [None])[0]

        if continue_url:
            log(f"🔄 Orijinal sayfaya dönülüyor: {continue_url[:60]}")
            try:
                resp = session.get(continue_url, timeout=REQUEST_TIMEOUT,
                                   allow_redirects=True,
                                   headers={"referer": "https://www.google.com/"})
                save_cookies_from_response(resp)
                if "sorry" not in str(resp.url).lower():
                    return resp
            except Exception:
                pass

        # Fallback: direkt döndür
        return resp

    log("❌ CAPTCHA çözülemedi!")
    return resp


# ═══════════════════════════════════════════════════════════
#  GOOGLE ARAMA
# ═══════════════════════════════════════════════════════════


def google_search(session, keyword: str, page_num: int = 0) -> list[dict]:
    """Google'da arama yapar, sonuçları döndürür."""
    params = {"q": keyword, "hl": "tr", "gl": "tr", "num": 10}
    if page_num > 0:
        params["start"] = page_num * 10

    url = f"https://www.google.com/search?{urlencode(params)}"

    try:
        resp = session.get(url, timeout=REQUEST_TIMEOUT, allow_redirects=True,
                           headers={"referer": "https://www.google.com/"})
        save_cookies_from_response(resp)
    except Exception as e:
        log(f"   ⚠️  İstek hatası: {e}")
        return []

    # CAPTCHA kontrolü
    resp = handle_captcha_if_needed(session, resp)
    final_url = str(resp.url)

    if "sorry" in final_url.lower() or resp.status_code == 429:
        log("❌ CAPTCHA çözülemedi!")
        return []

    if resp.status_code != 200:
        log(f"   ⚠️  HTTP {resp.status_code}")
        return []

    # HTML parse
    soup = BeautifulSoup(resp.text, "html.parser")
    results = []

    # Yöntem 1: div.g blokları
    for g in soup.select("div.g"):
        link = g.select_one("a[href^='http']")
        if not link:
            continue
        href = link.get("href", "")
        if "google.com" in href:
            continue

        title_el = g.select_one("h3")
        title = title_el.get_text(strip=True) if title_el else ""

        snippet_el = g.select_one("div[data-sncf], div.VwiC3b, span.aCOpRe")
        snippet = snippet_el.get_text(strip=True)[:200] if snippet_el else ""

        results.append({
            "title": title, "url": href,
            "domain": urlparse(href).netloc.lower(), "snippet": snippet,
        })

    # Yöntem 2: Fallback
    if not results:
        for a in soup.select("div#search a[href^='http'], div#rso a[href^='http']"):
            href = a.get("href", "")
            if "google.com" in href or not href.startswith("http"):
                continue
            text = a.get_text(strip=True)[:100]
            results.append({
                "title": text, "url": href,
                "domain": urlparse(href).netloc.lower(), "snippet": "",
            })

    # Duplicate kaldır
    seen = set()
    unique = []
    for r in results:
        if r["url"] not in seen:
            seen.add(r["url"])
            unique.append(r)

    return unique


# ═══════════════════════════════════════════════════════════
#  GA4 MEASUREMENT PROTOCOL
# ═══════════════════════════════════════════════════════════

# Ekran çözünürlükleri (rastgele seçim için)
_SCREEN_RESOLUTIONS = [
    "1920x1080", "1366x768", "1536x864", "1440x900", "1280x720",
    "2560x1440", "1600x900", "1280x800", "1680x1050", "3840x2160",
]


def _generate_client_id() -> str:
    """GA4 uyumlu kalıcı client_id üret."""
    seed = str(random.randint(100000000, 999999999))
    return f"{random.randint(1000000000, 9999999999)}.{int(time.time())}"


def _generate_session_id() -> str:
    """GA4 session_id üret."""
    return str(int(time.time()))


def extract_ga4_id(html: str) -> str | None:
    """
    Sayfa HTML'inden GA4 Measurement ID (G-XXXXXXXXXX) çıkarır.
    gtag.js, GTM veya inline script'lerden arar.
    """
    # Yöntem 1: gtag('config', 'G-...')
    m = re.search(r"gtag\s*\(\s*['\"]config['\"]\s*,\s*['\"](['\"]?G-[A-Z0-9]+)", html)
    if m:
        gid = m.group(1).strip("'\"")
        if gid.startswith("G-"):
            return gid

    # Yöntem 2: script src içinde G- ID
    m = re.search(r'googletagmanager\.com/gtag/js\?id=(G-[A-Z0-9]+)', html)
    if m:
        return m.group(1)

    # Yöntem 3: Herhangi bir yerde G-XXXXXXXXXX pattern
    m = re.search(r'["\']?(G-[A-Z0-9]{6,12})["\']?', html)
    if m:
        return m.group(1)

    return None


def send_ga4_hit(session, ga4_id: str, client_id: str, session_id: str,
                 page_url: str, page_title: str, referer: str,
                 event_name: str = "page_view", engagement_time_ms: int = 0):
    """
    GA4 Measurement Protocol ile hit gönderir.
    https://www.google-analytics.com/g/collect endpoint'ine istek atar.
    """
    parsed = urlparse(page_url)
    sr = random.choice(_SCREEN_RESOLUTIONS)

    params = {
        "v": "2",
        "tid": ga4_id,
        "gtm": "45je4a",  # GTM hash (sahte ama gerçekçi)
        "_p": str(random.randint(100000000, 999999999)),
        "cid": client_id,
        "ul": "tr-tr",
        "sr": sr,
        "_fv": "1",  # first visit
        "_ss": "1",  # session start
        "sid": session_id,
        "sct": "1",  # session count
        "seg": "1",  # session engaged
        "dl": page_url,
        "dr": referer,
        "dt": page_title[:100],
        "en": event_name,
        "_s": "1",
    }

    if engagement_time_ms > 0:
        params["_et"] = str(engagement_time_ms)
        params["en"] = "user_engagement"

    try:
        url = f"https://www.google-analytics.com/g/collect?{urlencode(params)}"
        session.post(url, timeout=5, headers={
            "referer": page_url,
            "origin": f"{parsed.scheme}://{parsed.netloc}",
        })
    except Exception:
        pass


def send_ga4_session(session, ga4_id: str, client_id: str, session_id: str,
                     pages_visited: list[dict], total_time_ms: int):
    """
    Tam bir GA4 oturumu simüle eder:
      1. session_start
      2. Her sayfa için page_view
      3. user_engagement (toplam süre)
    """
    log(f"📊 GA4 hit gönderiliyor ({ga4_id})...")

    # 1) session_start
    if pages_visited:
        first = pages_visited[0]
        send_ga4_hit(session, ga4_id, client_id, session_id,
                     first["url"], first.get("title", ""), "https://www.google.com/",
                     event_name="session_start")

    # 2) Her sayfa için page_view
    prev_url = "https://www.google.com/"
    for pg in pages_visited:
        send_ga4_hit(session, ga4_id, client_id, session_id,
                     pg["url"], pg.get("title", ""), prev_url,
                     event_name="page_view")
        prev_url = pg["url"]

    # 3) user_engagement (toplam süre)
    if pages_visited:
        last = pages_visited[-1]
        send_ga4_hit(session, ga4_id, client_id, session_id,
                     last["url"], last.get("title", ""), prev_url,
                     event_name="user_engagement",
                     engagement_time_ms=total_time_ms)

    log(f"   ✅ GA4: {len(pages_visited)} page_view + engagement ({total_time_ms}ms) gönderildi")


# ═══════════════════════════════════════════════════════════
#  SİTE ZİYARETİ
# ═══════════════════════════════════════════════════════════


def visit_page(session, url: str, referer: str) -> dict:
    """Tek bir sayfayı ziyaret eder."""
    try:
        resp = session.get(url, timeout=REQUEST_TIMEOUT, allow_redirects=True,
                           headers={"referer": referer})
        html_text = resp.text
        soup = BeautifulSoup(html_text, "html.parser")

        title_tag = soup.find("title")
        title = title_tag.get_text(strip=True) if title_tag else ""

        # GA4 ID çıkar
        ga4_id = extract_ga4_id(html_text)

        base_domain = urlparse(str(resp.url)).netloc.lower()
        links = []
        seen = set()
        for a in soup.find_all("a", href=True):
            href = a["href"]
            full = urljoin(str(resp.url), href)
            p = urlparse(full)
            if (p.scheme in ("http", "https") and base_domain in p.netloc.lower()
                    and p.path not in ("/", "")
                    and not href.startswith(("mailto:", "tel:", "javascript:", "#"))
                    and full not in seen and full != str(resp.url)):
                seen.add(full)
                links.append({"url": full, "text": a.get_text(strip=True)[:60]})

        return {"url": str(resp.url), "status": resp.status_code,
                "title": title, "size": len(resp.content), "links": links,
                "ga4_id": ga4_id}
    except Exception as e:
        log(f"   ⚠️  Sayfa hatası: {e}")
        return {"url": url, "status": 0, "title": "", "size": 0, "links": [],
                "ga4_id": None}


def simulate_google_click(session, search_url: str, target_url: str):
    """Google tıklama sinyallerini simüle eder."""
    # /url redirect
    try:
        redir = f"https://www.google.com/url?q={quote(target_url)}&sa=U&ved=2ahUKEwi"
        session.get(redir, timeout=5, allow_redirects=False,
                    headers={"referer": search_url})
    except Exception:
        pass

    # gen_204 ping
    try:
        session.post("https://www.google.com/gen_204?atyp=csi&s=web&t=clt",
                     timeout=3, headers={"referer": search_url})
    except Exception:
        pass


def browse_site(session, entry_url: str, referer: str,
                stay_min: int, stay_max: int, max_internal: int) -> int:
    """Sitede gezinir, sayfa sayısını döndürür."""
    total_stay = random.randint(stay_min, stay_max)
    log(f"🏠 Sitede {total_stay}s kalınacak")

    start = time.time()
    visited = 0
    ga4_pages = []  # GA4 hit'leri için sayfa listesi
    site_ga4_id = None
    ga4_client_id = _generate_client_id()
    ga4_session_id = _generate_session_id()

    # Giriş sayfası
    if is_stopped():
        return 0
    log(f"   📖 Giriş: {entry_url[:80]}")
    info = visit_page(session, entry_url, referer)
    visited += 1
    log(f"      {info['title'][:50]} — {info['size']:,} bytes — {len(info['links'])} link")

    # GA4 ID algıla
    if info.get("ga4_id"):
        site_ga4_id = info["ga4_id"]
        log(f"      📊 GA4 algılandı: {site_ga4_id}")
        ga4_pages.append({"url": info["url"], "title": info["title"]})

    read = random.randint(5, 12)
    log(f"      ⏳ {read}s okuma...")
    interruptible_sleep(read)

    # İç sayfalar
    available = info["links"]
    current = entry_url

    for i in range(max_internal):
        if is_stopped():
            break
        if time.time() - start >= total_stay or not available:
            break

        chosen = random.choice(available[:20])
        available = [l for l in available if l["url"] != chosen["url"]]

        interruptible_sleep(random.uniform(1.0, 3.0))
        if is_stopped():
            break

        log(f"   🔗 Sayfa {i + 2}: {chosen['text'][:40]} → {chosen['url'][:60]}")
        sub = visit_page(session, chosen["url"], current)
        visited += 1
        log(f"      {sub['title'][:50]} — {sub['size']:,} bytes")

        # GA4 sayfa kaydı
        if site_ga4_id:
            ga4_pages.append({"url": sub["url"], "title": sub["title"]})
        elif sub.get("ga4_id"):
            site_ga4_id = sub["ga4_id"]
            log(f"      📊 GA4 algılandı: {site_ga4_id}")
            ga4_pages.append({"url": sub["url"], "title": sub["title"]})

        current = chosen["url"]
        if sub["links"]:
            available.extend(sub["links"][:10])

        remaining = total_stay - (time.time() - start)
        if remaining <= 0:
            break
        read = min(random.randint(5, 12), int(remaining))
        log(f"      ⏳ {read}s okuma...")
        interruptible_sleep(read)

    remaining = total_stay - (time.time() - start)
    if remaining > 1 and not is_stopped():
        log(f"   ⏳ Son {int(remaining)}s bekleme...")
        interruptible_sleep(remaining)

    elapsed = int(time.time() - start)

    # GA4 oturum hit'lerini gönder
    if site_ga4_id and ga4_pages and not is_stopped():
        send_ga4_session(session, site_ga4_id, ga4_client_id, ga4_session_id,
                         ga4_pages, elapsed * 1000)
    elif not site_ga4_id:
        log("   ⚠️ GA4 kodu bulunamadı — hit gönderilmedi")

    log(f"✅ Sitede toplam {elapsed}s, {visited} sayfa gezildi")
    return visited


# ═══════════════════════════════════════════════════════════
#  ANA BOT
# ═══════════════════════════════════════════════════════════


def run_bot(keyword: str, target_domain: str, proxy: dict = None) -> dict:
    """Tek bir SEO bot turu çalıştırır."""
    log("=" * 60)
    log(f"⚡ SEO Bot Fast (pure requests + 2captcha)")
    log(f"   Anahtar kelime : {keyword}")
    log(f"   Hedef domain   : {target_domain}")
    log("=" * 60)

    session = create_session(proxy=proxy)
    target = None
    global_rank = 0

    # Google'da ara
    for pg in range(MAX_PAGES):
        if is_stopped():
            return {"success": False, "keyword": keyword, "domain": target_domain, "error": "stopped"}

        log(f"🔍 Google sayfa {pg + 1} aranıyor...")
        t0 = time.time()
        results = google_search(session, keyword, pg)
        dt = time.time() - t0

        if not results:
            if pg == 0:
                log("❌ Sonuç alınamadı")
                return {"success": False, "keyword": keyword, "domain": target_domain, "error": "no_results"}
            break

        log(f"   {len(results)} sonuç ({dt:.1f}s)")
        for i, r in enumerate(results, 1):
            rank = pg * 10 + i
            mark = " ◄◄◄" if target_domain.lower() in r["domain"] else ""
            log(f"   {rank:2d}. [{r['domain'][:30]}] {r['title'][:50]}{mark}")

        # Hedef bul
        for i, r in enumerate(results, 1):
            if target_domain.lower() in r["domain"]:
                global_rank = pg * 10 + i
                target = r
                break

        if target:
            log(f"\n🎯 HEDEF BULUNDU! Sıra: #{global_rank}")
            log(f"   URL: {target['url']}")
            log(f"   Başlık: {target['title']}")
            break

        if pg < MAX_PAGES - 1:
            wait = random.uniform(2.0, 5.0)
            log(f"   Hedef yok, sonraki sayfa ({wait:.1f}s)...")
            interruptible_sleep(wait)

    if is_stopped():
        return {"success": False, "keyword": keyword, "domain": target_domain, "error": "stopped"}

    if not target:
        log(f"\n❌ '{target_domain}' ilk {MAX_PAGES} sayfada bulunamadı!")
        return {"success": False, "keyword": keyword, "domain": target_domain, "error": "not_found"}

    # Google tıklama simülasyonu
    search_url = f"https://www.google.com/search?q={quote(keyword)}&hl=tr"
    log("\n🖱️  Google tıklama simüle ediliyor...")
    simulate_google_click(session, search_url, target["url"])
    interruptible_sleep(random.uniform(0.5, 1.5))

    # Siteyi ziyaret et
    pages = browse_site(session, target["url"], "https://www.google.com/",
                        STAY_SECONDS_MIN, STAY_SECONDS_MAX, INTERNAL_PAGES)

    log(f"\n{'=' * 60}")
    log(f"📊 Sıra #{global_rank} — Başarılı!")
    log(f"{'=' * 60}")

    return {
        "success": True, "keyword": keyword, "domain": target_domain,
        "rank": global_rank, "url": target["url"], "pages": pages,
    }


# ═══════════════════════════════════════════════════════════
#  BAŞLAT
# ═══════════════════════════════════════════════════════════


def main():
    print("\n" + "═" * 60)
    print("  ⚡ SEO Bot Fast — pure requests + 2captcha + proxy")
    print("═" * 60)

    global TWOCAPTCHA_API_KEY
    if not TWOCAPTCHA_API_KEY:
        TWOCAPTCHA_API_KEY = os.environ.get("TWOCAPTCHA_API_KEY", "")
    if TWOCAPTCHA_API_KEY:
        log(f"✅ 2captcha API key: ...{TWOCAPTCHA_API_KEY[-6:]}")
    else:
        log("⚠️  2captcha API key yok — CAPTCHA çözülemez!")
        log("   $env:TWOCAPTCHA_API_KEY='YOUR_KEY' ile ayarlayın")

    # Proxy yükle
    proxy_list = load_proxies()
    if proxy_list:
        log(f"✅ {len(proxy_list)} proxy yüklendi (proxies.txt)")
        shuffle_proxies()
    else:
        log("⚠️  Proxy yok — direkt IP ile çalışılacak")
        log("   proxies.txt dosyasına proxy ekleyin")

    if len(sys.argv) >= 3:
        keyword = sys.argv[1]
        domain = sys.argv[2]
        count = int(sys.argv[3]) if len(sys.argv) >= 4 else 1
    else:
        keyword = input("\n📝 Hedef anahtar kelime: ").strip()
        if not keyword:
            print("❌ Anahtar kelime gerekli!")
            return
        domain = input("🌐 Hedef domain: ").strip()
        if not domain:
            print("❌ Domain gerekli!")
            return
        try:
            count = int(input("🔄 Kaç kez? [1]: ").strip() or "1")
        except ValueError:
            count = 1

    domain = domain.replace("https://", "").replace("http://", "").rstrip("/")
    print()

    results = []
    for i in range(count):
        if count > 1:
            log(f"\n{'─' * 40}")
            log(f"Tur {i + 1}/{count}")
            log(f"{'─' * 40}")

        # Her tur için farklı proxy seç
        proxy = get_next_proxy()
        r = run_bot(keyword, domain, proxy=proxy)
        results.append(r)

        if i < count - 1:
            wait = random.randint(10, 45)
            log(f"⏳ Sonraki tur: {wait}s...")
            interruptible_sleep(wait)

    # Özet
    success = sum(1 for r in results if r.get("success"))
    print(f"\n{'═' * 60}")
    print(f"📊 Toplam: {success}/{count} başarılı")
    if success > 0:
        ranks = [r["rank"] for r in results if r.get("success")]
        print(f"   Sıralamalar: {', '.join(f'#{r}' for r in ranks)}")
        print(f"   Ortalama sıra: #{sum(ranks) / len(ranks):.1f}")
    failed = [r for r in results if not r.get("success")]
    if failed:
        print(f"   Hatalar: {', '.join(r.get('error', '?') for r in failed)}")
    print(f"{'═' * 60}\n")


if __name__ == "__main__":
    main()
