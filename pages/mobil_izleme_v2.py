import os
import json
import time
import hmac
import html
import base64
import hashlib
import psycopg2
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

GUN_ISIMLERI_KISA = ["Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz"]
GUN_ISIMLERI_TAM = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]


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

st.set_page_config(
    page_title="Sayar Yapı | Özet Grafik & Canlı Analiz",
    page_icon=LOGO_DATA_URI if LOGO_DATA_URI else "📊",
    layout="wide",
    initial_sidebar_state="collapsed"
)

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

                if (e.target.closest('#sy-hamburger-drawer a')) {{
                    closeHamburgerDrawer();
                }}
            }}, true);

            doc.addEventListener('keydown', function(e) {{
                if (e.key === 'Escape') {{
                    closeHamburgerDrawer();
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
    }})();
    </script>
    """,
    height=0,
    width=0
)

# ==============================================================================
# DERİNLİKLİ KATMANLAŞMA + GLASSMORPHISM + PARLAK KENARLIK + ÖZET GRAFİK CSS
# ==============================================================================
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@500;600;700;800&family=JetBrains+Mono:wght@600;700;800&display=swap');

:root {
    --bg-canvas: #e4ecf7;
    --ink-primary: #0b1528;
    --ink-secondary: #334155;
    --ink-muted: #64748b;
    --brand-cobalt: #0052ff;
    --brand-cyan: #0ea5e9;
    --brand-amber: #f97316;
    --brand-emerald: #10b981;
    --emboss-card:
        0 6px 18px -6px rgba(15, 23, 42, 0.12),
        0 2px 5px -1px rgba(15, 23, 42, 0.06),
        inset 0 1px 0 rgba(255, 255, 255, 0.98),
        inset 0 -1px 0 rgba(15, 23, 42, 0.05);
    --emboss-tile:
        0 8px 22px -8px rgba(0, 82, 255, 0.14),
        0 2px 6px -1px rgba(15, 23, 42, 0.07),
        inset 0 1.5px 0 rgba(255, 255, 255, 1),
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

/* Telemetri Dot-Grid + Mesh Katmanlı Arka Plan */
html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {
    max-width: 100vw !important;
    overflow-x: hidden !important;
    font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif !important;
    font-variant-numeric: tabular-nums;
    background-color: var(--bg-canvas) !important;
    background-image:
        radial-gradient(circle at 12% 0%, rgba(0, 82, 255, 0.13) 0%, transparent 42%),
        radial-gradient(circle at 90% 4%, rgba(14, 165, 233, 0.14) 0%, transparent 38%),
        radial-gradient(circle at 50% 100%, rgba(16, 185, 129, 0.08) 0%, transparent 48%),
        radial-gradient(rgba(15, 23, 42, 0.065) 1px, transparent 1px) !important;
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
    padding: 8px 0.55rem 1.25rem 0.55rem !important;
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
   HAMBURGER ÇEKMECE MENÜSÜ
   ========================================================================== */
.brand-logo, .brand-monogram {
    cursor: pointer !important;
    transition: transform 0.16s cubic-bezier(0.22, 1, 0.36, 1), box-shadow 0.16s ease;
}

.brand-logo:hover, .brand-monogram:hover {
    transform: scale(1.05);
    box-shadow: 0 5px 14px rgba(0, 82, 255, 0.25);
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
    background: linear-gradient(180deg, rgba(255, 255, 255, 0.94) 0%, rgba(244, 248, 255, 0.90) 100%);
    backdrop-filter: blur(18px) saturate(160%);
    -webkit-backdrop-filter: blur(18px) saturate(160%);
    border: 1px solid rgba(255, 255, 255, 0.92);
    box-shadow:
        12px 0 36px rgba(15, 23, 42, 0.24),
        inset 0 1px 0 rgba(255, 255, 255, 1);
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
}

.sy-drawer-role-card {
    background: linear-gradient(135deg, rgba(0, 82, 255, 0.09) 0%, rgba(14, 165, 233, 0.11) 100%);
    border: 1px solid rgba(0, 82, 255, 0.22);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.85);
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
    background: rgba(255, 255, 255, 0.86);
    border: 1px solid rgba(15, 23, 42, 0.08);
    box-shadow: 0 2px 6px rgba(15, 23, 42, 0.04), inset 0 1px 0 rgba(255, 255, 255, 0.95);
    transition: transform 0.14s ease, box-shadow 0.14s ease, border-color 0.14s ease;
}

a.sy-drawer-item:active {
    transform: scale(0.97);
}

a.sy-drawer-item.is-active,
a.sy-drawer-item:hover {
    background: linear-gradient(180deg, rgba(255, 255, 255, 0.98) 0%, rgba(234, 242, 255, 0.95) 100%);
    border-color: rgba(0, 82, 255, 0.36);
    color: #0052ff !important;
    box-shadow: 0 4px 12px rgba(0, 82, 255, 0.12);
}

a.sy-drawer-item.is-report {
    background: linear-gradient(135deg, #0052ff 0%, #0284c7 100%);
    color: #ffffff !important;
    border-color: rgba(255, 255, 255, 0.35);
    box-shadow: 0 6px 16px rgba(0, 82, 255, 0.28), inset 0 1px 0 rgba(255, 255, 255, 0.35);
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
   ÜST BAR (GLASSMORPHISM + CANLI SAAT + RADAR SHIMMER)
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

.command-header {
    position: relative;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    background: linear-gradient(180deg, rgba(255, 255, 255, 0.88) 0%, rgba(244, 248, 255, 0.78) 100%);
    backdrop-filter: blur(14px) saturate(150%);
    -webkit-backdrop-filter: blur(14px) saturate(150%);
    border: 1px solid rgba(255, 255, 255, 0.92);
    outline: 1px solid rgba(15, 23, 42, 0.07);
    border-radius: 14px;
    padding: 7px 10px;
    box-shadow: var(--emboss-tile);
    overflow: hidden;
    margin: 0 0 2px 0;
}

.command-header::after {
    content: "";
    position: absolute;
    bottom: 0;
    left: 0;
    right: 0;
    height: 2px;
    background: linear-gradient(90deg, #0052ff, #0ea5e9, #10b981, #0052ff);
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
    background: linear-gradient(135deg, #0052ff 0%, #0284c7 100%);
    color: #ffffff;
    font-size: 8.5px;
    font-weight: 800;
    display: flex;
    align-items: center;
    justify-content: center;
    border: 1.5px solid #ffffff;
    pointer-events: none;
    box-shadow: 0 2px 5px rgba(0, 82, 255, 0.32);
}

.brand-logo {
    width: 34px;
    height: 34px;
    border-radius: 9px;
    object-fit: contain;
    background: #ffffff;
    border: 1px solid rgba(15, 23, 42, 0.10);
    padding: 2px;
    flex-shrink: 0;
    box-shadow: 0 3px 8px rgba(15, 23, 42, 0.09);
}

.brand-monogram {
    width: 34px;
    height: 34px;
    border-radius: 9px;
    background: linear-gradient(135deg, #0052ff 0%, #0ea5e9 100%);
    color: #ffffff;
    font-weight: 800;
    font-size: 13px;
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
    box-shadow: 0 3px 10px rgba(0, 82, 255, 0.25);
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
    background: rgba(0, 82, 255, 0.09);
    border: 1px solid rgba(0, 82, 255, 0.16);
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
    background: linear-gradient(180deg, rgba(255, 255, 255, 0.95) 0%, rgba(238, 243, 250, 0.88) 100%);
    border: 1px solid rgba(255, 255, 255, 0.95);
    outline: 1px solid rgba(15, 23, 42, 0.09);
    color: var(--ink-primary) !important;
    text-decoration: none !important;
    font-size: 16px;
    font-weight: 800;
    box-shadow: 0 3px 8px rgba(15, 23, 42, 0.08), inset 0 1px 0 #ffffff;
    transition: transform 0.14s ease;
}

a.cmd-icon-btn.cmd-back-btn {
    width: auto;
    padding: 0 10px;
    font-size: 11.5px;
    gap: 4px;
    color: #0052ff !important;
}

a.cmd-icon-btn:active {
    transform: scale(0.92);
}

/* ==========================================================================
   ÖZET GRAFİK ANA KONSOLU
   ========================================================================== */
.og-shell {
    background: linear-gradient(180deg, rgba(255, 255, 255, 0.91) 0%, rgba(246, 250, 255, 0.85) 100%);
    backdrop-filter: blur(14px) saturate(150%);
    -webkit-backdrop-filter: blur(14px) saturate(150%);
    border: 1px solid rgba(255, 255, 255, 0.95);
    outline: 1px solid rgba(0, 82, 255, 0.22);
    border-top: 4px solid #0052ff;
    border-radius: 16px;
    padding: 11px;
    box-shadow: var(--emboss-tile);
}

.og-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    padding-bottom: 8px;
    margin-bottom: 8px;
    border-bottom: 1px solid rgba(15, 23, 42, 0.08);
}

.og-title-wrap {
    display: flex;
    align-items: center;
    gap: 7px;
    min-width: 0;
}

.og-title {
    font-size: 14px;
    font-weight: 800;
    color: var(--ink-primary);
    letter-spacing: -0.2px;
}

.og-period-pill {
    font-family: 'JetBrains Mono', monospace;
    font-size: 10.5px;
    font-weight: 800;
    color: #0052ff;
    background: rgba(0, 82, 255, 0.10);
    border: 1px solid rgba(0, 82, 255, 0.22);
    padding: 2px 8px;
    border-radius: 6px;
    white-space: nowrap;
}

div[data-testid="stSelectbox"] > div > div {
    background: rgba(255, 255, 255, 0.96) !important;
    border: 1px solid rgba(0, 82, 255, 0.26) !important;
    border-radius: 10px !important;
    font-weight: 800 !important;
    font-size: 12.5px !important;
    box-shadow: 0 2px 6px rgba(15, 23, 42, 0.05) !important;
}

/* ==========================================================================
   3'LÜ KOMPAKT KPI & DÖNEM KARŞILAŞTIRMA ŞERİDİ
   ========================================================================== */
.og-kpi-grid {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 6px;
    margin: 7px 0 8px 0;
}

.og-kpi-card {
    background: linear-gradient(180deg, #ffffff 0%, #f6faff 100%);
    border: 1px solid rgba(255, 255, 255, 0.96);
    outline: 1px solid rgba(15, 23, 42, 0.08);
    border-radius: 11px;
    padding: 6.5px 7px;
    text-align: center;
    box-shadow: 0 3px 8px rgba(15, 23, 42, 0.05), inset 0 1px 0 #ffffff;
}

.og-kpi-lbl {
    font-size: 8.8px;
    font-weight: 800;
    color: var(--ink-muted);
    text-transform: uppercase;
    letter-spacing: 0.25px;
}

.og-kpi-val {
    font-family: 'JetBrains Mono', monospace;
    font-size: 16px;
    font-weight: 800;
    color: var(--ink-primary);
    margin-top: 1px;
    line-height: 1.15;
}

.og-kpi-sub {
    display: inline-block;
    font-family: 'JetBrains Mono', monospace;
    font-size: 8.6px;
    font-weight: 700;
    margin-top: 2.5px;
    padding: 1px 5.5px;
    border-radius: 999px;
    background: rgba(15, 23, 42, 0.05);
    color: var(--ink-secondary);
}

/* ==========================================================================
   1) HAFTALIK / GÜNLÜK NABIZ (MİNİ SÜTUN GRAFİK)
   ========================================================================== */
.pulse-card {
    background: linear-gradient(180deg, rgba(255, 255, 255, 0.97) 0%, rgba(244, 248, 255, 0.92) 100%);
    border: 1px solid rgba(255, 255, 255, 0.96);
    outline: 1px solid rgba(0, 82, 255, 0.16);
    border-radius: 13px;
    padding: 10px 10px 9px 10px;
    margin-bottom: 9px;
    box-shadow: var(--emboss-card);
}

.card-sec-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
    margin-bottom: 8px;
}

.card-sec-title {
    font-size: 12px;
    font-weight: 800;
    color: var(--ink-primary);
    letter-spacing: -0.1px;
}

.card-sec-badge {
    font-family: 'JetBrains Mono', monospace;
    font-size: 9.2px;
    font-weight: 800;
    padding: 1.5px 6.5px;
    border-radius: 999px;
    background: rgba(0, 82, 255, 0.09);
    color: #0052ff;
    border: 1px solid rgba(0, 82, 255, 0.18);
    white-space: nowrap;
}

.pulse-columns {
    display: grid;
    grid-template-columns: repeat(7, minmax(0, 1fr));
    gap: 6px;
    align-items: end;
    padding: 4px 2px 2px 2px;
}

.pulse-col-item {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 4px;
    min-width: 0;
}

.pulse-track {
    position: relative;
    width: 100%;
    max-width: 34px;
    height: 112px;
    border-radius: 10px;
    background: linear-gradient(180deg, rgba(226, 232, 240, 0.55) 0%, rgba(241, 245, 249, 0.85) 100%);
    border: 1px solid rgba(15, 23, 42, 0.06);
    box-shadow: inset 0 1px 3px rgba(15, 23, 42, 0.06);
    display: flex;
    flex-direction: column;
    justify-content: flex-end;
    align-items: center;
    padding: 3px;
}

.pulse-count {
    font-family: 'JetBrains Mono', monospace;
    font-size: 10px;
    font-weight: 800;
    color: var(--ink-secondary);
    margin-bottom: 3px;
    line-height: 1;
}

.pulse-col-item.is-peak .pulse-count {
    color: #0052ff;
    font-size: 10.8px;
}

.pulse-col-item.is-second .pulse-count {
    color: #ea580c;
}

.pulse-bar {
    width: 100%;
    border-radius: 7px;
    background: linear-gradient(180deg, #94a3b8 0%, #cbd5e1 100%);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.6);
    transition: height 0.35s cubic-bezier(0.22, 1, 0.36, 1);
}

.pulse-col-item.is-second .pulse-bar {
    background: linear-gradient(180deg, #fb923c 0%, #f97316 100%);
    box-shadow: 0 3px 10px rgba(249, 115, 22, 0.25), inset 0 1px 0 rgba(255, 255, 255, 0.5);
}

.pulse-col-item.is-peak .pulse-bar {
    background: linear-gradient(180deg, #0ea5e9 0%, #0052ff 65%, #4f46e5 100%);
    box-shadow: 0 4px 14px rgba(0, 82, 255, 0.36), inset 0 1px 0 rgba(255, 255, 255, 0.65);
}

.pulse-day {
    font-size: 10px;
    font-weight: 700;
    color: var(--ink-secondary);
}

.pulse-col-item.is-peak .pulse-day {
    color: #0052ff;
    font-weight: 800;
}

.pulse-foot {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
    margin-top: 7px;
    padding-top: 6px;
    border-top: 1px dashed rgba(15, 23, 42, 0.09);
    font-size: 9.8px;
    font-weight: 700;
    color: var(--ink-muted);
}

/* ==========================================================================
   2) FİRMA ISI BARI (HEAT BAR)
   ========================================================================== */
.heat-card {
    background: linear-gradient(180deg, rgba(255, 255, 255, 0.97) 0%, rgba(247, 250, 255, 0.92) 100%);
    border: 1px solid rgba(255, 255, 255, 0.96);
    outline: 1px solid rgba(15, 23, 42, 0.08);
    border-radius: 13px;
    padding: 10px;
    margin-bottom: 9px;
    box-shadow: var(--emboss-card);
}

.heat-list {
    display: flex;
    flex-direction: column;
    gap: 7px;
}

.heat-row {
    position: relative;
    width: 100%;
    height: 31px;
    border-radius: 9px;
    background: #eef3fa;
    border: 1px solid rgba(15, 23, 42, 0.07);
    overflow: hidden;
    display: flex;
    align-items: center;
    box-shadow: inset 0 1px 2px rgba(15, 23, 42, 0.06);
}

.heat-fill {
    position: absolute;
    top: 0;
    left: 0;
    bottom: 0;
    border-radius: 8px;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.45);
    transition: width 0.35s ease;
}

.heat-content {
    position: relative;
    z-index: 2;
    width: 100%;
    padding: 0 9px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
}

.heat-name {
    font-size: 11.2px;
    font-weight: 800;
    color: #0b1528;
    text-shadow: 0 1px 0 rgba(255, 255, 255, 0.55);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}

.heat-val-pill {
    font-family: 'JetBrains Mono', monospace;
    font-size: 10px;
    font-weight: 800;
    color: #0b1528;
    background: rgba(255, 255, 255, 0.86);
    border: 1px solid rgba(15, 23, 42, 0.08);
    padding: 1px 6px;
    border-radius: 6px;
    flex-shrink: 0;
}

/* ==========================================================================
   3) OPERASYON AŞAMALARI & KIRILIM KARTLARI
   ========================================================================== */
.op-mini-grid {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 6px;
    margin-bottom: 8px;
}

.op-mini-cell {
    background: #f8fafd;
    border: 1px solid rgba(15, 23, 42, 0.07);
    border-radius: 9px;
    padding: 6px 7px;
}

.op-mini-top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 3px;
    font-size: 9.8px;
    font-weight: 700;
    color: var(--ink-secondary);
    margin-bottom: 4px;
}

.op-mini-num {
    font-family: 'JetBrains Mono', monospace;
    font-weight: 800;
    color: var(--ink-primary);
}

.op-mini-bar {
    width: 100%;
    height: 5px;
    background: #e2e8f0;
    border-radius: 999px;
    overflow: hidden;
}

.op-mini-fill {
    height: 100%;
    border-radius: 999px;
}

.dist-list {
    display: flex;
    flex-direction: column;
    gap: 6px;
}

.dist-row {
    display: flex;
    flex-direction: column;
    gap: 3px;
    padding: 4.5px 6px;
    border-radius: 8px;
    background: rgba(248, 250, 253, 0.85);
    border: 1px solid rgba(15, 23, 42, 0.05);
}

.dist-row.is-leader {
    background: linear-gradient(90deg, rgba(0, 82, 255, 0.06) 0%, rgba(255, 255, 255, 0.96) 100%);
    border-color: rgba(0, 82, 255, 0.18);
}

.dist-top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
    font-size: 11px;
}

.dist-name {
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

.dist-rank {
    font-family: 'JetBrains Mono', monospace;
    font-size: 9px;
    font-weight: 800;
    color: var(--ink-secondary);
    background: #eef2f7;
    border-radius: 4px;
    padding: 0.5px 4.5px;
    flex-shrink: 0;
}

.dist-row.is-leader .dist-rank {
    background: #0052ff;
    color: #ffffff;
}

.dist-metrics {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 10.2px;
    font-weight: 800;
    color: var(--ink-secondary);
    flex-shrink: 0;
}

.dist-pct {
    font-size: 9.2px;
    font-weight: 800;
    padding: 0.5px 4.5px;
    border-radius: 4px;
    background: rgba(15, 23, 42, 0.06);
    color: var(--ink-primary);
}

.dist-bar-track {
    width: 100%;
    height: 6.5px;
    background: #e6ecf5;
    border-radius: 999px;
    overflow: hidden;
}

.dist-bar-fill {
    height: 100%;
    border-radius: 999px;
}

/* ==========================================================================
   GİRİŞ FORMU
   ========================================================================== */
div[data-testid="stForm"] {
    background: linear-gradient(180deg, rgba(255, 255, 255, 0.92) 0%, rgba(247, 250, 255, 0.88) 100%) !important;
    backdrop-filter: blur(12px) !important;
    border: 1px solid rgba(255, 255, 255, 0.95) !important;
    outline: 1px solid rgba(0, 82, 255, 0.16) !important;
    border-radius: 15px !important;
    padding: 14px !important;
    box-shadow: var(--emboss-tile) !important;
    margin-top: 6px !important;
}

@media (max-width: 380px) {
    .block-container {
        padding-left: 0.4rem !important;
        padding-right: 0.4rem !important;
    }
    .pulse-columns {
        gap: 4px;
    }
    .pulse-track {
        height: 98px;
    }
    .brand-name {
        font-size: 12.5px;
    }
}
</style>
""", unsafe_allow_html=True)


def tarih_parse(tarih_val):
    """Sipariş tarihini güvenli şekilde pandas Timestamp'e çevirir."""
    if pd.isna(tarih_val):
        return pd.NaT
    s = str(tarih_val).strip()
    if not s or s.lower() in ("none", "nan", "nat", "-"):
        return pd.NaT
    dt = pd.NaT
    if len(s) >= 10 and s[4] in ("-", "/") and s[7] in ("-", "/"):
        dt = pd.to_datetime(s[:10], format="%Y-%m-%d" if s[4] == "-" else "%Y/%m/%d", errors="coerce")
    if pd.isna(dt):
        dt = pd.to_datetime(s, dayfirst=True, errors="coerce")
    return dt


def donem_etiketi_cikar(dt_val):
    if pd.isna(dt_val):
        return None
    yil = int(dt_val.year)
    ay = int(dt_val.month)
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
            f'<div class="brand-title-row"><span class="brand-name">SAYAR YAPI</span><span class="live-pill"><span class="live-dot-wrap"><span class="live-dot-ring"></span><span class="live-dot-core"></span></span>GÜVENLİ</span></div>'
            f'<div class="brand-sub-row">Özet Grafik & Canlı Analiz Modülü</div>'
            f'</div></div></div>',
            unsafe_allow_html=True
        )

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

if st.query_params.get("action") == "refresh":
    st.cache_data.clear()
    st.query_params.pop("action", None)
    st.rerun()

yetki_tipi = st.session_state.yetki_tipi
yetki_deger = st.session_state.yetki_deger
aktif_token = st.session_state.get("active_token") or st.query_params.get("token", "")
token_param = f"&token={aktif_token}" if aktif_token else ""
token_query_only = f"?token={aktif_token}" if aktif_token else "/"
refresh_href = f"?action=refresh{token_param}"


@st.cache_data(ttl=15, show_spinner=False)
def verileri_getir():
    conn = get_pg_connection()
    try:
        df_siparisler = pd.read_sql_query(
            "SELECT * FROM siparisler ORDER BY siparis_no DESC", conn
        )
    finally:
        conn.close()
    return df_siparisler


try:
    df_sip = verileri_getir()
except Exception as e:
    st.error(f"PostgreSQL veritabanı okunamadı. Bağlantıyı kontrol edin.\nDetay: {e}")
    st.stop()

if yetki_tipi == "MUSTERI":
    df_sip = df_sip[df_sip["musteri"].fillna("").str.strip().str.upper() == yetki_deger.strip().upper()]
elif yetki_tipi == "SIPARIS_VEREN":
    df_sip = df_sip[df_sip["siparis_veren"].fillna("").str.strip().str.upper() == yetki_deger.strip().upper()]

anlik_saat = datetime.now(ZoneInfo("Europe/Istanbul")).strftime("%H:%M:%S")

if yetki_tipi == "MUSTERI":
    baslik_metni = f"SAYAR YAPI · {html.escape(str(yetki_deger))}"
    rol_baslik = "Müşteri Hesabı"
    rol_deger = html.escape(str(yetki_deger or "-"))
elif yetki_tipi == "SIPARIS_VEREN":
    baslik_metni = f"SAYAR YAPI · {html.escape(str(yetki_deger))}"
    rol_baslik = "Sipariş Veren Personel"
    rol_deger = html.escape(str(yetki_deger or "-"))
else:
    baslik_metni = "SAYAR YAPI"
    rol_baslik = "Yetki Seviyesi"
    rol_deger = "Yönetici (Tam Erişim)"

# ==============================================================================
# HAMBURGER MENÜ + ÜST BAR
# ==============================================================================
drawer_html = (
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
    f'<div class="sy-drawer-sec-lbl">Sayfalar & Görünümler</div>'
    f'<a href="{token_query_only}" target="_self" class="sy-drawer-item">'
    f'<span>📡 Canlı Sipariş & Lojistik Radarı</span><span class="sy-drawer-badge">ANA</span>'
    f'</a>'
    f'<a data-spa="1" href="{refresh_href}" target="_self" class="sy-drawer-item is-report">'
    f'<span>📊 Özet Grafik</span><span class="sy-drawer-badge">AKTİF</span>'
    f'</a>'
    f'<div class="sy-drawer-sec-lbl">Sistem & Oturum</div>'
    f'<a data-spa="1" href="{refresh_href}" target="_self" class="sy-drawer-item">'
    f'<span>↻ Canlı Veriyi Yenile</span>'
    f'</a>'
    f'<a data-spa="1" href="?action=logout" target="_self" class="sy-drawer-item is-danger">'
    f'<span>⏻ Güvenli Çıkış</span>'
    f'</a>'
    f'</nav>'
)

st.markdown(
    drawer_html +
    f'<div class="command-header">'
    f'<div class="brand-cluster">'
    f'<div class="logo-menu-wrap">{LOGO_HTML}<span class="logo-menu-badge">☰</span></div>'
    f'<div class="brand-text-wrap">'
    f'<div class="brand-title-row">'
    f'<span class="brand-name">{baslik_metni}</span>'
    f'<span class="live-pill"><span class="live-dot-wrap"><span class="live-dot-ring"></span><span class="live-dot-core"></span></span>CANLI</span>'
    f'</div>'
    f'<div class="brand-sub-row"><span>Özet Grafik</span><span>•</span><span id="sy-live-clock" class="telemetry-clock">{anlik_saat}</span></div>'
    f'</div>'
    f'</div>'
    f'<div class="header-actions">'
    f'<a href="{token_query_only}" target="_self" class="cmd-icon-btn cmd-back-btn" title="Ana Akışa Dön">← Radar</a>'
    f'<a data-spa="1" href="{refresh_href}" target="_self" class="cmd-icon-btn" title="Verileri Yenile">↻</a>'
    f'</div>'
    f'</div>',
    unsafe_allow_html=True
)

# ==============================================================================
# DÖNEM HAZIRLIĞI
# ==============================================================================
df_kaynak = df_sip.copy()
if not df_kaynak.empty and "tarih" in df_kaynak.columns:
    df_kaynak["_dt"] = df_kaynak["tarih"].apply(tarih_parse)
    df_kaynak["_donem_tuple"] = df_kaynak["_dt"].apply(donem_etiketi_cikar)
else:
    df_kaynak["_dt"] = pd.NaT
    df_kaynak["_donem_tuple"] = None

mevcut_donem_tuplelar = sorted(
    {t for t in df_kaynak["_donem_tuple"].dropna().tolist()},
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
if "og_secili_donem" not in st.session_state or st.session_state.og_secili_donem not in donem_secenekleri:
    st.session_state.og_secili_donem = varsayilan_donem

st.markdown(
    f'<div class="og-shell">'
    f'<div class="og-head">'
    f'<div class="og-title-wrap"><span class="og-title">📊 ÖZET GRAFİK</span></div>'
    f'<span class="og-period-pill">{html.escape(st.session_state.og_secili_donem)}</span>'
    f'</div>',
    unsafe_allow_html=True
)

secili_donem = st.selectbox(
    "Dönem Seçimi",
    donem_secenekleri,
    key="og_secili_donem",
    label_visibility="collapsed"
)

if secili_donem == "TÜM DÖNEMLER":
    df_donem = df_kaynak
else:
    df_donem = df_kaynak[
        df_kaynak["_donem_tuple"].apply(lambda x: x[2] if isinstance(x, tuple) else None) == secili_donem
    ]

toplam_donem = len(df_donem)
donem_tamam = len(df_donem[df_donem["operasyon"].isin(["TAMAMLANDI", "MUHASEBEYE İLETİLDİ"])]) if toplam_donem else 0
donem_onay = len(df_donem[df_donem["operasyon"] == "ONAY BEKLİYOR"]) if toplam_donem else 0
donem_aktif = len(
    df_donem[
        (~df_donem["operasyon"].isin(["TAMAMLANDI", "MUHASEBEYE İLETİLDİ", "İPTAL EDİLDİ", "REDDEDİLDİ"])) &
        (df_donem["durum"].fillna("").str.replace("i", "İ").str.upper() != "İPTAL")
    ]
) if toplam_donem else 0

pay_tamam = int(round((donem_tamam / max(toplam_donem, 1)) * 100)) if toplam_donem else 0
pay_aktif = int(round((donem_aktif / max(toplam_donem, 1)) * 100)) if toplam_donem else 0
genel_pay = int(round((toplam_donem / max(len(df_kaynak), 1)) * 100)) if toplam_donem else 0

# ==============================================================================
# 1) HAFTALIK / GÜNLÜK NABIZ (MİNİ SÜTUN GRAFİK) HESAPLAMA
# ==============================================================================
gun_sayilari = [0] * 7
if toplam_donem and "_dt" in df_donem.columns:
    gecerli_dt = df_donem["_dt"].dropna()
    if not gecerli_dt.empty:
        dow_counts = gecerli_dt.dt.dayofweek.value_counts()
        for d_idx in range(7):
            gun_sayilari[d_idx] = int(dow_counts.get(d_idx, 0))

max_gun_sayi = max(gun_sayilari) if any(gun_sayilari) else 0
sirali_benzersiz = sorted({s for s in gun_sayilari if s > 0}, reverse=True)
ikinci_gun_sayi = sirali_benzersiz[1] if len(sirali_benzersiz) > 1 else -1

if max_gun_sayi > 0:
    zirve_idx = gun_sayilari.index(max_gun_sayi)
    zirve_gun_etiket = f"Zirve: {GUN_ISIMLERI_TAM[zirve_idx]} ({max_gun_sayi})"
else:
    zirve_gun_etiket = "Kayıt Bekleniyor"

nabiz_sutunlar_html = []
for idx in range(7):
    val = gun_sayilari[idx]
    oran = int(round((val / max_gun_sayi) * 74)) if max_gun_sayi > 0 and val > 0 else 4
    cls_ek = ""
    if max_gun_sayi > 0 and val == max_gun_sayi:
        cls_ek = " is-peak"
    elif ikinci_gun_sayi > 0 and val == ikinci_gun_sayi:
        cls_ek = " is-second"

    nabiz_sutunlar_html.append(
        f'<div class="pulse-col-item{cls_ek}">'
        f'<div class="pulse-track">'
        f'<span class="pulse-count">{val}</span>'
        f'<div class="pulse-bar" style="height:{oran}px;"></div>'
        f'</div>'
        f'<span class="pulse-day">{GUN_ISIMLERI_KISA[idx]}</span>'
        f'</div>'
    )

hafta_ici_top = sum(gun_sayilari[:5])
hafta_sonu_top = sum(gun_sayilari[5:])

# ==============================================================================
# 2) FİRMA ISI BARI (HEAT BAR) HESAPLAMA
# ==============================================================================
def seri_hazirla(col_name: str, bos_etiket: str = "Belirtilmemiş"):
    if df_donem.empty or col_name not in df_donem.columns:
        return pd.Series(dtype="int64")
    temiz = df_donem[col_name].fillna("").astype(str).str.strip()
    temiz = temiz.replace({"": bos_etiket, "None": bos_etiket, "nan": bos_etiket, "-": bos_etiket})
    return temiz.value_counts()


firma_seri = seri_hazirla("firma", "Belirtilmemiş")
op_seri = seri_hazirla("operasyon", "BELİRSİZ")
veren_seri = seri_hazirla("siparis_veren", "Belirtilmemiş")
musteri_seri = seri_hazirla("musteri", "Belirtilmemiş")

HEAT_GRADIENTS = [
    "linear-gradient(90deg, #38bdf8 0%, #2563eb 55%, #7c3aed 100%)",
    "linear-gradient(90deg, #fbbf24 0%, #fb923c 55%, #f87171 100%)",
    "linear-gradient(90deg, #fde047 0%, #fb923c 60%, #fb7185 100%)",
    "linear-gradient(90deg, #34d399 0%, #10b981 60%, #059669 100%)",
    "linear-gradient(90deg, #cbd5e1 0%, #94a3b8 100%)",
]

if firma_seri.empty or toplam_donem == 0:
    firma_heat_html = '<div style="font-size:11px; color:#64748b; padding:4px 0;">Seçili dönemde firma kaydı bulunamadı.</div>'
else:
    top_firmalar = firma_seri.head(5)
    kalan_firma_adet = int(firma_seri.iloc[5:].sum()) if len(firma_seri) > 5 else 0
    heat_items = list(top_firmalar.items())
    if kalan_firma_adet > 0:
        heat_items.append(("Diğer Firmalar", kalan_firma_adet))

    max_firma_adet = max(int(v) for _, v in heat_items)
    heat_satirlar = []
    for idx, (f_ad, f_adet) in enumerate(heat_items):
        f_adet_int = int(f_adet)
        pay_yuzde = int(round((f_adet_int / toplam_donem) * 100))
        bar_genislik = max(int(round((f_adet_int / max(max_firma_adet, 1)) * 100)), 18)
        grad = HEAT_GRADIENTS[min(idx, len(HEAT_GRADIENTS) - 1)]
        heat_satirlar.append(
            f'<div class="heat-row">'
            f'<div class="heat-fill" style="width:{bar_genislik}%; background:{grad};"></div>'
            f'<div class="heat-content">'
            f'<span class="heat-name">{html.escape(str(f_ad))} (%{pay_yuzde})</span>'
            f'<span class="heat-val-pill">{f_adet_int} Sipariş</span>'
            f'</div>'
            f'</div>'
        )
    firma_heat_html = f'<div class="heat-list">{"".join(heat_satirlar)}</div>'

# ==============================================================================
# 3) OPERASYON AŞAMALARI + PERSONEL & MÜŞTERİ YOĞUNLUĞU KARTLARI
# ==============================================================================
def kirilim_kart_html(baslik: str, seri: pd.Series, toplam_adet: int, palet: list):
    if seri.empty or toplam_adet <= 0:
        return (
            f'<div class="heat-card">'
            f'<div class="card-sec-head"><span class="card-sec-title">{html.escape(baslik)}</span><span class="card-sec-badge">0 Kayıt</span></div>'
            f'<div style="font-size:11px; color:#64748b;">Seçili dönemde veri bulunamadı.</div>'
            f'</div>'
        )

    max_val = max(int(seri.max()), 1)
    satirlar = []
    for idx, (etiket, adet) in enumerate(seri.items(), start=1):
        adet_int = int(adet)
        yuzde = (adet_int / toplam_adet) * 100.0
        yuzde_str = f"%{yuzde:.1f}".replace(".0%", "%")
        rel_w = max((adet_int / max_val) * 100.0, 5.0)
        renk = palet[(idx - 1) % len(palet)]
        leader_cls = " is-leader" if idx == 1 else ""
        satirlar.append(
            f'<div class="dist-row{leader_cls}">'
            f'<div class="dist-top">'
            f'<span class="dist-name"><span class="dist-rank">#{idx}</span><span>{html.escape(str(etiket))}</span></span>'
            f'<span class="dist-metrics"><span>{adet_int}</span><span class="dist-pct">{yuzde_str}</span></span>'
            f'</div>'
            f'<div class="dist-bar-track"><div class="dist-bar-fill" style="width:{rel_w:.1f}%; background:{renk};"></div></div>'
            f'</div>'
        )

    return (
        f'<div class="heat-card">'
        f'<div class="card-sec-head">'
        f'<span class="card-sec-title">{html.escape(baslik)}</span>'
        f'<span class="card-sec-badge">{len(seri)} Kalem · {toplam_adet}</span>'
        f'</div>'
        f'<div class="dist-list">{"".join(satirlar)}</div>'
        f'</div>'
    )


palet_op = ["#0052ff", "#10b981", "#f97316", "#0284c7", "#7c3aed", "#ef4444"]
palet_personel = ["#10b981", "#059669", "#0d9488", "#0284c7", "#0052ff"]
palet_musteri = ["#f97316", "#ea580c", "#d97706", "#0052ff", "#7c3aed"]

tam_govde_html = (
    # Üst 3'lü KPI
    f'<div class="og-kpi-grid">'
    f'<div class="og-kpi-card"><div class="og-kpi-lbl">Dönem Toplamı</div><div class="og-kpi-val">{toplam_donem}</div><span class="og-kpi-sub">Genel %{genel_pay}</span></div>'
    f'<div class="og-kpi-card"><div class="og-kpi-lbl">Tamamlanan</div><div class="og-kpi-val" style="color:#059669;">{donem_tamam}</div><span class="og-kpi-sub" style="background:rgba(16,185,129,0.12); color:#047857;">%{pay_tamam} Oran</span></div>'
    f'<div class="og-kpi-card"><div class="og-kpi-lbl">Devam Eden</div><div class="og-kpi-val" style="color:#0052ff;">{donem_aktif}</div><span class="og-kpi-sub" style="background:rgba(0,82,255,0.10); color:#0052ff;">%{pay_aktif} Oran</span></div>'
    f'</div>'
    # 1) Haftalık / Günlük Nabız (Mini Sütun Grafik)
    f'<div class="pulse-card">'
    f'<div class="card-sec-head">'
    f'<span class="card-sec-title">Haftalık / Günlük Nabız</span>'
    f'<span class="card-sec-badge">{html.escape(zirve_gun_etiket)}</span>'
    f'</div>'
    f'<div class="pulse-columns">{"".join(nabiz_sutunlar_html)}</div>'
    f'<div class="pulse-foot">'
    f'<span>Hafta İçi: <strong style="color:#0b1528;">{hafta_ici_top}</strong> Sipariş</span>'
    f'<span>Hafta Sonu: <strong style="color:#0b1528;">{hafta_sonu_top}</strong> Sipariş</span>'
    f'</div>'
    f'</div>'
    # 2) Firma Isı Barı
    f'<div class="heat-card">'
    f'<div class="card-sec-head">'
    f'<span class="card-sec-title">Firma Isı Barı</span>'
    f'<span class="card-sec-badge">{len(firma_seri)} Firma</span>'
    f'</div>'
    f'{firma_heat_html}'
    f'</div>'
    # 3) Operasyon Aşamaları
    + kirilim_kart_html("Operasyon Aşamaları", op_seri, toplam_donem, palet_op)
    # 4) Sipariş Veren Personel Yoğunluğu
    + kirilim_kart_html("Sipariş Veren Personel Yoğunluğu", veren_seri, toplam_donem, palet_personel)
    # 5) Müşteri Bazlı Sipariş Yoğunluğu
    + kirilim_kart_html("Müşteri Bazlı Sipariş Yoğunluğu", musteri_seri, toplam_donem, palet_musteri)
    + '</div>'
)

st.markdown(tam_govde_html, unsafe_allow_html=True)