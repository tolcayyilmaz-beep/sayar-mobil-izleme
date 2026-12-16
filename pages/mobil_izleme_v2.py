import os
import json
import time
import select
import hmac
import html
import base64
import hashlib
import requests
import psycopg2
from psycopg2.extras import RealDictCursor
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from datetime import datetime
from zoneinfo import ZoneInfo

# Railway ortam değişkeninden secrets.toml dosyasını sadece yoksa oluştur
if os.environ.get("STREAMLIT_SECRETS") and not os.path.exists(".streamlit/secrets.toml"):
    os.makedirs(".streamlit", exist_ok=True)
    with open(".streamlit/secrets.toml", "w", encoding="utf-8") as f:
        f.write(os.environ["STREAMLIT_SECRETS"])

NTFY_TOPIC = "sayar_yapi_kamyon_2026x"
RAILWAY_DEFAULT_DB_URL = "postgresql://postgres:vRnqPZifPAhgHJkVconMThDtIillFNFN@trolley.proxy.rlwy.net:41607/railway"

AY_ISIMLERI_TR = {
    1: "OCAK",
    2: "ŞUBAT",
    3: "MART",
    4: "NİSAN",
    5: "MAYIS",
    6: "HAZİRAN",
    7: "TEMMUZ",
    8: "AĞUSTOS",
    9: "EYLÜL",
    10: "EKİM",
    11: "KASIM",
    12: "ARALIK"
}


@st.cache_data(show_spinner=False)
def logo_base64_getir(dosya_yolu="logo.png"):
    """Logo dosyasını HTML img etiketi ve page_icon için Base64 formatına çevirir."""
    yol = dosya_yolu if os.path.exists(dosya_yolu) else os.path.join("static", dosya_yolu)
    if os.path.exists(yol):
        ext = os.path.splitext(yol)[1].lower()
        mime = "image/svg+xml" if ext == ".svg" else ("image/jpeg" if ext in (".jpg", ".jpeg") else "image/png")
        with open(yol, "rb") as f:
            encoded = base64.b64encode(f.read()).decode("utf-8")
        return f"data:{mime};base64,{encoded}"
    return None


LOGO_DATA_URI = logo_base64_getir("logo.png")
LOGO_HTML = (
    f'<img src="{LOGO_DATA_URI}" class="brand-logo" alt="Sayar Yapı" title="Menüyü Aç">'
    if LOGO_DATA_URI
    else '<div class="brand-monogram" title="Menüyü Aç">SY</div>'
)

# Sayfa ve Mobil Görünüm Ayarları
st.set_page_config(
    page_title="Sayar Yapı | Canlı Sipariş & Lojistik Radarı",
    page_icon=LOGO_DATA_URI if LOGO_DATA_URI else "🏗️",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# iOS Ana Ekran İkonu + SPA Link Yakalayıcı + Logo Hamburger Menü + Canlı Saat + Akış Yüksekliği + Accordion
logo_hedef_url = ""
try:
    if "LOGO_URL" in st.secrets:
        logo_hedef_url = str(st.secrets["LOGO_URL"]).strip()
except Exception:
    pass

if not logo_hedef_url and LOGO_DATA_URI:
    logo_hedef_url = LOGO_DATA_URI

components.html(
    f"""
    <script>
    (function() {{
        const doc = window.parent.document;
        const win = window.parent;
        const head = doc.head || doc.getElementsByTagName('head')[0];
        if (head) {{
            let vp = doc.querySelector('meta[name="viewport"]');
            if (!vp) {{
                vp = doc.createElement('meta');
                vp.name = 'viewport';
                head.appendChild(vp);
            }}
            vp.setAttribute('content', 'width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no, viewport-fit=cover');
        }}
        const logoUrl = {json.dumps(logo_hedef_url)};
        if (head && logoUrl) {{
            doc.querySelectorAll('link[rel*="apple-touch-icon"]').forEach(el => el.remove());
            const l1 = doc.createElement('link');
            l1.rel = 'apple-touch-icon';
            l1.sizes = '180x180';
            l1.href = logoUrl;
            head.appendChild(l1);
        }}

        function closeHamburgerDrawer() {{
            const drawer = doc.getElementById('sy-hamburger-drawer');
            const backdrop = doc.getElementById('sy-drawer-backdrop');
            if (drawer) drawer.classList.remove('is-open');
            if (backdrop) backdrop.classList.remove('is-open');
        }}

                if (!win.__themeInitDone) {{
            win.__themeInitDone = true;
            function applyTheme(t) {{
                if (t === 'dark') {{
                    doc.documentElement.setAttribute('data-theme', 'dark');
                    doc.body.setAttribute('data-theme', 'dark');
                }} else {{
                    doc.documentElement.removeAttribute('data-theme');
                    doc.body.removeAttribute('data-theme');
                }}
                const btn = doc.getElementById('sy-theme-toggle');
                if (btn) btn.textContent = (t === 'dark') ? '☀️' : '🌙';
            }}
            let savedTheme = 'light';
            try {{ savedTheme = win.localStorage.getItem('sy_theme_v1') || 'light'; }} catch(e) {{}}
            applyTheme(savedTheme);
            win.__syToggleTheme = function() {{
                const cur = doc.documentElement.getAttribute('data-theme') === 'dark' ? 'dark' : 'light';
                const nxt = cur === 'dark' ? 'light' : 'dark';
                try {{ win.localStorage.setItem('sy_theme_v1', nxt); }} catch(e) {{}}
                applyTheme(nxt);
            }};
        }}

        if (!win.__spotlightHooked) {{
            win.__spotlightHooked = true;
            doc.addEventListener('pointermove', function(e) {{
                const card = e.target.closest('details.neo-card, a.kpi-tile');
                if (!card) return;
                const rect = card.getBoundingClientRect();
                card.style.setProperty('--mx', (e.clientX - rect.left) + 'px');
                card.style.setProperty('--my', (e.clientY - rect.top) + 'px');
            }}, {{ passive: true }});
        }}

        if (!win.__logoMenuHooked) {{
            win.__logoMenuHooked = true;
            doc.addEventListener('click', function(e) {{
                                const themeBtn = e.target.closest('#sy-theme-toggle');
                if (themeBtn && win.__syToggleTheme) {{
                    e.preventDefault();
                    e.stopPropagation();
                    win.__syToggleTheme();
                    return;
                }}

                const logoEl = e.target.closest('.brand-logo, .brand-monogram');
                const backdrop = doc.getElementById('sy-drawer-backdrop');
                const drawer = doc.getElementById('sy-hamburger-drawer');

                if (logoEl && drawer && backdrop) {{
                    e.preventDefault();
                    e.stopPropagation();
                    const isOpen = drawer.classList.contains('is-open');
                    drawer.classList.toggle('is-open', !isOpen);
                    backdrop.classList.toggle('is-open', !isOpen);
                    return;
                }}

                if (e.target.closest('#sy-drawer-close') || e.target.id === 'sy-drawer-backdrop') {{
                    closeHamburgerDrawer();
                    return;
                }}

                if (e.target.closest('#sy-hamburger-drawer a[data-spa="1"]')) {{
                    closeHamburgerDrawer();
                }}
            }}, true);

            doc.addEventListener('keydown', function(e) {{
                if (e.key === 'Escape') {{
                    closeHamburgerDrawer();
                }}
            }}, true);
        }}

        const LS_TOKEN_KEY = 'sy_auth_token_v1';
        const CK_TOKEN_KEY = 'sy_auth_token_v1';

        function readTokenStore() {{
            let tok = '';
            try {{
                tok = win.localStorage.getItem(LS_TOKEN_KEY) || '';
            }} catch (e) {{
                console.warn('localStorage okuma hatası:', e);
            }}
            if (!tok) {{
                try {{
                    const m = doc.cookie.match(new RegExp('(?:^|; )' + CK_TOKEN_KEY + '=([^;]*)'));
                    if (m) tok = decodeURIComponent(m[1]);
                }} catch (e) {{
                    console.warn('cookie okuma hatası:', e);
                }}
            }}
            return tok;
        }}

        function writeTokenStore(tok) {{
            try {{
                win.localStorage.setItem(LS_TOKEN_KEY, tok);
            }} catch (e) {{
                console.warn('localStorage yazma hatası:', e);
            }}
            try {{
                const maxAge = 90 * 86400;
                const secureFlag = win.location.protocol === 'https:' ? '; Secure' : '';
                doc.cookie = CK_TOKEN_KEY + '=' + encodeURIComponent(tok) + '; Path=/; Max-Age=' + maxAge + '; SameSite=Lax' + secureFlag;
            }} catch (e) {{
                console.warn('cookie yazma hatası:', e);
            }}
        }}

        function clearTokenStore() {{
            try {{
                win.localStorage.removeItem(LS_TOKEN_KEY);
            }} catch (e) {{
                console.warn('localStorage silme hatası:', e);
            }}
            try {{
                doc.cookie = CK_TOKEN_KEY + '=; Path=/; Max-Age=0; SameSite=Lax';
            }} catch (e) {{
                console.warn('cookie silme hatası:', e);
            }}
        }}

        win.__syWriteToken = writeTokenStore;
        win.__syClearToken = clearTokenStore;

        try {{
            const urlObj = new URL(win.location.href);
            const isLogout = urlObj.searchParams.get('action') === 'logout' || urlObj.searchParams.get('logged_out') === '1';
            const urlTok = urlObj.searchParams.get('token');
            if (isLogout) {{
                clearTokenStore();
                win.__syLoggedOut = true;
                if (urlObj.searchParams.has('logged_out')) {{
                    urlObj.searchParams.delete('logged_out');
                    win.history.replaceState({{}}, '', urlObj.toString());
                }}
            }} else if (urlTok) {{
                win.__syLoggedOut = false;
                writeTokenStore(urlTok);
            }} else if (!win.__syLoggedOut) {{
                const savedTok = readTokenStore();
                if (savedTok) {{
                    urlObj.searchParams.set('token', savedTok);
                    win.history.replaceState({{}}, '', urlObj.toString());
                    win.dispatchEvent(new PopStateEvent('popstate'));
                }}
            }}
        }} catch (e) {{
            console.warn('Token senkronizasyon hatası:', e);
        }}

        if (!win.__spaLinkHooked) {{
            win.__spaLinkHooked = true;
            doc.addEventListener('click', function(e) {{
                const a = e.target.closest('a[data-spa="1"]');
                if (!a) return;
                e.preventDefault();
                const href = a.getAttribute('href');
                if (!href) return;
                if (href.indexOf('action=logout') !== -1) {{
                    clearTokenStore();
                    win.__syLoggedOut = true;
                }}
                win.history.pushState({{}}, '', href);
                win.dispatchEvent(new PopStateEvent('popstate'));
            }}, true);
        }}

        if (!win.__accordionHooked) {{
            win.__accordionHooked = true;
            doc.addEventListener('toggle', function(e) {{
                const target = e.target;
                if (!target || !target.matches || !target.matches('details.neo-card')) return;
                if (target.open) {{
                    doc.querySelectorAll('details.neo-card[open]').forEach(function(other) {{
                        if (other !== target) {{
                            other.open = false;
                        }}
                    }});
                }}
            }}, true);
        }}

        if (!win.__liveClockStarted) {{
            win.__liveClockStarted = true;
            setInterval(function() {{
                const clockEl = doc.getElementById('sy-live-clock');
                if (clockEl) {{
                    const now = new Date();
                    try {{
                        clockEl.textContent = new Intl.DateTimeFormat('tr-TR', {{
                            timeZone: 'Europe/Istanbul',
                            hour: '2-digit',
                            minute: '2-digit',
                            second: '2-digit',
                            hour12: false
                        }}).format(now);
                    }} catch (_) {{
                        const ist = new Date(now.getTime() + (3 * 60 + now.getTimezoneOffset()) * 60000);
                        const hh = String(ist.getHours()).padStart(2, '0');
                        const mm = String(ist.getMinutes()).padStart(2, '0');
                        const ss = String(ist.getSeconds()).padStart(2, '0');
                        clockEl.textContent = hh + ':' + mm + ':' + ss;
                    }}
                }}
            }}, 1000);
        }}

        let __streamHeightRaf = null;
        let __lastStreamTop = -1;
        let __lastStreamVh = -1;
        function updateStreamHeight(force) {{
            if (__streamHeightRaf) {{
                win.cancelAnimationFrame(__streamHeightRaf);
            }}
            __streamHeightRaf = win.requestAnimationFrame(function() {{
                const streamEl = doc.getElementById('sy-scroll-stream');
                if (!streamEl) return;
                const rect = streamEl.getBoundingClientRect();
                const vh = (win.visualViewport && win.visualViewport.height) ? win.visualViewport.height : (win.innerHeight || doc.documentElement.clientHeight);
                const topRounded = Math.round(rect.top);
                if (!force && Math.abs(topRounded - __lastStreamTop) < 3 && Math.abs(vh - __lastStreamVh) < 3) {{
                    return;
                }}
                __lastStreamTop = topRounded;
                __lastStreamVh = vh;
                const avail = Math.max(260, Math.floor(vh - rect.top - 2));
                streamEl.style.height = avail + 'px';
                streamEl.style.maxHeight = avail + 'px';
            }});
        }}

        updateStreamHeight(true);
        setTimeout(function() {{ updateStreamHeight(true); }}, 100);
        setTimeout(function() {{ updateStreamHeight(true); }}, 350);
        setTimeout(function() {{ updateStreamHeight(true); }}, 750);
        if (!win.__streamResizeHooked) {{
            win.__streamResizeHooked = true;
            win.addEventListener('resize', function() {{ updateStreamHeight(true); }});
            win.addEventListener('orientationchange', function() {{ updateStreamHeight(true); }});
            if (win.visualViewport) {{
                win.visualViewport.addEventListener('resize', function() {{ updateStreamHeight(true); }});
            }}
            if (win.ResizeObserver) {{
                const ro = new win.ResizeObserver(function() {{
                    updateStreamHeight(false);
                }});
                ro.observe(doc.body);
            }}
            const obs = new MutationObserver(function(mutations) {{
                for (let i = 0; i < mutations.length; i++) {{
                    const t = mutations[i].target;
                    if (t && t.closest && t.closest('#sy-scroll-stream')) {{
                        continue;
                    }}
                    updateStreamHeight(false);
                    break;
                }}
            }});
            obs.observe(doc.body, {{ childList: true, subtree: true }});
        }}
    }})();
    </script>
    """,
    height=0,
    width=0
)

# ==============================================================================
# DERİNLİKLİ KATMANLAŞMA + GLASSMORPHISM + PARLAK KENARLIK + DOKUNSAL TEPKİ CSS
# ==============================================================================
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@500;600;700;800&family=JetBrains+Mono:wght@600;700;800&display=swap');

:root {
    --bg-canvas: #dce2ea;
    --bg-surface: rgba(244, 246, 249, 0.86);
    --bg-surface-strong: rgba(249, 250, 252, 0.94);
    --ink-primary: #0f172a;
    --ink-secondary: #334155;
    --ink-muted: #64748b;
    --brand-cobalt: #1d4ed8;
    --brand-cyan: #0ea5e9;
    --brand-amber: #f97316;
    --brand-emerald: #10b981;
    --glass-border: rgba(241, 244, 248, 0.82);
    --glass-edge: rgba(15, 23, 42, 0.09);
    --emboss-card:
        0 6px 18px -6px rgba(15, 23, 42, 0.12),
        0 2px 5px -1px rgba(15, 23, 42, 0.06),
        inset 0 1px 0 rgba(248, 250, 252, 0.85),
        inset 0 -1px 0 rgba(15, 23, 42, 0.05);
    --emboss-tile:
        0 8px 22px -8px rgba(29, 78, 216, 0.14),
        0 2px 6px -1px rgba(15, 23, 42, 0.07),
        inset 0 1.5px 0 rgba(248, 250, 252, 0.72),
        inset 0 -1.5px 0 rgba(15, 23, 42, 0.06);
}

/* Streamlit Varsayılan Chrome Gizleme */
header[data-testid="stHeader"],
[data-testid="stToolbar"],
[data-testid="stDecoration"],
[data-testid="stStatusWidget"],
[data-testid="manage-app-button"],
footer,
.stAppDeployButton,
.viewerBadge_container__r5tak,
.viewerBadge_link__qRIco,
div[class*="viewerBadge"],
div[class*="StatusWidget"],
div[class*="profileContainer"],
div[class*="profilePreview"],
a[href*="streamlit.io/cloud"] {
    display: none !important;
    visibility: hidden !important;
    opacity: 0 !important;
    pointer-events: none !important;
}

/* Derinlikli Katmanlaşma: Telemetri Dot-Grid + Mesh Katmanlı Arka Plan */
html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {
    width: 100% !important;
    max-width: 100vw !important;
    overflow-x: hidden !important;
    touch-action: pan-x pan-y !important;
    -webkit-text-size-adjust: 100% !important;
    font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif !important;
    font-variant-numeric: tabular-nums;
    background-color: var(--bg-canvas) !important;
    background-image:
        radial-gradient(circle at 12% 0%, rgba(29, 78, 216, 0.13) 0%, transparent 42%),
        radial-gradient(circle at 90% 4%, rgba(14, 165, 233, 0.14) 0%, transparent 38%),
        radial-gradient(circle at 50% 100%, rgba(16, 185, 129, 0.08) 0%, transparent 48%),
        radial-gradient(rgba(15, 23, 42, 0.045) 1px, transparent 1px) !important;
    background-size: 100% 100%, 100% 100%, 100% 100%, 16px 16px !important;
    background-position: 0 0, 0 0, 0 0, 0 0 !important;
    color: var(--ink-primary) !important;
    -webkit-font-smoothing: antialiased;
}

*, *::before, *::after {
    box-sizing: border-box !important;
}

.block-container {
    max-width: 720px !important;
    margin: 0 auto !important;
    padding: 8px 0.55rem 0px 0.55rem !important;
}

[data-testid="stVerticalBlock"] {
    display: flex !important;
    flex-direction: column !important;
    row-gap: 8px !important;
    column-gap: 0px !important;
}

div[data-testid="stElementContainer"],
div[data-testid="stMarkdown"],
div[data-testid="stMarkdownContainer"] {
    position: relative !important;
    display: block !important;
    width: 100% !important;
    height: auto !important;
    min-height: 0 !important;
    margin: 0 !important;
    padding: 0 !important;
    overflow: visible !important;
}

div[data-testid="stElementContainer"]:has(iframe[height="0"]) {
    display: none !important;
    height: 0 !important;
    margin: 0 !important;
    padding: 0 !important;
}

/* ==========================================================================
   HAMBURGER ÇEKMECE MENÜSÜ (GLASSMORPHISM + İNCE PARLAK KENARLIK)
   ========================================================================== */
.brand-logo, .brand-monogram {
    cursor: pointer !important;
    transition: transform 0.16s cubic-bezier(0.22, 1, 0.36, 1), box-shadow 0.16s ease;
}

.brand-logo:hover, .brand-monogram:hover {
    transform: scale(1.05);
    box-shadow: 0 5px 14px rgba(29, 78, 216, 0.25);
}

.brand-logo:active, .brand-monogram:active {
    transform: scale(0.93);
}

.sy-drawer-backdrop {
    display: none;
    position: fixed;
    inset: 0;
    background: rgba(11, 21, 40, 0.45);
    backdrop-filter: blur(5px);
    -webkit-backdrop-filter: blur(5px);
    z-index: 9998;
}

.sy-drawer-backdrop.is-open {
    display: block;
}

.sy-hamburger-drawer {
    position: fixed;
    top: 6px;
    left: 6px;
    bottom: 6px;
    width: 284px;
    max-width: 84vw;
    border-radius: 16px;
    background: linear-gradient(180deg, rgba(244, 246, 249, 0.88) 0%, rgba(235, 240, 246, 0.86) 100%);
    backdrop-filter: blur(18px) saturate(160%);
    -webkit-backdrop-filter: blur(18px) saturate(160%);
    border: 1px solid rgba(244, 246, 249, 0.88);
    box-shadow:
        12px 0 36px rgba(15, 23, 42, 0.24),
        inset 0 1px 0 rgba(248, 250, 252, 0.72);
    z-index: 9999;
    transform: translateX(-108%);
    transition: transform 0.25s cubic-bezier(0.22, 1, 0.36, 1);
    display: flex;
    flex-direction: column;
    padding: 14px 12px;
    gap: 7px;
    overflow-y: auto;
}

.sy-hamburger-drawer.is-open {
    transform: translateX(0);
}

.sy-drawer-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    padding-bottom: 10px;
    margin-bottom: 2px;
    border-bottom: 1px solid rgba(15, 23, 42, 0.08);
}

.sy-drawer-brand {
    display: flex;
    align-items: center;
    gap: 8px;
    font-size: 13px;
    font-weight: 800;
    color: var(--ink-primary);
}

.sy-drawer-close-btn {
    border: 1px solid rgba(255, 255, 255, 0.9);
    background: rgba(241, 245, 249, 0.85);
    color: var(--ink-secondary);
    border-radius: 9px;
    width: 28px;
    height: 28px;
    font-weight: 800;
    font-size: 12px;
    cursor: pointer;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    box-shadow: 0 2px 5px rgba(15, 23, 42, 0.06);
    transition: transform 0.14s ease;
}

.sy-drawer-close-btn:active {
    transform: scale(0.92);
}

.sy-drawer-role-card {
    background: linear-gradient(135deg, rgba(29, 78, 216, 0.09) 0%, rgba(14, 165, 233, 0.11) 100%);
    border: 1px solid rgba(29, 78, 216, 0.22);
    box-shadow: inset 0 1px 0 rgba(241, 244, 248, 0.82);
    border-radius: 11px;
    padding: 8px 10px;
    margin-bottom: 2px;
}

.sy-drawer-role-lbl {
    font-size: 9px;
    font-weight: 800;
    letter-spacing: 0.45px;
    text-transform: uppercase;
    color: var(--brand-cobalt);
}

.sy-drawer-role-val {
    font-size: 12px;
    font-weight: 800;
    color: var(--ink-primary);
    margin-top: 1px;
}

.sy-drawer-sec-lbl {
    font-size: 9.5px;
    font-weight: 800;
    letter-spacing: 0.4px;
    text-transform: uppercase;
    color: var(--ink-muted);
    padding: 4px 4px 1px 4px;
}

a.sy-drawer-item {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    padding: 9px 10px;
    border-radius: 11px;
    color: var(--ink-primary) !important;
    text-decoration: none !important;
    font-size: 12.2px;
    font-weight: 700;
    background: rgba(241, 244, 248, 0.82);
    border: 1px solid rgba(15, 23, 42, 0.08);
    box-shadow: 0 2px 6px rgba(15, 23, 42, 0.04), inset 0 1px 0 rgba(245, 247, 250, 0.90);
    transition: transform 0.14s ease, box-shadow 0.14s ease, border-color 0.14s ease;
}

a.sy-drawer-item:active {
    transform: scale(0.97);
}

a.sy-drawer-item:hover,
a.sy-drawer-item.is-active {
    background: linear-gradient(180deg, rgba(248, 250, 252, 0.85) 0%, rgba(234, 242, 255, 0.95) 100%);
    border-color: rgba(29, 78, 216, 0.36);
    color: #1d4ed8 !important;
    box-shadow: 0 4px 12px rgba(29, 78, 216, 0.12);
}

a.sy-drawer-item.is-report {
    background: linear-gradient(135deg, #1d4ed8 0%, #0284c7 100%);
    color: #ffffff !important;
    border-color: rgba(255, 255, 255, 0.35);
    box-shadow: 0 6px 16px rgba(29, 78, 216, 0.28), inset 0 1px 0 rgba(255, 255, 255, 0.35);
}

a.sy-drawer-item.is-danger {
    color: #dc2626 !important;
    border-color: rgba(220, 38, 38, 0.22);
    background: rgba(255, 248, 248, 0.9);
}

.sy-drawer-badge {
    font-family: 'JetBrains Mono', monospace;
    font-size: 10px;
    font-weight: 800;
    padding: 1.5px 6px;
    border-radius: 999px;
    background: rgba(15, 23, 42, 0.07);
    color: var(--ink-secondary);
}

a.sy-drawer-item.is-report .sy-drawer-badge {
    background: rgba(255, 255, 255, 0.24);
    color: #ffffff;
}

/* ==========================================================================
   ÜST BAR (GLASSMORPHISM + İNCE PARLAK ÜST KENARLIK + RADAR SHIMMER)
   ========================================================================== */
@keyframes pulseRing {
    0% { transform: scale(0.85); opacity: 0.9; }
    70% { transform: scale(2.15); opacity: 0; }
    100% { transform: scale(2.15); opacity: 0; }
}

@keyframes shimmerSweep {
    0% { background-position: -200% 0; }
    100% { background-position: 200% 0; }
}

@keyframes cardReveal {
    from { opacity: 0; transform: translateY(-4px); }
    to { opacity: 1; transform: translateY(0); }
}

@keyframes cascadeSlideDown {
    0% {
        opacity: 0;
        transform: translateY(-16px) scale(0.985);
    }
    100% {
        opacity: 1;
        transform: translateY(0) scale(1);
    }
}

.sy-stream-cascade .sip-stream > .sip-row-wrap,
.sy-stream-cascade .sip-stream > details.neo-card {
    opacity: 0;
    animation: cascadeSlideDown 0.38s cubic-bezier(0.22, 1, 0.36, 1) forwards;
    animation-delay: calc(var(--stagger-i, 0) * 42ms);
    will-change: transform, opacity;
}

.command-header {
    position: relative;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    background: linear-gradient(180deg, rgba(242, 245, 248, 0.85) 0%, rgba(235, 240, 246, 0.80) 100%);
    backdrop-filter: blur(14px) saturate(150%);
    -webkit-backdrop-filter: blur(14px) saturate(150%);
    border: 1px solid rgba(244, 246, 249, 0.88);
    outline: 1px solid rgba(15, 23, 42, 0.07);
    border-radius: 14px;
    padding: 7px 10px;
    box-shadow: var(--emboss-tile);
    overflow: hidden;
    margin: 0 0 2px 0;
}

.command-header::before {
    content: "";
    position: absolute;
    top: 0;
    left: 12px;
    right: 12px;
    height: 1px;
    background: linear-gradient(90deg, transparent, rgba(248, 250, 252, 0.72), transparent);
    pointer-events: none;
}

.command-header::after {
    content: "";
    position: absolute;
    bottom: 0;
    left: 0;
    right: 0;
    height: 2px;
    background: linear-gradient(90deg, #1d4ed8, #0ea5e9, #10b981, #1d4ed8);
    background-size: 200% 100%;
    animation: shimmerSweep 5s linear infinite;
}

.brand-cluster {
    display: flex;
    align-items: center;
    gap: 9px;
    min-width: 0;
    flex: 1 1 auto;
}

.logo-menu-wrap {
    position: relative;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
}

.logo-menu-badge {
    position: absolute;
    bottom: -2px;
    right: -2px;
    width: 14px;
    height: 14px;
    border-radius: 4px;
    background: linear-gradient(135deg, #1d4ed8 0%, #0284c7 100%);
    color: #ffffff;
    font-size: 8.5px;
    font-weight: 800;
    display: flex;
    align-items: center;
    justify-content: center;
    border: 1.5px solid #ffffff;
    pointer-events: none;
    box-shadow: 0 2px 5px rgba(29, 78, 216, 0.32);
}

.brand-logo {
    width: 34px;
    height: 34px;
    border-radius: 9px;
    object-fit: contain;
    background: #f4f6f9;
    border: 1px solid rgba(15, 23, 42, 0.10);
    padding: 2px;
    flex-shrink: 0;
    box-shadow: 0 3px 8px rgba(15, 23, 42, 0.09);
}

.brand-monogram {
    width: 34px;
    height: 34px;
    border-radius: 9px;
    background: linear-gradient(135deg, #1d4ed8 0%, #0ea5e9 100%);
    color: #ffffff;
    font-weight: 800;
    font-size: 13px;
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
    box-shadow: 0 3px 10px rgba(29, 78, 216, 0.25);
}

.brand-text-wrap {
    min-width: 0;
    flex: 1 1 auto;
}

.brand-title-row {
    display: flex;
    align-items: center;
    gap: 5px;
    min-width: 0;
}

.brand-name {
    font-size: 13.5px;
    font-weight: 800;
    color: var(--ink-primary);
    letter-spacing: -0.2px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}

.live-pill {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    background: rgba(16, 185, 129, 0.14);
    border: 1px solid rgba(16, 185, 129, 0.35);
    color: #047857;
    padding: 1.5px 6px;
    border-radius: 999px;
    font-size: 8px;
    font-weight: 800;
    letter-spacing: 0.35px;
    flex-shrink: 0;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.7);
}

.live-dot-wrap {
    position: relative;
    width: 6px;
    height: 6px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
}

.live-dot-core {
    width: 5px;
    height: 5px;
    border-radius: 50%;
    background-color: #10b981;
}

.live-dot-ring {
    position: absolute;
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background-color: #10b981;
    animation: pulseRing 1.8s cubic-bezier(0.24, 0, 0.38, 1) infinite;
}

.brand-sub-row {
    display: flex;
    align-items: center;
    gap: 4px;
    margin-top: 2px;
    font-size: 9.8px;
    color: var(--ink-muted);
    font-weight: 600;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}

.telemetry-clock {
    font-family: 'JetBrains Mono', monospace;
    font-size: 9.2px;
    font-weight: 700;
    color: var(--brand-cobalt);
    background: rgba(29, 78, 216, 0.09);
    border: 1px solid rgba(29, 78, 216, 0.16);
    padding: 0.5px 5.5px;
    border-radius: 5px;
    flex-shrink: 0;
}

.header-actions {
    display: flex;
    align-items: center;
    gap: 6px;
    flex-shrink: 0;
}

a.cmd-icon-btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 34px;
    height: 34px;
    border-radius: 10px;
    background: linear-gradient(180deg, rgba(245, 247, 250, 0.90) 0%, rgba(238, 243, 250, 0.88) 100%);
    border: 1px solid rgba(245, 247, 250, 0.90);
    outline: 1px solid rgba(15, 23, 42, 0.09);
    color: var(--ink-primary) !important;
    text-decoration: none !important;
    font-size: 16px;
    font-weight: 800;
    box-shadow: 0 3px 8px rgba(15, 23, 42, 0.08), inset 0 1px 0 rgba(248, 250, 252, 0.72);
    transition: transform 0.14s cubic-bezier(0.22, 1, 0.36, 1), box-shadow 0.14s ease;
}

a.cmd-icon-btn.cmd-refresh-btn {
    width: 52px;
    padding: 0 10px;
}

a.cmd-icon-btn:active {
    transform: scale(0.91);
    box-shadow: 0 1px 3px rgba(15, 23, 42, 0.12);
}

/* ==========================================================================
   3'LÜ KOMPAKT GLASSMORPHISM + PARLAK KENARLIKLI KPI KARTLARI
   ========================================================================== */
.kpi-deck {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 6px;
    width: 100%;
    margin: 0 0 2px 0;
}

a.kpi-tile {
    position: relative;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    min-width: 0;
    background: linear-gradient(180deg, rgba(242, 245, 248, 0.85) 0%, rgba(236, 241, 247, 0.80) 100%);
    backdrop-filter: blur(12px) saturate(145%);
    -webkit-backdrop-filter: blur(12px) saturate(145%);
    border: 1px solid rgba(244, 246, 249, 0.88);
    outline: 1px solid rgba(15, 23, 42, 0.08);
    border-radius: 11px;
    padding: 5.5px 7.5px 5px 7.5px;
    text-decoration: none !important;
    box-shadow: var(--emboss-tile);
    overflow: hidden;
    transition: transform 0.15s cubic-bezier(0.22, 1, 0.36, 1), box-shadow 0.15s ease, outline-color 0.15s ease;
}

a.kpi-tile::before {
    content: "";
    position: absolute;
    top: 0;
    left: 6px;
    right: 6px;
    height: 1px;
    background: linear-gradient(90deg, transparent, rgba(248, 250, 252, 0.72), transparent);
}

a.kpi-tile:active {
    transform: scale(0.955);
}

.kpi-tile-top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 3px;
    margin-bottom: 1.5px;
}

.kpi-tag {
    font-size: 9.2px;
    font-weight: 700;
    color: var(--ink-secondary);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}

.kpi-dot-wrap {
    position: relative;
    width: 7px;
    height: 7px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
}

.kpi-badge-dot {
    width: 5.5px;
    height: 5.5px;
    border-radius: 50%;
    position: relative;
    z-index: 1;
}

.kpi-dot-ring {
    position: absolute;
    width: 6.5px;
    height: 6.5px;
    border-radius: 50%;
    animation: pulseRing 1.8s cubic-bezier(0.24, 0, 0.38, 1) infinite;
}

.kpi-tile-mid {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 3px;
}

.kpi-num {
    font-family: 'JetBrains Mono', monospace;
    font-size: 16px;
    font-weight: 800;
    line-height: 1.05;
    color: var(--ink-primary);
    letter-spacing: -0.5px;
}

.kpi-pct {
    font-family: 'JetBrains Mono', monospace;
    font-size: 8.5px;
    font-weight: 700;
    padding: 0.5px 4.5px;
    border-radius: 4px;
    flex-shrink: 0;
}

.kpi-mini-bar {
    width: 100%;
    height: 3px;
    background: rgba(15, 23, 42, 0.08);
    border-radius: 999px;
    margin-top: 3.5px;
    overflow: hidden;
}

.kpi-mini-fill {
    height: 100%;
    border-radius: 999px;
}

.kpi-t-blue .kpi-badge-dot,
.kpi-t-blue .kpi-dot-ring { background: #1d4ed8; }
.kpi-t-blue .kpi-pct { background: rgba(29, 78, 216, 0.10); color: #1d4ed8; }
.kpi-t-blue .kpi-mini-fill { background: linear-gradient(90deg, #1d4ed8, #38bdf8); }

.kpi-t-amber .kpi-badge-dot,
.kpi-t-amber .kpi-dot-ring { background: #f97316; }
.kpi-t-amber .kpi-pct { background: rgba(249, 115, 22, 0.13); color: #c2410c; }
.kpi-t-amber .kpi-mini-fill { background: linear-gradient(90deg, #f97316, #fbbf24); }

.kpi-t-emerald .kpi-badge-dot,
.kpi-t-emerald .kpi-dot-ring { background: #10b981; }
.kpi-t-emerald .kpi-pct { background: rgba(16, 185, 129, 0.12); color: #047857; }
.kpi-t-emerald .kpi-mini-fill { background: linear-gradient(90deg, #10b981, #34d399); }

a.kpi-tile.kpi-selected.kpi-t-blue {
    background: linear-gradient(180deg, rgba(246, 248, 251, 0.92) 0%, rgba(232, 241, 255, 0.92) 100%);
    outline: 1.5px solid #1d4ed8;
    box-shadow: 0 6px 18px -4px rgba(29, 78, 216, 0.24), inset 0 1px 0 rgba(248, 250, 252, 0.72);
}
a.kpi-tile.kpi-selected.kpi-t-amber {
    background: linear-gradient(180deg, rgba(246, 248, 251, 0.92) 0%, rgba(255, 241, 229, 0.92) 100%);
    outline: 1.5px solid #f97316;
    box-shadow: 0 6px 18px -4px rgba(249, 115, 22, 0.24), inset 0 1px 0 rgba(248, 250, 252, 0.72);
}
a.kpi-tile.kpi-selected.kpi-t-emerald {
    background: linear-gradient(180deg, rgba(246, 248, 251, 0.92) 0%, rgba(230, 251, 242, 0.92) 100%);
    outline: 1.5px solid #10b981;
    box-shadow: 0 6px 18px -4px rgba(16, 185, 129, 0.24), inset 0 1px 0 rgba(248, 250, 252, 0.72);
}

/* ==========================================================================
   ARAMA & FİLTRE SATIRI (GLASSMORPHISM + SIFIR ÇAKIŞMA)
   ========================================================================== */
div[data-testid="stHorizontalBlock"]:has(div[data-testid="stPopover"]) {
    position: relative !important;
    display: flex !important;
    flex-direction: row !important;
    flex-wrap: nowrap !important;
    align-items: center !important;
    gap: 6px !important;
    width: 100% !important;
    height: auto !important;
    min-height: 36px !important;
    margin: 2px 0 2px 0 !important;
    padding: 0 !important;
    z-index: 2 !important;
}

div[data-testid="stHorizontalBlock"]:has(div[data-testid="stPopover"]) > div {
    position: relative !important;
    height: auto !important;
    min-height: 0 !important;
    margin: 0 !important;
    padding: 0 !important;
}

div[data-testid="stHorizontalBlock"]:has(div[data-testid="stPopover"]) > div:first-child {
    flex: 1 1 auto !important;
    min-width: 0 !important;
    width: auto !important;
}

div[data-testid="stHorizontalBlock"]:has(div[data-testid="stPopover"]) > div:last-child {
    flex: 0 0 auto !important;
    width: auto !important;
    min-width: 52px !important;
}

div[data-testid="stTextInput"] > div,
div[data-testid="stTextInput"] > div > div {
    min-height: 35px !important;
    height: 35px !important;
}

div[data-testid="stTextInput"] input,
div[data-testid="stTextArea"] textarea {
    background: linear-gradient(180deg, rgba(244, 246, 249, 0.88) 0%, rgba(241, 244, 248, 0.86) 100%) !important;
    backdrop-filter: blur(10px) !important;
    border: 1px solid rgba(245, 247, 250, 0.90) !important;
    outline: 1px solid rgba(15, 23, 42, 0.09) !important;
    border-radius: 10px !important;
    color: var(--ink-primary) !important;
    font-family: 'Plus Jakarta Sans', sans-serif !important;
    font-size: 16px !important;
    font-weight: 500 !important;
    box-shadow: 0 3px 8px rgba(15, 23, 42, 0.05), inset 0 1px 0 rgba(248, 250, 252, 0.72) !important;
}

div[data-testid="stTextInput"] input {
    height: 35px !important;
    padding: 0 10px !important;
}

div[data-testid="stTextInput"] input:focus,
div[data-testid="stTextArea"] textarea:focus {
    outline: 1.5px solid #1d4ed8 !important;
    box-shadow: 0 0 0 3px rgba(29, 78, 216, 0.14) !important;
}

div[data-testid="stPopover"] > button {
    background: linear-gradient(180deg, rgba(244, 246, 249, 0.88) 0%, rgba(241, 245, 251, 0.86) 100%) !important;
    backdrop-filter: blur(10px) !important;
    border: 1px solid rgba(245, 247, 250, 0.90) !important;
    outline: 1px solid rgba(15, 23, 42, 0.09) !important;
    border-radius: 10px !important;
    color: var(--ink-primary) !important;
    height: 35px !important;
    min-height: 35px !important;
    min-width: 52px !important;
    padding: 0 9px !important;
    font-weight: 700 !important;
    font-size: 12.5px !important;
    box-shadow: 0 3px 8px rgba(15, 23, 42, 0.05), inset 0 1px 0 rgba(248, 250, 252, 0.72) !important;
    transition: transform 0.14s ease !important;
}

div[data-testid="stPopover"] > button:active {
    transform: scale(0.94) !important;
}

/* ==========================================================================
   AKIŞ SAYACI ŞERİDİ
   ========================================================================== */
.feed-header-bar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
    padding: 3px 2px 5px 2px;
    border-bottom: 1px solid rgba(15, 23, 42, 0.08);
    font-size: 10.5px;
    color: var(--ink-muted);
    font-weight: 600;
}

.feed-count-pill {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    background: rgba(241, 244, 248, 0.82);
    backdrop-filter: blur(8px);
    border: 1px solid rgba(245, 247, 250, 0.90);
    outline: 1px solid rgba(15, 23, 42, 0.07);
    padding: 1.5px 8px;
    border-radius: 999px;
    color: var(--ink-secondary);
    box-shadow: 0 2px 4px rgba(15, 23, 42, 0.04);
}

.feed-count-pill strong {
    font-family: 'JetBrains Mono', monospace;
    color: var(--ink-primary);
    font-weight: 800;
}

.feed-mode-badge {
    font-size: 9.5px;
    font-weight: 800;
    color: var(--brand-cobalt);
    background: rgba(29, 78, 216, 0.09);
    border: 1px solid rgba(29, 78, 216, 0.18);
    padding: 1.5px 8px;
    border-radius: 999px;
    white-space: nowrap;
}

/* ==========================================================================
   KAYDIRILABİLİR SİPARİŞ LİSTESİ KONTEYNERİ + GLASSMORPHISM KARTLAR + DOKUNSAL TEPKİ
   ========================================================================== */
.sy-scroll-stream {
    overflow-y: auto !important;
    overflow-x: hidden !important;
    -webkit-overflow-scrolling: touch;
    overscroll-behavior-y: contain;
    padding: 2px 1px calc(24px + env(safe-area-inset-bottom, 12px)) 1px;
    min-height: 260px;
    height: calc(100dvh - 188px);
    max-height: calc(100dvh - 188px);
    contain: layout style;
}

.sy-scroll-stream::-webkit-scrollbar {
    width: 4px;
}

.sy-scroll-stream::-webkit-scrollbar-thumb {
    background: rgba(100, 116, 139, 0.28);
    border-radius: 999px;
}

.sip-stream {
    display: flex;
    flex-direction: column;
    gap: 5.5px;
    width: 100%;
    max-width: 100%;
}

.sip-row-wrap {
    display: flex;
    flex-direction: row;
    flex-wrap: nowrap;
    align-items: stretch;
    gap: 5px;
    width: 100%;
    max-width: 100%;
}

details.neo-card {
    position: relative;
    flex: 1 1 auto;
    min-width: 0;
    background: linear-gradient(180deg, #f5f7fa 0%, #eef2f7 100%);
    border: 1px solid rgba(244, 246, 249, 0.95);
    outline: 1px solid rgba(15, 23, 42, 0.08);
    border-left: 3.5px solid var(--accent-color, #1d4ed8);
    border-radius: 11px;
    box-shadow: var(--emboss-card);
    transition: box-shadow 0.16s ease, outline-color 0.16s ease, background-color 0.16s ease;
}

details.neo-card:active {
    background: linear-gradient(180deg, #eef2f7 0%, #e5ebf3 100%);
    outline-color: rgba(29, 78, 216, 0.28);
}

details.neo-card.is-pending-approval {
    background: linear-gradient(180deg, #f7f9fc 0%, #fff7ed 100%);
    outline: 1px solid rgba(249, 115, 22, 0.36);
    box-shadow:
        0 5px 14px -3px rgba(249, 115, 22, 0.18),
        0 1px 2px rgba(15, 23, 42, 0.05),
        inset 0 1px 0 rgba(248, 250, 252, 0.72);
}

details.neo-card[open] {
    outline: 1.5px solid rgba(29, 78, 216, 0.36);
    box-shadow: 0 10px 24px -6px rgba(15, 23, 42, 0.16), inset 0 1px 0 rgba(248, 250, 252, 0.72);
}

details.neo-card > summary {
    list-style: none;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
    padding: 5px 8px;
    cursor: pointer;
    user-select: none;
    min-height: 41px;
    width: 100%;
    transition: background-color 0.14s ease;
}

details.neo-card > summary::-webkit-details-marker {
    display: none;
}

details.neo-card > summary:hover {
    background-color: rgba(241, 245, 251, 0.72);
}

.card-left-rail {
    display: flex;
    align-items: center;
    gap: 6px;
    min-width: 0;
    flex: 1 1 auto;
}

.sip-no-chip {
    display: inline-flex;
    align-items: center;
    gap: 3.5px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 10px;
    font-weight: 800;
    color: var(--ink-primary);
    background: linear-gradient(180deg, #ffffff 0%, #e9eff8 100%);
    border: 1px solid rgba(15, 23, 42, 0.10);
    padding: 2px 5.5px;
    border-radius: 6px;
    box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04), inset 0 1px 0 rgba(248, 250, 252, 0.72);
    flex-shrink: 0;
}

.status-dot {
    width: 5.5px;
    height: 5.5px;
    border-radius: 50%;
    background: var(--accent-color, #1d4ed8);
    flex-shrink: 0;
}

.status-dot.pulse {
    animation: pulseRing 1.8s infinite;
}

.card-main-info {
    min-width: 0;
    flex: 1 1 auto;
}

.card-route-line {
    font-size: 11.8px;
    font-weight: 700;
    color: var(--ink-primary);
    line-height: 1.2;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}

.route-arrow {
    color: var(--brand-cobalt);
    font-weight: 800;
    padding: 0 1px;
}

.card-meta-line {
    display: flex;
    align-items: center;
    gap: 4px;
    margin-top: 1.5px;
    font-size: 9.8px;
    font-weight: 500;
    color: var(--ink-muted);
    line-height: 1.15;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}

.card-meta-site {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
}

.card-meta-date {
    font-family: 'JetBrains Mono', monospace;
    font-size: 9px;
    color: var(--ink-secondary);
    flex-shrink: 0;
}

.card-right-rail {
    display: flex;
    align-items: center;
    gap: 5px;
    flex-shrink: 0;
}

.mini-op-pill {
    font-size: 8.6px;
    font-weight: 800;
    letter-spacing: 0.15px;
    padding: 2px 5.5px;
    border-radius: 5px;
    background: var(--accent-bg, #eff6ff);
    color: var(--accent-color, #1d4ed8);
    border: 1px solid var(--accent-border, rgba(29, 78, 216, 0.22));
    white-space: nowrap;
    max-width: 78px;
    overflow: hidden;
    text-overflow: ellipsis;
}

.neo-chevron {
    width: 18px;
    height: 18px;
    border-radius: 5px;
    background: linear-gradient(180deg, #ffffff 0%, #e9eff8 100%);
    border: 1px solid rgba(15, 23, 42, 0.09);
    color: var(--ink-secondary);
    font-size: 9px;
    font-weight: 800;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
    transition: transform 0.18s ease, background 0.18s ease, color 0.18s ease;
}

details.neo-card[open] .neo-chevron {
    transform: rotate(90deg);
    background: #1d4ed8;
    color: #ffffff;
}

.neo-card-body {
    padding: 8px 9px 9px 9px;
    border-top: 1px dashed rgba(15, 23, 42, 0.10);
    background: rgba(246, 248, 251, 0.92);
    animation: cardReveal 0.18s ease-out;
}

/* Kart Altı Eylem & Telemetri Alt Bilgi Şeridi */
.card-footer-strip {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
    margin-top: 7px;
    padding: 5px 8px;
    border-radius: 8px;
    background: linear-gradient(180deg, #ecf0f6 0%, #eaf0f9 100%);
    border: 1px solid rgba(15, 23, 42, 0.07);
    font-size: 9.8px;
    font-weight: 700;
    color: var(--ink-secondary);
}

.card-footer-meta {
    display: flex;
    align-items: center;
    gap: 5px;
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
}

a.card-footer-cta {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    padding: 3px 8px;
    border-radius: 6px;
    background: linear-gradient(135deg, #f97316 0%, #ea580c 100%);
    color: #ffffff !important;
    text-decoration: none !important;
    font-size: 9.8px;
    font-weight: 800;
    flex-shrink: 0;
    box-shadow: 0 2px 6px rgba(234, 88, 12, 0.28);
    transition: transform 0.13s ease;
}

a.card-footer-cta:active {
    transform: scale(0.94);
}

a.quick-inspect-btn {
    flex: 0 0 40px;
    width: 40px;
    min-height: 41px;
    border-radius: 11px;
    background: linear-gradient(180deg, #fb923c 0%, #ea580c 100%);
    border: 1px solid rgba(255, 255, 255, 0.45);
    outline: 1px solid #c2410c;
    color: #ffffff !important;
    text-decoration: none !important;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 0.5px;
    box-shadow: 0 4px 12px rgba(234, 88, 12, 0.30), inset 0 1px 0 rgba(255, 255, 255, 0.42);
    transition: transform 0.14s cubic-bezier(0.22, 1, 0.36, 1);
}

a.quick-inspect-btn:active {
    transform: scale(0.92);
}

.qi-icon {
    font-size: 12.5px;
    font-weight: 900;
    line-height: 1;
}

.qi-txt {
    font-size: 7.6px;
    font-weight: 800;
    letter-spacing: 0.25px;
    text-transform: uppercase;
}

.pagination-box {
    background: linear-gradient(180deg, rgba(243, 246, 249, 0.86) 0%, rgba(240, 244, 248, 0.84) 100%);
    backdrop-filter: blur(10px);
    border: 1px solid rgba(244, 246, 249, 0.88);
    outline: 1px solid rgba(15, 23, 42, 0.08);
    border-radius: 11px;
    padding: 8px 10px;
    margin-top: 7px;
    text-align: center;
    box-shadow: var(--emboss-card);
}

.pagination-text {
    font-size: 10.5px;
    color: var(--ink-secondary);
    margin-bottom: 5px;
    font-weight: 700;
}

.progress-track {
    width: 100%;
    max-width: 220px;
    height: 4.5px;
    background-color: #e2e8f0;
    border-radius: 999px;
    margin: 0 auto;
    overflow: hidden;
}

.progress-fill {
    height: 100%;
    background: linear-gradient(90deg, #1d4ed8 0%, #0ea5e9 50%, #10b981 100%);
    border-radius: 999px;
}

a.load-more-link {
    display: flex;
    align-items: center;
    justify-content: center;
    width: 100%;
    height: 37px;
    margin-top: 6px;
    border-radius: 11px;
    background: linear-gradient(180deg, rgba(245, 247, 250, 0.90) 0%, rgba(238, 244, 255, 0.90) 100%);
    border: 1px solid rgba(248, 250, 252, 0.85);
    outline: 1px solid rgba(29, 78, 216, 0.26);
    color: #1d4ed8 !important;
    font-size: 12px;
    font-weight: 800;
    text-decoration: none !important;
    box-shadow: var(--emboss-card);
    transition: transform 0.14s ease;
}

a.load-more-link:active {
    transform: scale(0.975);
}

.auto-toast-banner {
    display: flex;
    align-items: center;
    gap: 7px;
    background: linear-gradient(180deg, rgba(236, 253, 245, 0.95) 0%, rgba(209, 250, 229, 0.92) 100%);
    backdrop-filter: blur(8px);
    border: 1px solid #6ee7b7;
    border-left: 4px solid #10b981;
    color: #064e3b;
    border-radius: 10px;
    padding: 5.5px 10px;
    font-size: 11.5px;
    font-weight: 700;
    opacity: 1;
    box-shadow: 0 4px 12px rgba(16, 185, 129, 0.16);
    transition: opacity 0.35s ease;
}

/* ==========================================================================
   DETAY ROZETİ, BİLGİ IZGARASI & ÜRÜN TABLOSU
   ========================================================================== */
.detail-status-strip {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 5px;
    margin-bottom: 6px;
}

.op-status-badge {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    padding: 3px 8px;
    border-radius: 7px;
    color: #ffffff;
    font-size: 10.5px;
    font-weight: 800;
    letter-spacing: 0.2px;
    box-shadow: 0 2px 6px rgba(15, 23, 42, 0.14);
}

.sevk-status-chip {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    font-size: 10.5px;
    font-weight: 700;
    color: var(--ink-secondary);
    background: #e8edf4;
    border: 1px solid rgba(15, 23, 42, 0.08);
    padding: 2.5px 7px;
    border-radius: 7px;
}

.info-matrix {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 5px;
    margin-bottom: 7px;
}

.matrix-cell {
    background: linear-gradient(180deg, #f1f4f8 0%, #eaeff5 100%);
    border: 1px solid rgba(15, 23, 42, 0.07);
    border-radius: 8px;
    padding: 4px 7px;
    min-width: 0;
    box-shadow: inset 0 1px 0 rgba(248, 250, 252, 0.72);
}

.matrix-cell.span-2 {
    grid-column: span 2;
}

.matrix-lbl {
    display: block;
    font-size: 9px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.3px;
    color: var(--ink-muted);
    margin-bottom: 1px;
}

.matrix-val {
    display: block;
    font-size: 11.5px;
    font-weight: 700;
    color: var(--ink-primary);
    word-break: break-word;
}

.matrix-val-red {
    display: block;
    font-size: 11.8px;
    font-weight: 800;
    color: #dc2626;
    word-break: break-word;
}

.matrix-val-navy {
    display: block;
    font-size: 11.5px;
    font-weight: 700;
    color: #1d4ed8;
    word-break: break-word;
}

.neo-table-wrap {
    width: 100%;
    overflow-x: auto;
    border-radius: 9px;
    border: 1px solid rgba(15, 23, 42, 0.10);
}

.urun-table {
    width: 100%;
    border-collapse: collapse;
    font-size: 11.3px;
    background: #f4f6f9;
}

.urun-table th {
    background: linear-gradient(90deg, #0f172a 0%, #1e293b 100%);
    color: #f8fafc;
    text-align: left;
    padding: 5px 7px;
    font-weight: 700;
    font-size: 10px;
    letter-spacing: 0.25px;
}

.urun-table td {
    padding: 5px 7px;
    color: var(--ink-primary);
    border-bottom: 1px solid #eef2f7;
    font-weight: 600;
}

.urun-table tr:last-child td {
    border-bottom: none;
}

.urun-table tr:nth-child(even) td {
    background-color: #eef2f6;
}

.urun-miktar {
    font-family: 'JetBrains Mono', monospace;
    font-weight: 800;
    text-align: right;
    white-space: nowrap;
    color: #1d4ed8 !important;
}

/* ==========================================================================
   YÖNETİCİ TAM EKRAN ONAY İNCELEME KONSOLU (GLASS + PARLAK KENARLIK)
   ========================================================================== */
.review-console {
    background: linear-gradient(180deg, rgba(245, 247, 250, 0.90) 0%, rgba(242, 245, 249, 0.90) 100%);
    backdrop-filter: blur(14px);
    -webkit-backdrop-filter: blur(14px);
    border: 1px solid rgba(245, 247, 250, 0.90);
    outline: 1px solid rgba(249, 115, 22, 0.34);
    border-top: 4px solid #f97316;
    border-radius: 15px;
    padding: 11px;
    margin-top: 4px;
    box-shadow: 0 12px 28px -8px rgba(15, 23, 42, 0.16), inset 0 1px 0 rgba(248, 250, 252, 0.72);
}

.review-console-head {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
    padding-bottom: 8px;
    margin-bottom: 8px;
    border-bottom: 1px solid #eef2f7;
}

.review-console-title {
    display: flex;
    align-items: center;
    gap: 6px;
    font-size: 13.5px;
    font-weight: 800;
    color: var(--ink-primary);
    min-width: 0;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}

.review-id-pill {
    font-family: 'JetBrains Mono', monospace;
    background: #fff7ed;
    color: #ea580c;
    border: 1px solid #fed7aa;
    padding: 1.5px 6px;
    border-radius: 6px;
    font-size: 12px;
}

a.close-review-link {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 28px;
    height: 28px;
    border-radius: 8px;
    background: #e8edf4;
    border: 1px solid rgba(15, 23, 42, 0.1);
    color: var(--ink-secondary) !important;
    font-size: 12.5px;
    font-weight: 800;
    text-decoration: none !important;
    flex-shrink: 0;
    transition: transform 0.13s ease;
}

a.close-review-link:active {
    transform: scale(0.92);
}

.onay-aksiyon-bar {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 6px;
    margin-top: 10px;
    padding-top: 10px;
    border-top: 1px dashed rgba(15, 23, 42, 0.12);
    width: 100%;
}

a.aksiyon-btn {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 4px;
    height: 41px;
    border-radius: 11px;
    font-size: 11.5px;
    font-weight: 800;
    letter-spacing: 0.25px;
    text-decoration: none !important;
    padding: 0 5px;
    white-space: nowrap;
    border: 1px solid rgba(255, 255, 255, 0.35);
    box-shadow: 0 4px 12px rgba(15, 23, 42, 0.16), inset 0 1px 0 rgba(255, 255, 255, 0.38);
    transition: transform 0.14s cubic-bezier(0.22, 1, 0.36, 1);
}

a.aksiyon-btn:active {
    transform: scale(0.95);
}

a.aksiyon-onayla {
    background: linear-gradient(180deg, #10b981 0%, #059669 100%) !important;
    color: #ffffff !important;
}

a.aksiyon-revize {
    background: linear-gradient(180deg, #fbbf24 0%, #f59e0b 100%) !important;
    color: #0f172a !important;
}

a.aksiyon-reddet {
    background: linear-gradient(180deg, #ef4444 0%, #dc2626 100%) !important;
    color: #ffffff !important;
}

/* ==========================================================================
   ÖZET VERİ RAPORU PENCERESİ (ZENGİN BARLAR + KARŞILAŞTIRMA GÖSTERGELERİ)
   ========================================================================== */
.report-console {
    background: linear-gradient(180deg, rgba(244, 246, 249, 0.88) 0%, rgba(239, 243, 248, 0.86) 100%);
    backdrop-filter: blur(14px);
    -webkit-backdrop-filter: blur(14px);
    border: 1px solid rgba(245, 247, 250, 0.90);
    outline: 1px solid rgba(29, 78, 216, 0.22);
    border-top: 4px solid #1d4ed8;
    border-radius: 15px;
    padding: 11px;
    margin-top: 2px;
    box-shadow: var(--emboss-tile);
}

.report-console-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    padding-bottom: 8px;
    margin-bottom: 8px;
    border-bottom: 1px solid rgba(15, 23, 42, 0.08);
}

.report-console-title {
    display: flex;
    align-items: center;
    gap: 7px;
    font-size: 13.5px;
    font-weight: 800;
    color: var(--ink-primary);
}

.report-period-badge {
    font-family: 'JetBrains Mono', monospace;
    font-size: 10.5px;
    font-weight: 800;
    color: #1d4ed8;
    background: rgba(29, 78, 216, 0.09);
    border: 1px solid rgba(29, 78, 216, 0.22);
    padding: 2px 7px;
    border-radius: 6px;
}

/* Özet Karşılaştırma Göstergeleri (3'lü KPI + Oran & Trend + Segment Çubuğu) */
.report-summary-strip {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 6px;
    margin: 6px 0 8px 0;
}

.report-mini-kpi {
    position: relative;
    background: linear-gradient(180deg, #ffffff 0%, #eff3f8 100%);
    border: 1px solid rgba(245, 247, 250, 0.90);
    outline: 1px solid rgba(15, 23, 42, 0.08);
    border-radius: 10px;
    padding: 6.5px 7px;
    text-align: center;
    box-shadow: 0 3px 8px rgba(15, 23, 42, 0.05), inset 0 1px 0 rgba(248, 250, 252, 0.72);
}

.report-mini-lbl {
    font-size: 8.8px;
    font-weight: 800;
    color: var(--ink-muted);
    text-transform: uppercase;
    letter-spacing: 0.25px;
}

.report-mini-val {
    font-family: 'JetBrains Mono', monospace;
    font-size: 15.5px;
    font-weight: 800;
    color: var(--ink-primary);
    margin-top: 1px;
    line-height: 1.15;
}

.report-mini-sub {
    display: inline-block;
    font-family: 'JetBrains Mono', monospace;
    font-size: 8.6px;
    font-weight: 700;
    margin-top: 2.5px;
    padding: 1px 5px;
    border-radius: 999px;
    background: rgba(15, 23, 42, 0.05);
    color: var(--ink-secondary);
}

.report-compare-card {
    background: linear-gradient(180deg, #ffffff 0%, #edf1f7 100%);
    border: 1px solid rgba(245, 247, 250, 0.90);
    outline: 1px solid rgba(29, 78, 216, 0.14);
    border-radius: 11px;
    padding: 8px 10px;
    margin-bottom: 8px;
    box-shadow: 0 3px 10px rgba(15, 23, 42, 0.05);
}

.report-compare-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
    font-size: 10.5px;
    font-weight: 800;
    color: var(--ink-primary);
    margin-bottom: 5px;
}

.report-delta-pill {
    font-family: 'JetBrains Mono', monospace;
    font-size: 9.2px;
    font-weight: 800;
    padding: 1.5px 6px;
    border-radius: 999px;
}

.report-stack-bar {
    display: flex;
    width: 100%;
    height: 8px;
    border-radius: 999px;
    overflow: hidden;
    background: #e2e8f0;
    gap: 1.5px;
}

.report-stack-seg {
    height: 100%;
    transition: width 0.35s ease;
}

.report-stack-legend {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
    margin-top: 5px;
    font-size: 9.5px;
    font-weight: 700;
    color: var(--ink-secondary);
}

.legend-dot {
    display: inline-block;
    width: 7px;
    height: 7px;
    border-radius: 50%;
    margin-right: 4px;
}

/* Zengin Yatay Barlar & Oran Dağılımı Kartları */
.report-section-card {
    background: linear-gradient(180deg, rgba(245, 247, 250, 0.90) 0%, rgba(241, 244, 248, 0.88) 100%);
    border: 1px solid rgba(245, 247, 250, 0.90);
    outline: 1px solid rgba(15, 23, 42, 0.08);
    border-radius: 12px;
    padding: 9px 10px;
    margin-bottom: 8px;
    box-shadow: var(--emboss-card);
}

.report-section-card:last-child {
    margin-bottom: 0;
}

.report-section-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
    padding-bottom: 6px;
    margin-bottom: 7px;
    border-bottom: 1px dashed rgba(15, 23, 42, 0.10);
}

.report-section-title {
    font-size: 11.8px;
    font-weight: 800;
    color: var(--ink-primary);
    letter-spacing: -0.1px;
}

.report-section-sub {
    font-family: 'JetBrains Mono', monospace;
    font-size: 9.5px;
    font-weight: 700;
    color: var(--ink-muted);
}

.report-dist-list {
    display: flex;
    flex-direction: column;
    gap: 6.5px;
}

.report-dist-row {
    display: flex;
    flex-direction: column;
    gap: 3px;
    padding: 4px 6px;
    border-radius: 8px;
    background: rgba(248, 250, 253, 0.75);
    border: 1px solid rgba(15, 23, 42, 0.04);
    transition: transform 0.14s ease, background-color 0.14s ease, border-color 0.14s ease;
}

.report-dist-row:hover {
    background: #f4f6f9;
    border-color: rgba(29, 78, 216, 0.18);
    transform: translateX(2px);
}

.report-dist-row.is-leader {
    background: linear-gradient(90deg, rgba(29, 78, 216, 0.06) 0%, rgba(245, 247, 250, 0.90) 100%);
    border-color: rgba(29, 78, 216, 0.18);
}

.report-dist-top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
    font-size: 11px;
}

.report-dist-name {
    display: flex;
    align-items: center;
    gap: 5px;
    font-weight: 700;
    color: var(--ink-primary);
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
}

.report-rank-chip {
    font-family: 'JetBrains Mono', monospace;
    font-size: 9px;
    font-weight: 800;
    color: var(--ink-secondary);
    background: #eef2f7;
    border-radius: 4px;
    padding: 0.5px 4.5px;
    flex-shrink: 0;
}

.report-dist-row.is-leader .report-rank-chip {
    background: #1d4ed8;
    color: #ffffff;
}

.report-leader-tag {
    font-size: 8px;
    font-weight: 800;
    letter-spacing: 0.3px;
    text-transform: uppercase;
    color: #1d4ed8;
    background: rgba(29, 78, 216, 0.10);
    border: 1px solid rgba(29, 78, 216, 0.22);
    padding: 0.5px 4.5px;
    border-radius: 4px;
    flex-shrink: 0;
}

.report-dist-metrics {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 10.2px;
    font-weight: 800;
    color: var(--ink-secondary);
    flex-shrink: 0;
}

.report-pct-badge {
    font-size: 9.2px;
    font-weight: 800;
    padding: 0.5px 4.5px;
    border-radius: 4px;
    background: rgba(15, 23, 42, 0.06);
    color: var(--ink-primary);
}

.report-bar-track {
    position: relative;
    width: 100%;
    height: 7px;
    background: #e6ecf5;
    border-radius: 999px;
    overflow: hidden;
    box-shadow: inset 0 1px 2px rgba(15, 23, 42, 0.08);
}

.report-bar-fill {
    position: relative;
    height: 100%;
    border-radius: 999px;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.45);
}

.report-bar-fill::after {
    content: "";
    position: absolute;
    inset: 0;
    background: linear-gradient(90deg, transparent 0%, rgba(255, 255, 255, 0.35) 50%, transparent 100%);
}

div[data-testid="stSelectbox"] > div > div {
    background: rgba(245, 247, 250, 0.90) !important;
    border: 1px solid rgba(29, 78, 216, 0.25) !important;
    border-radius: 10px !important;
    font-weight: 700 !important;
    font-size: 12.5px !important;
    box-shadow: 0 2px 6px rgba(15, 23, 42, 0.04) !important;
}

/* ==========================================================================
   MODERN KOMUTA MERKEZİ GİRİŞ EKRANI & BOŞ DURUM
   ========================================================================== */
.login-shell {
    position: relative;
    background: linear-gradient(180deg, rgba(246, 248, 252, 0.90) 0%, rgba(236, 241, 248, 0.86) 100%);
    backdrop-filter: blur(18px) saturate(160%);
    -webkit-backdrop-filter: blur(18px) saturate(160%);
    border: 1px solid rgba(255, 255, 255, 0.92);
    outline: 1px solid rgba(29, 78, 216, 0.16);
    border-radius: 18px;
    padding: 16px 15px 14px 15px;
    margin-top: 10px;
    box-shadow:
        0 18px 38px -12px rgba(15, 23, 42, 0.20),
        0 4px 12px -2px rgba(29, 78, 216, 0.10),
        inset 0 1px 0 rgba(255, 255, 255, 0.95);
    overflow: hidden;
}

.login-shell::before {
    content: "";
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    height: 3px;
    background: linear-gradient(90deg, #1d4ed8, #0ea5e9, #10b981, #1d4ed8);
    background-size: 200% 100%;
    animation: shimmerSweep 5s linear infinite;
}

.login-hero-top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    margin-bottom: 0px;
}

.login-brand-box {
    display: flex;
    align-items: center;
    gap: 11px;
    min-width: 0;
}

.login-brand-box .brand-logo,
.login-brand-box .brand-monogram {
    width: 44px;
    height: 44px;
    border-radius: 12px;
    font-size: 16px;
}

.login-title {
    font-size: 16.5px;
    font-weight: 800;
    color: var(--ink-primary);
    letter-spacing: -0.3px;
    line-height: 1.15;
}

.login-subtitle {
    font-size: 11px;
    font-weight: 600;
    color: var(--ink-muted);
    margin-top: 2px;
}

.login-status-chip {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    padding: 4px 9px;
    border-radius: 999px;
    background: rgba(16, 185, 129, 0.13);
    border: 1px solid rgba(16, 185, 129, 0.34);
    color: #047857;
    font-size: 9.5px;
    font-weight: 800;
    letter-spacing: 0.4px;
    flex-shrink: 0;
}

.login-logout-toast {
    display: flex;
    align-items: center;
    gap: 7px;
    padding: 8px 11px;
    border-radius: 11px;
    background: rgba(16, 185, 129, 0.12);
    border: 1px solid rgba(16, 185, 129, 0.32);
    color: #065f46;
    font-size: 11.2px;
    font-weight: 700;
    margin-bottom: 8px;
}

div[data-testid="stForm"] {
    background: linear-gradient(180deg, rgba(250, 252, 255, 0.94) 0%, rgba(241, 245, 251, 0.90) 100%) !important;
    backdrop-filter: blur(14px) !important;
    border: 1px solid rgba(255, 255, 255, 0.95) !important;
    outline: 1px solid rgba(29, 78, 216, 0.18) !important;
    border-radius: 16px !important;
    padding: 14px !important;
    box-shadow: 0 10px 26px -10px rgba(15, 23, 42, 0.16), inset 0 1px 0 rgba(255, 255, 255, 0.95) !important;
    margin-top: 6px !important;
}

div[data-testid="stForm"] button[kind="primaryFormSubmit"] {
    background: linear-gradient(135deg, #1d4ed8 0%, #0284c7 100%) !important;
    border: 1px solid rgba(255, 255, 255, 0.32) !important;
    border-radius: 11px !important;
    height: 42px !important;
    font-weight: 800 !important;
    font-size: 13.5px !important;
    letter-spacing: 0.2px !important;
    box-shadow: 0 6px 16px rgba(29, 78, 216, 0.28), inset 0 1px 0 rgba(255, 255, 255, 0.35) !important;
    transition: transform 0.14s ease !important;
}

div[data-testid="stForm"] button[kind="primaryFormSubmit"]:active {
    transform: scale(0.98) !important;
}

.empty-state-box {
    background: linear-gradient(180deg, rgba(243, 246, 249, 0.86) 0%, rgba(241, 244, 248, 0.84) 100%);
    backdrop-filter: blur(10px);
    border: 1.5px dashed rgba(29, 78, 216, 0.28);
    border-radius: 15px;
    padding: 22px 14px;
    text-align: center;
    margin: 4px 0;
    box-shadow: var(--emboss-card);
}

.empty-state-icon {
    font-size: 26px;
    margin-bottom: 5px;
}

.empty-state-title {
    font-size: 13.5px;
    font-weight: 800;
    color: var(--ink-primary);
    margin-bottom: 3px;
}

.empty-state-desc {
    font-size: 11.5px;
    color: var(--ink-muted);
}


/* ==========================================================================
   YENİ ÖZET RAPOR WIDGETLARI (GÖRSEL TASARIMA BİREBİR UYUMLU GLASSMORPHISM)
   ========================================================================== */
.pulse-card-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
    margin-bottom: 10px;
}

.pulse-title {
    font-size: 12.2px;
    font-weight: 800;
    color: var(--ink-primary);
    letter-spacing: -0.15px;
}

.pulse-right-icons {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    font-size: 10px;
    color: var(--ink-muted);
}

.pulse-badge-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    display: inline-block;
}

.pulse-chart-grid {
    display: grid;
    grid-template-columns: repeat(7, minmax(0, 1fr));
    gap: 6px;
    align-items: end;
    padding: 4px 2px 2px 2px;
}

.pulse-col {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 4px;
    min-width: 0;
}

.pulse-track {
    width: 100%;
    max-width: 26px;
    height: 92px;
    border-radius: 8px;
    background: linear-gradient(180deg, rgba(226, 232, 240, 0.55) 0%, rgba(241, 245, 249, 0.85) 100%);
    border: 1px solid rgba(255, 255, 255, 0.9);
    box-shadow: inset 0 1px 3px rgba(15, 23, 42, 0.06);
    display: flex;
    flex-direction: column;
    justify-content: flex-end;
    align-items: center;
    padding: 2px;
    overflow: hidden;
}

.pulse-val-lbl {
    font-family: 'JetBrains Mono', monospace;
    font-size: 9.5px;
    font-weight: 800;
    color: var(--ink-secondary);
    margin-bottom: 2px;
    line-height: 1;
}

.pulse-fill {
    width: 100%;
    border-radius: 6px;
    transition: height 0.35s ease;
    box-shadow: 0 2px 6px rgba(15, 23, 42, 0.12), inset 0 1px 0 rgba(255, 255, 255, 0.45);
}

.pulse-day-lbl {
    font-size: 10px;
    font-weight: 700;
    color: var(--ink-secondary);
}

.pulse-col.is-peak .pulse-day-lbl {
    color: #1d4ed8;
    font-weight: 800;
}

/* Şantiye / Şehir Isı Barı (Pill İçinde Etiket + Yüzde) */
.heatbar-list {
    display: flex;
    flex-direction: column;
    gap: 7px;
}

.heatbar-track {
    position: relative;
    width: 100%;
    height: 26px;
    border-radius: 999px;
    background: linear-gradient(180deg, rgba(226, 232, 240, 0.65) 0%, rgba(241, 245, 249, 0.9) 100%);
    border: 1px solid rgba(245, 247, 250, 0.90);
    box-shadow: inset 0 1px 2px rgba(15, 23, 42, 0.07);
    overflow: hidden;
    display: flex;
    align-items: center;
}

.heatbar-fill {
    position: absolute;
    left: 0;
    top: 0;
    bottom: 0;
    border-radius: 999px;
    box-shadow: 0 2px 8px rgba(15, 23, 42, 0.12), inset 0 1px 0 rgba(255, 255, 255, 0.45);
}

.heatbar-label {
    position: relative;
    z-index: 2;
    padding: 0 11px;
    font-size: 10.6px;
    font-weight: 800;
    color: var(--ink-primary);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    max-width: 100%;
    text-shadow: 0 1px 0 rgba(255, 255, 255, 0.65);
}

/* Operasyon Aşamaları 3'lü Kompakt Kart */
.op-stage-grid {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 8px;
    margin-top: 2px;
}

.op-stage-item {
    display: flex;
    flex-direction: column;
    gap: 4px;
    min-width: 0;
}

.op-stage-top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 3px;
}

.op-stage-name {
    font-size: 10.2px;
    font-weight: 700;
    color: var(--ink-primary);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}

.op-stage-cnt {
    font-family: 'JetBrains Mono', monospace;
    font-size: 9.5px;
    font-weight: 800;
    color: var(--ink-secondary);
}

.op-stage-track {
    width: 100%;
    height: 6px;
    border-radius: 999px;
    background: #e2e8f0;
    overflow: hidden;
}

.op-stage-fill {
    height: 100%;
    border-radius: 999px;
}

/* En Yoğun Firmalar & Sipariş Personeli 2 Sütunlu Tablo Kartı */
.dual-density-grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 10px;
}

.dual-density-col {
    display: flex;
    flex-direction: column;
    min-width: 0;
}

.dual-density-col:first-child {
    border-right: 1px dashed rgba(15, 23, 42, 0.12);
    padding-right: 8px;
}

.dual-col-head {
    display: flex;
    align-items: flex-end;
    justify-content: space-between;
    gap: 4px;
    font-size: 9.2px;
    font-weight: 700;
    color: var(--ink-muted);
    padding-bottom: 5px;
    border-bottom: 1px solid rgba(15, 23, 42, 0.08);
    margin-bottom: 3px;
}

.dual-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 4px;
    padding: 5px 0;
    border-bottom: 1px solid rgba(15, 23, 42, 0.06);
    font-size: 10.5px;
}

.dual-row:last-child {
    border-bottom: none;
}

.dual-name {
    font-weight: 800;
    color: var(--ink-primary);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    min-width: 0;
}

.dual-pct {
    font-family: 'JetBrains Mono', monospace;
    font-size: 10.5px;
    font-weight: 800;
    color: var(--ink-secondary);
    flex-shrink: 0;
}

/* ==========================================================================
   KULLANICI & YETKİ YÖNETİMİ KONSOLU
   ========================================================================== */
.user-mgmt-card {
    background: linear-gradient(180deg, rgba(246, 248, 252, 0.94) 0%, rgba(239, 243, 249, 0.90) 100%);
    border: 1px solid rgba(255, 255, 255, 0.92);
    outline: 1px solid rgba(15, 23, 42, 0.08);
    border-radius: 12px;
    padding: 9px 11px;
    margin-bottom: 6px;
    box-shadow: var(--emboss-card);
}

.user-mgmt-card.is-inactive {
    opacity: 0.65;
    border-left: 3.5px solid #94a3b8;
}

.user-mgmt-card.is-admin {
    border-left: 3.5px solid #1d4ed8;
}

.user-mgmt-card.is-user {
    border-left: 3.5px solid #10b981;
}

.user-mgmt-top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
}

.user-mgmt-name {
    font-size: 13px;
    font-weight: 800;
    color: var(--ink-primary);
}

.user-role-pill {
    font-size: 9.2px;
    font-weight: 800;
    padding: 2px 7px;
    border-radius: 999px;
    letter-spacing: 0.3px;
}

.user-role-pill.admin {
    background: rgba(29, 78, 216, 0.12);
    color: #1d4ed8;
    border: 1px solid rgba(29, 78, 216, 0.25);
}

.user-role-pill.user {
    background: rgba(16, 185, 129, 0.12);
    color: #047857;
    border: 1px solid rgba(16, 185, 129, 0.25);
}

.user-perm-tags {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
    margin-top: 6px;
}

.user-perm-tag {
    font-size: 9.5px;
    font-weight: 700;
    padding: 2px 6px;
    border-radius: 6px;
    background: #eef2f7;
    color: var(--ink-secondary);
    border: 1px solid rgba(15, 23, 42, 0.07);
}

.user-perm-tag.on {
    background: rgba(29, 78, 216, 0.08);
    color: #1d4ed8;
    border-color: rgba(29, 78, 216, 0.20);
}

.user-perm-tag.scope {
    background: rgba(249, 115, 22, 0.10);
    color: #c2410c;
    border-color: rgba(249, 115, 22, 0.24);
}

/* Profesyonel Kullanıcı Yönetimi Özet & Online Radar & Tablo Görünümü */
.user-kpi-strip {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 6px;
    margin-bottom: 9px;
}

a.user-kpi-box {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    text-decoration: none !important;
    background: linear-gradient(180deg, #ffffff 0%, #eff4fa 100%);
    border: 1px solid rgba(255, 255, 255, 0.95);
    outline: 1px solid rgba(15, 23, 42, 0.09);
    border-radius: 10px;
    padding: 7px 8px;
    text-align: center;
    box-shadow: 0 3px 8px rgba(15, 23, 42, 0.05), inset 0 1px 0 rgba(255, 255, 255, 0.9);
    transition: transform 0.14s ease, outline-color 0.14s ease, box-shadow 0.14s ease;
    cursor: pointer;
}

a.user-kpi-box:active {
    transform: scale(0.96);
}

a.user-kpi-box.is-selected {
    background: linear-gradient(180deg, #f8fbff 0%, #e4eeff 100%);
    outline: 1.8px solid #1d4ed8;
    box-shadow: 0 6px 16px -4px rgba(29, 78, 216, 0.24), inset 0 1px 0 rgba(255, 255, 255, 0.95);
}

a.user-kpi-box.is-selected.is-online-kpi {
    background: linear-gradient(180deg, #f3fdf9 0%, #dcfce7 100%);
    outline: 1.8px solid #10b981;
    box-shadow: 0 6px 16px -4px rgba(16, 185, 129, 0.26), inset 0 1px 0 rgba(255, 255, 255, 0.95);
}

a.tbl-edit-btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 4px;
    padding: 5px 9px;
    border-radius: 8px;
    background: linear-gradient(180deg, #ffffff 0%, #e8f0fe 100%);
    border: 1px solid rgba(255, 255, 255, 0.95);
    outline: 1px solid rgba(29, 78, 216, 0.26);
    color: #1d4ed8 !important;
    text-decoration: none !important;
    font-size: 10.5px;
    font-weight: 800;
    white-space: nowrap;
    box-shadow: 0 2px 6px rgba(29, 78, 216, 0.10), inset 0 1px 0 rgba(255, 255, 255, 0.9);
    transition: transform 0.13s ease, background 0.13s ease;
}

a.tbl-edit-btn:active {
    transform: scale(0.93);
}

a.tbl-edit-btn.is-editing {
    background: linear-gradient(135deg, #1d4ed8 0%, #0284c7 100%);
    color: #ffffff !important;
    outline-color: #1d4ed8;
}

.user-kpi-lbl {
    font-size: 8.8px;
    font-weight: 800;
    color: var(--ink-muted);
    text-transform: uppercase;
    letter-spacing: 0.3px;
}

.user-kpi-val {
    font-family: 'JetBrains Mono', monospace;
    font-size: 16px;
    font-weight: 800;
    color: var(--ink-primary);
    margin-top: 2px;
    line-height: 1.1;
}

.online-radar-card {
    background: linear-gradient(180deg, rgba(236, 253, 245, 0.88) 0%, rgba(241, 247, 253, 0.90) 100%);
    border: 1px solid rgba(255, 255, 255, 0.94);
    outline: 1px solid rgba(16, 185, 129, 0.28);
    border-left: 3.5px solid #10b981;
    border-radius: 12px;
    padding: 9px 10px;
    margin-bottom: 9px;
    box-shadow: 0 6px 16px -6px rgba(16, 185, 129, 0.18), inset 0 1px 0 rgba(255, 255, 255, 0.9);
}

.online-radar-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
    padding-bottom: 6px;
    margin-bottom: 7px;
    border-bottom: 1px dashed rgba(16, 185, 129, 0.25);
}

.online-radar-title {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 11.5px;
    font-weight: 800;
    color: #065f46;
}

.online-radar-sub {
    font-family: 'JetBrains Mono', monospace;
    font-size: 9px;
    font-weight: 700;
    color: #047857;
    background: rgba(16, 185, 129, 0.14);
    border: 1px solid rgba(16, 185, 129, 0.30);
    padding: 1.5px 7px;
    border-radius: 999px;
}

.online-user-list {
    display: flex;
    flex-direction: column;
    gap: 5px;
}

.online-user-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    background: rgba(255, 255, 255, 0.88);
    border: 1px solid rgba(16, 185, 129, 0.18);
    border-radius: 9px;
    padding: 6px 8px;
    box-shadow: 0 2px 5px rgba(15, 23, 42, 0.04);
}

.online-user-left {
    display: flex;
    align-items: center;
    gap: 8px;
    min-width: 0;
}

.user-avatar-circle {
    position: relative;
    width: 30px;
    height: 30px;
    border-radius: 9px;
    background: linear-gradient(135deg, #1d4ed8 0%, #0ea5e9 100%);
    color: #ffffff;
    font-size: 11px;
    font-weight: 800;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
    box-shadow: 0 2px 6px rgba(29, 78, 216, 0.22);
}

.user-avatar-circle.is-user {
    background: linear-gradient(135deg, #059669 0%, #10b981 100%);
    box-shadow: 0 2px 6px rgba(16, 185, 129, 0.22);
}

.user-avatar-circle.is-inactive {
    background: linear-gradient(135deg, #64748b 0%, #94a3b8 100%);
    box-shadow: none;
}

.avatar-online-dot {
    position: absolute;
    bottom: -2px;
    right: -2px;
    width: 9px;
    height: 9px;
    border-radius: 50%;
    background: #10b981;
    border: 1.5px solid #ffffff;
    box-shadow: 0 0 0 2px rgba(16, 185, 129, 0.25);
}

.online-user-info {
    min-width: 0;
}

.online-user-name {
    font-size: 11.8px;
    font-weight: 800;
    color: var(--ink-primary);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}

.online-user-role {
    font-size: 9.5px;
    font-weight: 600;
    color: var(--ink-muted);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}

.online-user-right {
    display: flex;
    flex-direction: column;
    align-items: flex-end;
    gap: 2px;
    flex-shrink: 0;
}

.online-live-badge {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    font-size: 8.8px;
    font-weight: 800;
    color: #047857;
    background: rgba(16, 185, 129, 0.14);
    border: 1px solid rgba(16, 185, 129, 0.32);
    padding: 1px 6px;
    border-radius: 999px;
}

.online-time-chip {
    font-family: 'JetBrains Mono', monospace;
    font-size: 9.3px;
    font-weight: 700;
    color: var(--ink-secondary);
}

.pro-user-table-wrap {
    width: 100%;
    overflow-x: auto;
    border-radius: 12px;
    border: 1px solid rgba(255, 255, 255, 0.92);
    outline: 1px solid rgba(15, 23, 42, 0.09);
    background: rgba(248, 250, 253, 0.94);
    box-shadow: var(--emboss-card);
    margin-bottom: 8px;
}

.pro-user-table {
    width: 100%;
    border-collapse: collapse;
    font-size: 11px;
}

.pro-user-table th {
    background: linear-gradient(90deg, #0f172a 0%, #1e293b 100%);
    color: #f8fafc;
    text-align: left;
    padding: 7px 8px;
    font-size: 9.5px;
    font-weight: 800;
    letter-spacing: 0.3px;
    text-transform: uppercase;
    white-space: nowrap;
}

.pro-user-table td {
    padding: 7px 8px;
    border-bottom: 1px solid rgba(15, 23, 42, 0.07);
    vertical-align: middle;
}

.pro-user-table tr:last-child td {
    border-bottom: none;
}

.pro-user-table tr:nth-child(even) td {
    background: rgba(238, 243, 250, 0.55);
}

.pro-user-table tr.is-row-online td {
    background: rgba(236, 253, 245, 0.45);
}

.pro-user-table tr.is-row-inactive td {
    opacity: 0.62;
}

.tbl-user-cell {
    display: flex;
    align-items: center;
    gap: 7px;
    min-width: 110px;
}

.tbl-user-meta {
    display: flex;
    flex-direction: column;
    min-width: 0;
}

.tbl-user-title {
    font-size: 11.6px;
    font-weight: 800;
    color: var(--ink-primary);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}

.tbl-user-sub {
    font-size: 9.2px;
    font-weight: 600;
    color: var(--ink-muted);
    white-space: nowrap;
}

.status-badge-online {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    font-size: 9px;
    font-weight: 800;
    color: #047857;
    background: rgba(16, 185, 129, 0.14);
    border: 1px solid rgba(16, 185, 129, 0.35);
    padding: 2px 6.5px;
    border-radius: 999px;
    white-space: nowrap;
}

.status-badge-offline {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    font-size: 9px;
    font-weight: 700;
    color: #475569;
    background: rgba(100, 116, 139, 0.11);
    border: 1px solid rgba(100, 116, 139, 0.22);
    padding: 2px 6.5px;
    border-radius: 999px;
    white-space: nowrap;
}

.status-badge-passive {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    font-size: 9px;
    font-weight: 800;
    color: #b91c1c;
    background: rgba(239, 68, 68, 0.11);
    border: 1px solid rgba(239, 68, 68, 0.25);
    padding: 2px 6.5px;
    border-radius: 999px;
    white-space: nowrap;
}

.login-ts-box {
    display: flex;
    flex-direction: column;
    gap: 1px;
    white-space: nowrap;
}

.login-ts-main {
    font-family: 'JetBrains Mono', monospace;
    font-size: 10px;
    font-weight: 800;
    color: var(--ink-primary);
}

.login-ts-rel {
    font-size: 8.8px;
    font-weight: 600;
    color: var(--ink-muted);
}


/* ==========================================================================
   ULTRAMODERN OBSIDIAN DARK MODE + MESH AURA + BENTO + BOTTOM DOCK + ISLAND
   ========================================================================== */
html[data-theme="dark"], body[data-theme="dark"] {
    --bg-canvas: #070B14;
    --bg-surface: rgba(15, 23, 42, 0.78);
    --bg-surface-strong: rgba(15, 23, 42, 0.92);
    --ink-primary: #f1f5f9;
    --ink-secondary: #cbd5e1;
    --ink-muted: #94a3b8;
    --brand-cobalt: #38bdf8;
    --brand-cyan: #22d3ee;
    --glass-border: rgba(255, 255, 255, 0.09);
    --glass-edge: rgba(255, 255, 255, 0.06);
    --emboss-card:
        0 10px 26px -8px rgba(0, 0, 0, 0.65),
        0 2px 6px -1px rgba(0, 0, 0, 0.4),
        inset 0 1px 0 rgba(255, 255, 255, 0.08);
    --emboss-tile:
        0 10px 28px -8px rgba(2, 132, 199, 0.22),
        0 2px 8px -1px rgba(0, 0, 0, 0.5),
        inset 0 1px 0 rgba(255, 255, 255, 0.10);
}

html[data-theme="dark"] .stApp,
html[data-theme="dark"] [data-testid="stAppViewContainer"],
html[data-theme="dark"] [data-testid="stMain"] {
    background-color: #070B14 !important;
    background-image:
        radial-gradient(circle at 14% 0%, rgba(29, 78, 216, 0.24) 0%, transparent 45%),
        radial-gradient(circle at 88% 5%, rgba(14, 165, 233, 0.20) 0%, transparent 40%),
        radial-gradient(circle at 50% 100%, rgba(16, 185, 129, 0.12) 0%, transparent 50%),
        radial-gradient(rgba(148, 163, 184, 0.08) 1px, transparent 1px) !important;
}

html[data-theme="dark"] .command-header,
html[data-theme="dark"] a.kpi-tile,
html[data-theme="dark"] .report-console,
html[data-theme="dark"] .review-console,
html[data-theme="dark"] .report-section-card,
html[data-theme="dark"] .report-mini-kpi,
html[data-theme="dark"] .report-compare-card,
html[data-theme="dark"] .pagination-box,
html[data-theme="dark"] .empty-state-box,
html[data-theme="dark"] .login-shell,
html[data-theme="dark"] a.user-kpi-box,
html[data-theme="dark"] .pro-user-table-wrap {
    background: linear-gradient(180deg, rgba(15, 23, 42, 0.84) 0%, rgba(10, 16, 30, 0.88) 100%) !important;
    border-color: rgba(255, 255, 255, 0.09) !important;
    outline-color: rgba(56, 189, 248, 0.14) !important;
}

html[data-theme="dark"] .sy-hamburger-drawer {
    background: linear-gradient(180deg, rgba(15, 23, 42, 0.94) 0%, rgba(7, 11, 20, 0.96) 100%) !important;
    border-color: rgba(255, 255, 255, 0.10) !important;
}

html[data-theme="dark"] a.sy-drawer-item {
    background: rgba(30, 41, 59, 0.72) !important;
    border-color: rgba(255, 255, 255, 0.08) !important;
    color: #f1f5f9 !important;
}

html[data-theme="dark"] details.neo-card {
    background: linear-gradient(180deg, rgba(17, 25, 45, 0.92) 0%, rgba(12, 19, 35, 0.95) 100%) !important;
    border-color: rgba(255, 255, 255, 0.08) !important;
    outline-color: rgba(255, 255, 255, 0.06) !important;
}

html[data-theme="dark"] details.neo-card.is-pending-approval {
    background: linear-gradient(180deg, rgba(30, 22, 18, 0.94) 0%, rgba(22, 15, 12, 0.96) 100%) !important;
    outline-color: rgba(249, 115, 22, 0.45) !important;
    box-shadow: 0 0 22px -6px rgba(249, 115, 22, 0.32) !important;
}

html[data-theme="dark"] details.neo-card > summary:hover {
    background-color: rgba(30, 41, 59, 0.65) !important;
}

html[data-theme="dark"] .neo-card-body {
    background: rgba(9, 14, 26, 0.88) !important;
    border-top-color: rgba(255, 255, 255, 0.08) !important;
}

html[data-theme="dark"] .matrix-cell,
html[data-theme="dark"] .card-footer-strip,
html[data-theme="dark"] .sip-no-chip,
html[data-theme="dark"] .neo-chevron,
html[data-theme="dark"] a.cmd-icon-btn,
html[data-theme="dark"] button.cmd-icon-btn,
html[data-theme="dark"] .feed-count-pill,
html[data-theme="dark"] .sevk-status-chip {
    background: rgba(30, 41, 59, 0.82) !important;
    border-color: rgba(255, 255, 255, 0.09) !important;
    color: #e2e8f0 !important;
}

html[data-theme="dark"] .urun-table {
    background: #0f172a !important;
}
html[data-theme="dark"] .urun-table td {
    border-bottom-color: rgba(255, 255, 255, 0.06) !important;
    color: #e2e8f0 !important;
}
html[data-theme="dark"] .urun-table tr:nth-child(even) td {
    background-color: rgba(30, 41, 59, 0.55) !important;
}

html[data-theme="dark"] div[data-testid="stTextInput"] input,
html[data-theme="dark"] div[data-testid="stTextArea"] textarea,
html[data-theme="dark"] div[data-testid="stPopover"] > button,
html[data-theme="dark"] div[data-testid="stSelectbox"] > div > div {
    background: rgba(15, 23, 42, 0.88) !important;
    border-color: rgba(255, 255, 255, 0.10) !important;
    color: #f8fafc !important;
}

html[data-theme="dark"] .kpi-t-blue { box-shadow: 0 0 22px -8px rgba(56, 189, 248, 0.35), var(--emboss-tile) !important; }
html[data-theme="dark"] .kpi-t-amber { box-shadow: 0 0 22px -8px rgba(249, 115, 22, 0.38), var(--emboss-tile) !important; }
html[data-theme="dark"] .kpi-t-emerald { box-shadow: 0 0 22px -8px rgba(16, 185, 129, 0.35), var(--emboss-tile) !important; }

/* Mesh Aura Ambient Glow on Header */
.command-header.aura-alert {
    box-shadow: 0 8px 28px -6px rgba(249, 115, 22, 0.28), var(--emboss-tile) !important;
    border-color: rgba(249, 115, 22, 0.35) !important;
}
.command-header.aura-calm {
    box-shadow: 0 8px 28px -6px rgba(16, 185, 129, 0.20), var(--emboss-tile) !important;
}

/* Theme Toggle Button */
button.cmd-icon-btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 34px;
    height: 34px;
    border-radius: 10px;
    background: linear-gradient(180deg, rgba(245, 247, 250, 0.90) 0%, rgba(238, 243, 250, 0.88) 100%);
    border: 1px solid rgba(245, 247, 250, 0.90);
    outline: 1px solid rgba(15, 23, 42, 0.09);
    color: var(--ink-primary);
    font-size: 15px;
    cursor: pointer;
    box-shadow: 0 3px 8px rgba(15, 23, 42, 0.08), inset 0 1px 0 rgba(248, 250, 252, 0.72);
    transition: transform 0.14s ease;
}
button.cmd-icon-btn:active { transform: scale(0.91); }

/* Bento Sparkline SVG inside KPI Tile */
.kpi-sparkline-svg {
    width: 100%;
    height: 16px;
    margin-top: 3px;
    display: block;
    overflow: visible;
}

/* Dynamic Island Telemetry Pill */
@keyframes islandExpand {
    0% { transform: scale(0.92); opacity: 0.7; }
    50% { transform: scale(1.03); opacity: 1; }
    100% { transform: scale(1); opacity: 1; }
}
.sy-dynamic-island {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 3px 10px;
    border-radius: 999px;
    background: #0b1120;
    color: #f8fafc;
    border: 1px solid rgba(56, 189, 248, 0.35);
    box-shadow: 0 4px 14px rgba(2, 6, 23, 0.28), inset 0 1px 0 rgba(255, 255, 255, 0.14);
    font-size: 9.5px;
    font-weight: 800;
    letter-spacing: 0.25px;
    animation: islandExpand 0.35s cubic-bezier(0.22, 1, 0.36, 1);
    max-width: 100%;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
}
.sy-dynamic-island.is-alert {
    border-color: rgba(249, 115, 22, 0.65);
    box-shadow: 0 0 18px rgba(249, 115, 22, 0.35), inset 0 1px 0 rgba(255, 255, 255, 0.18);
}
.sy-island-clock {
    font-family: 'JetBrains Mono', monospace;
    color: #38bdf8;
    font-size: 9.2px;
}

/* Spotlight Border Hover/Touch Effect */
details.neo-card::after,
a.kpi-tile::after {
    content: "";
    position: absolute;
    inset: 0;
    border-radius: inherit;
    pointer-events: none;
    background: radial-gradient(180px circle at var(--mx, 50%) var(--my, 50%), rgba(56, 189, 248, 0.16), transparent 70%);
    opacity: 0;
    transition: opacity 0.22s ease;
}
details.neo-card:hover::after,
a.kpi-tile:hover::after {
    opacity: 1;
}

/* Skeleton Shimmer Loader */
@keyframes skeletonPulse {
    0% { background-position: -200% 0; }
    100% { background-position: 200% 0; }
}
.sy-skeleton-card {
    height: 46px;
    border-radius: 11px;
    background: linear-gradient(90deg, rgba(226, 232, 240, 0.55) 25%, rgba(248, 250, 252, 0.85) 50%, rgba(226, 232, 240, 0.55) 75%);
    background-size: 200% 100%;
    animation: skeletonPulse 1.5s infinite linear;
    margin-bottom: 6px;
}
html[data-theme="dark"] .sy-skeleton-card {
    background: linear-gradient(90deg, rgba(15, 23, 42, 0.7) 25%, rgba(30, 41, 59, 0.9) 50%, rgba(15, 23, 42, 0.7) 75%);
    background-size: 200% 100%;
}

/* Floating Native Bottom Navigation Dock */
.sy-bottom-dock {
    position: fixed;
    bottom: calc(10px + env(safe-area-inset-bottom, 0px));
    left: 50%;
    transform: translateX(-50%);
    z-index: 9990;
    display: flex;
    align-items: center;
    gap: 4px;
    padding: 5px 7px;
    border-radius: 999px;
    background: rgba(15, 23, 42, 0.86);
    backdrop-filter: blur(18px) saturate(170%);
    -webkit-backdrop-filter: blur(18px) saturate(170%);
    border: 1px solid rgba(255, 255, 255, 0.14);
    box-shadow: 0 12px 32px rgba(2, 6, 23, 0.36), inset 0 1px 0 rgba(255, 255, 255, 0.16);
}
a.sy-dock-item {
    position: relative;
    display: inline-flex;
    align-items: center;
    gap: 5px;
    padding: 7px 12px;
    border-radius: 999px;
    color: #cbd5e1 !important;
    text-decoration: none !important;
    font-size: 11px;
    font-weight: 700;
    white-space: nowrap;
    transition: background 0.18s ease, color 0.18s ease, transform 0.14s ease;
}
a.sy-dock-item:active { transform: scale(0.93); }
a.sy-dock-item.is-active {
    background: linear-gradient(135deg, #1d4ed8 0%, #0ea5e9 100%);
    color: #ffffff !important;
    box-shadow: 0 4px 14px rgba(14, 165, 233, 0.38);
}
.sy-dock-badge {
    font-family: 'JetBrains Mono', monospace;
    font-size: 9px;
    font-weight: 800;
    padding: 1px 5px;
    border-radius: 999px;
    background: #f97316;
    color: #ffffff;
    box-shadow: 0 0 10px rgba(249, 115, 22, 0.6);
}
.sy-scroll-stream {
    padding-bottom: calc(74px + env(safe-area-inset-bottom, 16px)) !important;
}

@media (max-width: 380px) {
    .block-container {
        padding-left: 0.4rem !important;
        padding-right: 0.4rem !important;
    }
    .kpi-num { font-size: 14.5px; }
    .kpi-tag { font-size: 8.6px; }
    .mini-op-pill { display: none; }
    .brand-name { font-size: 12.5px; }
}
</style>
""", unsafe_allow_html=True)


def md_temizle(metin):
    return str(metin or "-").replace("*", "").replace("_", " ").replace("`", "").strip()


def durum_metni_formatla(durum_val):
    metin = str(durum_val or "-").strip()
    if not metin or metin == "-":
        return "-"
    tr_upper = metin.replace("i", "İ").replace("ı", "I").upper()
    if tr_upper in ("SEVK EDİLDİ", "İPTAL", "İPTAL EDİLDİ"):
        return tr_upper
    return metin


def donem_etiketi_cikar(tarih_val):
    """Sipariş tarihinden (YYYY-MM-DD, DD.MM.YYYY vb.) (yil, ay, 'KASIM-2026') üretir."""
    if pd.isna(tarih_val):
        return None
    s = str(tarih_val).strip()
    if not s or s.lower() in ("none", "nan", "nat", "-"):
        return None

    dt = None
    if len(s) >= 10 and s[4] in ("-", "/") and s[7] in ("-", "/"):
        dt = pd.to_datetime(s[:10], format="%Y-%m-%d" if s[4] == "-" else "%Y/%m/%d", errors="coerce")
    if dt is None or pd.isna(dt):
        dt = pd.to_datetime(s, dayfirst=True, errors="coerce")
    if pd.isna(dt):
        return None

    yil = int(dt.year)
    ay = int(dt.month)
    etiket = f"{AY_ISIMLERI_TR.get(ay, str(ay))}-{yil}"
    return (yil, ay, etiket)


def get_postgres_url() -> str:
    env_url = os.environ.get("DATABASE_URL", "").strip()
    if env_url:
        return env_url.replace("postgres://", "postgresql://", 1)
    try:
        secret_url = str(st.secrets.get("DATABASE_URL") or st.secrets.get("RAILWAY_DATABASE_URL") or "").strip()
        if secret_url:
            return secret_url.replace("postgres://", "postgresql://", 1)
    except Exception:
        pass
    return RAILWAY_DEFAULT_DB_URL


def get_pg_connection():
    conn = psycopg2.connect(get_postgres_url(), connect_timeout=10)
    conn.autocommit = False
    return conn


def _imza_anahtari():
    try:
        if "DB_SECRET_KEY" in st.secrets and str(st.secrets["DB_SECRET_KEY"]).strip():
            return str(st.secrets["DB_SECRET_KEY"]).encode("utf-8")
        if "APP_PASSWORD" in st.secrets and str(st.secrets["APP_PASSWORD"]).strip():
            return str(st.secrets["APP_PASSWORD"]).encode("utf-8")
    except Exception:
        pass
    env_key = os.environ.get("DB_SECRET_KEY") or os.environ.get("APP_PASSWORD") or "sayar_yapi_fallback_secret_2026"
    return str(env_key).encode("utf-8")


def onay_kararini_veritabanina_yaz(siparis_no: int, karar: str, aciklama: str = ""):
    """Yönetici onay/revize/red kararını doğrudan PostgreSQL siparisler tablosuna işler."""
    zaman = datetime.now(ZoneInfo("Europe/Istanbul")).strftime("%Y-%m-%d %H:%M:%S")
    not_ek = aciklama.strip()

    conn = get_pg_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SELECT notlar FROM siparisler WHERE siparis_no = %s", (int(siparis_no),))
            row = cur.fetchone()
            if not row:
                raise RuntimeError(f"Sipariş #{siparis_no} veritabanında bulunamadı.")

            if not_ek:
                mevcut_not = str(row.get("notlar") or "").strip()
                etiket = f"[Mobil {karar} - {zaman}]: {not_ek}"
                yeni_not = f"{mevcut_not}\n{etiket}".strip() if mevcut_not else etiket
                cur.execute(
                    "UPDATE siparisler SET operasyon = %s, notlar = %s WHERE siparis_no = %s",
                    (karar, yeni_not, int(siparis_no))
                )
            else:
                cur.execute(
                    "UPDATE siparisler SET operasyon = %s WHERE siparis_no = %s",
                    (karar, int(siparis_no))
                )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def onay_ntfy_gonder(siparis_no: int, firma: str, musteri: str, karar: str, aciklama: str = ""):
    """Yönetici kararını ntfy kanalına anlık bildirim olarak gönderir."""
    try:
        ikon_tag = "white_check_mark" if karar == "ONAYLANDI" else ("warning" if karar == "REVİZE İSTENDİ" else "no_entry")
        baslik = f"Siparis #{siparis_no} - {karar}"
        mesaj_satirlar = [
            f"Karar: {karar}",
            f"Firma: {firma or '-'}",
            f"Musteri: {musteri or '-'}"
        ]
        if aciklama and aciklama.strip():
            mesaj_satirlar.append(f"Not: {aciklama.strip()}")

        mesaj = "\n".join(mesaj_satirlar)
        headers = {
            "Title": baslik.encode("utf-8").decode("latin-1", errors="ignore"),
            "Priority": "high",
            "Tags": ikon_tag
        }
        requests.post(
            f"https://ntfy.sh/{NTFY_TOPIC}",
            data=mesaj.encode("utf-8"),
            headers=headers,
            timeout=2
        )
    except Exception:
        pass


# ==============================================================================
# VERİTABANI TABANLI KULLANICI & YETKİ YÖNETİMİ + KALICI OTURUM JETONU
# ==============================================================================
def sifre_hashle(duz_sifre: str, salt_hex: str = None) -> str:
    """PBKDF2-HMAC-SHA256 ile güvenli tuzlanmış şifre özeti üretir."""
    if not salt_hex:
        salt_hex = os.urandom(16).hex()
    dk = hashlib.pbkdf2_hmac(
        "sha256",
        str(duz_sifre).encode("utf-8"),
        bytes.fromhex(salt_hex),
        120_000
    )
    return f"pbkdf2_sha256${salt_hex}${dk.hex()}"


def sifre_dogrula(duz_sifre: str, kayitli_hash: str) -> bool:
    try:
        if not kayitli_hash or "$" not in kayitli_hash:
            return hmac.compare_digest(str(duz_sifre), str(kayitli_hash or ""))
        parcalar = kayitli_hash.split("$")
        if len(parcalar) != 3 or parcalar[0] != "pbkdf2_sha256":
            return False
        _, salt_hex, beklenen_hex = parcalar
        hesaplanan = sifre_hashle(duz_sifre, salt_hex).split("$")[2]
        return hmac.compare_digest(hesaplanan, beklenen_hex)
    except Exception:
        return False


def kullanici_tablosunu_hazirla():
    """online_kullanicilar tablosunu oluşturur, eksik sütunları tamamlar ve boşsa secrets'tan ilk aktarımı yapar."""
    conn = get_pg_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS online_kullanicilar (
                    id SERIAL PRIMARY KEY,
                    kullanici_adi VARCHAR(120) UNIQUE NOT NULL,
                    sifre_hash TEXT NOT NULL,
                    yetki VARCHAR(20) NOT NULL DEFAULT 'KULLANICI',
                    onay_verebilir BOOLEAN NOT NULL DEFAULT FALSE,
                    tum_siparisleri_gorebilir BOOLEAN NOT NULL DEFAULT FALSE,
                    kapsam_tipi VARCHAR(30) NOT NULL DEFAULT 'TUMU',
                    kapsam_deger VARCHAR(150),
                    rapor_gorebilir BOOLEAN NOT NULL DEFAULT FALSE,
                    aktif BOOLEAN NOT NULL DEFAULT TRUE,
                    olusturulma_tarihi TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
            """)
            # Mevcut eski tablo varsa eksik sütunları güvenle ekle
            ek_sutunlar = [
                "ALTER TABLE online_kullanicilar ADD COLUMN IF NOT EXISTS yetki VARCHAR(20) NOT NULL DEFAULT 'KULLANICI'",
                "ALTER TABLE online_kullanicilar ADD COLUMN IF NOT EXISTS onay_verebilir BOOLEAN NOT NULL DEFAULT FALSE",
                "ALTER TABLE online_kullanicilar ADD COLUMN IF NOT EXISTS tum_siparisleri_gorebilir BOOLEAN NOT NULL DEFAULT FALSE",
                "ALTER TABLE online_kullanicilar ADD COLUMN IF NOT EXISTS kapsam_tipi VARCHAR(30) NOT NULL DEFAULT 'TUMU'",
                "ALTER TABLE online_kullanicilar ADD COLUMN IF NOT EXISTS kapsam_deger VARCHAR(150)",
                "ALTER TABLE online_kullanicilar ADD COLUMN IF NOT EXISTS rapor_gorebilir BOOLEAN NOT NULL DEFAULT FALSE",
                "ALTER TABLE online_kullanicilar ADD COLUMN IF NOT EXISTS aktif BOOLEAN NOT NULL DEFAULT TRUE",
                "ALTER TABLE online_kullanicilar ADD COLUMN IF NOT EXISTS son_giris_tarihi TIMESTAMP",
                "ALTER TABLE online_kullanicilar ADD COLUMN IF NOT EXISTS son_gorulme_tarihi TIMESTAMP"
            ]
            for ddl in ek_sutunlar:
                cur.execute(ddl)

            cur.execute("SELECT COUNT(*) AS sayi FROM online_kullanicilar")
            sayi = int(cur.fetchone()["sayi"])
            if sayi == 0:
                # İlk kurulum: st.secrets içindeki mevcut hesapları otomatik aktar
                try:
                    app_pw = str(st.secrets.get("APP_PASSWORD") or "").strip()
                except Exception:
                    app_pw = ""
                if app_pw:
                    cur.execute("""
                        INSERT INTO online_kullanicilar
                        (kullanici_adi, sifre_hash, yetki, onay_verebilir, tum_siparisleri_gorebilir, kapsam_tipi, kapsam_deger, rapor_gorebilir, aktif)
                        VALUES (%s, %s, 'YONETICI', TRUE, TRUE, 'TUMU', NULL, TRUE, TRUE)
                        ON CONFLICT (kullanici_adi) DO NOTHING
                    """, ("Yönetici", sifre_hashle(app_pw)))

                try:
                    musteri_map = st.secrets.get("MUSTERI_SIFRELERI") or {}
                except Exception:
                    musteri_map = {}
                for m_adi, m_pw in musteri_map.items():
                    m_pw_str = str(m_pw or "").strip()
                    if m_pw_str:
                        cur.execute("""
                            INSERT INTO online_kullanicilar
                            (kullanici_adi, sifre_hash, yetki, onay_verebilir, tum_siparisleri_gorebilir, kapsam_tipi, kapsam_deger, rapor_gorebilir, aktif)
                            VALUES (%s, %s, 'KULLANICI', FALSE, FALSE, 'MUSTERI', %s, FALSE, TRUE)
                            ON CONFLICT (kullanici_adi) DO NOTHING
                        """, (str(m_adi).strip(), sifre_hashle(m_pw_str), str(m_adi).strip()))

                try:
                    veren_map = st.secrets.get("SIPARIS_VEREN_SIFRELERI") or {}
                except Exception:
                    veren_map = {}
                for v_adi, v_pw in veren_map.items():
                    v_pw_str = str(v_pw or "").strip()
                    if v_pw_str:
                        cur.execute("""
                            INSERT INTO online_kullanicilar
                            (kullanici_adi, sifre_hash, yetki, onay_verebilir, tum_siparisleri_gorebilir, kapsam_tipi, kapsam_deger, rapor_gorebilir, aktif)
                            VALUES (%s, %s, 'KULLANICI', FALSE, FALSE, 'SIPARIS_VEREN', %s, FALSE, TRUE)
                            ON CONFLICT (kullanici_adi) DO NOTHING
                        """, (str(v_adi).strip(), sifre_hashle(v_pw_str), str(v_adi).strip()))
        conn.commit()
    except Exception:
        conn.rollback()
    finally:
        conn.close()


@st.cache_data(ttl=20, show_spinner=False)
def kullanicilari_getir():
    """Veritabanındaki tüm kullanıcı kayıtlarını döner."""
    kullanici_tablosunu_hazirla()
    conn = get_pg_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("""
                SELECT id, kullanici_adi, sifre_hash, yetki,
                       onay_verebilir, tum_siparisleri_gorebilir,
                       kapsam_tipi, kapsam_deger, rapor_gorebilir,
                       aktif, olusturulma_tarihi,
                       son_giris_tarihi, son_gorulme_tarihi
                FROM online_kullanicilar
                ORDER BY
                    (CASE WHEN son_gorulme_tarihi IS NOT NULL AND son_gorulme_tarihi >= ((CURRENT_TIMESTAMP AT TIME ZONE 'Europe/Istanbul') - INTERVAL '3 minutes') THEN 0 ELSE 1 END),
                    (CASE WHEN yetki = 'YONETICI' THEN 0 ELSE 1 END),
                    kullanici_adi ASC
            """)
            return [dict(r) for r in cur.fetchall()]
    finally:
        conn.close()


def kullanici_aktivite_guncelle(kullanici_id, kullanici_adi: str, giris_yapildi: bool = False):
    """Kullanıcının son giriş saatini ve canlı çevrimiçi kalp atışını (son_gorulme_tarihi) günceller."""
    try:
        kullanici_tablosunu_hazirla()
        now_ist_naive = datetime.now(ZoneInfo("Europe/Istanbul")).replace(tzinfo=None)
        conn = get_pg_connection()
        try:
            with conn.cursor() as cur:
                if giris_yapildi:
                    if kullanici_id and int(kullanici_id) > 0:
                        cur.execute(
                            "UPDATE online_kullanicilar SET son_giris_tarihi = %s, son_gorulme_tarihi = %s WHERE id = %s",
                            (now_ist_naive, now_ist_naive, int(kullanici_id))
                        )
                    elif kullanici_adi:
                        cur.execute(
                            "UPDATE online_kullanicilar SET son_giris_tarihi = %s, son_gorulme_tarihi = %s WHERE LOWER(kullanici_adi) = LOWER(%s)",
                            (now_ist_naive, now_ist_naive, str(kullanici_adi).strip())
                        )
                else:
                    if kullanici_id and int(kullanici_id) > 0:
                        cur.execute(
                            "UPDATE online_kullanicilar SET son_gorulme_tarihi = %s WHERE id = %s",
                            (now_ist_naive, int(kullanici_id))
                        )
                    elif kullanici_adi:
                        cur.execute(
                            "UPDATE online_kullanicilar SET son_gorulme_tarihi = %s WHERE LOWER(kullanici_adi) = LOWER(%s)",
                            (now_ist_naive, str(kullanici_adi).strip())
                        )
            conn.commit()
        except Exception:
            conn.rollback()
        finally:
            conn.close()
        if giris_yapildi:
            kullanicilari_getir.clear()
    except Exception:
        pass


def kullanici_cikis_kaydet(kullanici_id, kullanici_adi: str):
    """Güvenli çıkış yapıldığında kullanıcıyı anında çevrimdışı durumuna çeker."""
    try:
        conn = get_pg_connection()
        try:
            with conn.cursor() as cur:
                if kullanici_id and int(kullanici_id) > 0:
                    cur.execute("UPDATE online_kullanicilar SET son_gorulme_tarihi = NULL WHERE id = %s", (int(kullanici_id),))
                elif kullanici_adi:
                    cur.execute("UPDATE online_kullanicilar SET son_gorulme_tarihi = NULL WHERE LOWER(kullanici_adi) = LOWER(%s)", (str(kullanici_adi).strip(),))
            conn.commit()
        except Exception:
            conn.rollback()
        finally:
            conn.close()
        kullanicilari_getir.clear()
    except Exception:
        pass


def kullanici_online_bilgisi(k_item: dict, simdi_ist: datetime) -> dict:
    """Kullanıcının çevrimiçi (son 3 dk aktif) olup olmadığını ve son giriş saati etiketlerini hesaplar."""
    son_giris_raw = k_item.get("son_giris_tarihi")
    son_gorulme_raw = k_item.get("son_gorulme_tarihi")

    def to_naive_dt(val):
        if val is None or pd.isna(val):
            return None
        if isinstance(val, datetime):
            return val.replace(tzinfo=None)
        parsed = pd.to_datetime(val, errors="coerce")
        if pd.isna(parsed):
            return None
        return parsed.to_pydatetime().replace(tzinfo=None)

    dt_giris = to_naive_dt(son_giris_raw)
    dt_gorulme = to_naive_dt(son_gorulme_raw)

    online_mi = False
    if k_item.get("aktif", True) and dt_gorulme is not None:
        fark_sn = (simdi_ist - dt_gorulme).total_seconds()
        if -30 <= fark_sn <= 180:
            online_mi = True

    if dt_giris is not None:
        saat_str = dt_giris.strftime("%H:%M")
        tarih_str = dt_giris.strftime("%d.%m.%Y")
        if dt_giris.date() == simdi_ist.date():
            giris_ana = f"Bugün {saat_str}"
        else:
            giris_ana = f"{dt_giris.strftime('%d.%m')} {saat_str}"

        gecen_sn = max(0, int((simdi_ist - dt_giris).total_seconds()))
        if gecen_sn < 60:
            giris_goreli = "Az önce giriş yaptı"
        elif gecen_sn < 3600:
            giris_goreli = f"{gecen_sn // 60} dk önce"
        elif gecen_sn < 86400:
            giris_goreli = f"{gecen_sn // 3600} sa önce"
        else:
            giris_goreli = f"{gecen_sn // 86400} gün önce ({tarih_str})"
    else:
        giris_ana = "Henüz giriş yok"
        giris_goreli = "-"

    return {
        "online": online_mi,
        "giris_ana": giris_ana,
        "giris_goreli": giris_goreli,
        "dt_gorulme": dt_gorulme
    }


def kullanici_ekle(
    kullanici_adi: str,
    sifre: str,
    yetki: str,
    onay_verebilir: bool,
    tum_siparisleri_gorebilir: bool,
    kapsam_tipi: str,
    kapsam_deger: str,
    rapor_gorebilir: bool
):
    ad = str(kullanici_adi or "").strip()
    pw = str(sifre or "").strip()
    if not ad or not pw:
        raise ValueError("Kullanıcı adı ve şifre boş bırakılamaz.")

    if yetki == "YONETICI":
        onay_verebilir = True
        tum_siparisleri_gorebilir = True
        kapsam_tipi = "TUMU"
        kapsam_deger = None
        rapor_gorebilir = True
    else:
        if tum_siparisleri_gorebilir:
            kapsam_tipi = "TUMU"
            kapsam_deger = None
        else:
            kapsam_deger = str(kapsam_deger or "").strip() or None
            if kapsam_tipi not in ("FIRMA", "SIPARIS_VEREN", "MUSTERI") or not kapsam_deger:
                raise ValueError("Tüm siparişleri göremeyen kullanıcı için Firma, Sipariş Veren veya Müşteri seçilmelidir.")

    conn = get_pg_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO online_kullanicilar
                (kullanici_adi, sifre_hash, yetki, onay_verebilir, tum_siparisleri_gorebilir, kapsam_tipi, kapsam_deger, rapor_gorebilir, aktif)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, TRUE)
            """, (
                ad,
                sifre_hashle(pw),
                yetki,
                bool(onay_verebilir),
                bool(tum_siparisleri_gorebilir),
                kapsam_tipi,
                kapsam_deger,
                bool(rapor_gorebilir)
            ))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    kullanicilari_getir.clear()


def kullanici_guncelle(
    kullanici_id: int,
    kullanici_adi: str,
    yeni_sifre: str,
    yetki: str,
    onay_verebilir: bool,
    tum_siparisleri_gorebilir: bool,
    kapsam_tipi: str,
    kapsam_deger: str,
    rapor_gorebilir: bool,
    aktif: bool
):
    ad = str(kullanici_adi or "").strip()
    if not ad:
        raise ValueError("Kullanıcı adı boş bırakılamaz.")

    if yetki == "YONETICI":
        onay_verebilir = True
        tum_siparisleri_gorebilir = True
        kapsam_tipi = "TUMU"
        kapsam_deger = None
        rapor_gorebilir = True
    else:
        if tum_siparisleri_gorebilir:
            kapsam_tipi = "TUMU"
            kapsam_deger = None
        else:
            kapsam_deger = str(kapsam_deger or "").strip() or None
            if kapsam_tipi not in ("FIRMA", "SIPARIS_VEREN", "MUSTERI") or not kapsam_deger:
                raise ValueError("Tüm siparişleri göremeyen kullanıcı için Firma, Sipariş Veren veya Müşteri seçilmelidir.")

    conn = get_pg_connection()
    try:
        with conn.cursor() as cur:
            if yeni_sifre and str(yeni_sifre).strip():
                cur.execute("""
                    UPDATE online_kullanicilar
                    SET kullanici_adi = %s,
                        sifre_hash = %s,
                        yetki = %s,
                        onay_verebilir = %s,
                        tum_siparisleri_gorebilir = %s,
                        kapsam_tipi = %s,
                        kapsam_deger = %s,
                        rapor_gorebilir = %s,
                        aktif = %s
                    WHERE id = %s
                """, (
                    ad,
                    sifre_hashle(str(yeni_sifre).strip()),
                    yetki,
                    bool(onay_verebilir),
                    bool(tum_siparisleri_gorebilir),
                    kapsam_tipi,
                    kapsam_deger,
                    bool(rapor_gorebilir),
                    bool(aktif),
                    int(kullanici_id)
                ))
            else:
                cur.execute("""
                    UPDATE online_kullanicilar
                    SET kullanici_adi = %s,
                        yetki = %s,
                        onay_verebilir = %s,
                        tum_siparisleri_gorebilir = %s,
                        kapsam_tipi = %s,
                        kapsam_deger = %s,
                        rapor_gorebilir = %s,
                        aktif = %s
                    WHERE id = %s
                """, (
                    ad,
                    yetki,
                    bool(onay_verebilir),
                    bool(tum_siparisleri_gorebilir),
                    kapsam_tipi,
                    kapsam_deger,
                    bool(rapor_gorebilir),
                    bool(aktif),
                    int(kullanici_id)
                ))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    kullanicilari_getir.clear()


def kullanici_sil(kullanici_id: int):
    conn = get_pg_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM online_kullanicilar WHERE id = %s", (int(kullanici_id),))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    kullanicilari_getir.clear()


def oturum_yetkilerini_yukle(k_row: dict):
    """Kullanıcı kaydından oturum yetki bayraklarını doldurur."""
    yetki = str(k_row.get("yetki") or "KULLANICI").upper()
    yonetici_mi = (yetki == "YONETICI")
    st.session_state.authenticated = True
    st.session_state.kullanici_id = k_row.get("id")
    st.session_state.kullanici_adi = str(k_row.get("kullanici_adi") or "Kullanıcı")
    st.session_state.yetki_tipi = "YONETICI" if yonetici_mi else "KULLANICI"
    st.session_state.onay_verebilir = True if yonetici_mi else bool(k_row.get("onay_verebilir"))
    st.session_state.tum_siparisleri_gorebilir = True if yonetici_mi else bool(k_row.get("tum_siparisleri_gorebilir"))
    st.session_state.kapsam_tipi = "TUMU" if (yonetici_mi or st.session_state.tum_siparisleri_gorebilir) else str(k_row.get("kapsam_tipi") or "TUMU").upper()
    st.session_state.kapsam_deger = None if st.session_state.kapsam_tipi == "TUMU" else str(k_row.get("kapsam_deger") or "").strip()
    st.session_state.rapor_gorebilir = True if yonetici_mi else bool(k_row.get("rapor_gorebilir"))
    # Geriye dönük uyumluluk alanları
    st.session_state.yetki_deger = st.session_state.kapsam_deger


# Kalıcı Oturum Jetonu (Beni Hatırla - localStorage + Cookie + URL Senkronize) Oluşturma ve Doğrulama
def token_olustur(kullanici_id, kullanici_adi, gun=90):
    exp = int(time.time()) + (gun * 86400)
    payload_json = json.dumps(
        {"v": 2, "uid": kullanici_id, "uname": kullanici_adi, "exp": exp},
        separators=(",", ":")
    ).encode("utf-8")
    payload_b64 = base64.urlsafe_b64encode(payload_json).decode("utf-8").rstrip("=")
    sig = hmac.new(_imza_anahtari(), payload_b64.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{payload_b64}.{sig}"


def token_dogrula(token_str):
    try:
        if not token_str or "." not in token_str:
            return None
        payload_b64, sig = token_str.strip().split(".", 1)
        expected_sig = hmac.new(_imza_anahtari(), payload_b64.encode("utf-8"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected_sig):
            return None
        padded = payload_b64 + "=" * (-len(payload_b64) % 4)
        data = json.loads(base64.urlsafe_b64decode(padded.encode("utf-8")).decode("utf-8"))
        if int(data.get("exp", 0)) <= int(time.time()):
            return None

        # v2 veritabanı kullanıcısı doğrulaması (pasife alınan kullanıcı otomatik düşer)
        if data.get("v") == 2:
            uid = data.get("uid")
            uname = str(data.get("uname") or "").strip()
            if uid == 0:
                return {
                    "id": 0,
                    "kullanici_adi": uname or "Yönetici",
                    "yetki": "YONETICI",
                    "onay_verebilir": True,
                    "tum_siparisleri_gorebilir": True,
                    "kapsam_tipi": "TUMU",
                    "kapsam_deger": None,
                    "rapor_gorebilir": True,
                    "aktif": True
                }
            for k in kullanicilari_getir():
                if k.get("aktif") and (k.get("id") == uid or str(k.get("kullanici_adi") or "").strip().lower() == uname.lower()):
                    return k
            return None

        # Eski v1 token desteği
        tip = data.get("tip")
        deger = data.get("deger")
        if tip == "YONETICI":
            return {
                "id": 0,
                "kullanici_adi": "Yönetici",
                "yetki": "YONETICI",
                "onay_verebilir": True,
                "tum_siparisleri_gorebilir": True,
                "kapsam_tipi": "TUMU",
                "kapsam_deger": None,
                "rapor_gorebilir": True,
                "aktif": True
            }
        elif tip in ("MUSTERI", "SIPARIS_VEREN"):
            return {
                "id": 0,
                "kullanici_adi": str(deger or "Kullanıcı"),
                "yetki": "KULLANICI",
                "onay_verebilir": False,
                "tum_siparisleri_gorebilir": False,
                "kapsam_tipi": tip,
                "kapsam_deger": deger,
                "rapor_gorebilir": False,
                "aktif": True
            }
    except Exception:
        pass
    return None


def _browser_token_yaz_js(token_degeri: str):
    """Token değerini hem localStorage hem de 90 günlük kalıcı çereze doğrudan yazar."""
    components.html(
        f"""
        <script>
        (function() {{
            const tok = {json.dumps(token_degeri)};
            const win = window.parent;
            const doc = win.document;
            win.__syLoggedOut = false;
            if (win.__syWriteToken) {{
                win.__syWriteToken(tok);
            }} else {{
                try {{ win.localStorage.setItem('sy_auth_token_v1', tok); }} catch (e) {{}}
                try {{
                    const maxAge = 90 * 86400;
                    const secureFlag = win.location.protocol === 'https:' ? '; Secure' : '';
                    doc.cookie = 'sy_auth_token_v1=' + encodeURIComponent(tok) + '; Path=/; Max-Age=' + maxAge + '; SameSite=Lax' + secureFlag;
                }} catch (e) {{}}
            }}
        }})();
        </script>
        """,
        height=0,
        width=0
    )


def _browser_token_sil_js():
    """Token değerini hem localStorage hem de çerezden temizler."""
    components.html(
        """
        <script>
        (function() {
            const win = window.parent;
            const doc = win.document;
            win.__syLoggedOut = true;
            if (win.__syClearToken) {
                win.__syClearToken();
            }
            try { win.localStorage.removeItem('sy_auth_token_v1'); } catch (e) {}
            try {
                const secureFlag = win.location.protocol === 'https:' ? '; Secure' : '';
                doc.cookie = 'sy_auth_token_v1=; Path=/; Max-Age=0; Expires=Thu, 01 Jan 1970 00:00:00 GMT; SameSite=Lax' + secureFlag;
                doc.cookie = 'sy_auth_token_v1=; Max-Age=0; Expires=Thu, 01 Jan 1970 00:00:00 GMT';
            } catch (e) {}
        })();
        </script>
        """,
        height=0,
        width=0
    )


# 1. Veritabanı Tabanlı Kullanıcı Adı & Şifre + Beni Hatırla Kontrolü
def check_password():
    if "authenticated" not in st.session_state:
        st.session_state.authenticated = False
        st.session_state.kullanici_id = None
        st.session_state.kullanici_adi = ""
        st.session_state.yetki_tipi = None
        st.session_state.yetki_deger = None
        st.session_state.onay_verebilir = False
        st.session_state.tum_siparisleri_gorebilir = False
        st.session_state.kapsam_tipi = "TUMU"
        st.session_state.kapsam_deger = None
        st.session_state.rapor_gorebilir = False
        st.session_state.active_token = ""
    if "login_fail_count" not in st.session_state:
        st.session_state.login_fail_count = 0
    if "login_lock_until" not in st.session_state:
        st.session_state.login_lock_until = 0.0
    if "logout_notice" not in st.session_state:
        st.session_state.logout_notice = False

    if "logged_out_block_cookie" not in st.session_state:
        st.session_state.logged_out_block_cookie = ""

    if st.query_params.get("action") == "logout":
        if st.session_state.get("authenticated"):
            kullanici_cikis_kaydet(st.session_state.get("kullanici_id"), st.session_state.get("kullanici_adi", ""))
        eski_tok = st.session_state.get("active_token", "") or str(st.query_params.get("token", "") or "").strip()
        if not eski_tok:
            try:
                if hasattr(st, "context") and hasattr(st.context, "cookies"):
                    eski_tok = str(st.context.cookies.get("sy_auth_token_v1", "") or "").strip()
            except Exception:
                pass
        st.session_state.logged_out_block_cookie = eski_tok
        st.session_state.authenticated = False
        st.session_state.kullanici_id = None
        st.session_state.kullanici_adi = ""
        st.session_state.yetki_tipi = None
        st.session_state.yetki_deger = None
        st.session_state.onay_verebilir = False
        st.session_state.tum_siparisleri_gorebilir = False
        st.session_state.kapsam_tipi = "TUMU"
        st.session_state.kapsam_deger = None
        st.session_state.rapor_gorebilir = False
        st.session_state.active_token = ""
        st.session_state.onay_inceleme_sip_no = None
        st.session_state.rapor_acik = False
        st.session_state.kullanicilar_acik = False
        st.session_state.ilk_giris_animasyonu_yapildi = False
        st.session_state.logout_notice = True
        st.query_params.clear()
        st.query_params["logged_out"] = "1"
        st.rerun()

    if st.query_params.get("logged_out") == "1":
        _browser_token_sil_js()
        st.query_params.pop("logged_out", None)

    url_token = str(st.query_params.get("token", "") or "").strip()

    # Streamlit st.context.cookies üzerinden sunucu tarafı çerez yedek okuması (Android PWA / WebView uyumu)
    cookie_token = ""
    try:
        if hasattr(st, "context") and hasattr(st.context, "cookies"):
            cookie_token = str(st.context.cookies.get("sy_auth_token_v1", "") or "").strip()
    except Exception:
        cookie_token = ""

    # Çıkış yapılmış token çerezde henüz silinmemişse yoksay
    if cookie_token and cookie_token == st.session_state.get("logged_out_block_cookie", ""):
        cookie_token = ""
        _browser_token_sil_js()

    if not st.session_state.authenticated:
        aday_token = url_token or cookie_token or st.session_state.get("active_token", "")
        if aday_token:
            k_kayit = token_dogrula(aday_token)
            if k_kayit:
                oturum_yetkilerini_yukle(k_kayit)
                kullanici_aktivite_guncelle(k_kayit.get("id"), k_kayit.get("kullanici_adi", ""), giris_yapildi=True)
                st.session_state.active_token = aday_token
                st.session_state.logout_notice = False
                if not url_token:
                    st.query_params["token"] = aday_token
                _browser_token_yaz_js(aday_token)
            else:
                st.session_state.active_token = ""
                if "token" in st.query_params:
                    st.query_params.pop("token", None)
                _browser_token_sil_js()
    elif st.session_state.get("active_token"):
        if not url_token:
            st.query_params["token"] = st.session_state.active_token
        if not cookie_token:
            _browser_token_yaz_js(st.session_state.active_token)

    if not st.session_state.authenticated:
        logout_html = ""
        if st.session_state.get("logout_notice"):
            logout_html = '<div class="login-logout-toast">✓ Oturum güvenli şekilde kapatıldı ve cihaz jetonu temizlendi.</div>'
            st.session_state.logout_notice = False

        st.markdown(
            f'<div class="login-shell">'
            f'{logout_html}'
            f'<div class="login-hero-top">'
            f'<div class="login-brand-box">'
            f'{LOGO_HTML}'
            f'<div>'
            f'<div class="login-title">SAYAR YAPI</div>'
            f'<div class="login-subtitle">Sipariş & Sevkiyat Kontrol Paneli</div>'
            f'</div>'
            f'</div>'
            f'<span class="login-status-chip"><span class="live-dot-wrap"><span class="live-dot-ring"></span><span class="live-dot-core"></span></span>SSL AKTİF</span>'
            f'</div>'
            f'</div>',
            unsafe_allow_html=True
        )

        kalan_kilit = int(st.session_state.login_lock_until - time.time())
        if kalan_kilit > 0:
            st.warning(f"Çok fazla hatalı deneme yapıldı. Güvenlik nedeniyle {kalan_kilit} saniye bekleyiniz.")

        with st.form("login_form", clear_on_submit=False):
            k_adi_input = st.text_input(
                "Kullanıcı Adı",
                placeholder="Kullanıcı adınızı giriniz (veya boş bırakıp şifre ile girin)...",
                disabled=(kalan_kilit > 0)
            )
            pin = st.text_input(
                "Şifre",
                type="password",
                placeholder="Şifrenizi giriniz...",
                disabled=(kalan_kilit > 0)
            )
            beni_hatirla = st.checkbox("Bu cihazda oturumu açık tut", value=True)
            giris_yapildi = st.form_submit_button(
                "🔐 Güvenli Bağlantı Kur",
                use_container_width=True,
                type="primary",
                disabled=(kalan_kilit > 0)
            )

        if giris_yapildi and kalan_kilit <= 0:
            girilen_ad = (k_adi_input or "").strip()
            girilen_pin = (pin or "").strip()
            eslesen_kullanici = None

            if girilen_pin:
                try:
                    tum_kullanicilar = kullanicilari_getir()
                except Exception:
                    tum_kullanicilar = []

                aktif_kullanicilar = [k for k in tum_kullanicilar if k.get("aktif")]

                if girilen_ad:
                    for k in aktif_kullanicilar:
                        if str(k.get("kullanici_adi") or "").strip().lower() == girilen_ad.lower():
                            if sifre_dogrula(girilen_pin, k.get("sifre_hash", "")):
                                eslesen_kullanici = k
                            break
                else:
                    # Geriye dönük uyumluluk: sadece şifre girilirse benzersiz eşleşen kullanıcıyı bul
                    uyusanlar = [k for k in aktif_kullanicilar if sifre_dogrula(girilen_pin, k.get("sifre_hash", ""))]
                    if len(uyusanlar) == 1:
                        eslesen_kullanici = uyusanlar[0]

                # Acil durum / ilk geçiş koruması: st.secrets["APP_PASSWORD"] her zaman yedek yönetici olarak çalışır
                if not eslesen_kullanici:
                    try:
                        master_pw = str(st.secrets.get("APP_PASSWORD") or "").strip()
                    except Exception:
                        master_pw = ""
                    if master_pw and hmac.compare_digest(girilen_pin, master_pw):
                        if not girilen_ad or girilen_ad.lower() in ("yönetici", "yonetici", "admin"):
                            eslesen_kullanici = {
                                "id": 0,
                                "kullanici_adi": girilen_ad or "Yönetici",
                                "yetki": "YONETICI",
                                "onay_verebilir": True,
                                "tum_siparisleri_gorebilir": True,
                                "kapsam_tipi": "TUMU",
                                "kapsam_deger": None,
                                "rapor_gorebilir": True,
                                "aktif": True
                            }

            if eslesen_kullanici:
                st.session_state.logged_out_block_cookie = ""
                oturum_yetkilerini_yukle(eslesen_kullanici)
                kullanici_aktivite_guncelle(eslesen_kullanici.get("id"), eslesen_kullanici.get("kullanici_adi", ""), giris_yapildi=True)
                st.session_state.login_fail_count = 0
                st.session_state.login_lock_until = 0.0
                if beni_hatirla:
                    yeni_token = token_olustur(eslesen_kullanici.get("id", 0), eslesen_kullanici.get("kullanici_adi", "Kullanıcı"))
                    st.session_state.active_token = yeni_token
                    st.query_params["token"] = yeni_token
                    _browser_token_yaz_js(yeni_token)
                else:
                    st.session_state.active_token = ""
                    st.query_params.pop("token", None)
                    _browser_token_sil_js()
                st.rerun()
            else:
                st.session_state.login_fail_count += 1
                if st.session_state.login_fail_count >= 5:
                    st.session_state.login_lock_until = time.time() + 15
                    st.session_state.login_fail_count = 0
                    st.error("5 kez hatalı giriş denemesi yapıldı. Sistem 15 saniye kilitlendi.")
                else:
                    kalan_hak = 5 - st.session_state.login_fail_count
                    st.error(f"Kullanıcı adı veya şifre hatalı! (Kalan deneme hakkı: {kalan_hak})")
        st.stop()


check_password()

# Session State Varsayılanları
if "kpi_mod" not in st.session_state:
    st.session_state.kpi_mod = "SEVK"
if "sayfa_limiti" not in st.session_state:
    st.session_state.sayfa_limiti = 25
if "arama_metni" not in st.session_state:
    st.session_state.arama_metni = ""
if "onay_inceleme_sip_no" not in st.session_state:
    st.session_state.onay_inceleme_sip_no = None
if "bekleyen_revize_sip_no" not in st.session_state:
    st.session_state.bekleyen_revize_sip_no = None
if "yerel_kararlar" not in st.session_state:
    st.session_state.yerel_kararlar = {}
if "flash_mesaj" not in st.session_state:
    st.session_state.flash_mesaj = None
if "rapor_acik" not in st.session_state:
    st.session_state.rapor_acik = False
if "kullanicilar_acik" not in st.session_state:
    st.session_state.kullanicilar_acik = False
if "ilk_giris_animasyonu_yapildi" not in st.session_state:
    st.session_state.ilk_giris_animasyonu_yapildi = False


def filtreleri_sifirla():
    st.session_state.kpi_mod = "SEVK"
    st.session_state.arama_metni = ""
    st.session_state.f_op = "[TÜMÜ]"
    st.session_state.f_firma = "[TÜMÜ]"
    st.session_state.f_musteri = "[TÜMÜ]"
    st.session_state.f_gizle_muh = True
    st.session_state.f_gizle_ipt = True
    st.session_state.sayfa_limiti = 25


if st.query_params.get("action") == "refresh":
    st.cache_data.clear()
    st.session_state.sayfa_limiti = 25
    st.query_params.pop("action", None)
    st.rerun()

if st.query_params.get("action") == "more":
    st.session_state.sayfa_limiti += 25
    st.query_params.pop("action", None)
    st.rerun()

if st.query_params.get("action") == "reset":
    filtreleri_sifirla()
    st.session_state.onay_inceleme_sip_no = None
    st.session_state.rapor_acik = False
    st.session_state.kullanicilar_acik = False
    st.query_params.pop("action", None)
    st.rerun()

if "kul_filtre" in st.query_params:
    kf_val = st.query_params.get("kul_filtre", "").strip().upper()
    if kf_val in ("TUMU", "ONLINE", "AKTIF"):
        st.session_state.kul_liste_filtre = kf_val
    st.query_params.pop("kul_filtre", None)
    st.rerun()

if "duzenle_kul" in st.query_params:
    dk_val = st.query_params.get("duzenle_kul", "").strip()
    if dk_val == "0":
        st.session_state.duzenlenen_kul_id = None
    elif dk_val.isdigit():
        st.session_state.duzenlenen_kul_id = int(dk_val)
    st.query_params.pop("duzenle_kul", None)
    st.rerun()

if "kullanicilar" in st.query_params:
    kul_val = st.query_params.get("kullanicilar", "").strip()
    if st.session_state.get("yetki_tipi") == "YONETICI":
        st.session_state.kullanicilar_acik = (kul_val == "1")
        if st.session_state.kullanicilar_acik:
            st.session_state.rapor_acik = False
            st.session_state.onay_inceleme_sip_no = None
            st.session_state.duzenlenen_kul_id = None
    else:
        st.session_state.kullanicilar_acik = False
    st.query_params.pop("kullanicilar", None)
    st.rerun()

if "rapor" in st.query_params:
    rapor_val = st.query_params.get("rapor", "").strip()
    if st.session_state.get("rapor_gorebilir") or st.session_state.get("yetki_tipi") == "YONETICI":
        st.session_state.rapor_acik = (rapor_val == "1")
        if st.session_state.rapor_acik:
            st.session_state.onay_inceleme_sip_no = None
            st.session_state.kullanicilar_acik = False
    else:
        st.session_state.rapor_acik = False
    st.query_params.pop("rapor", None)
    st.rerun()

if "incele" in st.query_params:
    incele_val = st.query_params.get("incele", "").strip()
    if incele_val.isdigit() and (st.session_state.get("yetki_tipi") == "YONETICI" or st.session_state.get("onay_verebilir")):
        st.session_state.onay_inceleme_sip_no = int(incele_val)
        st.session_state.rapor_acik = False
        st.session_state.kullanicilar_acik = False
    st.query_params.pop("incele", None)

if "incele_kapat" in st.query_params:
    st.session_state.onay_inceleme_sip_no = None
    st.session_state.bekleyen_revize_sip_no = None
    st.query_params.pop("incele_kapat", None)
    st.query_params.pop("karar", None)
    st.rerun()

bekleyen_karar_param = st.query_params.get("karar", "").strip().upper()
if bekleyen_karar_param:
    st.query_params.pop("karar", None)

if "kpi" in st.query_params:
    secilen_kpi = st.query_params.get("kpi", "").upper()
    if secilen_kpi in ("TAMAMLANDI", "ONAY", "SEVK"):
        if st.session_state.kpi_mod == secilen_kpi and secilen_kpi != "SEVK" and not st.session_state.rapor_acik:
            st.session_state.kpi_mod = "SEVK"
        else:
            st.session_state.kpi_mod = secilen_kpi

        if st.session_state.kpi_mod == "ONAY":
            st.session_state.f_op = "ONAY BEKLİYOR"
        elif st.session_state.kpi_mod == "TAMAMLANDI":
            st.session_state.f_op = "TAMAMLANDI"
        else:
            st.session_state.f_op = "[TÜMÜ]"

        st.session_state.f_gizle_muh = (st.session_state.kpi_mod == "SEVK")
        st.session_state.f_gizle_ipt = (st.session_state.kpi_mod == "SEVK")
        st.session_state.sayfa_limiti = 25
        st.session_state.onay_inceleme_sip_no = None
        st.session_state.rapor_acik = False
        st.session_state.kullanicilar_acik = False
    st.query_params.pop("kpi", None)
    st.rerun()

yetki_tipi = st.session_state.yetki_tipi
kullanici_adi_oturum = st.session_state.get("kullanici_adi") or "Kullanıcı"
onay_yetkisi_var = (yetki_tipi == "YONETICI" or bool(st.session_state.get("onay_verebilir")))
tum_siparis_yetkisi_var = (yetki_tipi == "YONETICI" or bool(st.session_state.get("tum_siparisleri_gorebilir")))
kapsam_tipi = "TUMU" if tum_siparis_yetkisi_var else str(st.session_state.get("kapsam_tipi") or "TUMU").upper()
kapsam_deger = None if kapsam_tipi == "TUMU" else str(st.session_state.get("kapsam_deger") or "").strip()
rapor_yetkisi_var = (yetki_tipi == "YONETICI" or bool(st.session_state.get("rapor_gorebilir")))
yetki_deger = kapsam_deger
aktif_token = st.session_state.get("active_token") or st.query_params.get("token", "")
inceleme_aktif_mi = (onay_yetkisi_var and st.session_state.get("onay_inceleme_sip_no") is not None)


@st.cache_resource(show_spinner=False)
def _pg_notify_dinleyici_getir():
    """PostgreSQL 'siparis_degisti' kanalını dinleyen kalıcı LISTEN bağlantısı tutar."""
    return {"conn": None, "son_olay": None}


def pg_degisiklik_kontrol_et() -> bool:
    """siparis_degisti kanalından yeni bildirim gelmişse True döner ve önbelleği tazeler."""
    state = _pg_notify_dinleyici_getir()
    try:
        conn = state.get("conn")
        if conn is None or conn.closed != 0:
            ilk_acilis = (state.get("conn") is None and state.get("baslatildi") is None)
            conn = psycopg2.connect(get_postgres_url(), connect_timeout=5)
            conn.set_isolation_level(psycopg2.extensions.ISOLATION_LEVEL_AUTOCOMMIT)
            with conn.cursor() as cur:
                cur.execute("LISTEN siparis_degisti;")
            state["conn"] = conn
            state["baslatildi"] = True
            return (not ilk_acilis)

        degisiklik_var = False
        while select.select([conn], [], [], 0.05)[0]:
            conn.poll()
            while conn.notifies:
                notify = conn.notifies.pop(0)
                state["son_olay"] = notify.payload
                degisiklik_var = True
        return degisiklik_var
    except Exception:
        try:
            if state.get("conn") is not None:
                state["conn"].close()
        except Exception:
            pass
        state["conn"] = None
        return False


# 2. Railway PostgreSQL'den doğrudan veri okuma (LISTEN/NOTIFY destekli)
@st.cache_data(ttl=60, show_spinner=False)
def _verileri_sorgula():
    conn = get_pg_connection()
    try:
        df_siparisler = pd.read_sql_query(
            "SELECT * FROM siparisler ORDER BY siparis_no DESC", conn
        )
        df_kalemler = pd.read_sql_query(
            "SELECT * FROM siparis_kalemleri ORDER BY id ASC", conn
        )
    finally:
        conn.close()

    return df_siparisler, df_kalemler


def verileri_getir():
    if pg_degisiklik_kontrol_et():
        _verileri_sorgula.clear()
    return _verileri_sorgula()


@st.fragment(run_every=2)
def canli_pg_sinyal_bekcisi():
    """Arka planda her 2 saniyede bir PostgreSQL LISTEN/NOTIFY kanalını kontrol eder ve çevrimiçi kalp atışını günceller."""
    now_ts = time.time()
    son_hb = float(st.session_state.get("_son_hb_ts") or 0.0)
    if (now_ts - son_hb) >= 30.0 and st.session_state.get("authenticated"):
        st.session_state["_son_hb_ts"] = now_ts
        kullanici_aktivite_guncelle(
            st.session_state.get("kullanici_id"),
            st.session_state.get("kullanici_adi", ""),
            giris_yapildi=False
        )
        if st.session_state.get("kullanicilar_acik"):
            kullanicilari_getir.clear()
            st.rerun()

    if st.session_state.get("bekleyen_revize_sip_no") is not None:
        return
    if pg_degisiklik_kontrol_et():
        _verileri_sorgula.clear()
        st.rerun()


canli_pg_sinyal_bekcisi()


token_param = f"&token={aktif_token}" if aktif_token else ""
refresh_href = f"?action=refresh{token_param}"
anlik_saat = datetime.now(ZoneInfo("Europe/Istanbul")).strftime("%H:%M:%S")

try:
    df_sip, df_kalem = verileri_getir()
except Exception as e:
    st.error(f"PostgreSQL veritabanı okunamadı. Bağlantıyı kontrol edin.\nDetay: {e}")
    st.stop()

# Mobil oturumda verilen kararları güncel veri gelene kadar anlık yansıt
if st.session_state.yerel_kararlar and not df_sip.empty:
    df_sip = df_sip.copy()
    for s_no, karar_bilgi in list(st.session_state.yerel_kararlar.items()):
        mask = df_sip["siparis_no"] == int(s_no)
        if mask.any():
            db_op = str(df_sip.loc[mask, "operasyon"].iloc[0] or "").upper()
            if db_op == "ONAY BEKLİYOR":
                df_sip.loc[mask, "operasyon"] = karar_bilgi["karar"]
                if karar_bilgi.get("not"):
                    mevcut_not = str(df_sip.loc[mask, "notlar"].iloc[0] or "").strip()
                    ek_not = f"[Mobil {karar_bilgi['karar']}]: {karar_bilgi['not']}"
                    df_sip.loc[mask, "notlar"] = f"{mevcut_not}\n{ek_not}".strip() if mevcut_not else ek_not
            else:
                st.session_state.yerel_kararlar.pop(s_no, None)

# Yönetim ekranındaki açılır listeler için tüm benzersiz firma/personel/müşteri değerlerini sakla
tum_firmalar_secenek = sorted([x for x in df_sip["firma"].dropna().astype(str).str.strip().unique().tolist() if x and x != "-"]) if not df_sip.empty and "firma" in df_sip.columns else []
tum_verenler_secenek = sorted([x for x in df_sip["siparis_veren"].dropna().astype(str).str.strip().unique().tolist() if x and x != "-"]) if not df_sip.empty and "siparis_veren" in df_sip.columns else []
tum_musteriler_secenek = sorted([x for x in df_sip["musteri"].dropna().astype(str).str.strip().unique().tolist() if x and x != "-"]) if not df_sip.empty and "musteri" in df_sip.columns else []

# Yetki ve Kapsam Tipine Göre Veriyi Kısıtlama
if not tum_siparis_yetkisi_var:
    hedef_deger = str(kapsam_deger or "").strip().upper()
    if not hedef_deger:
        df_sip = df_sip.iloc[0:0]
    elif kapsam_tipi == "FIRMA":
        df_sip = df_sip[df_sip["firma"].fillna("").str.strip().str.upper() == hedef_deger]
    elif kapsam_tipi == "SIPARIS_VEREN":
        df_sip = df_sip[df_sip["siparis_veren"].fillna("").str.strip().str.upper() == hedef_deger]
    elif kapsam_tipi == "MUSTERI":
        df_sip = df_sip[df_sip["musteri"].fillna("").str.strip().str.upper() == hedef_deger]

OP_STYLE = {
    "İŞLENDİ": {"color": "#1d4ed8", "bg": "#eff6ff", "border": "rgba(0,82,255,0.22)", "short": "İŞLENDİ", "pulse": True},
    "ONAY BEKLİYOR": {"color": "#f97316", "bg": "#fff7ed", "border": "rgba(249,115,22,0.28)", "short": "ONAY BEKLİYOR", "pulse": True},
    "ONAYLANDI": {"color": "#10b981", "bg": "#ecfdf5", "border": "rgba(16,185,129,0.25)", "short": "ONAYLANDI", "pulse": True},
    "REVİZE İSTENDİ": {"color": "#d97706", "bg": "#fffbeb", "border": "rgba(217,119,6,0.28)", "short": "REVİZE", "pulse": True},
    "REDDEDİLDİ": {"color": "#ef4444", "bg": "#fef2f2", "border": "rgba(239,68,68,0.25)", "short": "REDDEDİLDİ", "pulse": False},
    "TAMAMLANDI": {"color": "#059669", "bg": "#ecfdf5", "border": "rgba(5,150,105,0.22)", "short": "TAMAMLANDI", "pulse": False},
    "MUHASEBEYE İLETİLDİ": {"color": "#0284c7", "bg": "#f0f9ff", "border": "rgba(2,132,199,0.22)", "short": "MUHASEBE", "pulse": False},
    "İPTAL EDİLDİ": {"color": "#dc2626", "bg": "#fef2f2", "border": "rgba(220,38,38,0.22)", "short": "İPTAL", "pulse": False},
    "KISMİ EVRAK": {"color": "#7c3aed", "bg": "#f5f3ff", "border": "rgba(124,58,237,0.25)", "short": "KISMİ EVRAK", "pulse": True}
}

DEFAULT_OP_STYLE = {"color": "#475569", "bg": "#f1f5f9", "border": "rgba(71,85,105,0.2)", "short": "BEKLİYOR", "pulse": False}

ETIKET_MAP = {
    "tarih": "Sipariş Tarihi",
    "sevk_tarihi": "Sevk Tarihi",
    "firma": "Tedarikçi Firma",
    "musteri": "Müşteri",
    "santiye": "Şantiye",
    "sehir": "Şehir",
    "fabrika": "Fabrika",
    "nakliye": "Nakliye",
    "yetkili": "Yetkili",
    "telefon": "Telefon",
    "arac": "Araç",
    "ted_sip_no": "Ted.Sip.No",
    "siparis_veren": "Sipariş Veren",
    "plaka": "Plaka",
    "notlar": "Not",
    "nakliye_fatura": "Nakliye Fatura",
    "firma_yetkili": "Firma Yetkili",
    "siparis_gecen": "Sipariş Geçen"
}

oncelik = [
    "tarih",
    "sevk_tarihi",
    "firma",
    "musteri",
    "santiye",
    "sehir",
    "fabrika",
    "nakliye",
    "yetkili",
    "telefon",
    "arac",
    "ted_sip_no",
    "siparis_veren",
    "plaka",
    "notlar"
]

kalem_gruplari = dict(tuple(df_kalem.groupby("siparis_no"))) if not df_kalem.empty else {}



def bento_sparkline_svg(df_kaynak: pd.DataFrame, filtre_tipi: str, renk_hex: str) -> str:
    """Son 7 günün sipariş trendini gösteren minimal SVG sparkline üretir."""
    noktalar = [2, 3, 2, 4, 3, 5, 4]
    if df_kaynak is not None and not df_kaynak.empty and "tarih" in df_kaynak.columns:
        sub = df_kaynak
        if filtre_tipi == "ONAY":
            sub = sub[sub["operasyon"] == "ONAY BEKLİYOR"]
        elif filtre_tipi == "TAMAMLANDI":
            sub = sub[sub["operasyon"].isin(["TAMAMLANDI", "MUHASEBEYE İLETİLDİ"])]
        else:
            sub = sub[(~sub["operasyon"].isin(["TAMAMLANDI", "MUHASEBEYE İLETİLDİ", "İPTAL EDİLDİ"])) & (sub["durum"].fillna("").str.replace("i", "İ").str.upper() != "İPTAL")]
        parsed = sub["tarih"].apply(tarih_parse_et).dropna()
        if not parsed.empty:
            son_gunler = parsed.dt.date.value_counts().sort_index().tail(7).tolist()
            if len(son_gunler) >= 2:
                noktalar = son_gunler
    mn, mx = min(noktalar), max(noktalar)
    span = max(mx - mn, 1)
    n = len(noktalar)
    coords = []
    for i, val in enumerate(noktalar):
        x = round((i / max(n - 1, 1)) * 100, 1)
        y = round(14 - ((val - mn) / span) * 11, 1)
        coords.append(f"{x},{y}")
    pts_str = " ".join(coords)
    grad_id = f"spk_{filtre_tipi.lower()}"
    return (
        f'<svg class="kpi-sparkline-svg" viewBox="0 0 100 16" preserveAspectRatio="none">'
        f'<defs><linearGradient id="{grad_id}" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0%" stop-color="{renk_hex}" stop-opacity="0.32"/>'
        f'<stop offset="100%" stop-color="{renk_hex}" stop-opacity="0.0"/>'
        f'</linearGradient></defs>'
        f'<polygon points="0,16 {pts_str} 100,16" fill="url(#{grad_id})"/>'
        f'<polyline fill="none" stroke="{renk_hex}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" points="{pts_str}"/>'
        f'</svg>'
    )


def floating_bottom_dock_html(sevk_say: int, onay_say: int) -> str:
    """Mobil tek elle erişim için yüzen alt navigasyon çubuğu (Bottom Dock) üretir."""
    rapor_aktif = bool(st.session_state.get("rapor_acik"))
    kul_aktif = bool(st.session_state.get("kullanicilar_acik"))
    kpi_mod = st.session_state.get("kpi_mod", "SEVK")

    c_akis = " is-active" if (not rapor_aktif and not kul_aktif and kpi_mod == "SEVK") else ""
    c_onay = " is-active" if (not rapor_aktif and not kul_aktif and kpi_mod == "ONAY") else ""
    c_rapor = " is-active" if rapor_aktif else ""
    c_kul = " is-active" if kul_aktif else ""

    onay_badge = f'<span class="sy-dock-badge">{onay_say}</span>' if onay_say > 0 else ""
    rapor_link = f'<a data-spa="1" href="?rapor=1{token_param}" target="_self" class="sy-dock-item{c_rapor}">📊 Rapor</a>' if rapor_yetkisi_var else ""
    kul_link = f'<a data-spa="1" href="?kullanicilar=1{token_param}" target="_self" class="sy-dock-item{c_kul}">👥 Ekip</a>' if yetki_tipi == "YONETICI" else ""

    return (
        f'<nav class="sy-bottom-dock" aria-label="Hızlı Alt Menü">'
        f'<a data-spa="1" href="?kpi=SEVK{token_param}" target="_self" class="sy-dock-item{c_akis}">🚛 Akış</a>'
        f'<a data-spa="1" href="?kpi=ONAY{token_param}" target="_self" class="sy-dock-item{c_onay}">⚡ Onay {onay_badge}</a>'
        f'{rapor_link}'
        f'{kul_link}'
        f'</nav>'
    )

def hamburger_menu_html_olustur(tamamlandi_say, onay_say, sevk_say):
    """En üstteki logoya tıklandığında açılan sol çekmece menüsünün HTML'ini üretir."""
    if yetki_tipi == "YONETICI":
        rol_baslik = "Yönetici (Tam Yetki)"
        rol_deger = html.escape(kullanici_adi_oturum)
    else:
        rol_baslik = "Kullanıcı Hesabı"
        kapsam_ozet = f" · {kapsam_deger}" if (not tum_siparis_yetkisi_var and kapsam_deger) else " · Tüm Kayıtlar"
        rol_deger = html.escape(f"{kullanici_adi_oturum}{kapsam_ozet}")

    rapor_aktif = bool(st.session_state.get("rapor_acik"))
    kullanicilar_aktif = bool(st.session_state.get("kullanicilar_acik"))
    kpi_mod = st.session_state.get("kpi_mod", "SEVK")

    cls_sevk = " is-active" if (not rapor_aktif and not kullanicilar_aktif and kpi_mod == "SEVK") else ""
    cls_onay = " is-active" if (not rapor_aktif and not kullanicilar_aktif and kpi_mod == "ONAY") else ""
    cls_tamam = " is-active" if (not rapor_aktif and not kullanicilar_aktif and kpi_mod == "TAMAMLANDI") else ""
    cls_kul = " is-active" if kullanicilar_aktif else ""

    rapor_bolumu_html = ""
    if rapor_yetkisi_var:
        rapor_bolumu_html = (
            f'<div class="sy-drawer-sec-lbl">Rapor & Analiz</div>'
            f'<a data-spa="1" href="?rapor=1{token_param}" target="_self" class="sy-drawer-item is-report">'
            f'<span>📊 Özet Veri Raporu</span><span class="sy-drawer-badge">CANLI</span>'
            f'</a>'
        )

    kullanicilar_bolumu_html = ""
    if yetki_tipi == "YONETICI":
        toplam_kul_say = len(kullanicilari_getir())
        kullanicilar_bolumu_html = (
            f'<div class="sy-drawer-sec-lbl">Yönetim</div>'
            f'<a data-spa="1" href="?kullanicilar=1{token_param}" target="_self" class="sy-drawer-item{cls_kul}">'
            f'<span>👥 Kullanıcılar</span><span class="sy-drawer-badge">{toplam_kul_say}</span>'
            f'</a>'
        )

    return (
        f'<div id="sy-drawer-backdrop" class="sy-drawer-backdrop"></div>'
        f'<nav id="sy-hamburger-drawer" class="sy-hamburger-drawer" aria-label="Sayar Yapı Menü">'
        f'<div class="sy-drawer-head">'
        f'<div class="sy-drawer-brand"><span>☰</span><span>SAYAR YAPI MENÜ</span></div>'
        f'<button id="sy-drawer-close" type="button" class="sy-drawer-close-btn" title="Menüyü Kapat">✕</button>'
        f'</div>'
        f'<div class="sy-drawer-role-card">'
        f'<div class="sy-drawer-role-lbl">{rol_baslik}</div>'
        f'<div class="sy-drawer-role-val">{rol_deger}</div>'
        f'</div>'
        f'{rapor_bolumu_html}'
        f'{kullanicilar_bolumu_html}'
        f'<div class="sy-drawer-sec-lbl">Hızlı Görünümler</div>'
        f'<a data-spa="1" href="?kpi=SEVK{token_param}" target="_self" class="sy-drawer-item{cls_sevk}">'
        f'<span>🚛 Aktif Sevkiyat Akışı</span><span class="sy-drawer-badge">{sevk_say}</span>'
        f'</a>'
        f'<a data-spa="1" href="?kpi=ONAY{token_param}" target="_self" class="sy-drawer-item{cls_onay}">'
        f'<span>⏳ Onay Bekleyenler</span><span class="sy-drawer-badge">{onay_say}</span>'
        f'</a>'
        f'<a data-spa="1" href="?kpi=TAMAMLANDI{token_param}" target="_self" class="sy-drawer-item{cls_tamam}">'
        f'<span>✅ Tamamlanan Arşiv</span><span class="sy-drawer-badge">{tamamlandi_say}</span>'
        f'</a>'
        f'<div class="sy-drawer-sec-lbl">Sistem & Oturum</div>'
        f'<a data-spa="1" href="?action=reset{token_param}" target="_self" class="sy-drawer-item">'
        f'<span>🧹 Filtreleri Sıfırla</span>'
        f'</a>'
        f'<a data-spa="1" href="{refresh_href}" target="_self" class="sy-drawer-item">'
        f'<span>↻ Canlı Veriyi Yenile</span>'
        f'</a>'
        f'<a data-spa="1" href="?action=logout" data-logout="1" target="_self" class="sy-drawer-item is-danger">'
        f'<span>⏻ Güvenli Çıkış</span>'
        f'</a>'
        f'</nav>'
    )



def tarih_parse_et(tarih_val):
    if pd.isna(tarih_val):
        return None
    s = str(tarih_val).strip()
    if not s or s.lower() in ("none", "nan", "nat", "-"):
        return None
    dt = None
    if len(s) >= 10 and s[4] in ("-", "/") and s[7] in ("-", "/"):
        dt = pd.to_datetime(s[:10], format="%Y-%m-%d" if s[4] == "-" else "%Y/%m/%d", errors="coerce")
    if dt is None or pd.isna(dt):
        dt = pd.to_datetime(s, dayfirst=True, errors="coerce")
    if pd.isna(dt):
        return None
    return dt


def haftalik_gunluk_nabiz_html(df_kaynak: pd.DataFrame) -> str:
    """Haftanın günlerine (Pzt-Paz) göre sipariş yoğunluğu dikey bar grafiği üretir."""
    gun_etiketleri = ["Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz"]
    sayimlar = [0] * 7
    if df_kaynak is not None and not df_kaynak.empty and "tarih" in df_kaynak.columns:
        parsed_dates = df_kaynak["tarih"].apply(tarih_parse_et).dropna()
        for dt in parsed_dates:
            wd = int(dt.weekday())
            if 0 <= wd <= 6:
                sayimlar[wd] += 1

    max_val = max(sayimlar) if any(sayimlar) else 1
    sorted_vals = sorted(set(sayimlar), reverse=True)
    peak_val = sorted_vals[0] if sorted_vals else 0
    second_val = sorted_vals[1] if len(sorted_vals) > 1 else -1

    sutunlar = []
    for idx, gun in enumerate(gun_etiketleri):
        val = sayimlar[idx]
        pct_h = int(round((val / max_val) * 76)) if val > 0 else 4
        pct_h = max(pct_h, 8) if val > 0 else 4

        if val > 0 and val == peak_val:
            grad = "linear-gradient(180deg, #22d3ee 0%, #3b82f6 52%, #6366f1 100%)"
            col_cls = " is-peak"
        elif val > 0 and val == second_val:
            grad = "linear-gradient(180deg, #fbbf24 0%, #fb7185 100%)"
            col_cls = ""
        elif val > 0:
            grad = "linear-gradient(180deg, #cbd5e1 0%, #94a3b8 100%)"
            col_cls = ""
        else:
            grad = "rgba(203, 213, 225, 0.45)"
            col_cls = ""

        sutunlar.append(
            f'<div class="pulse-col{col_cls}">'
            f'<div class="pulse-track">'
            f'<span class="pulse-val-lbl">{val}</span>'
            f'<div class="pulse-fill" style="height:{pct_h}%; background:{grad};"></div>'
            f'</div>'
            f'<span class="pulse-day-lbl">{gun}</span>'
            f'</div>'
        )

    return (
        f'<div class="report-section-card">'
        f'<div class="pulse-card-head">'
        f'<span class="pulse-title">Haftalık / Günlük Nabız</span>'
        f'<span class="pulse-right-icons">'
        f'<span class="pulse-badge-dot" style="background:#f43f5e;"></span>'
        f'<span class="pulse-badge-dot" style="background:#f97316;"></span>'
        f'<span class="pulse-badge-dot" style="background:#1d4ed8;"></span>'
        f'</span>'
        f'</div>'
        f'<div class="pulse-chart-grid">{"".join(sutunlar)}</div>'
        f'</div>'
    )


def santiye_sehir_isi_bari_html(df_kaynak: pd.DataFrame) -> str:
    """Şantiye / Şehir bazlı yoğunluğu yatay ısı barları (Top 3 + Diğer) olarak gösterir."""
    toplam = len(df_kaynak) if df_kaynak is not None else 0
    if toplam <= 0:
        return (
            f'<div class="report-section-card">'
            f'<div class="report-section-head">'
            f'<span class="report-section-title">Şantiye / Şehir Isı Barı</span>'
            f'<span class="report-section-sub">0 Kayıt</span>'
            f'</div>'
            f'<div style="font-size:11px; color:#64748b;">Seçili dönemde veri bulunamadı.</div>'
            f'</div>'
        )

    def etiket_birlestir(r):
        santiye = str(r.get("santiye") or "").strip()
        sehir = str(r.get("sehir") or "").strip()
        if santiye and santiye.lower() not in ("none", "nan", "-"):
            return santiye
        if sehir and sehir.lower() not in ("none", "nan", "-"):
            return sehir
        return "Belirtilmemiş"

    etiketler = df_kaynak.apply(etiket_birlestir, axis=1)
    sayim = etiketler.value_counts()

    top3 = sayim.head(3)
    diger_adet = int(sayim.iloc[3:].sum()) if len(sayim) > 3 else 0

    ogeler = [(str(k), int(v)) for k, v in top3.items()]
    if diger_adet > 0:
        ogeler.append(("Diğer", diger_adet))

    gradyanlar = [
        "linear-gradient(90deg, #22d3ee 0%, #3b82f6 55%, #8b5cf6 100%)",
        "linear-gradient(90deg, #fbbf24 0%, #fb923c 50%, #f87171 100%)",
        "linear-gradient(90deg, #fde047 0%, #fbbf24 55%, #fb923c 100%)",
        "linear-gradient(90deg, #cbd5e1 0%, #94a3b8 100%)",
    ]

    bar_rows = []
    for idx, (ad, adet) in enumerate(ogeler):
        yuzde = int(round((adet / toplam) * 100))
        grad = gradyanlar[idx % len(gradyanlar)]
        bar_w = max(yuzde, 14)
        bar_rows.append(
            f'<div class="heatbar-track">'
            f'<div class="heatbar-fill" style="width:{bar_w}%; background:{grad};"></div>'
            f'<span class="heatbar-label">{html.escape(ad)} (%{yuzde})</span>'
            f'</div>'
        )

    return (
        f'<div class="report-section-card">'
        f'<div class="report-section-head">'
        f'<span class="report-section-title">Şantiye / Şehir Isı Barı</span>'
        f'<span class="report-section-sub">{len(sayim)} Lokasyon</span>'
        f'</div>'
        f'<div class="heatbar-list">{"".join(bar_rows)}</div>'
        f'</div>'
    )


def operasyon_asamalari_ozet_html(df_kaynak: pd.DataFrame) -> str:
    """Onay Bekleyen, Yolda (Aktif Sevk) ve Teslim Edildi (Tamamlandı) özet kartını üretir."""
    toplam = max(len(df_kaynak), 1) if df_kaynak is not None else 1
    if df_kaynak is None or df_kaynak.empty:
        c_onay = c_yolda = c_teslim = 0
    else:
        op_s = df_kaynak["operasyon"].fillna("").astype(str).str.upper()
        dur_s = df_kaynak["durum"].fillna("").astype(str).str.replace("i", "İ").str.upper()
        c_onay = int((op_s == "ONAY BEKLİYOR").sum())
        c_teslim = int(op_s.isin(["TAMAMLANDI", "MUHASEBEYE İLETİLDİ"]).sum())
        c_yolda = int((~op_s.isin(["ONAY BEKLİYOR", "TAMAMLANDI", "MUHASEBEYE İLETİLDİ", "İPTAL EDİLDİ", "REDDEDİLDİ"]) & (dur_s != "İPTAL")).sum())

    p_onay = min(100, max(int(round((c_onay / toplam) * 100)), 8 if c_onay > 0 else 4))
    p_yolda = min(100, max(int(round((c_yolda / toplam) * 100)), 8 if c_yolda > 0 else 4))
    p_teslim = min(100, max(int(round((c_teslim / toplam) * 100)), 8 if c_teslim > 0 else 4))

    return (
        f'<div class="report-section-card">'
        f'<div class="report-section-head">'
        f'<span class="report-section-title">Operasyon Aşamaları</span>'
        f'<span class="report-section-sub">{c_onay + c_yolda + c_teslim} Aktif/Tamam</span>'
        f'</div>'
        f'<div class="op-stage-grid">'
        f'<div class="op-stage-item">'
        f'<div class="op-stage-top"><span class="op-stage-name">Onay Bekleyen</span><span class="op-stage-cnt">{c_onay}</span></div>'
        f'<div class="op-stage-track"><div class="op-stage-fill" style="width:{p_onay}%; background:linear-gradient(90deg,#22d3ee,#3b82f6,#8b5cf6);"></div></div>'
        f'</div>'
        f'<div class="op-stage-item">'
        f'<div class="op-stage-top"><span class="op-stage-name">Yolda / Sevk</span><span class="op-stage-cnt">{c_yolda}</span></div>'
        f'<div class="op-stage-track"><div class="op-stage-fill" style="width:{p_yolda}%; background:linear-gradient(90deg,#fbbf24,#f97316,#ef4444);"></div></div>'
        f'</div>'
        f'<div class="op-stage-item">'
        f'<div class="op-stage-top"><span class="op-stage-name">Teslim Edildi</span><span class="op-stage-cnt">{c_teslim}</span></div>'
        f'<div class="op-stage-track"><div class="op-stage-fill" style="width:{p_teslim}%; background:linear-gradient(90deg,#10b981,#34d399);"></div></div>'
        f'</div>'
        f'</div>'
        f'</div>'
    )


def en_yogun_firmalar_ve_personel_html(firma_seri: pd.Series, veren_seri: pd.Series, toplam_adet: int) -> str:
    """En Yoğun Firmalar ve Sipariş Personeli sıralamasını yan yana 2 sütunda gösterir."""
    payda = max(toplam_adet, 1)

    def sutun_satirlari(seri: pd.Series):
        if seri is None or seri.empty:
            return '<div class="dual-row"><span class="dual-name" style="color:#94a3b8;">Kayıt yok</span><span class="dual-pct">%0</span></div>'
        rows = []
        for ad, adet in seri.head(5).items():
            yuzde = int(round((int(adet) / payda) * 100))
            rows.append(
                f'<div class="dual-row">'
                f'<span class="dual-name" title="{html.escape(str(ad))}">{html.escape(str(ad))}</span>'
                f'<span class="dual-pct">%{yuzde}</span>'
                f'</div>'
            )
        return "".join(rows)

    return (
        f'<div class="report-section-card">'
        f'<div class="report-section-head">'
        f'<span class="report-section-title">En Yoğun Firmalar & Sipariş Personeli</span>'
        f'<span class="report-section-sub">Top 5 Yoğunluk</span>'
        f'</div>'
        f'<div class="dual-density-grid">'
        f'<div class="dual-density-col">'
        f'<div class="dual-col-head"><span>Firmalar</span><span style="text-align:right;">Sipariş<br>Yoğunluğu</span></div>'
        f'{sutun_satirlari(firma_seri)}'
        f'</div>'
        f'<div class="dual-density-col">'
        f'<div class="dual-col-head"><span>Personel</span><span style="text-align:right;">Sipariş<br>Yoğunluğu</span></div>'
        f'{sutun_satirlari(veren_seri)}'
        f'</div>'
        f'</div>'
        f'</div>'
    )


def rapor_dagilim_karti_html(baslik: str, seri: pd.Series, toplam_adet: int, renk_paleti: list):
    """Tek bir kırılım için zengin yatay barlar, lider rozeti ve oran dağılımı kartı üretir."""
    if seri is None or seri.empty or toplam_adet <= 0:
        return (
            f'<div class="report-section-card">'
            f'<div class="report-section-head">'
            f'<span class="report-section-title">{html.escape(baslik)}</span>'
            f'<span class="report-section-sub">0 Kayıt</span>'
            f'</div>'
            f'<div style="font-size:11px; color:#64748b; padding:4px 0;">Seçili dönemde veri bulunamadı.</div>'
            f'</div>'
        )

    max_adet = max(int(seri.max()), 1)
    satirlar_html = []
    for idx, (etiket, adet) in enumerate(seri.items(), start=1):
        adet_int = int(adet)
        yuzde = (adet_int / toplam_adet) * 100.0
        rel_width = (adet_int / max_adet) * 100.0
        yuzde_str = f"%{yuzde:.1f}".replace(".0%", "%")
        bar_renk = renk_paleti[(idx - 1) % len(renk_paleti)]
        etiket_esc = html.escape(str(etiket))
        leader_cls = " is-leader" if idx == 1 else ""
        leader_badge = '<span class="report-leader-tag">LİDER</span>' if idx == 1 else ""

        satirlar_html.append(
            f'<div class="report-dist-row{leader_cls}">'
            f'<div class="report-dist-top">'
            f'<span class="report-dist-name"><span class="report-rank-chip">#{idx}</span><span>{etiket_esc}</span>{leader_badge}</span>'
            f'<span class="report-dist-metrics"><span>{adet_int}</span><span class="report-pct-badge">{yuzde_str}</span></span>'
            f'</div>'
            f'<div class="report-bar-track">'
            f'<div class="report-bar-fill" style="width:{max(rel_width, 4):.1f}%; background:linear-gradient(90deg, {bar_renk}, {bar_renk}cc);"></div>'
            f'</div>'
            f'</div>'
        )

    return (
        f'<div class="report-section-card">'
        f'<div class="report-section-head">'
        f'<span class="report-section-title">{html.escape(baslik)}</span>'
        f'<span class="report-section-sub">{len(seri)} Kalem · {toplam_adet} Sipariş</span>'
        f'</div>'
        f'<div class="report-dist-list">{"".join(satirlar_html)}</div>'
        f'</div>'
    )


def siparis_detay_html_olustur(row, sip_no, vurgulu_onay=False, footer_html=""):
    op_val = str(row.get("operasyon") or "-")
    op_upper = op_val.upper()
    st_info = OP_STYLE.get(op_upper, DEFAULT_OP_STYLE)
    renk = st_info["color"]
    durum_gosterim = html.escape(durum_metni_formatla(row.get("durum")))

    haric_sutunlar = {
        "id", "siparis_no", "operasyon", "durum",
        "nakliye_fatura", "firma_yetkili", "siparis_gecen",
        "musteri" if (not tum_siparis_yetkisi_var and kapsam_tipi == "MUSTERI") else ""
    }
    if vurgulu_onay:
        haric_sutunlar.update({"yetkili", "telefon", "plaka"})

    kirmizi_alanlar = {"firma", "musteri", "nakliye"}
    lacivert_alanlar = {"notlar"}

    sirali_sutunlar = [c for c in oncelik if c in row.index] + [c for c in row.index if c not in oncelik]
    grid_items_html = ""
    for col_name in sirali_sutunlar:
        col_lower = col_name.lower()
        if col_lower in haric_sutunlar:
            continue
        val = row.get(col_name)
        bos_mu = pd.isna(val) or str(val).strip() in ("", "None", "nan")

        etiket = ETIKET_MAP.get(col_lower, col_name.replace("_", " ").title())
        deger_str = "-" if bos_mu else html.escape(str(val).strip())

        if vurgulu_onay and col_lower in kirmizi_alanlar:
            val_cls = "matrix-val-red"
        elif vurgulu_onay and col_lower in lacivert_alanlar:
            val_cls = "matrix-val-navy"
        else:
            val_cls = "matrix-val"

        span_cls = " span-2" if (col_lower == "notlar" or len(deger_str) > 32) else ""
        grid_items_html += (
            f'<div class="matrix-cell{span_cls}">'
            f'<span class="matrix-lbl">{html.escape(etiket)}</span>'
            f'<span class="{val_cls}">{deger_str}</span>'
            f'</div>'
        )

    grid_html = f'<div class="info-matrix">{grid_items_html}</div>' if grid_items_html else ""

    tablo_html = ""
    kalemler = kalem_gruplari.get(sip_no)
    if kalemler is not None and not kalemler.empty:
        olasi_ad = ["urun", "urun_adi", "malzeme", "malzeme_adi", "stok_adi", "kalem", "aciklama", "cinsi"]
        ad_sutunu = next((c for c in olasi_ad if c in kalemler.columns), None)

        olasi_miktar = ["miktar", "adet", "siparis_miktari", "siparis_adet", "tonaj", "kilo", "metraj", "miktari"]
        miktar_sutunu = next((c for c in olasi_miktar if c in kalemler.columns), None)

        olasi_birim = ["birim", "birimi", "olcu_birimi"]
        birim_sutunu = next((c for c in olasi_birim if c in kalemler.columns), None)

        haric = {"id", "siparis_no", ad_sutunu, miktar_sutunu, birim_sutunu}
        kalan_sutunlar = [c for c in kalemler.columns if c not in haric]

        if ad_sutunu is None and kalan_sutunlar:
            ad_sutunu = kalan_sutunlar.pop(0)
        if miktar_sutunu is None and kalan_sutunlar:
            miktar_sutunu = kalan_sutunlar.pop(0)

        satirlar_html = ""
        for _, k_row in kalemler.iterrows():
            urun_adi = html.escape(str(k_row.get(ad_sutunu) or "-")) if ad_sutunu else "-"
            miktar_val = k_row.get(miktar_sutunu) if miktar_sutunu else "-"
            if isinstance(miktar_val, float) and miktar_val.is_integer():
                miktar_val = int(miktar_val)
            miktar_str = html.escape(str(miktar_val if pd.notna(miktar_val) and str(miktar_val).strip() != "" else "-"))
            birim_str = html.escape(str(k_row.get(birim_sutunu) or "-")) if birim_sutunu else "-"

            satirlar_html += (
                f"<tr>"
                f"<td>{urun_adi}</td>"
                f"<td style='text-align:left; white-space:nowrap; color:#64748b; font-weight:700;'>{birim_str}</td>"
                f"<td class='urun-miktar'>{miktar_str}</td>"
                f"</tr>"
            )

        tablo_html = (
            f"<div class='neo-table-wrap'>"
            f"<table class='urun-table'>"
            f"<thead><tr>"
            f"<th>Malzeme / Ürün</th>"
            f"<th style='text-align:left;'>Birim</th>"
            f"<th style='text-align:right;'>Miktar</th>"
            f"</tr></thead>"
            f"<tbody>{satirlar_html}</tbody>"
            f"</table>"
            f"</div>"
        )

    rozet_html = (
        f"<div class='detail-status-strip'>"
        f"<span class='op-status-badge' style='background-color:{renk};'>● {html.escape(op_val)}</span>"
        f"<span class='sevk-status-chip'>Sevk Durumu: <strong>{durum_gosterim}</strong></span>"
        f"</div>"
    )
    return rozet_html, grid_html, tablo_html + footer_html


def karari_uygula(sip_no: int, row_data, karar: str, aciklama: str = ""):
    """Kararı doğrudan PostgreSQL'e yazar, önbelleği yeniler ve listeye döner."""
    try:
        onay_kararini_veritabanina_yaz(sip_no, karar, aciklama)
        onay_ntfy_gonder(
            siparis_no=sip_no,
            firma=str(row_data.get("firma") or "-"),
            musteri=str(row_data.get("musteri") or "-"),
            karar=karar,
            aciklama=aciklama
        )
        st.session_state.yerel_kararlar[int(sip_no)] = {
            "karar": karar,
            "not": aciklama.strip()
        }
        st.cache_data.clear()
        st.session_state.onay_inceleme_sip_no = None
        st.session_state.bekleyen_revize_sip_no = None
        st.session_state.flash_mesaj = f"Sipariş #{sip_no} için {karar} kararı işlendi."
        st.rerun()
    except Exception as err:
        st.error(f"Karar PostgreSQL'e yazılamadı: {err}")


@st.dialog("Revize Talebi Notu")
def revize_not_penceresi(sip_no: int, row_data):
    st.caption(f"Sipariş #{sip_no} için revize açıklamasını giriniz:")
    revize_aciklama = st.text_area(
        "Revize Açıklaması",
        placeholder="Örn: Fiyat kontrol edilsin veya araç bilgisi güncellensin...",
        height=100,
        label_visibility="collapsed"
    )
    col_r1, col_r2 = st.columns(2)
    with col_r1:
        if st.button("Gönder", type="primary", use_container_width=True):
            if not revize_aciklama.strip():
                st.warning("Lütfen kısa bir revize açıklaması yazınız.")
            else:
                karari_uygula(sip_no, row_data, "REVİZE İSTENDİ", revize_aciklama)
    with col_r2:
        if st.button("İptal", use_container_width=True):
            st.session_state.bekleyen_revize_sip_no = None
            st.rerun()


# Ortak KPI Sayaçları (Hem üst kartlarda hem hamburger menüde kullanılır)
tamamlandi_siparis = len(df_sip[df_sip["operasyon"].isin(["TAMAMLANDI", "MUHASEBEYE İLETİLDİ"])])
onay_bekleyen = len(df_sip[df_sip["operasyon"] == "ONAY BEKLİYOR"])
sevk_bekleyen = len(
    df_sip[
        (~df_sip["operasyon"].isin(["TAMAMLANDI", "MUHASEBEYE İLETİLDİ", "İPTAL EDİLDİ"])) &
        (df_sip["durum"].fillna("").str.replace("i", "İ").str.upper() != "İPTAL")
    ]
)

if yetki_tipi != "YONETICI":
    baslik_metni = f"SAYAR YAPI · {html.escape(kullanici_adi_oturum)}"
    if not tum_siparis_yetkisi_var and kapsam_deger:
        alt_etiket = "Firma Filtreli" if kapsam_tipi == "FIRMA" else ("Satıcı / Personel Filtreli" if kapsam_tipi == "SIPARIS_VEREN" else "Müşteri Filtreli")
        alt_satir_html = f'<div class="brand-sub-row"><span>{alt_etiket}: {html.escape(kapsam_deger)}</span></div>'
    else:
        alt_satir_html = '<div class="brand-sub-row"><span>Kullanıcı İzleme</span></div>'
else:
    baslik_metni = "SAYAR YAPI"
    alt_satir_html = ""

# Üst Bar + Mesh Aura + Dynamic Island + Tema Değiştirici + Hamburger Çekmece Menüsü
aura_cls = " aura-alert" if onay_bekleyen > 0 else " aura-calm"
island_alert_cls = " is-alert" if (st.session_state.get("flash_mesaj") or onay_bekleyen > 0) else ""
if st.session_state.get("flash_mesaj"):
    island_text = f"✓ {html.escape(str(st.session_state.flash_mesaj))}"
elif onay_bekleyen > 0:
    island_text = f"⚡ {onay_bekleyen} Onay Bekliyor"
else:
    island_text = "● Sistem Senkron"

st.markdown(
    hamburger_menu_html_olustur(tamamlandi_siparis, onay_bekleyen, sevk_bekleyen) +
    floating_bottom_dock_html(sevk_bekleyen, onay_bekleyen) +
    f'<div class="command-header{aura_cls}">'
    f'<div class="brand-cluster">'
    f'<div class="logo-menu-wrap">{LOGO_HTML}<span class="logo-menu-badge">☰</span></div>'
    f'<div class="brand-text-wrap">'
    f'<div class="brand-title-row">'
    f'<span class="brand-name">{baslik_metni}</span>'
    f'<span class="sy-dynamic-island{island_alert_cls}"><span>{island_text}</span><span id="sy-live-clock" class="sy-island-clock">{anlik_saat}</span></span>'
    f'</div>'
    f'{alt_satir_html}'
    f'</div>'
    f'</div>'
    f'<div class="header-actions">'
    f'<button id="sy-theme-toggle" type="button" class="cmd-icon-btn" title="Tema Değiştir (Açık / Karanlık)">🌙</button>'
    f'<a data-spa="1" href="{refresh_href}" target="_self" class="cmd-icon-btn" title="Verileri Yenile">↻</a>'
    f'<a data-spa="1" href="?action=logout" data-logout="1" target="_self" class="cmd-icon-btn" title="Güvenli Çıkış">⏻</a>'
    f'</div>'
    f'</div>',
    unsafe_allow_html=True
)

# ==============================================================================
# KULLANICILAR & YETKİ YÖNETİMİ PENCERESİ (HAMBURGER MENÜDEN AÇILIR)
# ==============================================================================
if st.session_state.get("kullanicilar_acik") and yetki_tipi == "YONETICI":
    if "kul_liste_filtre" not in st.session_state:
        st.session_state.kul_liste_filtre = "TUMU"
    if "duzenlenen_kul_id" not in st.session_state:
        st.session_state.duzenlenen_kul_id = None

    st.markdown(
        f'<div class="report-console">'
        f'<div class="report-console-head">'
        f'<div class="report-console-title"><span>👥 KULLANICILAR & YETKİLER</span><span class="report-period-badge">YÖNETİCİ</span></div>'
        f'<a data-spa="1" href="?kullanicilar=0{token_param}" target="_self" class="close-review-link" title="Akışa Dön">✕</a>'
        f'</div>'
        f'</div>',
        unsafe_allow_html=True
    )

    if st.session_state.get("flash_mesaj"):
        st.success(st.session_state.flash_mesaj)
        st.session_state.flash_mesaj = None

    tab_liste, tab_yeni = st.tabs(["📋 Kayıtlı Kullanıcılar", "➕ Yeni Kullanıcı Ekle"])

    with tab_yeni:
        y_yetki_secim = st.selectbox(
            "Yetki Rolü",
            ["Kullanıcı", "Yönetici"],
            key="yeni_kul_yetki_secim"
        )
        y_yetki_kod = "YONETICI" if y_yetki_secim == "Yönetici" else "KULLANICI"

        if y_yetki_kod == "YONETICI":
            st.info("Yönetici rolü otomatik olarak tüm siparişleri görme, onay verme, raporları görüntüleme ve kullanıcı yönetme tam yetkisine sahiptir.")
            y_onay = True
            y_tum_sip = True
            y_kapsam_tip = "TUMU"
            y_kapsam_val = ""
            y_rapor = True
        else:
            c_y1, c_y2, c_y3 = st.columns(3)
            with c_y1:
                y_onay = st.checkbox("Onay verebilir", value=False, key="yeni_kul_onay")
            with c_y2:
                y_tum_sip = st.checkbox("Tüm siparişleri görebilir", value=False, key="yeni_kul_tum_sip")
            with c_y3:
                y_rapor = st.checkbox("Raporları görebilir", value=False, key="yeni_kul_rapor")

            if y_tum_sip:
                y_kapsam_tip = "TUMU"
                y_kapsam_val = ""
                st.caption("Tüm siparişler açık olduğu için Müşteri / Sipariş Veren kısıtlaması uygulanmayacak.")
            else:
                kapsam_tur_etiket = st.radio(
                    "Kapsam Türü",
                    ["Müşteri", "Sipariş Veren (Satıcı / Personel)"],
                    horizontal=True,
                    key="yeni_kul_kapsam_tur"
                )
                if kapsam_tur_etiket == "Müşteri":
                    y_kapsam_tip = "MUSTERI"
                    secenek_havuzu = tum_musteriler_secenek
                    alan_baslik = "Müşteri Seçin veya Manuel Yazın"
                else:
                    y_kapsam_tip = "SIPARIS_VEREN"
                    secenek_havuzu = tum_verenler_secenek
                    alan_baslik = "Sipariş Veren Seçin veya Manuel Yazın"

                col_ks1, col_ks2 = st.columns([3, 2])
                with col_ks1:
                    secilen_kapsam = st.selectbox(
                        alan_baslik,
                        ["[Manuel Yaz]"] + secenek_havuzu,
                        key="yeni_kul_kapsam_sec"
                    )
                with col_ks2:
                    manuel_kapsam = st.text_input(
                        "Manuel İsim",
                        placeholder="Listede yoksa yazın...",
                        key="yeni_kul_kapsam_manuel"
                    )
                y_kapsam_val = manuel_kapsam.strip() if secilen_kapsam == "[Manuel Yaz]" else secilen_kapsam

        with st.form("yeni_kullanici_form", clear_on_submit=True):
            col_u1, col_u2 = st.columns(2)
            with col_u1:
                y_ad = st.text_input("Kullanıcı Adı", placeholder="Örn: Ahmet Yılmaz")
            with col_u2:
                y_sifre = st.text_input("Şifre", type="password", placeholder="Giriş şifresi belirleyin")

            kaydet_btn = st.form_submit_button("✅ Kullanıcıyı Kaydet", type="primary", use_container_width=True)
            if kaydet_btn:
                try:
                    kullanici_ekle(
                        kullanici_adi=y_ad,
                        sifre=y_sifre,
                        yetki=y_yetki_kod,
                        onay_verebilir=y_onay,
                        tum_siparisleri_gorebilir=y_tum_sip,
                        kapsam_tipi=y_kapsam_tip,
                        kapsam_deger=y_kapsam_val,
                        rapor_gorebilir=y_rapor
                    )
                    st.session_state.flash_mesaj = f"'{y_ad.strip()}' kullanıcısı oluşturuldu."
                    st.rerun()
                except Exception as err:
                    st.error(f"Kullanıcı kaydedilemedi: {err}")

    with tab_liste:
        kayitli_kullanicilar = kullanicilari_getir()
        simdi_ist_naive = datetime.now(ZoneInfo("Europe/Istanbul")).replace(tzinfo=None)

        if not kayitli_kullanicilar:
            st.info("Henüz veritabanında kayıtlı kullanıcı bulunmuyor.")
        else:
            zengin_kullanicilar = []
            for k_item in kayitli_kullanicilar:
                bilgi = kullanici_online_bilgisi(k_item, simdi_ist_naive)
                zengin_kullanicilar.append((k_item, bilgi))

            toplam_kul_sayisi = len(zengin_kullanicilar)
            online_sayisi = sum(1 for _, b in zengin_kullanicilar if b["online"])
            aktif_hesap_sayisi = sum(1 for k, _ in zengin_kullanicilar if k.get("aktif", True))

            aktif_filtre = st.session_state.get("kul_liste_filtre", "TUMU")
            cls_f_tumu = " is-selected" if aktif_filtre == "TUMU" else ""
            cls_f_online = " is-selected is-online-kpi" if aktif_filtre == "ONLINE" else ""
            cls_f_aktif = " is-selected" if aktif_filtre == "AKTIF" else ""

            # 1) Tıklanabilir KPI Filtre Kartları (Sadece seçili listeyi gösterir)
            st.markdown(
                f'<div class="user-kpi-strip">'
                f'<a data-spa="1" href="?kul_filtre=TUMU{token_param}" target="_self" class="user-kpi-box{cls_f_tumu}">'
                f'<div class="user-kpi-lbl">Toplam Hesap</div><div class="user-kpi-val">{toplam_kul_sayisi}</div>'
                f'</a>'
                f'<a data-spa="1" href="?kul_filtre=ONLINE{token_param}" target="_self" class="user-kpi-box{cls_f_online}">'
                f'<div class="user-kpi-lbl" style="color:#047857;">Şu An Online</div><div class="user-kpi-val" style="color:#059669;">{online_sayisi}</div>'
                f'</a>'
                f'<a data-spa="1" href="?kul_filtre=AKTIF{token_param}" target="_self" class="user-kpi-box{cls_f_aktif}">'
                f'<div class="user-kpi-lbl">Aktif Hesap</div><div class="user-kpi-val" style="color:#1d4ed8;">{aktif_hesap_sayisi}</div>'
                f'</a>'
                f'</div>',
                unsafe_allow_html=True
            )

            # 2) Seçili KPI Filtresine Göre Listeyi Süz
            if aktif_filtre == "ONLINE":
                gosterilecek_liste = [(k, b) for k, b in zengin_kullanicilar if b["online"]]
                liste_baslik = f"🟢 Şu An Online Kullanıcılar ({len(gosterilecek_liste)})"
            elif aktif_filtre == "AKTIF":
                gosterilecek_liste = [(k, b) for k, b in zengin_kullanicilar if k.get("aktif", True)]
                liste_baslik = f"✅ Aktif Hesaplar ({len(gosterilecek_liste)})"
            else:
                gosterilecek_liste = zengin_kullanicilar
                liste_baslik = f"📋 Tüm Kullanıcılar ({len(gosterilecek_liste)})"

            # 3) Satırdaki "Düzenle" Butonuna Basıldıysa Seçili Kullanıcının Düzenleme Formunu Üstte Aç
            duzenlenen_id = st.session_state.get("duzenlenen_kul_id")
            if duzenlenen_id is not None:
                secili_duz_kayit = next((k for k, _ in zengin_kullanicilar if int(k["id"]) == int(duzenlenen_id)), None)
                if secili_duz_kayit is None:
                    st.session_state.duzenlenen_kul_id = None
                else:
                    k_id = int(secili_duz_kayit["id"])
                    k_ad = str(secili_duz_kayit.get("kullanici_adi") or "-")
                    k_yetki = str(secili_duz_kayit.get("yetki") or "KULLANICI").upper()
                    k_aktif = bool(secili_duz_kayit.get("aktif", True))
                    k_onay = True if k_yetki == "YONETICI" else bool(secili_duz_kayit.get("onay_verebilir"))
                    k_tum = True if k_yetki == "YONETICI" else bool(secili_duz_kayit.get("tum_siparisleri_gorebilir"))
                    k_rapor = True if k_yetki == "YONETICI" else bool(secili_duz_kayit.get("rapor_gorebilir"))
                    k_ktip = str(secili_duz_kayit.get("kapsam_tipi") or "TUMU").upper()
                    k_kdeger = str(secili_duz_kayit.get("kapsam_deger") or "").strip()

                    st.markdown(
                        f'<div class="report-console-head" style="margin-top:2px; padding:6px 4px;">'
                        f'<div class="report-console-title" style="font-size:12.5px;"><span>✏️ Kullanıcı Düzenle:</span><span class="report-period-badge">{html.escape(k_ad)}</span></div>'
                        f'<a data-spa="1" href="?duzenle_kul=0{token_param}" target="_self" class="close-review-link" title="Düzenlemeyi Kapat">✕</a>'
                        f'</div>',
                        unsafe_allow_html=True
                    )

                    d_yetki_sec = st.selectbox(
                        "Yetki Rolü",
                        ["Kullanıcı", "Yönetici"],
                        index=1 if k_yetki == "YONETICI" else 0,
                        key=f"duz_yetki_{k_id}"
                    )
                    d_yetki_kod = "YONETICI" if d_yetki_sec == "Yönetici" else "KULLANICI"

                    if d_yetki_kod == "YONETICI":
                        d_onay = True
                        d_tum = True
                        d_ktip = "TUMU"
                        d_kdeger = ""
                        d_rapor = True
                    else:
                        dc1, dc2, dc3 = st.columns(3)
                        with dc1:
                            d_onay = st.checkbox("Onay verebilir", value=k_onay, key=f"duz_onay_{k_id}")
                        with dc2:
                            d_tum = st.checkbox("Tüm siparişleri görebilir", value=k_tum, key=f"duz_tum_{k_id}")
                        with dc3:
                            d_rapor = st.checkbox("Raporları görebilir", value=k_rapor, key=f"duz_rapor_{k_id}")

                        if d_tum:
                            d_ktip = "TUMU"
                            d_kdeger = ""
                        else:
                            default_tur_idx = 1 if k_ktip == "SIPARIS_VEREN" else 0
                            d_tur_etiket = st.radio(
                                "Kapsam Türü",
                                ["Müşteri", "Sipariş Veren (Satıcı / Personel)"],
                                index=default_tur_idx,
                                horizontal=True,
                                key=f"duz_tur_{k_id}"
                            )
                            d_ktip = "MUSTERI" if d_tur_etiket == "Müşteri" else "SIPARIS_VEREN"
                            havuz = tum_musteriler_secenek if d_ktip == "MUSTERI" else tum_verenler_secenek
                            secenekler_list = ["[Manuel Yaz]"] + havuz
                            def_idx = secenekler_list.index(k_kdeger) if k_kdeger in secenekler_list else 0

                            dk1, dk2 = st.columns([3, 2])
                            with dk1:
                                d_sec = st.selectbox("Müşteri / Sipariş Veren", secenekler_list, index=def_idx, key=f"duz_ksec_{k_id}")
                            with dk2:
                                d_man = st.text_input("Manuel İsim", value="" if def_idx > 0 else k_kdeger, key=f"duz_kman_{k_id}")
                            d_kdeger = d_man.strip() if d_sec == "[Manuel Yaz]" else d_sec

                    with st.form(f"form_duz_kul_{k_id}"):
                        df1, df2, df3 = st.columns([2, 2, 1])
                        with df1:
                            d_ad = st.text_input("Kullanıcı Adı", value=k_ad)
                        with df2:
                            d_pw = st.text_input("Yeni Şifre (Değişmeyecekse boş bırakın)", type="password")
                        with df3:
                            d_aktif = st.checkbox("Aktif", value=k_aktif)

                        b1, b2 = st.columns([3, 1])
                        with b1:
                            guncelle_ok = st.form_submit_button("💾 Değişiklikleri Kaydet", type="primary", use_container_width=True)
                        with b2:
                            sil_ok = st.form_submit_button("🗑️ Sil", use_container_width=True)

                        if guncelle_ok:
                            try:
                                kullanici_guncelle(
                                    kullanici_id=k_id,
                                    kullanici_adi=d_ad,
                                    yeni_sifre=d_pw,
                                    yetki=d_yetki_kod,
                                    onay_verebilir=d_onay,
                                    tum_siparisleri_gorebilir=d_tum,
                                    kapsam_tipi=d_ktip,
                                    kapsam_deger=d_kdeger,
                                    rapor_gorebilir=d_rapor,
                                    aktif=d_aktif
                                )
                                st.session_state.duzenlenen_kul_id = None
                                st.session_state.flash_mesaj = f"'{d_ad.strip()}' güncellendi."
                                st.rerun()
                            except Exception as err:
                                st.error(f"Güncelleme hatası: {err}")

                        if sil_ok:
                            if k_id == st.session_state.get("kullanici_id"):
                                st.error("Aktif giriş yaptığınız kendi hesabınızı silemezsiniz.")
                            else:
                                try:
                                    kullanici_sil(k_id)
                                    st.session_state.duzenlenen_kul_id = None
                                    st.session_state.flash_mesaj = f"'{k_ad}' silindi."
                                    st.rerun()
                                except Exception as err:
                                    st.error(f"Silme hatası: {err}")

            # 4) Sade & Profesyonel Kullanıcı Tablosu (Yetki bilgileri yok, sağda Düzenle butonu var)
            st.markdown(
                f'<div class="feed-header-bar" style="margin-bottom:5px;">'
                f'<span class="feed-count-pill"><strong>{html.escape(liste_baslik)}</strong></span>'
                f'</div>',
                unsafe_allow_html=True
            )

            if not gosterilecek_liste:
                st.info("Bu filtreye uygun kullanıcı bulunmuyor.")
            else:
                tablo_satirlar_html = []
                for k_item, k_bilgi in gosterilecek_liste:
                    k_id = int(k_item["id"])
                    k_ad = str(k_item.get("kullanici_adi") or "-")
                    k_yetki = str(k_item.get("yetki") or "KULLANICI").upper()
                    k_aktif = bool(k_item.get("aktif", True))

                    harfler = "".join([p[0] for p in k_ad.split()[:2]]).upper() or "K"
                    av_cls = " is-inactive" if not k_aktif else ("" if k_yetki == "YONETICI" else " is-user")
                    online_dot_html = '<span class="avatar-online-dot"></span>' if k_bilgi["online"] else ""

                    row_cls = ""
                    if not k_aktif:
                        row_cls = "is-row-inactive"
                    elif k_bilgi["online"]:
                        row_cls = "is-row-online"

                    role_cls = "admin" if k_yetki == "YONETICI" else "user"
                    role_txt = "YÖNETİCİ" if k_yetki == "YONETICI" else "KULLANICI"

                    if not k_aktif:
                        durum_rozet = '<span class="status-badge-passive">● PASİF</span>'
                    elif k_bilgi["online"]:
                        durum_rozet = '<span class="status-badge-online"><span class="live-dot-core"></span>ONLINE</span>'
                    else:
                        durum_rozet = '<span class="status-badge-offline">○ Çevrimdışı</span>'

                    is_editing_now = (duzenlenen_id is not None and int(duzenlenen_id) == k_id)
                    edit_cls = " is-editing" if is_editing_now else ""
                    edit_href = f"?duzenle_kul={0 if is_editing_now else k_id}{token_param}"

                    tablo_satirlar_html.append(
                        f'<tr class="{row_cls}">'
                        f'<td>'
                        f'<div class="tbl-user-cell">'
                        f'<div class="user-avatar-circle{av_cls}">{html.escape(harfler)}{online_dot_html}</div>'
                        f'<div class="tbl-user-meta">'
                        f'<span class="tbl-user-title">{html.escape(k_ad)}</span>'
                        f'<span class="tbl-user-sub"><span class="user-role-pill {role_cls}" style="padding:1px 5px; font-size:8.2px;">{role_txt}</span></span>'
                        f'</div>'
                        f'</div>'
                        f'</td>'
                        f'<td>'
                        f'<div class="login-ts-box">'
                        f'{durum_rozet}'
                        f'<span class="login-ts-main">{html.escape(k_bilgi["giris_ana"])}</span>'
                        f'<span class="login-ts-rel">{html.escape(k_bilgi["giris_goreli"])}</span>'
                        f'</div>'
                        f'</td>'
                        f'<td style="text-align:right; width:1%;">'
                        f'<a data-spa="1" href="{edit_href}" target="_self" class="tbl-edit-btn{edit_cls}">✏️ Düzenle</a>'
                        f'</td>'
                        f'</tr>'
                    )

                st.markdown(
                    f'<div class="pro-user-table-wrap">'
                    f'<table class="pro-user-table">'
                    f'<thead><tr>'
                    f'<th>Kullanıcı</th>'
                    f'<th>Durum & Son Giriş</th>'
                    f'<th style="text-align:right;">İşlem</th>'
                    f'</tr></thead>'
                    f'<tbody>{"".join(tablo_satirlar_html)}</tbody>'
                    f'</table>'
                    f'</div>',
                    unsafe_allow_html=True
                )

    st.stop()


# ==============================================================================
# ÖZET VERİ RAPORU PENCERESİ (HAMBURGER MENÜDEN AÇILIR)
# ==============================================================================
if st.session_state.get("rapor_acik") and rapor_yetkisi_var:
    df_rapor_kaynak = df_sip.copy()
    if not df_rapor_kaynak.empty and "tarih" in df_rapor_kaynak.columns:
        df_rapor_kaynak["_donem_tuple"] = df_rapor_kaynak["tarih"].apply(donem_etiketi_cikar)
    else:
        df_rapor_kaynak["_donem_tuple"] = None

    mevcut_donem_tuplelar = sorted(
        {t for t in df_rapor_kaynak["_donem_tuple"].dropna().tolist()},
        key=lambda x: (x[0], x[1]),
        reverse=True
    )

    now_ist = datetime.now(ZoneInfo("Europe/Istanbul"))
    guncel_ay_etiket = f"{AY_ISIMLERI_TR[now_ist.month]}-{now_ist.year}"
    sonraki_ay = 1 if now_ist.month == 12 else now_ist.month + 1
    sonraki_yil = now_ist.year + 1 if now_ist.month == 12 else now_ist.year
    sonraki_ay_etiket = f"{AY_ISIMLERI_TR[sonraki_ay]}-{sonraki_yil}"

    donem_secenekleri = [t[2] for t in mevcut_donem_tuplelar]
    for zorunlu_donem in (guncel_ay_etiket, sonraki_ay_etiket):
        if zorunlu_donem not in donem_secenekleri:
            donem_secenekleri.insert(0, zorunlu_donem)
    donem_secenekleri.append("TÜM DÖNEMLER")

    varsayilan_donem = guncel_ay_etiket if guncel_ay_etiket in donem_secenekleri else donem_secenekleri[0]
    if "rapor_secili_donem" not in st.session_state or st.session_state.rapor_secili_donem not in donem_secenekleri:
        st.session_state.rapor_secili_donem = varsayilan_donem

    st.markdown(
        f'<div class="report-console">'
        f'<div class="report-console-head">'
        f'<div class="report-console-title"><span>📊 ÖZET VERİ RAPORU</span><span class="report-period-badge">{html.escape(st.session_state.rapor_secili_donem)}</span></div>'
        f'<a data-spa="1" href="?rapor=0{token_param}" target="_self" class="close-review-link" title="Akışa Dön">✕</a>'
        f'</div>',
        unsafe_allow_html=True
    )

    secili_donem = st.selectbox(
        "Dönem Seçimi",
        donem_secenekleri,
        key="rapor_secili_donem",
        label_visibility="collapsed"
    )

    if secili_donem == "TÜM DÖNEMLER":
        df_donem = df_rapor_kaynak
        onceki_donem_etiket = None
        df_onceki = pd.DataFrame()
    else:
        df_donem = df_rapor_kaynak[
            df_rapor_kaynak["_donem_tuple"].apply(lambda x: x[2] if isinstance(x, tuple) else None) == secili_donem
        ]
        # Bir önceki dönemle karşılaştırma göstergesi
        ay_listesi_sadece = [d for d in donem_secenekleri if d != "TÜM DÖNEMLER"]
        curr_idx = ay_listesi_sadece.index(secili_donem) if secili_donem in ay_listesi_sadece else -1
        if curr_idx >= 0 and (curr_idx + 1) < len(ay_listesi_sadece):
            onceki_donem_etiket = ay_listesi_sadece[curr_idx + 1]
            df_onceki = df_rapor_kaynak[
                df_rapor_kaynak["_donem_tuple"].apply(lambda x: x[2] if isinstance(x, tuple) else None) == onceki_donem_etiket
            ]
        else:
            onceki_donem_etiket = None
            df_onceki = pd.DataFrame()

    toplam_donem_sip = len(df_donem)
    donem_tamam = len(df_donem[df_donem["operasyon"].isin(["TAMAMLANDI", "MUHASEBEYE İLETİLDİ"])]) if toplam_donem_sip else 0
    donem_aktif = len(
        df_donem[
            (~df_donem["operasyon"].isin(["TAMAMLANDI", "MUHASEBEYE İLETİLDİ", "İPTAL EDİLDİ", "REDDEDİLDİ"])) &
            (df_donem["durum"].fillna("").str.replace("i", "İ").str.upper() != "İPTAL")
        ]
    ) if toplam_donem_sip else 0
    donem_iptal = max(toplam_donem_sip - donem_tamam - donem_aktif, 0)

    pay_tamam = int(round((donem_tamam / max(toplam_donem_sip, 1)) * 100)) if toplam_donem_sip else 0
    pay_aktif = int(round((donem_aktif / max(toplam_donem_sip, 1)) * 100)) if toplam_donem_sip else 0
    pay_iptal = max(100 - pay_tamam - pay_aktif, 0) if toplam_donem_sip else 0

    genel_toplam_sip = max(len(df_rapor_kaynak), 1)
    genel_pay = int(round((toplam_donem_sip / genel_toplam_sip) * 100)) if toplam_donem_sip else 0

    if onceki_donem_etiket:
        onceki_sayi = len(df_onceki)
        fark = toplam_donem_sip - onceki_sayi
        if fark > 0:
            delta_html = f'<span class="report-delta-pill" style="background:rgba(16,185,129,0.14); color:#047857;">▲ +{fark} ({html.escape(onceki_donem_etiket)})</span>'
        elif fark < 0:
            delta_html = f'<span class="report-delta-pill" style="background:rgba(239,68,68,0.13); color:#b91c1c;">▼ {fark} ({html.escape(onceki_donem_etiket)})</span>'
        else:
            delta_html = f'<span class="report-delta-pill" style="background:rgba(100,116,139,0.12); color:#475569;">= Sabit ({html.escape(onceki_donem_etiket)})</span>'
    else:
        delta_html = f'<span class="report-delta-pill" style="background:rgba(0,82,255,0.10); color:#1d4ed8;">Genel Pay %{genel_pay}</span>'

    def seri_hazirla(col_name: str, bos_etiket: str = "Belirtilmemiş"):
        if df_donem.empty or col_name not in df_donem.columns:
            return pd.Series(dtype="int64")
        temiz = df_donem[col_name].fillna("").astype(str).str.strip()
        temiz = temiz.replace({"": bos_etiket, "None": bos_etiket, "nan": bos_etiket, "-": bos_etiket})
        return temiz.value_counts()

    op_dagilim = seri_hazirla("operasyon", "BELİRSİZ")
    firma_dagilim = seri_hazirla("firma", "Belirtilmemiş")
    veren_dagilim = seri_hazirla("siparis_veren", "Belirtilmemiş")
    musteri_dagilim = seri_hazirla("musteri", "Belirtilmemiş")

    palet_op = ["#1d4ed8", "#10b981", "#f97316", "#0284c7", "#7c3aed", "#ef4444", "#475569"]
    palet_firma = ["#1d4ed8", "#0ea5e9", "#2563eb", "#0284c7", "#3b82f6", "#6366f1"]
    palet_personel = ["#10b981", "#059669", "#0d9488", "#14b8a6", "#0284c7", "#1d4ed8"]
    palet_musteri = ["#f97316", "#ea580c", "#d97706", "#1d4ed8", "#7c3aed", "#059669"]

    rapor_govde_html = (
        f'<div class="report-summary-strip">'
        f'<div class="report-mini-kpi"><div class="report-mini-lbl">Dönem Toplamı</div><div class="report-mini-val">{toplam_donem_sip}</div><span class="report-mini-sub">Genel %{genel_pay}</span></div>'
        f'<div class="report-mini-kpi"><div class="report-mini-lbl">Tamamlanan</div><div class="report-mini-val" style="color:#059669;">{donem_tamam}</div><span class="report-mini-sub" style="background:rgba(16,185,129,0.12); color:#047857;">%{pay_tamam} Oran</span></div>'
        f'<div class="report-mini-kpi"><div class="report-mini-lbl">Devam Eden</div><div class="report-mini-val" style="color:#1d4ed8;">{donem_aktif}</div><span class="report-mini-sub" style="background:rgba(0,82,255,0.10); color:#1d4ed8;">%{pay_aktif} Oran</span></div>'
        f'</div>'
        f'<div class="report-compare-card">'
        f'<div class="report-compare-head"><span>Dönem Tamamlanma & Hacim Dengesi</span>{delta_html}</div>'
        f'<div class="report-stack-bar">'
        f'<div class="report-stack-seg" style="width:{pay_tamam}%; background:linear-gradient(90deg,#10b981,#059669);" title="Tamamlanan %{pay_tamam}"></div>'
        f'<div class="report-stack-seg" style="width:{pay_aktif}%; background:linear-gradient(90deg,#1d4ed8,#38bdf8);" title="Devam Eden %{pay_aktif}"></div>'
        f'<div class="report-stack-seg" style="width:{pay_iptal}%; background:#cbd5e1;" title="Diğer/İptal %{pay_iptal}"></div>'
        f'</div>'
        f'<div class="report-stack-legend">'
        f'<span><i class="legend-dot" style="background:#10b981;"></i>Tamam %{pay_tamam}</span>'
        f'<span><i class="legend-dot" style="background:#1d4ed8;"></i>Aktif %{pay_aktif}</span>'
        f'<span><i class="legend-dot" style="background:#94a3b8;"></i>Diğer %{pay_iptal} ({donem_iptal})</span>'
        f'</div>'
        f'</div>'
        + haftalik_gunluk_nabiz_html(df_donem)
        + santiye_sehir_isi_bari_html(df_donem)
        + operasyon_asamalari_ozet_html(df_donem)
        + en_yogun_firmalar_ve_personel_html(firma_dagilim, veren_dagilim, toplam_donem_sip)
        + rapor_dagilim_karti_html("1. Operasyon Aşama Dağılımı", op_dagilim, toplam_donem_sip, palet_op)
        + rapor_dagilim_karti_html("2. Firma Bazlı Sipariş Yoğunluğu", firma_dagilim, toplam_donem_sip, palet_firma)
        + rapor_dagilim_karti_html("3. Sipariş Veren Personel Yoğunluğu", veren_dagilim, toplam_donem_sip, palet_personel)
        + rapor_dagilim_karti_html("4. Müşteri Bazlı Sipariş Yoğunluğu", musteri_dagilim, toplam_donem_sip, palet_musteri)
        + '</div>'
    )

    st.markdown(rapor_govde_html, unsafe_allow_html=True)
    st.stop()


# ==============================================================================
# YÖNETİCİ TAM EKRAN ONAY İNCELEME KONSOLU
# ==============================================================================
if inceleme_aktif_mi:
    inc_no = int(st.session_state.onay_inceleme_sip_no)
    inc_rows = df_sip[df_sip["siparis_no"] == inc_no]

    if inc_rows.empty:
        st.session_state.onay_inceleme_sip_no = None
        st.rerun()

    inc_row = inc_rows.iloc[0]

    if bekleyen_karar_param == "ONAYLA":
        karari_uygula(inc_no, inc_row, "ONAYLANDI")
    elif bekleyen_karar_param == "REDDET":
        karari_uygula(inc_no, inc_row, "REDDEDİLDİ")
    elif bekleyen_karar_param == "REVIZE":
        st.session_state.bekleyen_revize_sip_no = inc_no
        st.rerun()

    if st.session_state.get("bekleyen_revize_sip_no") == inc_no:
        revize_not_penceresi(inc_no, inc_row)

    rozet_h, grid_h, tablo_h = siparis_detay_html_olustur(inc_row, inc_no, vurgulu_onay=True)

    st.markdown(
        f'<div class="review-console">'
        f'<div class="review-console-head">'
        f'<div class="review-console-title"><span>📋 ONAY İNCELEME</span><span class="review-id-pill">#{inc_no}</span></div>'
        f'<a data-spa="1" href="?incele_kapat=1{token_param}" target="_self" class="close-review-link" title="Listeye Dön">✕</a>'
        f'</div>'
        f'{rozet_h}{grid_h}{tablo_h}'
        f'<div class="onay-aksiyon-bar">'
        f'<a data-spa="1" href="?incele={inc_no}&karar=ONAYLA{token_param}" target="_self" class="aksiyon-btn aksiyon-onayla">✓ ONAYLA</a>'
        f'<a data-spa="1" href="?incele={inc_no}&karar=REVIZE{token_param}" target="_self" class="aksiyon-btn aksiyon-revize">✎ REVİZE</a>'
        f'<a data-spa="1" href="?incele={inc_no}&karar=REDDET{token_param}" target="_self" class="aksiyon-btn aksiyon-reddet">✕ REDDET</a>'
        f'</div>'
        f'</div>',
        unsafe_allow_html=True
    )
    st.stop()


# 3. 3'lü Kompakt KPI Şeridi (Aktif Sevk | Onay Bekleyen | Tamamlanan)
toplam_kayit_payda = max(len(df_sip), 1)
pct_sevk = int(round((sevk_bekleyen / toplam_kayit_payda) * 100)) if len(df_sip) else 0
pct_onay = int(round((onay_bekleyen / toplam_kayit_payda) * 100)) if len(df_sip) else 0
pct_tamam = int(round((tamamlandi_siparis / toplam_kayit_payda) * 100)) if len(df_sip) else 0

cls_sevk = " kpi-selected" if st.session_state.kpi_mod == "SEVK" else ""
cls_onay = " kpi-selected" if st.session_state.kpi_mod == "ONAY" else ""
cls_tamam = " kpi-selected" if st.session_state.kpi_mod == "TAMAMLANDI" else ""

spk_sevk = bento_sparkline_svg(df_sip, "SEVK", "#1d4ed8")
spk_onay = bento_sparkline_svg(df_sip, "ONAY", "#f97316")
spk_tamam = bento_sparkline_svg(df_sip, "TAMAMLANDI", "#10b981")

st.markdown(
    f'<div class="kpi-deck">'
    f'<a data-spa="1" href="?kpi=SEVK{token_param}" target="_self" class="kpi-tile kpi-t-blue{cls_sevk}">'
    f'<div class="kpi-tile-top"><span class="kpi-tag">Aktif Sevk</span><span class="kpi-dot-wrap"><span class="kpi-dot-ring"></span><span class="kpi-badge-dot"></span></span></div>'
    f'<div class="kpi-tile-mid"><span class="kpi-num">{sevk_bekleyen}</span><span class="kpi-pct">%{pct_sevk}</span></div>'
    f'{spk_sevk}'
    f'</a>'
    f'<a data-spa="1" href="?kpi=ONAY{token_param}" target="_self" class="kpi-tile kpi-t-amber{cls_onay}">'
    f'<div class="kpi-tile-top"><span class="kpi-tag">Onay Bekleyen</span><span class="kpi-dot-wrap"><span class="kpi-dot-ring"></span><span class="kpi-badge-dot"></span></span></div>'
    f'<div class="kpi-tile-mid"><span class="kpi-num">{onay_bekleyen}</span><span class="kpi-pct">%{pct_onay}</span></div>'
    f'{spk_onay}'
    f'</a>'
    f'<a data-spa="1" href="?kpi=TAMAMLANDI{token_param}" target="_self" class="kpi-tile kpi-t-emerald{cls_tamam}">'
    f'<div class="kpi-tile-top"><span class="kpi-tag">Tamamlanan</span><span class="kpi-dot-wrap"><span class="kpi-dot-ring"></span><span class="kpi-badge-dot"></span></span></div>'
    f'<div class="kpi-tile-mid"><span class="kpi-num">{tamamlandi_siparis}</span><span class="kpi-pct">%{pct_tamam}</span></div>'
    f'{spk_tamam}'
    f'</a>'
    f'</div>',
    unsafe_allow_html=True
)

# 4. Kompakt Arama + Filtre Popover
col_search, col_filter = st.columns([6, 1], gap="small")

with col_search:
    arama = st.text_input(
        "Ara",
        key="arama_metni",
        placeholder="Sipariş no, firma, müşteri, şantiye, plaka ara...",
        label_visibility="collapsed"
    )

with col_filter:
    op_listesi = ["[TÜMÜ]"] + sorted(df_sip["operasyon"].dropna().unique().tolist()) if not df_sip.empty else ["[TÜMÜ]"]
    firma_listesi = ["[TÜMÜ]"] + sorted(df_sip["firma"].dropna().unique().tolist()) if not df_sip.empty else ["[TÜMÜ]"]
    musteri_listesi = ["[TÜMÜ]"] + sorted(df_sip["musteri"].dropna().unique().tolist()) if not df_sip.empty else ["[TÜMÜ]"]

    aktif_filtre_sayisi = 0
    if st.session_state.get("f_op", "[TÜMÜ]") != "[TÜMÜ]":
        aktif_filtre_sayisi += 1
    if st.session_state.get("f_firma", "[TÜMÜ]") != "[TÜMÜ]":
        aktif_filtre_sayisi += 1
    if st.session_state.get("f_musteri", "[TÜMÜ]") != "[TÜMÜ]":
        aktif_filtre_sayisi += 1

    filtre_etiketi = f"⚙️ {aktif_filtre_sayisi}" if aktif_filtre_sayisi > 0 else "⚙️"

    with st.popover(filtre_etiketi, use_container_width=True):
        st.markdown("**Hızlı Liste Filtreleri**")
        secilen_op = st.selectbox("Operasyon Durumu", op_listesi, key="f_op")
        secilen_firma = st.selectbox("Tedarikçi Firma", firma_listesi, key="f_firma")
        secilen_musteri = st.selectbox("Müşteri", musteri_listesi, key="f_musteri")

        st.markdown("---")
        gizle_muhasebe = st.checkbox(
            "Tamamlanan & Muhasebeyi gizle",
            value=(st.session_state.kpi_mod == "SEVK"),
            key="f_gizle_muh"
        )
        gizle_iptal = st.checkbox(
            "İptalleri gizle",
            value=(st.session_state.kpi_mod == "SEVK"),
            key="f_gizle_ipt"
        )

        st.markdown("---")
        if st.button("🧹 Filtreleri Sıfırla", use_container_width=True):
            filtreleri_sifirla()
            st.rerun()

# Flash bildirim banner'ı (varsa 3 sn sonra otomatik kaybolur)
if st.session_state.flash_mesaj:
    st.markdown(
        f'<div id="sy-auto-toast" class="auto-toast-banner">'
        f'<span>✓</span><span>{html.escape(st.session_state.flash_mesaj)}</span>'
        f'</div>',
        unsafe_allow_html=True
    )
    components.html(
        """
        <script>
        setTimeout(function() {
            const el = window.parent.document.getElementById('sy-auto-toast');
            if (el) {
                el.style.opacity = '0';
                setTimeout(() => el.remove(), 350);
            }
        }, 3000);
        </script>
        """,
        height=0,
        width=0
    )
    st.session_state.flash_mesaj = None

# 5. Filtreleme İşlemi
df_filtered = df_sip.copy()

if not df_filtered.empty:
    if secilen_op != "[TÜMÜ]":
        df_filtered = df_filtered[df_filtered["operasyon"] == secilen_op]
    if secilen_firma != "[TÜMÜ]":
        df_filtered = df_filtered[df_filtered["firma"] == secilen_firma]
    if secilen_musteri != "[TÜMÜ]":
        df_filtered = df_filtered[df_filtered["musteri"] == secilen_musteri]

    if gizle_muhasebe and secilen_op not in ("TAMAMLANDI", "MUHASEBEYE İLETİLDİ"):
        df_filtered = df_filtered[~df_filtered["operasyon"].isin(["TAMAMLANDI", "MUHASEBEYE İLETİLDİ"])]

    if gizle_iptal and secilen_op != "İPTAL EDİLDİ":
        df_filtered = df_filtered[
            (df_filtered["operasyon"] != "İPTAL EDİLDİ") &
            (df_filtered["durum"].fillna("").str.replace("i", "İ").str.upper() != "İPTAL")
        ]

    if arama.strip():
        q = arama.strip().lower()
        arama_sutunlari = [c for c in ["siparis_no", "firma", "musteri", "santiye", "sehir", "plaka", "ted_sip_no", "notlar", "siparis_veren"] if c in df_filtered.columns]
        if arama_sutunlari:
            mask = df_filtered[arama_sutunlari].astype(str).apply(lambda col: col.str.lower().str.contains(q, na=False)).any(axis=1)
            df_filtered = df_filtered[mask]

# 6. Akış Başlık Şeridi & Kart Listesi
toplam_bulunan = len(df_filtered)
mod_baslik_map = {
    "SEVK": "AKTİF SEVKİYAT AKIŞI",
    "ONAY": "ONAY BEKLEYENLER",
    "TAMAMLANDI": "TAMAMLANAN ARŞİV"
}
aktif_mod_etiket = mod_baslik_map.get(st.session_state.kpi_mod, "SİPARİŞ AKIŞI")
if arama.strip() or aktif_filtre_sayisi > 0:
    aktif_mod_etiket = "FİLTRELENMİŞ SONUÇLAR"

st.markdown(
    f'<div class="feed-header-bar">'
    f'<span class="feed-count-pill">Kayıt: <strong>{toplam_bulunan}</strong></span>'
    f'<span class="feed-mode-badge">{aktif_mod_etiket}</span>'
    f'</div>',
    unsafe_allow_html=True
)

if toplam_bulunan == 0:
    st.markdown(
        '<div class="empty-state-box">'
        '<div class="empty-state-icon">📭</div>'
        '<div class="empty-state-title">Kriterlere Uygun Sipariş Bulunamadı</div>'
        '<div class="empty-state-desc">Arama terimini temizleyin veya farklı bir durum filtresi seçin.</div>'
        '</div>',
        unsafe_allow_html=True
    )
else:
    gosterilen_adet = min(st.session_state.sayfa_limiti, toplam_bulunan)
    df_gosterim = df_filtered.head(gosterilen_adet)

    animasyon_aktif_mi = not st.session_state.get("ilk_giris_animasyonu_yapildi", False)
    if animasyon_aktif_mi:
        st.session_state.ilk_giris_animasyonu_yapildi = True

    cards_html_parts = []
    for kart_idx, (_, row) in enumerate(df_gosterim.iterrows()):
        stagger_idx = min(kart_idx, 10)
        stagger_style = f"--stagger-i:{stagger_idx}; " if animasyon_aktif_mi else ""

        sip_no = row.get("siparis_no", "-")
        firma_raw = md_temizle(row.get("firma"))
        musteri_raw = md_temizle(row.get("musteri"))
        santiye_raw = md_temizle(row.get("santiye"))
        sehir_raw = md_temizle(row.get("sehir"))
        tarih_raw = md_temizle(row.get("tarih"))
        op_val = str(row.get("operasyon") or "-")
        op_upper = op_val.upper()

        st_info = OP_STYLE.get(op_upper, DEFAULT_OP_STYLE)
        accent_color = st_info["color"]
        accent_bg = st_info["bg"]
        accent_border = st_info["border"]
        short_op = st_info["short"]
        pulse_cls = " pulse" if st_info["pulse"] else ""

        firma_esc = html.escape(firma_raw)
        musteri_esc = html.escape(musteri_raw)
        santiye_esc = html.escape(santiye_raw)
        sehir_esc = html.escape(sehir_raw)
        tarih_esc = html.escape(tarih_raw)
        short_op_esc = html.escape(short_op)

        onay_bekliyor_mu = (op_upper == "ONAY BEKLİYOR")
        pending_cls = " is-pending-approval" if onay_bekliyor_mu else ""

        if yetki_tipi != "YONETICI" and not tum_siparis_yetkisi_var and kapsam_tipi == "MUSTERI":
            rota_html = f"{firma_esc} <span class='route-arrow'>▸</span> {santiye_esc}"
            alt_bilgi_html = f"<span class='card-meta-site'>📍 {sehir_esc}</span>"
        else:
            rota_html = f"{firma_esc} <span class='route-arrow'>▸</span> {musteri_esc}"
            lokasyon = f"{santiye_esc} ({sehir_esc})" if sehir_raw != "-" else santiye_esc
            alt_bilgi_html = f"<span class='card-meta-site'>📍 {lokasyon}</span>"

        # Kart altı eylem & telemetri şeridi
        veren_raw = md_temizle(row.get("siparis_veren"))
        arac_raw = md_temizle(row.get("arac"))
        footer_meta_parts = []
        if veren_raw != "-":
            footer_meta_parts.append(f"👤 {html.escape(veren_raw)}")
        if arac_raw != "-":
            footer_meta_parts.append(f"🚛 {html.escape(arac_raw)}")
        footer_meta_str = " · ".join(footer_meta_parts) if footer_meta_parts else f"Sipariş #{sip_no}"

        if onay_yetkisi_var and onay_bekliyor_mu:
            card_footer = (
                f"<div class='card-footer-strip'>"
                f"<span class='card-footer-meta'>{footer_meta_str}</span>"
                f"<a data-spa='1' href='?incele={sip_no}{token_param}' target='_self' class='card-footer-cta'>⚡ Onay Konsolunu Aç</a>"
                f"</div>"
            )
        else:
            card_footer = (
                f"<div class='card-footer-strip'>"
                f"<span class='card-footer-meta'>{footer_meta_str}</span>"
                f"<span style='font-family:\"JetBrains Mono\",monospace; font-size:9px; color:#64748b;'>#{sip_no}</span>"
                f"</div>"
            )

        rozet_h, grid_h, tablo_h = siparis_detay_html_olustur(row, sip_no, vurgulu_onay=False, footer_html=card_footer)

        has_row_wrap = bool(onay_yetkisi_var and onay_bekliyor_mu)
        card_stagger = "" if has_row_wrap else stagger_style

        card_html = (
            f"<details class='neo-card{pending_cls}' style='{card_stagger}--accent-color:{accent_color}; --accent-bg:{accent_bg}; --accent-border:{accent_border};'>"
            f"<summary>"
            f"<div class='card-left-rail'>"
            f"<span class='sip-no-chip'><span class='status-dot{pulse_cls}'></span>#{sip_no}</span>"
            f"<div class='card-main-info'>"
            f"<div class='card-route-line'>{rota_html}</div>"
            f"<div class='card-meta-line'>{alt_bilgi_html}<span>•</span><span class='card-meta-date'>{tarih_esc}</span></div>"
            f"</div>"
            f"</div>"
            f"<div class='card-right-rail'>"
            f"<span class='mini-op-pill'>{short_op_esc}</span>"
            f"<span class='neo-chevron'>▸</span>"
            f"</div>"
            f"</summary>"
            f"<div class='neo-card-body'>{rozet_h}{grid_h}{tablo_h}</div>"
            f"</details>"
        )

        if has_row_wrap:
            wrap_style = f" style='{stagger_style.strip()}'" if stagger_style else ""
            cards_html_parts.append(
                f"<div class='sip-row-wrap'{wrap_style}>"
                f"{card_html}"
                f"<a data-spa='1' href='?incele={sip_no}{token_param}' target='_self' class='quick-inspect-btn' title='Siparişi İncele'>"
                f"<span class='qi-icon'>⚡</span>"
                f"<span class='qi-txt'>ONAY</span>"
                f"</a>"
                f"</div>"
            )
        else:
            cards_html_parts.append(card_html)

    oran_yuzde = int((gosterilen_adet / toplam_bulunan) * 100)
    pagination_html = (
        f"<div class='pagination-box'>"
        f"<div class='pagination-text'>Gösterilen: <strong>{gosterilen_adet}</strong> / <strong>{toplam_bulunan}</strong> sipariş</div>"
        f"<div class='progress-track'><div class='progress-fill' style='width:{oran_yuzde}%;'></div></div>"
        f"</div>"
    )

    if gosterilen_adet < toplam_bulunan:
        kalan = toplam_bulunan - gosterilen_adet
        eklenecek = min(25, kalan)
        pagination_html += (
            f"<a data-spa='1' href='?action=more{token_param}' target='_self' class='load-more-link'>"
            f"⬇️ Daha Fazla Yükle (+{eklenecek} Sipariş)"
            f"</a>"
        )

    stream_cascade_cls = " sy-stream-cascade" if animasyon_aktif_mi else ""
    st.markdown(
        f"<div id='sy-scroll-stream' class='sy-scroll-stream{stream_cascade_cls}'>"
        f"<div class='sip-stream'>{''.join(cards_html_parts)}</div>"
        f"{pagination_html}"
        f"</div>",
        unsafe_allow_html=True
    )
