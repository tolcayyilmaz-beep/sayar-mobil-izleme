import os
import json
import time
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
    f'<img src="{LOGO_DATA_URI}" class="brand-logo" alt="Sayar Yapı" title="Komuta Menüsünü Aç">'
    if LOGO_DATA_URI
    else '<div class="brand-monogram" title="Komuta Menüsünü Aç">SY</div>'
)

# Sayfa ve Mobil Görünüm Ayarları
st.set_page_config(
    page_title="Sayar Yapı | Komuta & Telemetri Radarı v3",
    page_icon=LOGO_DATA_URI if LOGO_DATA_URI else "🏗️",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# iOS Ana Ekran İkonu + SPA Link Yakalayıcı + Logo Hamburger Menü + Canlı Saat + Akış Yüksekliği + Accordion + Komuta Kısayolları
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

        if (!win.__logoMenuHooked) {{
            win.__logoMenuHooked = true;
            doc.addEventListener('click', function(e) {{
                const logoEl = e.target.closest('.brand-logo, .brand-monogram, #sy-menu-trigger');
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
                if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {{
                    e.preventDefault();
                    const searchInput = doc.querySelector('div[data-testid="stTextInput"] input');
                    if (searchInput) searchInput.focus();
                }}
            }}, true);
        }}

        if (!win.__spaLinkHooked) {{
            win.__spaLinkHooked = true;
            doc.addEventListener('click', function(e) {{
                const a = e.target.closest('a[data-spa="1"]');
                if (!a) return;
                e.preventDefault();
                const href = a.getAttribute('href');
                if (!href) return;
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

        function updateStreamHeight() {{
            const streamEl = doc.getElementById('sy-scroll-stream');
            if (!streamEl) return;
            const rect = streamEl.getBoundingClientRect();
            const vh = win.innerHeight || doc.documentElement.clientHeight;
            const avail = Math.max(240, Math.floor(vh - rect.top - 10));
            streamEl.style.height = avail + 'px';
            streamEl.style.maxHeight = avail + 'px';
        }}

        updateStreamHeight();
        setTimeout(updateStreamHeight, 100);
        setTimeout(updateStreamHeight, 350);
        setTimeout(updateStreamHeight, 800);
        if (!win.__streamResizeHooked) {{
            win.__streamResizeHooked = true;
            win.addEventListener('resize', updateStreamHeight);
            win.addEventListener('orientationchange', updateStreamHeight);
            const obs = new MutationObserver(updateStreamHeight);
            obs.observe(doc.body, {{ childList: true, subtree: true }});
        }}
    }})();
    </script>
    """,
    height=0,
    width=0
)

# ==============================================================================
# ULTRAMODERN SPATIAL OBSIDIAN & FROSTED TELEMETRY CSS (HIGH-TECH COMMAND UI)
# ==============================================================================
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;600;700&family=Plus+Jakarta+Sans:wght@500;600;700;800&family=JetBrains+Mono:wght@500;600;700;800&display=swap');

:root {
    --bg-void: #060a14;
    --bg-deep: #0b1120;
    --bg-panel: rgba(15, 23, 42, 0.72);
    --bg-panel-elevated: rgba(22, 32, 56, 0.84);
    --bg-card: rgba(17, 25, 46, 0.78);
    --bg-card-hover: rgba(26, 38, 68, 0.90);
    --ink-primary: #f8fafc;
    --ink-secondary: #cbd5e1;
    --ink-muted: #64748b;
    --ink-dim: #475569;
    --neon-cyan: #00f0ff;
    --neon-blue: #3b82f6;
    --neon-indigo: #6366f1;
    --neon-emerald: #10b981;
    --neon-amber: #f59e0b;
    --neon-orange: #fb923c;
    --neon-rose: #f43f5e;
    --border-hairline: rgba(148, 163, 184, 0.14);
    --border-glow: rgba(0, 240, 255, 0.35);
    --shadow-spatial:
        0 12px 32px -8px rgba(0, 0, 0, 0.65),
        0 2px 8px -2px rgba(0, 0, 0, 0.45),
        inset 0 1px 0 rgba(255, 255, 255, 0.08);
    --shadow-card:
        0 6px 20px -6px rgba(0, 0, 0, 0.55),
        inset 0 1px 0 rgba(255, 255, 255, 0.06);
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

/* Ultramodern Uzamsal Telemetri Grid + Aurora Mesh Arka Plan */
html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {
    max-width: 100vw !important;
    overflow-x: hidden !important;
    font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif !important;
    font-variant-numeric: tabular-nums;
    background-color: var(--bg-void) !important;
    background-image:
        radial-gradient(ellipse 80% 45% at 15% -5%, rgba(0, 240, 255, 0.14) 0%, transparent 55%),
        radial-gradient(ellipse 70% 40% at 88% 0%, rgba(99, 102, 241, 0.18) 0%, transparent 50%),
        radial-gradient(ellipse 60% 45% at 50% 105%, rgba(16, 185, 129, 0.10) 0%, transparent 55%),
        linear-gradient(rgba(148, 163, 184, 0.035) 1px, transparent 1px),
        linear-gradient(90deg, rgba(148, 163, 184, 0.035) 1px, transparent 1px) !important;
    background-size: 100% 100%, 100% 100%, 100% 100%, 24px 24px, 24px 24px !important;
    background-position: 0 0, 0 0, 0 0, 0 0, 0 0 !important;
    color: var(--ink-primary) !important;
    -webkit-font-smoothing: antialiased;
}

*, *::before, *::after {
    box-sizing: border-box !important;
}

.block-container {
    max-width: 740px !important;
    margin: 0 auto !important;
    padding: 8px 0.55rem 0.75rem 0.55rem !important;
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
   KEYFRAMES & HOLOGRAPHIC TELEMETRY ANIMATIONS
   ========================================================================== */
@keyframes pulseBeacon {
    0% { transform: scale(0.8); opacity: 0.95; }
    70% { transform: scale(2.4); opacity: 0; }
    100% { transform: scale(2.4); opacity: 0; }
}

@keyframes radarSweep {
    0% { background-position: -200% 0; }
    100% { background-position: 200% 0; }
}

@keyframes holoSlideIn {
    from { opacity: 0; transform: translateY(-6px) scale(0.99); }
    to { opacity: 1; transform: translateY(0) scale(1); }
}

@keyframes borderBreath {
    0%, 100% { border-color: rgba(251, 146, 60, 0.35); box-shadow: 0 0 18px -4px rgba(251, 146, 60, 0.25); }
    50% { border-color: rgba(251, 146, 60, 0.75); box-shadow: 0 0 24px -2px rgba(251, 146, 60, 0.42); }
}

/* ==========================================================================
   HAMBURGER KOMUTA ÇEKMECESİ (SPATIAL FROSTED DRAWER)
   ========================================================================== */
.brand-logo, .brand-monogram {
    cursor: pointer !important;
    transition: transform 0.18s cubic-bezier(0.22, 1, 0.36, 1), box-shadow 0.18s ease;
}

.brand-logo:hover, .brand-monogram:hover {
    transform: scale(1.06);
    box-shadow: 0 0 18px rgba(0, 240, 255, 0.45);
}

.brand-logo:active, .brand-monogram:active {
    transform: scale(0.93);
}

.sy-drawer-backdrop {
    display: none;
    position: fixed;
    inset: 0;
    background: rgba(2, 6, 17, 0.72);
    backdrop-filter: blur(8px);
    -webkit-backdrop-filter: blur(8px);
    z-index: 9998;
}

.sy-drawer-backdrop.is-open {
    display: block;
}

.sy-hamburger-drawer {
    position: fixed;
    top: 8px;
    left: 8px;
    bottom: 8px;
    width: 292px;
    max-width: 85vw;
    border-radius: 18px;
    background: linear-gradient(165deg, rgba(15, 23, 42, 0.96) 0%, rgba(9, 14, 28, 0.98) 100%);
    backdrop-filter: blur(24px) saturate(180%);
    -webkit-backdrop-filter: blur(24px) saturate(180%);
    border: 1px solid rgba(0, 240, 255, 0.24);
    box-shadow:
        16px 0 48px rgba(0, 0, 0, 0.8),
        inset 0 1px 0 rgba(255, 255, 255, 0.12);
    z-index: 9999;
    transform: translateX(-110%);
    transition: transform 0.28s cubic-bezier(0.22, 1, 0.36, 1);
    display: flex;
    flex-direction: column;
    padding: 15px 13px;
    gap: 8px;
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
    padding-bottom: 11px;
    margin-bottom: 2px;
    border-bottom: 1px solid rgba(148, 163, 184, 0.14);
}

.sy-drawer-brand {
    display: flex;
    align-items: center;
    gap: 8px;
    font-family: 'Space Grotesk', sans-serif;
    font-size: 13px;
    font-weight: 700;
    letter-spacing: 0.6px;
    color: var(--neon-cyan);
}

.sy-drawer-close-btn {
    border: 1px solid rgba(148, 163, 184, 0.22);
    background: rgba(30, 41, 59, 0.7);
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
    transition: all 0.15s ease;
}

.sy-drawer-close-btn:hover {
    border-color: var(--neon-cyan);
    color: #ffffff;
}

.sy-drawer-role-card {
    background: linear-gradient(135deg, rgba(0, 240, 255, 0.10) 0%, rgba(99, 102, 241, 0.14) 100%);
    border: 1px solid rgba(0, 240, 255, 0.28);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.08);
    border-radius: 12px;
    padding: 9px 11px;
    margin-bottom: 2px;
}

.sy-drawer-role-lbl {
    font-family: 'JetBrains Mono', monospace;
    font-size: 9px;
    font-weight: 700;
    letter-spacing: 0.6px;
    text-transform: uppercase;
    color: var(--neon-cyan);
}

.sy-drawer-role-val {
    font-size: 12.5px;
    font-weight: 700;
    color: #ffffff;
    margin-top: 2px;
}

.sy-drawer-sec-lbl {
    font-family: 'JetBrains Mono', monospace;
    font-size: 9.2px;
    font-weight: 700;
    letter-spacing: 0.7px;
    text-transform: uppercase;
    color: var(--ink-muted);
    padding: 5px 4px 1px 4px;
}

a.sy-drawer-item {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    padding: 9.5px 11px;
    border-radius: 11px;
    color: var(--ink-secondary) !important;
    text-decoration: none !important;
    font-size: 12.2px;
    font-weight: 600;
    background: rgba(30, 41, 59, 0.55);
    border: 1px solid rgba(148, 163, 184, 0.12);
    transition: all 0.16s ease;
}

a.sy-drawer-item:hover,
a.sy-drawer-item.is-active {
    background: linear-gradient(90deg, rgba(0, 240, 255, 0.16) 0%, rgba(59, 130, 246, 0.14) 100%);
    border-color: rgba(0, 240, 255, 0.45);
    color: #ffffff !important;
    box-shadow: 0 4px 16px rgba(0, 240, 255, 0.15);
}

a.sy-drawer-item.is-report {
    background: linear-gradient(135deg, #0284c7 0%, #4f46e5 100%);
    color: #ffffff !important;
    border-color: rgba(0, 240, 255, 0.5);
    box-shadow: 0 6px 20px rgba(79, 70, 229, 0.38), inset 0 1px 0 rgba(255, 255, 255, 0.25);
}

a.sy-drawer-item.is-danger {
    color: #fda4af !important;
    border-color: rgba(244, 63, 94, 0.25);
    background: rgba(136, 19, 55, 0.22);
}

.sy-drawer-badge {
    font-family: 'JetBrains Mono', monospace;
    font-size: 10px;
    font-weight: 800;
    padding: 1.5px 7px;
    border-radius: 999px;
    background: rgba(15, 23, 42, 0.75);
    border: 1px solid rgba(148, 163, 184, 0.18);
    color: var(--neon-cyan);
}

a.sy-drawer-item.is-report .sy-drawer-badge {
    background: rgba(255, 255, 255, 0.2);
    border-color: rgba(255, 255, 255, 0.35);
    color: #ffffff;
}

/* ==========================================================================
   ÜST KOMUTA BAŞLIĞI (HUD TELEMETRY HEADER)
   ========================================================================== */
.command-header {
    position: relative;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    background: linear-gradient(180deg, rgba(19, 29, 52, 0.88) 0%, rgba(11, 18, 34, 0.92) 100%);
    backdrop-filter: blur(18px) saturate(160%);
    -webkit-backdrop-filter: blur(18px) saturate(160%);
    border: 1px solid rgba(148, 163, 184, 0.16);
    border-radius: 15px;
    padding: 8px 11px;
    box-shadow: var(--shadow-spatial);
    overflow: hidden;
    margin: 0 0 2px 0;
}

.command-header::before {
    content: "";
    position: absolute;
    top: 0;
    left: 16px;
    right: 16px;
    height: 1px;
    background: linear-gradient(90deg, transparent, rgba(0, 240, 255, 0.65), transparent);
    pointer-events: none;
}

.command-header::after {
    content: "";
    position: absolute;
    bottom: 0;
    left: 0;
    right: 0;
    height: 2px;
    background: linear-gradient(90deg, transparent, #00f0ff, #6366f1, #10b981, transparent);
    background-size: 200% 100%;
    animation: radarSweep 4.5s linear infinite;
}

.brand-cluster {
    display: flex;
    align-items: center;
    gap: 10px;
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
    bottom: -3px;
    right: -3px;
    width: 15px;
    height: 15px;
    border-radius: 5px;
    background: linear-gradient(135deg, #00f0ff 0%, #3b82f6 100%);
    color: #040812;
    font-size: 8.5px;
    font-weight: 900;
    display: flex;
    align-items: center;
    justify-content: center;
    border: 1.5px solid #0b1120;
    pointer-events: none;
    box-shadow: 0 0 10px rgba(0, 240, 255, 0.55);
}

.brand-logo {
    width: 36px;
    height: 36px;
    border-radius: 10px;
    object-fit: contain;
    background: rgba(255, 255, 255, 0.96);
    border: 1px solid rgba(0, 240, 255, 0.35);
    padding: 2px;
    flex-shrink: 0;
    box-shadow: 0 4px 12px rgba(0, 0, 0, 0.4);
}

.brand-monogram {
    width: 36px;
    height: 36px;
    border-radius: 10px;
    background: linear-gradient(135deg, #00f0ff 0%, #3b82f6 55%, #6366f1 100%);
    color: #040812;
    font-family: 'Space Grotesk', sans-serif;
    font-weight: 800;
    font-size: 14px;
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
    box-shadow: 0 0 16px rgba(0, 240, 255, 0.35);
}

.brand-text-wrap {
    min-width: 0;
    flex: 1 1 auto;
}

.brand-title-row {
    display: flex;
    align-items: center;
    gap: 6px;
    min-width: 0;
}

.brand-name {
    font-family: 'Space Grotesk', sans-serif;
    font-size: 14.5px;
    font-weight: 700;
    color: #ffffff;
    letter-spacing: 0.2px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}

.live-pill {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    background: rgba(16, 185, 129, 0.14);
    border: 1px solid rgba(16, 185, 129, 0.42);
    color: #34d399;
    padding: 1.5px 7px;
    border-radius: 999px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 8px;
    font-weight: 800;
    letter-spacing: 0.5px;
    flex-shrink: 0;
    box-shadow: 0 0 12px rgba(16, 185, 129, 0.2);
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
    box-shadow: 0 0 6px #10b981;
}

.live-dot-ring {
    position: absolute;
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background-color: #10b981;
    animation: pulseBeacon 1.8s cubic-bezier(0.24, 0, 0.38, 1) infinite;
}

.brand-sub-row {
    display: flex;
    align-items: center;
    gap: 5px;
    margin-top: 2.5px;
    font-size: 10px;
    color: #94a3b8;
    font-weight: 600;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}

.telemetry-clock {
    font-family: 'JetBrains Mono', monospace;
    font-size: 9.5px;
    font-weight: 700;
    color: var(--neon-cyan);
    background: rgba(0, 240, 255, 0.08);
    border: 1px solid rgba(0, 240, 255, 0.24);
    padding: 0.5px 6px;
    border-radius: 5px;
    flex-shrink: 0;
    text-shadow: 0 0 8px rgba(0, 240, 255, 0.35);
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
    width: 35px;
    height: 35px;
    border-radius: 10px;
    background: linear-gradient(180deg, rgba(30, 41, 59, 0.85) 0%, rgba(15, 23, 42, 0.92) 100%);
    border: 1px solid rgba(148, 163, 184, 0.20);
    color: #e2e8f0 !important;
    text-decoration: none !important;
    font-size: 15px;
    font-weight: 800;
    box-shadow: 0 4px 10px rgba(0, 0, 0, 0.35), inset 0 1px 0 rgba(255, 255, 255, 0.08);
    transition: all 0.16s cubic-bezier(0.22, 1, 0.36, 1);
}

a.cmd-icon-btn:hover {
    border-color: var(--neon-cyan);
    color: var(--neon-cyan) !important;
    box-shadow: 0 0 14px rgba(0, 240, 255, 0.25);
}

a.cmd-icon-btn.cmd-refresh-btn {
    width: 50px;
    padding: 0 10px;
}

a.cmd-icon-btn:active {
    transform: scale(0.91);
}

/* ==========================================================================
   3'LÜ TELEMETRİ KPI DECK (NEON HALO + GLASSMORPHISM)
   ========================================================================== */
.kpi-deck {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 7px;
    width: 100%;
    margin: 0 0 2px 0;
}

a.kpi-tile {
    position: relative;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    min-width: 0;
    background: linear-gradient(180deg, rgba(22, 33, 58, 0.82) 0%, rgba(13, 20, 38, 0.90) 100%);
    backdrop-filter: blur(14px);
    -webkit-backdrop-filter: blur(14px);
    border: 1px solid rgba(148, 163, 184, 0.15);
    border-radius: 12px;
    padding: 6.5px 8.5px 6px 8.5px;
    text-decoration: none !important;
    box-shadow: var(--shadow-card);
    overflow: hidden;
    transition: all 0.18s cubic-bezier(0.22, 1, 0.36, 1);
}

a.kpi-tile::before {
    content: "";
    position: absolute;
    top: 0;
    left: 8px;
    right: 8px;
    height: 1px;
    background: linear-gradient(90deg, transparent, rgba(255, 255, 255, 0.25), transparent);
}

a.kpi-tile:hover {
    transform: translateY(-1px);
    background: linear-gradient(180deg, rgba(28, 42, 72, 0.90) 0%, rgba(15, 23, 42, 0.95) 100%);
}

a.kpi-tile:active {
    transform: scale(0.96);
}

.kpi-tile-top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 3px;
    margin-bottom: 2px;
}

.kpi-tag {
    font-size: 9.4px;
    font-weight: 700;
    color: #94a3b8;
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
    animation: pulseBeacon 1.8s cubic-bezier(0.24, 0, 0.38, 1) infinite;
}

.kpi-tile-mid {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 3px;
}

.kpi-num {
    font-family: 'JetBrains Mono', monospace;
    font-size: 17px;
    font-weight: 800;
    line-height: 1.05;
    color: #ffffff;
    letter-spacing: -0.5px;
}

.kpi-pct {
    font-family: 'JetBrains Mono', monospace;
    font-size: 8.6px;
    font-weight: 700;
    padding: 1px 5px;
    border-radius: 5px;
    flex-shrink: 0;
}

.kpi-mini-bar {
    width: 100%;
    height: 3.5px;
    background: rgba(148, 163, 184, 0.14);
    border-radius: 999px;
    margin-top: 4.5px;
    overflow: hidden;
}

.kpi-mini-fill {
    height: 100%;
    border-radius: 999px;
}

.kpi-t-blue .kpi-badge-dot,
.kpi-t-blue .kpi-dot-ring { background: #38bdf8; box-shadow: 0 0 6px #38bdf8; }
.kpi-t-blue .kpi-pct { background: rgba(56, 189, 248, 0.14); color: #38bdf8; border: 1px solid rgba(56, 189, 248, 0.25); }
.kpi-t-blue .kpi-mini-fill { background: linear-gradient(90deg, #3b82f6, #00f0ff); }

.kpi-t-amber .kpi-badge-dot,
.kpi-t-amber .kpi-dot-ring { background: #fb923c; box-shadow: 0 0 6px #fb923c; }
.kpi-t-amber .kpi-pct { background: rgba(251, 146, 60, 0.15); color: #fdba74; border: 1px solid rgba(251, 146, 60, 0.28); }
.kpi-t-amber .kpi-mini-fill { background: linear-gradient(90deg, #f97316, #fbbf24); }

.kpi-t-emerald .kpi-badge-dot,
.kpi-t-emerald .kpi-dot-ring { background: #10b981; box-shadow: 0 0 6px #10b981; }
.kpi-t-emerald .kpi-pct { background: rgba(16, 185, 129, 0.15); color: #34d399; border: 1px solid rgba(16, 185, 129, 0.28); }
.kpi-t-emerald .kpi-mini-fill { background: linear-gradient(90deg, #10b981, #34d399); }

a.kpi-tile.kpi-selected.kpi-t-blue {
    background: linear-gradient(180deg, rgba(14, 42, 78, 0.92) 0%, rgba(11, 22, 46, 0.96) 100%);
    border-color: #38bdf8;
    box-shadow: 0 0 20px -4px rgba(56, 189, 248, 0.42), inset 0 1px 0 rgba(255, 255, 255, 0.15);
}
a.kpi-tile.kpi-selected.kpi-t-amber {
    background: linear-gradient(180deg, rgba(62, 31, 18, 0.92) 0%, rgba(28, 17, 24, 0.96) 100%);
    border-color: #fb923c;
    box-shadow: 0 0 20px -4px rgba(251, 146, 60, 0.42), inset 0 1px 0 rgba(255, 255, 255, 0.15);
}
a.kpi-tile.kpi-selected.kpi-t-emerald {
    background: linear-gradient(180deg, rgba(12, 52, 44, 0.92) 0%, rgba(10, 26, 34, 0.96) 100%);
    border-color: #10b981;
    box-shadow: 0 0 20px -4px rgba(16, 185, 129, 0.42), inset 0 1px 0 rgba(255, 255, 255, 0.15);
}

/* ==========================================================================
   ARAMA & AKILLI FİLTRE ÇUBUĞU (DARK GLASS INPUTS)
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
    min-width: 54px !important;
}

div[data-testid="stTextInput"] > div,
div[data-testid="stTextInput"] > div > div {
    min-height: 36px !important;
    height: 36px !important;
    background: transparent !important;
}

div[data-testid="stTextInput"] input,
div[data-testid="stTextArea"] textarea {
    background: rgba(15, 23, 42, 0.86) !important;
    backdrop-filter: blur(12px) !important;
    border: 1px solid rgba(148, 163, 184, 0.20) !important;
    border-radius: 11px !important;
    color: #f8fafc !important;
    font-family: 'Plus Jakarta Sans', sans-serif !important;
    font-size: 12.5px !important;
    font-weight: 500 !important;
    box-shadow: inset 0 2px 4px rgba(0, 0, 0, 0.35) !important;
}

div[data-testid="stTextInput"] input::placeholder,
div[data-testid="stTextArea"] textarea::placeholder {
    color: #64748b !important;
}

div[data-testid="stTextInput"] input {
    height: 36px !important;
    padding: 0 11px !important;
}

div[data-testid="stTextInput"] input:focus,
div[data-testid="stTextArea"] textarea:focus {
    border-color: var(--neon-cyan) !important;
    box-shadow: 0 0 0 3px rgba(0, 240, 255, 0.16), inset 0 1px 2px rgba(0, 0, 0, 0.4) !important;
}

div[data-testid="stPopover"] > button {
    background: linear-gradient(180deg, rgba(30, 41, 59, 0.88) 0%, rgba(15, 23, 42, 0.94) 100%) !important;
    backdrop-filter: blur(12px) !important;
    border: 1px solid rgba(148, 163, 184, 0.22) !important;
    border-radius: 11px !important;
    color: #f8fafc !important;
    height: 36px !important;
    min-height: 36px !important;
    min-width: 54px !important;
    padding: 0 10px !important;
    font-weight: 700 !important;
    font-size: 12.5px !important;
    box-shadow: 0 4px 10px rgba(0, 0, 0, 0.32), inset 0 1px 0 rgba(255, 255, 255, 0.08) !important;
    transition: all 0.15s ease !important;
}

div[data-testid="stPopover"] > button:hover {
    border-color: var(--neon-cyan) !important;
}

div[data-testid="stPopover"] > button:active {
    transform: scale(0.94) !important;
}

/* Popover İçerik Penceresi Dark Glass Uyumu */
div[data-testid="stPopoverBody"] {
    background: rgba(15, 23, 42, 0.96) !important;
    backdrop-filter: blur(20px) !important;
    border: 1px solid rgba(0, 240, 255, 0.28) !important;
    border-radius: 14px !important;
    color: #f8fafc !important;
    box-shadow: 0 20px 44px rgba(0, 0, 0, 0.8) !important;
}

div[data-testid="stPopoverBody"] label,
div[data-testid="stPopoverBody"] p,
div[data-testid="stPopoverBody"] span {
    color: #e2e8f0 !important;
}

/* ==========================================================================
   AKIŞ SAYACI ŞERİDİ (TELEMETRY STREAM BAR)
   ========================================================================== */
.feed-header-bar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
    padding: 3px 2px 6px 2px;
    border-bottom: 1px solid rgba(148, 163, 184, 0.12);
    font-size: 10.5px;
    color: var(--ink-muted);
    font-weight: 600;
}

.feed-count-pill {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    background: rgba(15, 23, 42, 0.82);
    border: 1px solid rgba(148, 163, 184, 0.16);
    padding: 2px 9px;
    border-radius: 999px;
    color: #94a3b8;
}

.feed-count-pill strong {
    font-family: 'JetBrains Mono', monospace;
    color: var(--neon-cyan);
    font-weight: 800;
}

.feed-mode-badge {
    font-family: 'JetBrains Mono', monospace;
    font-size: 9.2px;
    font-weight: 700;
    letter-spacing: 0.3px;
    color: #38bdf8;
    background: rgba(56, 189, 248, 0.12);
    border: 1px solid rgba(56, 189, 248, 0.26);
    padding: 2px 9px;
    border-radius: 999px;
    white-space: nowrap;
}

/* ==========================================================================
   KAYDIRILABİLİR SİPARİŞ AKIŞI + HOLOGRAPHIC GLASS KARTLAR
   ========================================================================== */
.sy-scroll-stream {
    overflow-y: auto !important;
    overflow-x: hidden !important;
    -webkit-overflow-scrolling: touch;
    overscroll-behavior-y: contain;
    padding: 2px 2px 18px 1px;
    height: calc(100dvh - 208px);
    max-height: calc(100dvh - 208px);
}

.sy-scroll-stream::-webkit-scrollbar {
    width: 4px;
}

.sy-scroll-stream::-webkit-scrollbar-thumb {
    background: rgba(0, 240, 255, 0.28);
    border-radius: 999px;
}

.sip-stream {
    display: flex;
    flex-direction: column;
    gap: 6px;
    width: 100%;
    max-width: 100%;
}

.sip-row-wrap {
    display: flex;
    flex-direction: row;
    flex-wrap: nowrap;
    align-items: stretch;
    gap: 6px;
    width: 100%;
    max-width: 100%;
}

details.neo-card {
    position: relative;
    flex: 1 1 auto;
    min-width: 0;
    background: linear-gradient(180deg, rgba(20, 30, 54, 0.84) 0%, rgba(13, 20, 38, 0.90) 100%);
    backdrop-filter: blur(12px);
    -webkit-backdrop-filter: blur(12px);
    border: 1px solid rgba(148, 163, 184, 0.14);
    border-left: 3.5px solid var(--accent-color, #38bdf8);
    border-radius: 12px;
    box-shadow: var(--shadow-card);
    overflow: hidden;
    transition: transform 0.15s cubic-bezier(0.22, 1, 0.36, 1), border-color 0.18s ease, box-shadow 0.18s ease;
}

details.neo-card:hover {
    border-color: rgba(148, 163, 184, 0.28);
    background: linear-gradient(180deg, rgba(26, 39, 68, 0.90) 0%, rgba(15, 23, 42, 0.94) 100%);
}

details.neo-card:active {
    transform: scale(0.988);
}

details.neo-card.is-pending-approval {
    background: linear-gradient(180deg, rgba(44, 26, 18, 0.88) 0%, rgba(22, 16, 26, 0.94) 100%);
    animation: borderBreath 2.8s ease-in-out infinite;
}

details.neo-card[open] {
    border-color: rgba(0, 240, 255, 0.45);
    box-shadow: 0 12px 28px -6px rgba(0, 0, 0, 0.7), 0 0 18px -4px rgba(0, 240, 255, 0.22);
}

details.neo-card > summary {
    list-style: none;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 7px;
    padding: 6px 9px;
    cursor: pointer;
    user-select: none;
    min-height: 44px;
    width: 100%;
    transition: background-color 0.14s ease;
}

details.neo-card > summary::-webkit-details-marker {
    display: none;
}

.card-left-rail {
    display: flex;
    align-items: center;
    gap: 7px;
    min-width: 0;
    flex: 1 1 auto;
}

.sip-no-chip {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 10.2px;
    font-weight: 800;
    color: #f8fafc;
    background: rgba(15, 23, 42, 0.92);
    border: 1px solid rgba(148, 163, 184, 0.22);
    padding: 2.5px 6.5px;
    border-radius: 7px;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.08);
    flex-shrink: 0;
}

.status-dot {
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: var(--accent-color, #38bdf8);
    box-shadow: 0 0 8px var(--accent-color, #38bdf8);
    flex-shrink: 0;
}

.status-dot.pulse {
    animation: pulseBeacon 1.8s infinite;
}

.card-main-info {
    min-width: 0;
    flex: 1 1 auto;
}

.card-route-line {
    font-size: 12.2px;
    font-weight: 700;
    color: #f8fafc;
    line-height: 1.22;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}

.route-arrow {
    color: var(--neon-cyan);
    font-weight: 800;
    padding: 0 2px;
    text-shadow: 0 0 8px rgba(0, 240, 255, 0.45);
}

.card-meta-line {
    display: flex;
    align-items: center;
    gap: 5px;
    margin-top: 2px;
    font-size: 10px;
    font-weight: 500;
    color: #94a3b8;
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
    font-size: 9.2px;
    color: #cbd5e1;
    flex-shrink: 0;
}

.card-right-rail {
    display: flex;
    align-items: center;
    gap: 6px;
    flex-shrink: 0;
}

.mini-op-pill {
    font-family: 'JetBrains Mono', monospace;
    font-size: 8.6px;
    font-weight: 800;
    letter-spacing: 0.25px;
    padding: 2.5px 6.5px;
    border-radius: 6px;
    background: var(--accent-bg, rgba(56, 189, 248, 0.14));
    color: var(--accent-color, #38bdf8);
    border: 1px solid var(--accent-border, rgba(56, 189, 248, 0.35));
    white-space: nowrap;
    max-width: 84px;
    overflow: hidden;
    text-overflow: ellipsis;
}

.neo-chevron {
    width: 20px;
    height: 20px;
    border-radius: 6px;
    background: rgba(30, 41, 59, 0.85);
    border: 1px solid rgba(148, 163, 184, 0.18);
    color: #94a3b8;
    font-size: 9px;
    font-weight: 800;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
    transition: transform 0.2s ease, background 0.2s ease, color 0.2s ease, border-color 0.2s ease;
}

details.neo-card[open] .neo-chevron {
    transform: rotate(90deg);
    background: var(--neon-cyan);
    border-color: var(--neon-cyan);
    color: #040812;
}

.neo-card-body {
    padding: 9px 10px 10px 10px;
    border-top: 1px dashed rgba(148, 163, 184, 0.18);
    background: rgba(9, 14, 28, 0.88);
    animation: holoSlideIn 0.2s ease-out;
}

/* Kart Altı Telemetri & Hızlı Aksiyon Şeridi */
.card-footer-strip {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
    margin-top: 8px;
    padding: 6px 9px;
    border-radius: 9px;
    background: rgba(15, 23, 42, 0.9);
    border: 1px solid rgba(148, 163, 184, 0.14);
    font-size: 10px;
    font-weight: 700;
    color: #94a3b8;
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
    padding: 3.5px 9px;
    border-radius: 7px;
    background: linear-gradient(135deg, #f97316 0%, #ea580c 100%);
    color: #ffffff !important;
    text-decoration: none !important;
    font-size: 10px;
    font-weight: 800;
    flex-shrink: 0;
    box-shadow: 0 0 14px rgba(249, 115, 22, 0.42);
    transition: transform 0.13s ease;
}

a.card-footer-cta:active {
    transform: scale(0.94);
}

a.quick-inspect-btn {
    flex: 0 0 42px;
    width: 42px;
    min-height: 44px;
    border-radius: 12px;
    background: linear-gradient(180deg, #fb923c 0%, #ea580c 100%);
    border: 1px solid rgba(255, 255, 255, 0.35);
    color: #ffffff !important;
    text-decoration: none !important;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 1px;
    box-shadow: 0 0 16px rgba(234, 88, 12, 0.45), inset 0 1px 0 rgba(255, 255, 255, 0.4);
    transition: transform 0.14s cubic-bezier(0.22, 1, 0.36, 1);
}

a.quick-inspect-btn:active {
    transform: scale(0.92);
}

.qi-icon {
    font-size: 13px;
    font-weight: 900;
    line-height: 1;
}

.qi-txt {
    font-family: 'JetBrains Mono', monospace;
    font-size: 7.5px;
    font-weight: 800;
    letter-spacing: 0.3px;
    text-transform: uppercase;
}

.pagination-box {
    background: rgba(15, 23, 42, 0.85);
    backdrop-filter: blur(10px);
    border: 1px solid rgba(148, 163, 184, 0.15);
    border-radius: 12px;
    padding: 9px 11px;
    margin-top: 8px;
    text-align: center;
    box-shadow: var(--shadow-card);
}

.pagination-text {
    font-size: 10.5px;
    color: #94a3b8;
    margin-bottom: 6px;
    font-weight: 700;
}

.progress-track {
    width: 100%;
    max-width: 240px;
    height: 4.5px;
    background-color: rgba(148, 163, 184, 0.16);
    border-radius: 999px;
    margin: 0 auto;
    overflow: hidden;
}

.progress-fill {
    height: 100%;
    background: linear-gradient(90deg, #3b82f6 0%, #00f0ff 55%, #10b981 100%);
    border-radius: 999px;
    box-shadow: 0 0 8px rgba(0, 240, 255, 0.5);
}

a.load-more-link {
    display: flex;
    align-items: center;
    justify-content: center;
    width: 100%;
    height: 38px;
    margin-top: 7px;
    border-radius: 12px;
    background: linear-gradient(180deg, rgba(22, 34, 62, 0.92) 0%, rgba(15, 23, 42, 0.96) 100%);
    border: 1px solid rgba(0, 240, 255, 0.35);
    color: var(--neon-cyan) !important;
    font-size: 12px;
    font-weight: 800;
    text-decoration: none !important;
    box-shadow: 0 4px 14px rgba(0, 0, 0, 0.4);
    transition: all 0.15s ease;
}

a.load-more-link:hover {
    background: rgba(0, 240, 255, 0.12);
    box-shadow: 0 0 18px rgba(0, 240, 255, 0.25);
}

a.load-more-link:active {
    transform: scale(0.975);
}

.auto-toast-banner {
    display: flex;
    align-items: center;
    gap: 8px;
    background: linear-gradient(90deg, rgba(6, 78, 59, 0.92) 0%, rgba(16, 185, 129, 0.25) 100%);
    backdrop-filter: blur(10px);
    border: 1px solid rgba(52, 211, 153, 0.55);
    border-left: 4px solid #10b981;
    color: #ecfdf5;
    border-radius: 11px;
    padding: 6.5px 11px;
    font-size: 11.5px;
    font-weight: 700;
    opacity: 1;
    box-shadow: 0 6px 18px rgba(16, 185, 129, 0.25);
    transition: opacity 0.35s ease;
}

/* ==========================================================================
   DETAY ROZETİ, BİLGİ MATRİSİ & ÜRÜN TABLOSU (DARK TELEMETRY MATRIX)
   ========================================================================== */
.detail-status-strip {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
    margin-bottom: 7px;
}

.op-status-badge {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    padding: 3.5px 9px;
    border-radius: 7px;
    color: #ffffff;
    font-family: 'JetBrains Mono', monospace;
    font-size: 10.2px;
    font-weight: 800;
    letter-spacing: 0.3px;
    box-shadow: 0 2px 10px rgba(0, 0, 0, 0.35);
}

.sevk-status-chip {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    font-size: 10.5px;
    font-weight: 600;
    color: #cbd5e1;
    background: rgba(30, 41, 59, 0.85);
    border: 1px solid rgba(148, 163, 184, 0.18);
    padding: 3px 8px;
    border-radius: 7px;
}

.sevk-status-chip strong {
    color: #ffffff;
}

.info-matrix {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 5.5px;
    margin-bottom: 8px;
}

.matrix-cell {
    background: rgba(15, 23, 42, 0.82);
    border: 1px solid rgba(148, 163, 184, 0.12);
    border-radius: 9px;
    padding: 5px 8px;
    min-width: 0;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.04);
}

.matrix-cell.span-2 {
    grid-column: span 2;
}

.matrix-lbl {
    display: block;
    font-family: 'JetBrains Mono', monospace;
    font-size: 8.6px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.45px;
    color: #64748b;
    margin-bottom: 1.5px;
}

.matrix-val {
    display: block;
    font-size: 11.5px;
    font-weight: 700;
    color: #f1f5f9;
    word-break: break-word;
}

.matrix-val-red {
    display: block;
    font-size: 11.8px;
    font-weight: 800;
    color: #fb7185;
    word-break: break-word;
}

.matrix-val-navy {
    display: block;
    font-size: 11.5px;
    font-weight: 700;
    color: var(--neon-cyan);
    word-break: break-word;
}

.neo-table-wrap {
    width: 100%;
    overflow-x: auto;
    border-radius: 10px;
    border: 1px solid rgba(148, 163, 184, 0.18);
}

.urun-table {
    width: 100%;
    border-collapse: collapse;
    font-size: 11.3px;
    background: rgba(15, 23, 42, 0.92);
}

.urun-table th {
    background: linear-gradient(90deg, rgba(30, 41, 59, 0.98) 0%, rgba(15, 23, 42, 0.98) 100%);
    color: var(--neon-cyan);
    text-align: left;
    padding: 6px 8px;
    font-family: 'JetBrains Mono', monospace;
    font-weight: 700;
    font-size: 9.6px;
    letter-spacing: 0.35px;
    border-bottom: 1px solid rgba(0, 240, 255, 0.22);
}

.urun-table td {
    padding: 6px 8px;
    color: #e2e8f0;
    border-bottom: 1px solid rgba(148, 163, 184, 0.10);
    font-weight: 600;
}

.urun-table tr:last-child td {
    border-bottom: none;
}

.urun-table tr:nth-child(even) td {
    background-color: rgba(30, 41, 59, 0.35);
}

.urun-miktar {
    font-family: 'JetBrains Mono', monospace;
    font-weight: 800;
    text-align: right;
    white-space: nowrap;
    color: var(--neon-cyan) !important;
}

/* ==========================================================================
   YÖNETİCİ TAM EKRAN ONAY İNCELEME KONSOLU (TACTICAL APPROVAL HUD)
   ========================================================================== */
.review-console {
    background: linear-gradient(180deg, rgba(20, 28, 48, 0.94) 0%, rgba(11, 16, 30, 0.97) 100%);
    backdrop-filter: blur(18px);
    -webkit-backdrop-filter: blur(18px);
    border: 1px solid rgba(251, 146, 60, 0.38);
    border-top: 3.5px solid #fb923c;
    border-radius: 16px;
    padding: 12px;
    margin-top: 4px;
    box-shadow: 0 16px 36px rgba(0, 0, 0, 0.75), 0 0 24px -6px rgba(251, 146, 60, 0.25);
}

.review-console-head {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
    padding-bottom: 9px;
    margin-bottom: 9px;
    border-bottom: 1px solid rgba(148, 163, 184, 0.14);
}

.review-console-title {
    display: flex;
    align-items: center;
    gap: 7px;
    font-family: 'Space Grotesk', sans-serif;
    font-size: 14px;
    font-weight: 700;
    color: #ffffff;
    min-width: 0;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}

.review-id-pill {
    font-family: 'JetBrains Mono', monospace;
    background: rgba(251, 146, 60, 0.16);
    color: #fdba74;
    border: 1px solid rgba(251, 146, 60, 0.42);
    padding: 2px 7px;
    border-radius: 6px;
    font-size: 12px;
}

a.close-review-link {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 29px;
    height: 29px;
    border-radius: 8px;
    background: rgba(30, 41, 59, 0.85);
    border: 1px solid rgba(148, 163, 184, 0.22);
    color: #cbd5e1 !important;
    font-size: 12.5px;
    font-weight: 800;
    text-decoration: none !important;
    flex-shrink: 0;
    transition: all 0.14s ease;
}

a.close-review-link:hover {
    border-color: var(--neon-cyan);
    color: #ffffff !important;
}

.onay-aksiyon-bar {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 7px;
    margin-top: 11px;
    padding-top: 11px;
    border-top: 1px dashed rgba(148, 163, 184, 0.18);
    width: 100%;
}

a.aksiyon-btn {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 5px;
    height: 43px;
    border-radius: 11px;
    font-family: 'Space Grotesk', sans-serif;
    font-size: 12px;
    font-weight: 700;
    letter-spacing: 0.35px;
    text-decoration: none !important;
    padding: 0 6px;
    white-space: nowrap;
    border: 1px solid rgba(255, 255, 255, 0.22);
    transition: transform 0.14s cubic-bezier(0.22, 1, 0.36, 1), box-shadow 0.15s ease;
}

a.aksiyon-btn:active {
    transform: scale(0.95);
}

a.aksiyon-onayla {
    background: linear-gradient(180deg, #10b981 0%, #059669 100%) !important;
    color: #ffffff !important;
    box-shadow: 0 0 18px rgba(16, 185, 129, 0.38), inset 0 1px 0 rgba(255, 255, 255, 0.3);
}

a.aksiyon-revize {
    background: linear-gradient(180deg, #fbbf24 0%, #d97706 100%) !important;
    color: #090d16 !important;
    box-shadow: 0 0 18px rgba(245, 158, 11, 0.35), inset 0 1px 0 rgba(255, 255, 255, 0.4);
}

a.aksiyon-reddet {
    background: linear-gradient(180deg, #f43f5e 0%, #be123c 100%) !important;
    color: #ffffff !important;
    box-shadow: 0 0 18px rgba(244, 63, 94, 0.38), inset 0 1px 0 rgba(255, 255, 255, 0.3);
}

/* ==========================================================================
   ÖZET VERİ RAPORU ANALİTİK KONSOLU (HIGH-TECH TELEMETRY ANALYTICS)
   ========================================================================== */
.report-console {
    background: linear-gradient(180deg, rgba(17, 25, 46, 0.92) 0%, rgba(10, 15, 29, 0.96) 100%);
    backdrop-filter: blur(18px);
    -webkit-backdrop-filter: blur(18px);
    border: 1px solid rgba(0, 240, 255, 0.26);
    border-top: 3.5px solid var(--neon-cyan);
    border-radius: 16px;
    padding: 12px;
    margin-top: 2px;
    box-shadow: var(--shadow-spatial);
}

.report-console-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    padding-bottom: 9px;
    margin-bottom: 9px;
    border-bottom: 1px solid rgba(148, 163, 184, 0.14);
}

.report-console-title {
    display: flex;
    align-items: center;
    gap: 7px;
    font-family: 'Space Grotesk', sans-serif;
    font-size: 14px;
    font-weight: 700;
    color: #ffffff;
}

.report-period-badge {
    font-family: 'JetBrains Mono', monospace;
    font-size: 10.5px;
    font-weight: 800;
    color: var(--neon-cyan);
    background: rgba(0, 240, 255, 0.10);
    border: 1px solid rgba(0, 240, 255, 0.32);
    padding: 2px 8px;
    border-radius: 6px;
}

.report-summary-strip {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 7px;
    margin: 7px 0 9px 0;
}

.report-mini-kpi {
    position: relative;
    background: rgba(15, 23, 42, 0.86);
    border: 1px solid rgba(148, 163, 184, 0.15);
    border-radius: 11px;
    padding: 7.5px 8px;
    text-align: center;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.05);
}

.report-mini-lbl {
    font-family: 'JetBrains Mono', monospace;
    font-size: 8.6px;
    font-weight: 700;
    color: #94a3b8;
    text-transform: uppercase;
    letter-spacing: 0.3px;
}

.report-mini-val {
    font-family: 'JetBrains Mono', monospace;
    font-size: 16.5px;
    font-weight: 800;
    color: #ffffff;
    margin-top: 2px;
    line-height: 1.15;
}

.report-mini-sub {
    display: inline-block;
    font-family: 'JetBrains Mono', monospace;
    font-size: 8.5px;
    font-weight: 700;
    margin-top: 3px;
    padding: 1px 6px;
    border-radius: 999px;
    background: rgba(148, 163, 184, 0.12);
    color: #cbd5e1;
}

.report-compare-card {
    background: rgba(15, 23, 42, 0.85);
    border: 1px solid rgba(0, 240, 255, 0.18);
    border-radius: 12px;
    padding: 9px 11px;
    margin-bottom: 9px;
}

.report-compare-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
    font-size: 11px;
    font-weight: 700;
    color: #f1f5f9;
    margin-bottom: 6px;
}

.report-delta-pill {
    font-family: 'JetBrains Mono', monospace;
    font-size: 9.2px;
    font-weight: 800;
    padding: 2px 7px;
    border-radius: 999px;
}

.report-stack-bar {
    display: flex;
    width: 100%;
    height: 8.5px;
    border-radius: 999px;
    overflow: hidden;
    background: rgba(148, 163, 184, 0.15);
    gap: 2px;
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
    margin-top: 6px;
    font-size: 9.8px;
    font-weight: 600;
    color: #94a3b8;
}

.legend-dot {
    display: inline-block;
    width: 7px;
    height: 7px;
    border-radius: 50%;
    margin-right: 4px;
}

.report-section-card {
    background: rgba(15, 23, 42, 0.84);
    border: 1px solid rgba(148, 163, 184, 0.14);
    border-radius: 13px;
    padding: 10px 11px;
    margin-bottom: 9px;
    box-shadow: var(--shadow-card);
}

.report-section-card:last-child {
    margin-bottom: 0;
}

.report-section-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
    padding-bottom: 7px;
    margin-bottom: 8px;
    border-bottom: 1px dashed rgba(148, 163, 184, 0.16);
}

.report-section-title {
    font-family: 'Space Grotesk', sans-serif;
    font-size: 12.2px;
    font-weight: 700;
    color: #f8fafc;
}

.report-section-sub {
    font-family: 'JetBrains Mono', monospace;
    font-size: 9.5px;
    font-weight: 700;
    color: var(--neon-cyan);
}

.report-dist-list {
    display: flex;
    flex-direction: column;
    gap: 7px;
}

.report-dist-row {
    display: flex;
    flex-direction: column;
    gap: 4px;
    padding: 5px 7px;
    border-radius: 9px;
    background: rgba(30, 41, 59, 0.42);
    border: 1px solid rgba(148, 163, 184, 0.08);
    transition: all 0.15s ease;
}

.report-dist-row:hover {
    background: rgba(30, 41, 59, 0.72);
    border-color: rgba(0, 240, 255, 0.25);
    transform: translateX(2px);
}

.report-dist-row.is-leader {
    background: linear-gradient(90deg, rgba(0, 240, 255, 0.10) 0%, rgba(30, 41, 59, 0.55) 100%);
    border-color: rgba(0, 240, 255, 0.28);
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
    gap: 6px;
    font-weight: 700;
    color: #f1f5f9;
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
}

.report-rank-chip {
    font-family: 'JetBrains Mono', monospace;
    font-size: 9px;
    font-weight: 800;
    color: #94a3b8;
    background: rgba(15, 23, 42, 0.9);
    border: 1px solid rgba(148, 163, 184, 0.2);
    border-radius: 5px;
    padding: 0.5px 5px;
    flex-shrink: 0;
}

.report-dist-row.is-leader .report-rank-chip {
    background: var(--neon-cyan);
    border-color: var(--neon-cyan);
    color: #040812;
}

.report-leader-tag {
    font-family: 'JetBrains Mono', monospace;
    font-size: 8px;
    font-weight: 800;
    letter-spacing: 0.4px;
    text-transform: uppercase;
    color: var(--neon-cyan);
    background: rgba(0, 240, 255, 0.12);
    border: 1px solid rgba(0, 240, 255, 0.35);
    padding: 0.5px 5px;
    border-radius: 4px;
    flex-shrink: 0;
}

.report-dist-metrics {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 10.2px;
    font-weight: 800;
    color: #cbd5e1;
    flex-shrink: 0;
}

.report-pct-badge {
    font-size: 9.2px;
    font-weight: 800;
    padding: 1px 5px;
    border-radius: 4px;
    background: rgba(15, 23, 42, 0.85);
    color: #f8fafc;
}

.report-bar-track {
    position: relative;
    width: 100%;
    height: 7px;
    background: rgba(148, 163, 184, 0.14);
    border-radius: 999px;
    overflow: hidden;
}

.report-bar-fill {
    position: relative;
    height: 100%;
    border-radius: 999px;
    box-shadow: 0 0 10px rgba(0, 240, 255, 0.25);
}

div[data-testid="stSelectbox"] > div > div {
    background: rgba(15, 23, 42, 0.92) !important;
    border: 1px solid rgba(0, 240, 255, 0.32) !important;
    border-radius: 11px !important;
    color: #f8fafc !important;
    font-weight: 700 !important;
    font-size: 12.5px !important;
}

div[data-testid="stSelectbox"] svg {
    fill: var(--neon-cyan) !important;
}

/* ==========================================================================
   GİRİŞ EKRANI & BOŞ DURUM KARTLARI
   ========================================================================== */
div[data-testid="stForm"] {
    background: linear-gradient(180deg, rgba(19, 29, 52, 0.90) 0%, rgba(11, 17, 32, 0.95) 100%) !important;
    backdrop-filter: blur(16px) !important;
    border: 1px solid rgba(0, 240, 255, 0.26) !important;
    border-radius: 16px !important;
    padding: 16px !important;
    box-shadow: var(--shadow-spatial) !important;
    margin-top: 8px !important;
}

div[data-testid="stForm"] label,
div[data-testid="stForm"] p {
    color: #e2e8f0 !important;
}

button[kind="primary"] {
    background: linear-gradient(135deg, #0284c7 0%, #3b82f6 50%, #6366f1 100%) !important;
    border: 1px solid rgba(0, 240, 255, 0.45) !important;
    color: #ffffff !important;
    font-family: 'Space Grotesk', sans-serif !important;
    font-weight: 700 !important;
    letter-spacing: 0.4px !important;
    border-radius: 11px !important;
    box-shadow: 0 6px 20px rgba(59, 130, 246, 0.38) !important;
}

.empty-state-box {
    background: rgba(15, 23, 42, 0.82);
    backdrop-filter: blur(12px);
    border: 1.5px dashed rgba(0, 240, 255, 0.32);
    border-radius: 16px;
    padding: 24px 16px;
    text-align: center;
    margin: 6px 0;
    box-shadow: var(--shadow-card);
}

.empty-state-icon {
    font-size: 28px;
    margin-bottom: 6px;
}

.empty-state-title {
    font-family: 'Space Grotesk', sans-serif;
    font-size: 14px;
    font-weight: 700;
    color: #ffffff;
    margin-bottom: 4px;
}

.empty-state-desc {
    font-size: 11.5px;
    color: #94a3b8;
}

/* ==========================================================================
   ANALİTİK WIDGETLAR (DARK TELEMETRY CHARTS & HEATBARS)
   ========================================================================== */
.pulse-card-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
    margin-bottom: 10px;
}

.pulse-title {
    font-family: 'Space Grotesk', sans-serif;
    font-size: 12.2px;
    font-weight: 700;
    color: #f8fafc;
}

.pulse-right-icons {
    display: inline-flex;
    align-items: center;
    gap: 5px;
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
    gap: 5px;
    min-width: 0;
}

.pulse-track {
    width: 100%;
    max-width: 28px;
    height: 92px;
    border-radius: 9px;
    background: rgba(30, 41, 59, 0.65);
    border: 1px solid rgba(148, 163, 184, 0.14);
    display: flex;
    flex-direction: column;
    justify-content: flex-end;
    align-items: center;
    padding: 2.5px;
    overflow: hidden;
}

.pulse-val-lbl {
    font-family: 'JetBrains Mono', monospace;
    font-size: 9.5px;
    font-weight: 800;
    color: #cbd5e1;
    margin-bottom: 2px;
    line-height: 1;
}

.pulse-fill {
    width: 100%;
    border-radius: 6px;
    transition: height 0.35s ease;
    box-shadow: 0 0 10px rgba(0, 240, 255, 0.25);
}

.pulse-day-lbl {
    font-family: 'JetBrains Mono', monospace;
    font-size: 10px;
    font-weight: 700;
    color: #94a3b8;
}

.pulse-col.is-peak .pulse-day-lbl {
    color: var(--neon-cyan);
    font-weight: 800;
}

.heatbar-list {
    display: flex;
    flex-direction: column;
    gap: 7px;
}

.heatbar-track {
    position: relative;
    width: 100%;
    height: 27px;
    border-radius: 999px;
    background: rgba(30, 41, 59, 0.72);
    border: 1px solid rgba(148, 163, 184, 0.16);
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
    opacity: 0.85;
}

.heatbar-label {
    position: relative;
    z-index: 2;
    padding: 0 12px;
    font-size: 10.6px;
    font-weight: 800;
    color: #ffffff;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    max-width: 100%;
    text-shadow: 0 1px 4px rgba(0, 0, 0, 0.75);
}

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
    font-size: 10px;
    font-weight: 700;
    color: #e2e8f0;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}

.op-stage-cnt {
    font-family: 'JetBrains Mono', monospace;
    font-size: 9.5px;
    font-weight: 800;
    color: var(--neon-cyan);
}

.op-stage-track {
    width: 100%;
    height: 6px;
    border-radius: 999px;
    background: rgba(148, 163, 184, 0.16);
    overflow: hidden;
}

.op-stage-fill {
    height: 100%;
    border-radius: 999px;
}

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
    border-right: 1px dashed rgba(148, 163, 184, 0.18);
    padding-right: 8px;
}

.dual-col-head {
    display: flex;
    align-items: flex-end;
    justify-content: space-between;
    gap: 4px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 9px;
    font-weight: 700;
    color: #64748b;
    padding-bottom: 5px;
    border-bottom: 1px solid rgba(148, 163, 184, 0.12);
    margin-bottom: 3px;
}

.dual-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 4px;
    padding: 5px 0;
    border-bottom: 1px solid rgba(148, 163, 184, 0.08);
    font-size: 10.5px;
}

.dual-row:last-child {
    border-bottom: none;
}

.dual-name {
    font-weight: 700;
    color: #f1f5f9;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    min-width: 0;
}

.dual-pct {
    font-family: 'JetBrains Mono', monospace;
    font-size: 10.5px;
    font-weight: 800;
    color: var(--neon-cyan);
    flex-shrink: 0;
}

@media (max-width: 380px) {
    .block-container {
        padding-left: 0.4rem !important;
        padding-right: 0.4rem !important;
    }
    .kpi-num { font-size: 15px; }
    .kpi-tag { font-size: 8.6px; }
    .mini-op-pill { display: none; }
    .brand-name { font-size: 13px; }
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
    if "DB_SECRET_KEY" in st.secrets and str(st.secrets["DB_SECRET_KEY"]).strip():
        return str(st.secrets["DB_SECRET_KEY"]).encode("utf-8")
    return str(st.secrets["APP_PASSWORD"]).encode("utf-8")


def onay_kararini_veritabanina_yaz(siparis_no: int, karar: str, aciklama: str = ""):
    """Yönetici onay/revize/red kararını doğrudan PostgreSQL siparisler tablosuna işler."""
    zaman = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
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


# Şifrelemesiz Oturum Jetonu (Beni Hatırla) Oluşturma ve Doğrulama
def token_olustur(yetki_tipi, yetki_deger, gun=90):
    exp = int(time.time()) + (gun * 86400)
    payload_json = json.dumps({"tip": yetki_tipi, "deger": yetki_deger, "exp": exp}, separators=(",", ":")).encode("utf-8")
    payload_b64 = base64.urlsafe_b64encode(payload_json).decode("utf-8").rstrip("=")
    sig = hmac.new(_imza_anahtari(), payload_b64.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{payload_b64}.{sig}"


def token_dogrula(token_str):
    try:
        payload_b64, sig = token_str.split(".", 1)
        expected_sig = hmac.new(_imza_anahtari(), payload_b64.encode("utf-8"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected_sig):
            return None, None
        padded = payload_b64 + "=" * (-len(payload_b64) % 4)
        data = json.loads(base64.urlsafe_b64decode(padded.encode("utf-8")).decode("utf-8"))
        if int(data.get("exp", 0)) > int(time.time()):
            return data.get("tip"), data.get("deger")
    except Exception:
        pass
    return None, None


# 1. Rol, Müşteri ve Sipariş Veren Bazlı Şifre + Beni Hatırla Kontrolü
def check_password():
    if "authenticated" not in st.session_state:
        st.session_state.authenticated = False
        st.session_state.yetki_tipi = None
        st.session_state.yetki_deger = None
        st.session_state.active_token = ""

    if st.query_params.get("action") == "logout":
        st.session_state.authenticated = False
        st.session_state.yetki_tipi = None
        st.session_state.yetki_deger = None
        st.session_state.active_token = ""
        st.session_state.onay_inceleme_sip_no = None
        st.session_state.rapor_acik = False
        st.query_params.clear()
        st.rerun()

    if not st.session_state.authenticated:
        url_token = st.query_params.get("token", "")
        if url_token:
            t_tip, t_deger = token_dogrula(url_token)
            if t_tip:
                st.session_state.authenticated = True
                st.session_state.yetki_tipi = t_tip
                st.session_state.yetki_deger = t_deger
                st.session_state.active_token = url_token
            else:
                st.query_params.pop("token", None)

    url_musteri = st.query_params.get("musteri", "")
    url_veren = st.query_params.get("veren", "")

    if not st.session_state.authenticated:
        st.markdown(
            f'<div class="command-header">'
            f'<div class="brand-cluster">'
            f'<div class="logo-menu-wrap">{LOGO_HTML}</div>'
            f'<div class="brand-text-wrap">'
            f'<div class="brand-title-row"><span class="brand-name">SAYAR YAPI · KOMUTA</span><span class="live-pill"><span class="live-dot-wrap"><span class="live-dot-ring"></span><span class="live-dot-core"></span></span>GÜVENLİ</span></div>'
            f'<div class="brand-sub-row">Canlı Sipariş & Sevkiyat Telemetri Sistemi</div>'
            f'</div></div></div>',
            unsafe_allow_html=True
        )

        if url_musteri:
            st.caption(f"Müşteri Erişimi: **{url_musteri}**")
        elif url_veren:
            st.caption(f"Personel Erişimi: **{url_veren}**")

        with st.form("login_form", clear_on_submit=False):
            pin = st.text_input("Erişim Şifresi:", type="password", placeholder="••••••••")
            beni_hatirla = st.checkbox("Bu cihazda oturumu açık tut (90 Gün)", value=True)
            giris_yapildi = st.form_submit_button("Sisteme Bağlan", use_container_width=True, type="primary")

        if giris_yapildi:
            basarili_tip = None
            basarili_deger = None

            if pin == st.secrets["APP_PASSWORD"]:
                basarili_tip = "YONETICI"
                basarili_deger = None

            if not basarili_tip and not url_veren:
                musteri_map = st.secrets.get("MUSTERI_SIFRELERI", {})
                for m_adi, m_sifre in musteri_map.items():
                    if pin == str(m_sifre):
                        if not url_musteri or url_musteri.strip().upper() == m_adi.strip().upper():
                            basarili_tip = "MUSTERI"
                            basarili_deger = m_adi
                            break

            if not basarili_tip and not url_musteri:
                veren_map = st.secrets.get("SIPARIS_VEREN_SIFRELERI", {})
                for v_adi, v_sifre in veren_map.items():
                    if pin == str(v_sifre):
                        if not url_veren or url_veren.strip().upper() == v_adi.strip().upper():
                            basarili_tip = "SIPARIS_VEREN"
                            basarili_deger = v_adi
                            break

            if basarili_tip:
                st.session_state.authenticated = True
                st.session_state.yetki_tipi = basarili_tip
                st.session_state.yetki_deger = basarili_deger
                if beni_hatirla:
                    yeni_token = token_olustur(basarili_tip, basarili_deger, gun=90)
                    st.session_state.active_token = yeni_token
                    st.query_params["token"] = yeni_token
                else:
                    st.session_state.active_token = ""
                st.rerun()
            else:
                st.error("Hatalı erişim şifresi!")
        st.stop()


check_password()

# Session State Varsayılanları
if "kpi_mod" not in st.session_state:
    st.session_state.kpi_mod = "SEVK"
if "sayfa_limiti" not in st.session_state:
    st.session_state.sayfa_limiti = 50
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


def filtreleri_sifirla():
    st.session_state.kpi_mod = "SEVK"
    st.session_state.arama_metni = ""
    st.session_state.f_op = "[TÜMÜ]"
    st.session_state.f_firma = "[TÜMÜ]"
    st.session_state.f_musteri = "[TÜMÜ]"
    st.session_state.f_gizle_muh = True
    st.session_state.f_gizle_ipt = True
    st.session_state.sayfa_limiti = 50


if st.query_params.get("action") == "refresh":
    st.cache_data.clear()
    st.session_state.sayfa_limiti = 50
    st.query_params.pop("action", None)
    st.rerun()

if st.query_params.get("action") == "more":
    st.session_state.sayfa_limiti += 50
    st.query_params.pop("action", None)
    st.rerun()

if st.query_params.get("action") == "reset":
    filtreleri_sifirla()
    st.session_state.onay_inceleme_sip_no = None
    st.session_state.rapor_acik = False
    st.query_params.pop("action", None)
    st.rerun()

if "rapor" in st.query_params:
    rapor_val = st.query_params.get("rapor", "").strip()
    st.session_state.rapor_acik = (rapor_val == "1")
    if st.session_state.rapor_acik:
        st.session_state.onay_inceleme_sip_no = None
    st.query_params.pop("rapor", None)
    st.rerun()

if "incele" in st.query_params:
    incele_val = st.query_params.get("incele", "").strip()
    if incele_val.isdigit():
        st.session_state.onay_inceleme_sip_no = int(incele_val)
        st.session_state.rapor_acik = False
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
        st.session_state.sayfa_limiti = 50
        st.session_state.onay_inceleme_sip_no = None
        st.session_state.rapor_acik = False
    st.query_params.pop("kpi", None)
    st.rerun()

yetki_tipi = st.session_state.yetki_tipi
yetki_deger = st.session_state.yetki_deger
aktif_token = st.session_state.get("active_token") or st.query_params.get("token", "")
inceleme_aktif_mi = (yetki_tipi == "YONETICI" and st.session_state.get("onay_inceleme_sip_no") is not None)


# 2. Railway PostgreSQL'den doğrudan veri okuma (15 sn önbellekli)
@st.cache_data(ttl=15, show_spinner=False)
def verileri_getir():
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

# Yetki Tipine Göre Veriyi Kısıtlama
if yetki_tipi == "MUSTERI":
    df_sip = df_sip[df_sip["musteri"].fillna("").str.strip().str.upper() == yetki_deger.strip().upper()]
elif yetki_tipi == "SIPARIS_VEREN":
    df_sip = df_sip[df_sip["siparis_veren"].fillna("").str.strip().str.upper() == yetki_deger.strip().upper()]

OP_STYLE = {
    "İŞLENDİ": {"color": "#38bdf8", "bg": "rgba(56, 189, 248, 0.14)", "border": "rgba(56, 189, 248, 0.35)", "short": "İŞLENDİ", "pulse": True},
    "ONAY BEKLİYOR": {"color": "#fb923c", "bg": "rgba(251, 146, 60, 0.16)", "border": "rgba(251, 146, 60, 0.42)", "short": "ONAY BEKLİYOR", "pulse": True},
    "ONAYLANDI": {"color": "#34d399", "bg": "rgba(16, 185, 129, 0.15)", "border": "rgba(16, 185, 129, 0.38)", "short": "ONAYLANDI", "pulse": True},
    "REVİZE İSTENDİ": {"color": "#fbbf24", "bg": "rgba(251, 191, 36, 0.15)", "border": "rgba(251, 191, 36, 0.38)", "short": "REVİZE", "pulse": True},
    "REDDEDİLDİ": {"color": "#fb7185", "bg": "rgba(244, 63, 94, 0.16)", "border": "rgba(244, 63, 94, 0.38)", "short": "REDDEDİLDİ", "pulse": False},
    "TAMAMLANDI": {"color": "#10b981", "bg": "rgba(16, 185, 129, 0.14)", "border": "rgba(16, 185, 129, 0.32)", "short": "TAMAMLANDI", "pulse": False},
    "MUHASEBEYE İLETİLDİ": {"color": "#00f0ff", "bg": "rgba(0, 240, 255, 0.12)", "border": "rgba(0, 240, 255, 0.32)", "short": "MUHASEBE", "pulse": False},
    "İPTAL EDİLDİ": {"color": "#f43f5e", "bg": "rgba(244, 63, 94, 0.14)", "border": "rgba(244, 63, 94, 0.32)", "short": "İPTAL", "pulse": False},
    "KISMİ EVRAK": {"color": "#a78bfa", "bg": "rgba(167, 139, 250, 0.16)", "border": "rgba(167, 139, 250, 0.38)", "short": "KISMİ EVRAK", "pulse": True}
}

DEFAULT_OP_STYLE = {"color": "#94a3b8", "bg": "rgba(148, 163, 184, 0.14)", "border": "rgba(148, 163, 184, 0.28)", "short": "BEKLİYOR", "pulse": False}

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


def hamburger_menu_html_olustur(tamamlandi_say, onay_say, sevk_say):
    """En üstteki logoya tıklandığında açılan sol çekmece menüsünün HTML'ini üretir."""
    if yetki_tipi == "MUSTERI":
        rol_baslik = "Müşteri Hesabı"
        rol_deger = html.escape(str(yetki_deger or "-"))
    elif yetki_tipi == "SIPARIS_VEREN":
        rol_baslik = "Sipariş Veren Personel"
        rol_deger = html.escape(str(yetki_deger or "-"))
    else:
        rol_baslik = "Yetki Seviyesi"
        rol_deger = "Yönetici (Tam Erişim)"

    rapor_aktif = bool(st.session_state.get("rapor_acik"))
    kpi_mod = st.session_state.get("kpi_mod", "SEVK")

    cls_sevk = " is-active" if (not rapor_aktif and kpi_mod == "SEVK") else ""
    cls_onay = " is-active" if (not rapor_aktif and kpi_mod == "ONAY") else ""
    cls_tamam = " is-active" if (not rapor_aktif and kpi_mod == "TAMAMLANDI") else ""

    return (
        f'<div id="sy-drawer-backdrop" class="sy-drawer-backdrop"></div>'
        f'<nav id="sy-hamburger-drawer" class="sy-hamburger-drawer" aria-label="Sayar Yapı Menü">'
        f'<div class="sy-drawer-head">'
        f'<div class="sy-drawer-brand"><span>⌘</span><span>KOMUTA MERKEZİ</span></div>'
        f'<button id="sy-drawer-close" type="button" class="sy-drawer-close-btn" title="Menüyü Kapat">✕</button>'
        f'</div>'
        f'<div class="sy-drawer-role-card">'
        f'<div class="sy-drawer-role-lbl">{rol_baslik}</div>'
        f'<div class="sy-drawer-role-val">{rol_deger}</div>'
        f'</div>'
        f'<div class="sy-drawer-sec-lbl">Telemetri & Analiz</div>'
        f'<a data-spa="1" href="?rapor=1{token_param}" target="_self" class="sy-drawer-item is-report">'
        f'<span>📊 Özet Veri Raporu</span><span class="sy-drawer-badge">CANLI</span>'
        f'</a>'
        f'<div class="sy-drawer-sec-lbl">Hızlı Radar Görünümleri</div>'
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
        f'<a data-spa="1" href="?action=logout" target="_self" class="sy-drawer-item is-danger">'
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
            grad = "linear-gradient(180deg, #00f0ff 0%, #3b82f6 52%, #6366f1 100%)"
            col_cls = " is-peak"
        elif val > 0 and val == second_val:
            grad = "linear-gradient(180deg, #fbbf24 0%, #f43f5e 100%)"
            col_cls = ""
        elif val > 0:
            grad = "linear-gradient(180deg, #64748b 0%, #475569 100%)"
            col_cls = ""
        else:
            grad = "rgba(148, 163, 184, 0.16)"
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
        f'<span class="pulse-badge-dot" style="background:#fb923c;"></span>'
        f'<span class="pulse-badge-dot" style="background:#00f0ff;"></span>'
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
        "linear-gradient(90deg, #00f0ff 0%, #3b82f6 55%, #8b5cf6 100%)",
        "linear-gradient(90deg, #fbbf24 0%, #f97316 50%, #f43f5e 100%)",
        "linear-gradient(90deg, #10b981 0%, #059669 55%, #0284c7 100%)",
        "linear-gradient(90deg, #64748b 0%, #475569 100%)",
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
        f'<div class="op-stage-track"><div class="op-stage-fill" style="width:{p_onay}%; background:linear-gradient(90deg,#00f0ff,#3b82f6,#8b5cf6);"></div></div>'
        f'</div>'
        f'<div class="op-stage-item">'
        f'<div class="op-stage-top"><span class="op-stage-name">Yolda / Sevk</span><span class="op-stage-cnt">{c_yolda}</span></div>'
        f'<div class="op-stage-track"><div class="op-stage-fill" style="width:{p_yolda}%; background:linear-gradient(90deg,#fbbf24,#f97316,#f43f5e);"></div></div>'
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
            return '<div class="dual-row"><span class="dual-name" style="color:#64748b;">Kayıt yok</span><span class="dual-pct">%0</span></div>'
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
            f'<div class="report-bar-fill" style="width:{max(rel_width, 4):.1f}%; background:linear-gradient(90deg, {bar_renk}, {bar_renk}bb);"></div>'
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
        "musteri" if yetki_tipi == "MUSTERI" else ""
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
                f"<td style='text-align:left; white-space:nowrap; color:#94a3b8; font-weight:700;'>{birim_str}</td>"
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
        f"<span class='op-status-badge' style='background-color:{renk}; color:#040812;'>● {html.escape(op_val)}</span>"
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

if yetki_tipi == "MUSTERI":
    baslik_metni = f"SAYAR YAPI · {html.escape(str(yetki_deger))}"
    alt_metin = "Müşteri İzleme"
elif yetki_tipi == "SIPARIS_VEREN":
    baslik_metni = f"SAYAR YAPI · {html.escape(str(yetki_deger))}"
    alt_metin = "Personel Takip"
else:
    baslik_metni = "SAYAR YAPI"
    alt_metin = "Lojistik Telemetri Radarı"

# Üst Bar + Hamburger Çekmece Menüsü
st.markdown(
    hamburger_menu_html_olustur(tamamlandi_siparis, onay_bekleyen, sevk_bekleyen) +
    f'<div class="command-header">'
    f'<div class="brand-cluster">'
    f'<div class="logo-menu-wrap">{LOGO_HTML}<span class="logo-menu-badge">☰</span></div>'
    f'<div class="brand-text-wrap">'
    f'<div class="brand-title-row">'
    f'<span class="brand-name">{baslik_metni}</span>'
    f'<span class="live-pill"><span class="live-dot-wrap"><span class="live-dot-ring"></span><span class="live-dot-core"></span></span>CANLI</span>'
    f'</div>'
    f'<div class="brand-sub-row"><span>{alt_metin}</span><span>•</span><span id="sy-live-clock" class="telemetry-clock">{anlik_saat}</span></div>'
    f'</div>'
    f'</div>'
    f'<div class="header-actions">'
    f'<a data-spa="1" href="{refresh_href}" target="_self" class="cmd-icon-btn cmd-refresh-btn" title="Verileri Yenile">↻</a>'
    f'<a data-spa="1" href="?action=logout" target="_self" class="cmd-icon-btn" title="Güvenli Çıkış">⏻</a>'
    f'</div>'
    f'</div>',
    unsafe_allow_html=True
)

# ==============================================================================
# ÖZET VERİ RAPORU PENCERESİ (HAMBURGER MENÜDEN AÇILIR)
# ==============================================================================
if st.session_state.get("rapor_acik"):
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
            delta_html = f'<span class="report-delta-pill" style="background:rgba(16,185,129,0.18); color:#34d399; border:1px solid rgba(16,185,129,0.35);">▲ +{fark} ({html.escape(onceki_donem_etiket)})</span>'
        elif fark < 0:
            delta_html = f'<span class="report-delta-pill" style="background:rgba(244,63,94,0.18); color:#fda4af; border:1px solid rgba(244,63,94,0.35);">▼ {fark} ({html.escape(onceki_donem_etiket)})</span>'
        else:
            delta_html = f'<span class="report-delta-pill" style="background:rgba(148,163,184,0.14); color:#cbd5e1;">= Sabit ({html.escape(onceki_donem_etiket)})</span>'
    else:
        delta_html = f'<span class="report-delta-pill" style="background:rgba(0,240,255,0.12); color:#00f0ff; border:1px solid rgba(0,240,255,0.3);">Genel Pay %{genel_pay}</span>'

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

    palet_op = ["#00f0ff", "#10b981", "#fb923c", "#3b82f6", "#a78bfa", "#f43f5e", "#94a3b8"]
    palet_firma = ["#00f0ff", "#38bdf8", "#3b82f6", "#6366f1", "#818cf8", "#2dd4bf"]
    palet_personel = ["#10b981", "#34d399", "#2dd4bf", "#38bdf8", "#00f0ff", "#6366f1"]
    palet_musteri = ["#fb923c", "#f97316", "#fbbf24", "#00f0ff", "#a78bfa", "#10b981"]

    rapor_govde_html = (
        f'<div class="report-summary-strip">'
        f'<div class="report-mini-kpi"><div class="report-mini-lbl">Dönem Toplamı</div><div class="report-mini-val">{toplam_donem_sip}</div><span class="report-mini-sub">Genel %{genel_pay}</span></div>'
        f'<div class="report-mini-kpi"><div class="report-mini-lbl">Tamamlanan</div><div class="report-mini-val" style="color:#34d399;">{donem_tamam}</div><span class="report-mini-sub" style="background:rgba(16,185,129,0.16); color:#34d399;">%{pay_tamam} Oran</span></div>'
        f'<div class="report-mini-kpi"><div class="report-mini-lbl">Devam Eden</div><div class="report-mini-val" style="color:#00f0ff;">{donem_aktif}</div><span class="report-mini-sub" style="background:rgba(0,240,255,0.14); color:#00f0ff;">%{pay_aktif} Oran</span></div>'
        f'</div>'
        f'<div class="report-compare-card">'
        f'<div class="report-compare-head"><span>Dönem Tamamlanma & Hacim Dengesi</span>{delta_html}</div>'
        f'<div class="report-stack-bar">'
        f'<div class="report-stack-seg" style="width:{pay_tamam}%; background:linear-gradient(90deg,#10b981,#34d399);" title="Tamamlanan %{pay_tamam}"></div>'
        f'<div class="report-stack-seg" style="width:{pay_aktif}%; background:linear-gradient(90deg,#3b82f6,#00f0ff);" title="Devam Eden %{pay_aktif}"></div>'
        f'<div class="report-stack-seg" style="width:{pay_iptal}%; background:#475569;" title="Diğer/İptal %{pay_iptal}"></div>'
        f'</div>'
        f'<div class="report-stack-legend">'
        f'<span><i class="legend-dot" style="background:#10b981;"></i>Tamam %{pay_tamam}</span>'
        f'<span><i class="legend-dot" style="background:#00f0ff;"></i>Aktif %{pay_aktif}</span>'
        f'<span><i class="legend-dot" style="background:#64748b;"></i>Diğer %{pay_iptal} ({donem_iptal})</span>'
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
aktif_inceleme_no = st.session_state.get("onay_inceleme_sip_no")
if inceleme_aktif_mi and aktif_inceleme_no is not None:
    secili_df = df_sip[df_sip["siparis_no"] == aktif_inceleme_no]
    if secili_df.empty:
        st.session_state.onay_inceleme_sip_no = None
        st.rerun()

    inceleme_row = secili_df.iloc[0]

    if bekleyen_karar_param == "ONAYLA":
        karari_uygula(aktif_inceleme_no, inceleme_row, "ONAYLANDI", "")
    elif bekleyen_karar_param == "REDDET":
        karari_uygula(aktif_inceleme_no, inceleme_row, "REDDEDİLDİ", "")
    elif bekleyen_karar_param == "REVIZE":
        st.session_state.bekleyen_revize_sip_no = int(aktif_inceleme_no)

    rozet_html, grid_html, tablo_html = siparis_detay_html_olustur(inceleme_row, aktif_inceleme_no, vurgulu_onay=True)

    base_incele_href = f"?incele={aktif_inceleme_no}{token_param}"
    onayla_href = f"{base_incele_href}&karar=ONAYLA"
    revize_href = f"{base_incele_href}&karar=REVIZE"
    reddet_href = f"{base_incele_href}&karar=REDDET"

    st.markdown(
        f'<div class="review-console">'
        f'<div class="review-console-head">'
        f'<div class="review-console-title"><span class="review-id-pill">#{html.escape(str(aktif_inceleme_no))}</span><span>Yönetici Onay İnceleme</span></div>'
        f'<a data-spa="1" href="?incele_kapat=1{token_param}" target="_self" class="close-review-link" title="Listeye Dön">✕</a>'
        f'</div>'
        f'{rozet_html}'
        f'{grid_html}'
        f'{tablo_html}'
        f'<div class="onay-aksiyon-bar">'
        f'<a data-spa="1" href="{onayla_href}" target="_self" class="aksiyon-btn aksiyon-onayla">✓ ONAYLA</a>'
        f'<a data-spa="1" href="{revize_href}" target="_self" class="aksiyon-btn aksiyon-revize">↻ REVİZE</a>'
        f'<a data-spa="1" href="{reddet_href}" target="_self" class="aksiyon-btn aksiyon-reddet">✕ REDDET</a>'
        f'</div>'
        f'</div>',
        unsafe_allow_html=True
    )

    if st.session_state.get("bekleyen_revize_sip_no") == int(aktif_inceleme_no):
        revize_not_penceresi(aktif_inceleme_no, inceleme_row)

    st.stop()

# ==============================================================================
# ÜST BÖLGE: 3'LÜ TELEMETRİ KPI KARTLARI
# ==============================================================================
kpi_toplam = max(tamamlandi_siparis + onay_bekleyen + sevk_bekleyen, 1)
pct_tamam = int(round((tamamlandi_siparis / kpi_toplam) * 100))
pct_onay = int(round((onay_bekleyen / kpi_toplam) * 100))
pct_sevk = int(round((sevk_bekleyen / kpi_toplam) * 100))

kpi_mod = st.session_state.kpi_mod
cls_tamamlandi = "kpi-selected" if kpi_mod == "TAMAMLANDI" else ""
cls_onay = "kpi-selected" if kpi_mod == "ONAY" else ""
cls_sevk = "kpi-selected" if kpi_mod == "SEVK" else ""

st.markdown(
    f'<div class="kpi-deck">'
    f'<a data-spa="1" href="?kpi=TAMAMLANDI{token_param}" target="_self" class="kpi-tile kpi-t-blue {cls_tamamlandi}" title="Tamamlanan siparişleri filtrele">'
    f'<div class="kpi-tile-top"><span class="kpi-tag">Tamamlanan</span><span class="kpi-dot-wrap"><span class="kpi-dot-ring"></span><span class="kpi-badge-dot"></span></span></div>'
    f'<div class="kpi-tile-mid"><span class="kpi-num">{tamamlandi_siparis}</span><span class="kpi-pct">%{pct_tamam}</span></div>'
    f'<div class="kpi-mini-bar"><div class="kpi-mini-fill" style="width:{max(pct_tamam, 6)}%;"></div></div>'
    f'</a>'
    f'<a data-spa="1" href="?kpi=ONAY{token_param}" target="_self" class="kpi-tile kpi-t-amber {cls_onay}" title="Onay bekleyenleri filtrele">'
    f'<div class="kpi-tile-top"><span class="kpi-tag">Onay Bekleyen</span><span class="kpi-dot-wrap"><span class="kpi-dot-ring"></span><span class="kpi-badge-dot"></span></span></div>'
    f'<div class="kpi-tile-mid"><span class="kpi-num">{onay_bekleyen}</span><span class="kpi-pct">%{pct_onay}</span></div>'
    f'<div class="kpi-mini-bar"><div class="kpi-mini-fill" style="width:{max(pct_onay, 6)}%;"></div></div>'
    f'</a>'
    f'<a data-spa="1" href="?kpi=SEVK{token_param}" target="_self" class="kpi-tile kpi-t-emerald {cls_sevk}" title="Sevk bekleyen aktif siparişleri filtrele">'
    f'<div class="kpi-tile-top"><span class="kpi-tag">Sevk Bekleyen</span><span class="kpi-dot-wrap"><span class="kpi-dot-ring"></span><span class="kpi-badge-dot"></span></span></div>'
    f'<div class="kpi-tile-mid"><span class="kpi-num">{sevk_bekleyen}</span><span class="kpi-pct">%{pct_sevk}</span></div>'
    f'<div class="kpi-mini-bar"><div class="kpi-mini-fill" style="width:{max(pct_sevk, 6)}%;"></div></div>'
    f'</a>'
    f'</div>',
    unsafe_allow_html=True
)

# ==============================================================================
# ÜST BÖLGE: 2) ARAMA & FİLTRE ÇUBUĞU
# ==============================================================================
op_listesi = ["[TÜMÜ]"] + sorted(df_sip["operasyon"].dropna().unique().tolist())
firma_listesi = ["[TÜMÜ]"] + sorted(df_sip["firma"].dropna().unique().tolist())
musteri_listesi = ["[TÜMÜ]"] + sorted(df_sip["musteri"].dropna().unique().tolist())

if "f_op" not in st.session_state:
    if kpi_mod == "ONAY":
        st.session_state.f_op = "ONAY BEKLİYOR"
    elif kpi_mod == "TAMAMLANDI":
        st.session_state.f_op = "TAMAMLANDI"
    else:
        st.session_state.f_op = "[TÜMÜ]"
if st.session_state.f_op not in op_listesi:
    st.session_state.f_op = "[TÜMÜ]"
if "f_firma" not in st.session_state or st.session_state.f_firma not in firma_listesi:
    st.session_state.f_firma = "[TÜMÜ]"
if "f_musteri" not in st.session_state or st.session_state.f_musteri not in musteri_listesi:
    st.session_state.f_musteri = "[TÜMÜ]"
if "f_gizle_muh" not in st.session_state:
    st.session_state.f_gizle_muh = (kpi_mod == "SEVK")
if "f_gizle_ipt" not in st.session_state:
    st.session_state.f_gizle_ipt = (kpi_mod == "SEVK")

ek_filtre_aktif = (
    st.session_state.f_op != "[TÜMÜ]" or
    st.session_state.f_firma != "[TÜMÜ]" or
    st.session_state.f_musteri != "[TÜMÜ]" or
    st.session_state.f_gizle_muh or
    st.session_state.f_gizle_ipt
)
popover_etiket = "🎛️ •" if ek_filtre_aktif else "🎛️"

col_arama, col_filtre = st.columns([5, 1])
with col_arama:
    arama = st.text_input(
        "Arama",
        key="arama_metni",
        placeholder="🔎 Sipariş No, Firma, Müşteri, Şantiye... (⌘K)",
        label_visibility="collapsed"
    )

with col_filtre:
    with st.popover(popover_etiket, use_container_width=True):
        st.markdown("**Akıllı Filtre Merkezi**")
        secili_op = st.selectbox("Operasyon Durumu", op_listesi, key="f_op")
        secili_firma = st.selectbox("Tedarikçi Firma", firma_listesi, key="f_firma")

        if yetki_tipi != "MUSTERI":
            secili_musteri = st.selectbox("Müşteri", musteri_listesi, key="f_musteri")
        else:
            secili_musteri = "[TÜMÜ]"

        gizle_tamamlanan = st.checkbox("Tamamlananları Gizle", key="f_gizle_muh")
        gizle_iptal = st.checkbox("İptal Edilenleri Gizle", key="f_gizle_ipt")

        if ek_filtre_aktif or arama.strip():
            st.button("Filtreleri Sıfırla", on_click=filtreleri_sifirla, use_container_width=True)

# Flash Bildirim Bandı
flash_msg = st.session_state.flash_mesaj
if flash_msg:
    toast_id = f"toast_{int(time.time() * 1000)}"
    st.markdown(
        f'<div id="{toast_id}" class="auto-toast-banner">✅ {html.escape(str(flash_msg))}</div>',
        unsafe_allow_html=True
    )
    components.html(
        f"""
        <script>
        (function() {{
            const doc = window.parent.document;
            const el = doc.getElementById({json.dumps(toast_id)});
            if (!el) return;
            setTimeout(function() {{
                el.style.opacity = '0';
                setTimeout(function() {{
                    if (el && el.parentNode) el.parentNode.removeChild(el);
                }}, 350);
            }}, 2500);
        }})();
        </script>
        """,
        height=0,
        width=0
    )
    st.session_state.flash_mesaj = None

# ==============================================================================
# FİLTRELEME + SABİT AKIŞ ŞERİDİ + ALTINDA KAYDIRMALI LİSTE
# ==============================================================================
filtered = df_sip

if gizle_tamamlanan:
    filtered = filtered[~filtered["operasyon"].isin(["TAMAMLANDI", "MUHASEBEYE İLETİLDİ"])]
if gizle_iptal:
    filtered = filtered[
        (filtered["operasyon"] != "İPTAL EDİLDİ") &
        (filtered["durum"].fillna("").str.replace("i", "İ").str.upper() != "İPTAL")
    ]
if secili_op != "[TÜMÜ]":
    if secili_op == "TAMAMLANDI":
        filtered = filtered[filtered["operasyon"].isin(["TAMAMLANDI", "MUHASEBEYE İLETİLDİ"])]
    else:
        filtered = filtered[filtered["operasyon"] == secili_op]
if secili_firma != "[TÜMÜ]":
    filtered = filtered[filtered["firma"] == secili_firma]
if secili_musteri != "[TÜMÜ]":
    filtered = filtered[filtered["musteri"] == secili_musteri]
if arama.strip():
    q = arama.strip().lower()
    mask = (
        filtered["siparis_no"].astype(str).str.contains(q, na=False) |
        filtered["firma"].fillna("").str.lower().str.contains(q) |
        filtered["musteri"].fillna("").str.lower().str.contains(q) |
        filtered["santiye"].fillna("").str.lower().str.contains(q)
    )
    filtered = filtered[mask]

toplam_filtrelenen = len(filtered)
gosterilen_limit = st.session_state.sayfa_limiti
gosterilen_adet = min(toplam_filtrelenen, gosterilen_limit)

MOD_ETIKET = {
    "SEVK": "AKTİF SEVKİYAT AKIŞI",
    "ONAY": "ONAY BEKLEYENLER",
    "TAMAMLANDI": "TAMAMLANAN ARŞİV"
}

if toplam_filtrelenen == 0:
    st.markdown(
        '<div class="empty-state-box">'
        '<div class="empty-state-icon">📡</div>'
        '<div class="empty-state-title">Kriterlere Uygun Kayıt Bulunamadı</div>'
        '<div class="empty-state-desc">Arama terimini değiştirebilir veya aktif filtreleri tek dokunuşla sıfırlayabilirsiniz.</div>'
        '</div>',
        unsafe_allow_html=True
    )
    col_e1, col_e2, col_e3 = st.columns([1, 2, 1])
    with col_e2:
        st.button("↻ Tüm Filtreleri Temizle", on_click=filtreleri_sifirla, use_container_width=True, type="primary")
else:
    st.markdown(
        f'<div class="feed-header-bar">'
        f'<span class="feed-count-pill">Akış: <strong>{gosterilen_adet}</strong> / {toplam_filtrelenen}</span>'
        f'<span class="feed-mode-badge">{MOD_ETIKET.get(kpi_mod, "CANLI AKIŞ")}</span>'
        f'</div>',
        unsafe_allow_html=True
    )

    kart_parcalari = ['<div id="sy-scroll-stream" class="sy-scroll-stream"><div class="sip-stream">']
    for _, row in filtered.head(gosterilen_limit).iterrows():
        sip_no = row.get("siparis_no", "-")
        op_val = str(row.get("operasyon") or "-")
        op_upper = op_val.upper()
        st_info = OP_STYLE.get(op_upper, DEFAULT_OP_STYLE)

        firma_str = row.get("firma") or "-"
        musteri_str = row.get("musteri") or "-"
        santiye_str = row.get("santiye") or "-"
        tarih_str = row.get("tarih") or "-"
        veren_str = row.get("siparis_veren") or "-"

        f_md = md_temizle(firma_str)
        m_md = md_temizle(musteri_str)
        s_md = md_temizle(santiye_str)
        t_md = md_temizle(tarih_str)
        v_md = md_temizle(veren_str)

        kalem_sayisi = len(kalem_gruplari.get(sip_no)) if kalem_gruplari.get(sip_no) is not None else 0
        if yetki_tipi == "YONETICI" and op_upper == "ONAY BEKLİYOR":
            footer_cta = f'<a data-spa="1" href="?incele={sip_no}{token_param}" target="_self" class="card-footer-cta">✓ Onay Ekranını Aç</a>'
        else:
            footer_cta = f'<span>{kalem_sayisi} Kalem</span>'

        card_footer_html = (
            f'<div class="card-footer-strip">'
            f'<span class="card-footer-meta">👤 {html.escape(v_md)} · #{html.escape(str(sip_no))}</span>'
            f'{footer_cta}'
            f'</div>'
        )

        rozet_html, grid_html, tablo_html = siparis_detay_html_olustur(row, sip_no, footer_html=card_footer_html)

        if yetki_tipi == "MUSTERI":
            rota_html = f'{html.escape(f_md)}'
        else:
            rota_html = f'{html.escape(f_md)} <span class="route-arrow">➔</span> {html.escape(m_md)}'

        dot_pulse_cls = " pulse" if st_info["pulse"] else ""
        pending_cls = " is-pending-approval" if op_upper == "ONAY BEKLİYOR" else ""
        card_style = (
            f'--accent-color:{st_info["color"]};'
            f'--accent-bg:{st_info["bg"]};'
            f'--accent-border:{st_info["border"]};'
        )

        onay_buton_html = ""
        if yetki_tipi == "YONETICI" and op_upper == "ONAY BEKLİYOR":
            onay_buton_html = (
                f'<a data-spa="1" href="?incele={sip_no}{token_param}" target="_self" class="quick-inspect-btn" title="Siparişi İncele">'
                f'<span class="qi-icon">✓</span>'
                f'<span class="qi-txt">ONAY</span>'
                f'</a>'
            )

        kart_parcalari.append(
            f'<div class="sip-row-wrap">'
            f'<details class="neo-card{pending_cls}" style="{card_style}">'
            f'<summary>'
            f'<div class="card-left-rail">'
            f'<span class="sip-no-chip"><span class="status-dot{dot_pulse_cls}"></span>#{html.escape(str(sip_no))}</span>'
            f'<div class="card-main-info">'
            f'<div class="card-route-line">{rota_html}</div>'
            f'<div class="card-meta-line"><span class="card-meta-site">📍 {html.escape(s_md)}</span><span>•</span><span class="card-meta-date">{html.escape(t_md)}</span></div>'
            f'</div>'
            f'</div>'
            f'<div class="card-right-rail">'
            f'<span class="mini-op-pill">{html.escape(st_info["short"])}</span>'
            f'<span class="neo-chevron">❯</span>'
            f'</div>'
            f'</summary>'
            f'<div class="neo-card-body">{rozet_html}{grid_html}{tablo_html}</div>'
            f'</details>'
            f'{onay_buton_html}'
            f'</div>'
        )

    kart_parcalari.append('</div>')

    yuzde = int((gosterilen_adet / toplam_filtrelenen) * 100) if toplam_filtrelenen > 0 else 100
    kart_parcalari.append(
        f'<div class="pagination-box">'
        f'<div class="pagination-text">{toplam_filtrelenen} siparişten {gosterilen_adet} tanesi canlı akışta (%{yuzde})</div>'
        f'<div class="progress-track"><div class="progress-fill" style="width:{yuzde}%;"></div></div>'
        f'</div>'
    )

    if gosterilen_adet < toplam_filtrelenen:
        kalan = toplam_filtrelenen - gosterilen_adet
        eklenecek = min(50, kalan)
        kart_parcalari.append(
            f'<a data-spa="1" href="?action=more{token_param}" target="_self" class="load-more-link">'
            f'Daha Fazla Sipariş Yükle (+{eklenecek})'
            f'</a>'
        )

    kart_parcalari.append('</div>')
    st.markdown("".join(kart_parcalari), unsafe_allow_html=True)