import os
import hashlib
import urllib.request
from datetime import datetime, date, timedelta
from decimal import Decimal
import pandas as pd
import psycopg2
from psycopg2.extras import RealDictCursor
import streamlit as st


st.set_page_config(
    page_title="SAYAR YAPI • Mobil",
    page_icon="📦",
    layout="centered",
    initial_sidebar_state="collapsed"
)


RAILWAY_DEFAULT_DB_URL = "postgresql://postgres:vRnqPZifPAhgHJkVconMThDtIillFNFN@trolley.proxy.rlwy.net:41607/railway"
NTFY_TOPIC_URL = "https://ntfy.sh/sayar_yapi_siparis_2026"
MOBIL_IZLEME_URL = "https://sayar-yapi-kamyon.up.railway.app"


# ==========================================
# 1. VERİTABANI & YARDIMCI FONKSİYONLAR
# ==========================================
def get_db_url() -> str:
    url = os.environ.get("DATABASE_URL", "").strip() or RAILWAY_DEFAULT_DB_URL
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql://", 1)
    return url


def get_conn():
    return psycopg2.connect(get_db_url(), connect_timeout=10, cursor_factory=RealDictCursor)


def verify_password(stored_password_hash: str, provided_password: str) -> bool:
    if not stored_password_hash:
        return False
    if ":" not in stored_password_hash:
        return stored_password_hash == provided_password
    try:
        salt_hex, key_hex = stored_password_hash.split(":")
        salt = bytes.fromhex(salt_hex)
        key = bytes.fromhex(key_hex)
        new_key = hashlib.pbkdf2_hmac("sha256", provided_password.encode("utf-8"), salt, 100000)
        return new_key == key
    except Exception:
        return False


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    key = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 100000)
    return salt.hex() + ":" + key.hex()


def format_durum_text(val) -> str:
    metin = str(val or "").strip()
    if not metin:
        return ""
    tr_upper = metin.replace("i", "İ").replace("ı", "I").upper()
    if tr_upper in ("SEVK EDİLDİ", "İPTAL"):
        return tr_upper
    return metin


def format_miktar_text(val) -> str:
    if val is None:
        return ""
    s = str(val).strip()
    try:
        f = float(s.replace(",", "."))
        if f.is_integer():
            return str(int(f))
        return f"{f:.2f}".rstrip("0").rstrip(".")
    except ValueError:
        return s


def parse_tutar(val) -> float:
    if val is None:
        return 0.0
    if isinstance(val, (int, float)):
        return round(float(val), 2)
    if isinstance(val, Decimal):
        return round(float(val), 2)
    s = str(val).strip().replace("₺", "").replace("TL", "").replace(" ", "")
    if not s or s == "-":
        return 0.0
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        s = s.replace(",", "") if s.count(",") > 1 else s.replace(",", ".")
    elif "." in s:
        if s.count(".") > 1:
            s = s.replace(".", "")
        else:
            parts = s.split(".")
            if len(parts) == 2 and len(parts[1]) == 3 and len(parts[0].lstrip("-")) <= 3:
                s = s.replace(".", "")
    try:
        return round(float(s), 2)
    except ValueError:
        return 0.0


def format_tutar(val) -> str:
    t = parse_tutar(val)
    if t == 0:
        return "0 ₺"
    if t.is_integer():
        return f"{int(t):,}".replace(",", ".") + " ₺"
    return f"{t:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".") + " ₺"


def tr_lower(metin: str) -> str:
    return str(metin or "").replace("İ", "i").replace("I", "ı").lower().strip()


def send_ntfy_notification(siparis_no, firma, musteri, operasyon):
    try:
        baslik = f"Yeni Siparis #{siparis_no}"
        safe_title = (
            baslik.replace("İ", "I").replace("ı", "i")
            .replace("Ş", "S").replace("ş", "s")
            .replace("Ğ", "G").replace("ğ", "g")
            .replace("Ü", "U").replace("ü", "u")
            .replace("Ö", "O").replace("ö", "o")
            .replace("Ç", "C").replace("ç", "c")
        )
        mesaj = f"Firma: {firma}\nMüşteri: {musteri}\nOperasyon Durumu: {operasyon}"
        req = urllib.request.Request(NTFY_TOPIC_URL, data=mesaj.encode("utf-8"), method="POST")
        req.add_header("Title", safe_title)
        req.add_header("Priority", "high")
        req.add_header("Tags", "package")
        req.add_header("Click", MOBIL_IZLEME_URL)
        req.add_header("Actions", f"view, Onayla, {MOBIL_IZLEME_URL}")
        with urllib.request.urlopen(req, timeout=5):
            pass
    except Exception:
        pass


def get_tanimlar(cur, kategori, sadece_aktif=False, firma_filtre=None):
    if kategori in ("ÜRÜN", "FABRİKA"):
        sql = "SELECT DISTINCT deger FROM tanimlar WHERE kategori=%s"
        params = [kategori]
        if sadece_aktif and kategori == "ÜRÜN":
            sql += " AND COALESCE(aktif, 1) = 1"
        if firma_filtre:
            sql += " AND (COALESCE(firma, '') = '' OR firma = %s)"
            params.append(firma_filtre)
        sql += " ORDER BY deger ASC"
        cur.execute(sql, params)
    else:
        cur.execute(
            "SELECT DISTINCT deger FROM tanimlar WHERE kategori=%s ORDER BY deger ASC",
            (kategori,)
        )
    return [r["deger"] for r in cur.fetchall() if r["deger"]]


def get_default_tanim(cur, kategori):
    if kategori == "ÜRÜN":
        cur.execute(
            "SELECT deger FROM tanimlar WHERE kategori='ÜRÜN' AND is_default=1 AND COALESCE(aktif, 1)=1 LIMIT 1"
        )
    else:
        cur.execute(
            "SELECT deger FROM tanimlar WHERE kategori=%s AND is_default=1 LIMIT 1",
            (kategori,)
        )
    row = cur.fetchone()
    return row["deger"] if row else ""


def ensure_tanim(cur, kategori, deger):
    val = (format_durum_text(deger) if kategori == "SİPARİŞ DURUMU" else str(deger or "").strip())
    if not val:
        return
    cur.execute(
        "INSERT INTO tanimlar (kategori, deger, aktif) VALUES (%s, %s, 1) ON CONFLICT DO NOTHING",
        (kategori, val)
    )


def _select_index(options, target):
    if not target:
        return 0
    for i, opt in enumerate(options):
        if str(opt).strip().upper() == str(target).strip().upper():
            return i
    return 0


# ==========================================
# 2. %100 EKRAN İÇİNE SIĞAN MOBİL APP CSS
# ==========================================
def inject_mobile_css():
    st.markdown(
        """
        <style>
        /* Sıfır Taşma Garantisi */
        *, *::before, *::after {
            box-sizing: border-box !important;
        }
        html, body, [data-testid="stAppViewContainer"], .main, [data-testid="stMainBlockContainer"] {
            background-color: #f1f5f9 !important;
            color: #0f172a !important;
            width: 100% !important;
            max-width: 100% !important;
            overflow-x: hidden !important;
            margin: 0 !important;
        }
        [data-testid="stHeader"], [data-testid="stToolbar"], #MainMenu, footer, [data-testid="stDecoration"] {
            display: none !important;
        }
        .block-container {
            width: 100% !important;
            max-width: 480px !important;
            padding: 0.4rem 0.55rem 2rem 0.55rem !important;
            margin: 0 auto !important;
            overflow-x: hidden !important;
        }
        /* Üst App Header (HTML ile tek parça, kesinlikle taşmaz) */
        .sy-app-header {
            background: linear-gradient(135deg, #0f172a 0%, #1e293b 100%);
            border-radius: 12px;
            padding: 10px 12px;
            color: #ffffff;
            display: flex;
            align-items: center;
            justify-content: space-between;
            width: 100%;
            box-shadow: 0 3px 10px rgba(15, 23, 42, 0.14);
        }
        .sy-app-title {
            display: flex;
            align-items: center;
            gap: 7px;
            font-size: 14px;
            font-weight: 900;
            letter-spacing: 0.3px;
            min-width: 0;
        }
        .sy-live-dot {
            width: 8px;
            height: 8px;
            border-radius: 50%;
            background: #10b981;
            flex-shrink: 0;
        }
        .sy-user-badge {
            font-size: 11px;
            font-weight: 700;
            color: #e2e8f0;
            background: rgba(255, 255, 255, 0.12);
            padding: 3px 9px;
            border-radius: 99px;
            white-space: nowrap;
            max-width: 130px;
            overflow: hidden;
            text-overflow: ellipsis;
        }
        /* Alt / Üst Hızlı Tab Şeridi (st.radio yatay) */
        div[data-testid="stRadio"] > div {
            display: flex !important;
            flex-direction: row !important;
            flex-wrap: nowrap !important;
            width: 100% !important;
            gap: 4px !important;
            background: #e2e8f0 !important;
            padding: 4px !important;
            border-radius: 10px !important;
        }
        div[data-testid="stRadio"] label {
            flex: 1 1 0% !important;
            min-width: 0 !important;
            margin: 0 !important;
            padding: 7px 2px !important;
            border-radius: 8px !important;
            background: transparent !important;
            display: flex !important;
            align-items: center !important;
            justify-content: center !important;
            text-align: center !important;
            cursor: pointer !important;
            transition: all 0.15s ease !important;
        }
        div[data-testid="stRadio"] label > div:first-child {
            display: none !important;
        }
        div[data-testid="stRadio"] label p {
            font-size: 11.5px !important;
            font-weight: 800 !important;
            color: #475569 !important;
            white-space: nowrap !important;
            overflow: hidden !important;
            text-overflow: ellipsis !important;
            margin: 0 !important;
        }
        div[data-testid="stRadio"] label[data-checked="true"],
        div[data-testid="stRadio"] label:has(input:checked) {
            background: #ffffff !important;
            box-shadow: 0 1px 4px rgba(15, 23, 42, 0.12) !important;
        }
        div[data-testid="stRadio"] label[data-checked="true"] p,
        div[data-testid="stRadio"] label:has(input:checked) p {
            color: #0f172a !important;
        }
        /* KPI 4'lü Şerit */
        .sy-kpi-grid {
            display: grid;
            grid-template-columns: repeat(4, minmax(0, 1fr));
            gap: 5px;
            width: 100%;
            margin: 2px 0;
        }
        .sy-kpi {
            background: #ffffff;
            border: 1px solid #e2e8f0;
            border-radius: 9px;
            padding: 6px 2px;
            text-align: center;
            min-width: 0;
        }
        .sy-kpi-val {
            font-size: 15px;
            font-weight: 900;
            line-height: 1.15;
            display: block;
        }
        .sy-kpi-lbl {
            font-size: 9px;
            font-weight: 700;
            color: #64748b;
            text-transform: uppercase;
            display: block;
            overflow: hidden;
            text-overflow: ellipsis;
            white-space: nowrap;
        }
        /* Kart & Bölüm Başlığı */
        .sy-sec-title {
            font-size: 11px;
            font-weight: 800;
            color: #334155;
            text-transform: uppercase;
            letter-spacing: 0.4px;
            background: #e2e8f0;
            padding: 5px 10px;
            border-radius: 8px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            width: 100%;
        }
        .sy-card {
            background: #ffffff;
            border: 1px solid #e2e8f0;
            border-radius: 10px;
            padding: 10px;
            margin-bottom: 6px;
            width: 100%;
        }
        .sy-card-title {
            font-size: 13px;
            font-weight: 800;
            color: #0f172a;
            margin-bottom: 5px;
            word-break: break-word;
        }
        .sy-meta-grid {
            display: grid;
            grid-template-columns: repeat(2, minmax(0, 1fr));
            gap: 5px 8px;
            background: #f8fafc;
            border: 1px solid #e2e8f0;
            border-radius: 8px;
            padding: 7px 8px;
            margin-bottom: 6px;
            font-size: 11.5px;
            width: 100%;
        }
        .sy-meta-grid > div {
            min-width: 0;
        }
        .sy-meta-grid span {
            color: #64748b;
            font-size: 9px;
            font-weight: 700;
            display: block;
            text-transform: uppercase;
        }
        .sy-meta-grid strong {
            color: #0f172a;
            font-weight: 700;
            display: block;
            word-break: break-word;
        }
        .sy-item-chip {
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 8px;
            padding: 7px 10px;
            background: #eff6ff;
            border: 1px solid #bfdbfe;
            border-radius: 8px;
            font-size: 12px;
            color: #1e3a8a;
            width: 100%;
        }
        .sy-item-row {
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 8px;
            padding: 6px 9px;
            background: #ffffff;
            border: 1px solid #e2e8f0;
            border-radius: 8px;
            font-size: 11.5px;
            margin-bottom: 4px;
            width: 100%;
        }
        .sy-badge {
            display: inline-block;
            padding: 2px 8px;
            border-radius: 99px;
            color: #ffffff;
            font-size: 10px;
            font-weight: 800;
        }
        .sy-bar-wrap {
            margin-bottom: 7px;
            width: 100%;
        }
        .sy-bar-head {
            display: flex;
            justify-content: space-between;
            font-size: 11px;
            font-weight: 700;
            color: #1e293b;
            margin-bottom: 2px;
            gap: 8px;
        }
        .sy-bar-bg {
            width: 100%;
            height: 7px;
            background: #e2e8f0;
            border-radius: 99px;
            overflow: hidden;
        }
        .sy-bar-fill {
            height: 100%;
            border-radius: 99px;
        }
        /* Form & Input Tam Genişlik ve Mobil Zoom Koruması (16px) */
        div[data-testid="stTextInput"],
        div[data-testid="stDateInput"],
        div[data-testid="stNumberInput"],
        div[data-testid="stTextArea"],
        div[data-testid="stSelectbox"] {
            width: 100% !important;
            max-width: 100% !important;
        }
        div[data-testid="stTextInput"] input,
        div[data-testid="stDateInput"] input,
        div[data-testid="stNumberInput"] input,
        div[data-testid="stTextArea"] textarea {
            background-color: #ffffff !important;
            color: #0f172a !important;
            border: 1px solid #cbd5e1 !important;
            border-radius: 9px !important;
            font-size: 16px !important;
            min-height: 40px !important;
            padding: 6px 10px !important;
            width: 100% !important;
        }
        div[data-baseweb="select"] > div {
            background-color: #ffffff !important;
            color: #0f172a !important;
            border: 1px solid #cbd5e1 !important;
            border-radius: 9px !important;
            min-height: 40px !important;
            font-size: 15px !important;
            width: 100% !important;
        }
        label[data-testid="stWidgetLabel"] p {
            font-size: 11.5px !important;
            font-weight: 700 !important;
            color: #334155 !important;
            margin-bottom: 2px !important;
        }
        div[data-testid="stVerticalBlock"] {
            gap: 0.4rem !important;
        }
        .stButton > button, .stFormSubmitButton > button, .stDownloadButton > button {
            width: 100% !important;
            max-width: 100% !important;
            border-radius: 9px !important;
            font-weight: 800 !important;
            font-size: 13.5px !important;
            min-height: 42px !important;
            padding: 6px 12px !important;
        }
        div[data-testid="stExpander"] {
            background: #ffffff !important;
            border: 1px solid #e2e8f0 !important;
            border-radius: 10px !important;
            width: 100% !important;
            max-width: 100% !important;
            overflow: hidden !important;
        }
        div[data-testid="stExpander"] details summary {
            padding: 9px 11px !important;
        }
        div[data-testid="stExpander"] details summary p {
            font-size: 12px !important;
            font-weight: 700 !important;
            color: #0f172a !important;
            line-height: 1.3 !important;
            word-break: break-word !important;
            white-space: normal !important;
        }
        div[data-testid="stForm"] {
            border: none !important;
            padding: 0 !important;
            width: 100% !important;
        }
        pre, code {
            white-space: pre-wrap !important;
            word-break: break-word !important;
            max-width: 100% !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


# ==========================================
# 3. GİRİŞ EKRANI
# ==========================================
def render_login():
    st.markdown(
        """
        <div style="background:linear-gradient(135deg,#0f172a,#1e293b); border-radius:14px;
                    padding:22px 16px; margin-top:18px; text-align:center; color:#ffffff;
                    box-shadow:0 6px 18px rgba(15,23,42,0.16);">
            <div style="font-size:10px; font-weight:800; color:#38bdf8; letter-spacing:1.2px;">ENTERPRISE LOGISTICS OS</div>
            <div style="font-size:22px; font-weight:900; margin-top:3px;">SAYAR YAPI</div>
            <div style="font-size:11.5px; color:#94a3b8; font-weight:600; margin-top:2px;">Mobil Sipariş & Sevkiyat Portalı</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    with st.form("login_form"):
        username = st.text_input("Kullanıcı Adı", placeholder="Kullanıcı adınız")
        password = st.text_input("Şifre", type="password", placeholder="••••••")
        submitted = st.form_submit_button("Giriş Yap →", type="primary")
        if submitted:
            conn = get_conn()
            try:
                with conn.cursor() as cur:
                    cur.execute(
                        "SELECT id, kullanici_adi, sifre, rol, kendi_siparisleri_gor, kullanici_siparis_veren "
                        "FROM kullanicilar WHERE kullanici_adi=%s",
                        (username.strip(),),
                    )
                    u = cur.fetchone()
            finally:
                conn.close()

            if u and verify_password(u["sifre"], password.strip()):
                st.session_state["mobil_user"] = {
                    "id": u["id"],
                    "username": u["kullanici_adi"],
                    "role": u["rol"],
                    "kendi_siparisleri_gor": u["kendi_siparisleri_gor"] or 0,
                    "siparis_veren": u["kullanici_siparis_veren"] or "",
                }
                st.session_state["nav_tab"] = "📦 Siparişler"
                st.rerun()
            else:
                st.error("Kullanıcı adı veya şifre hatalı!")


# ==========================================
# 4. MOBİL APP NAVİGASYON BARI (TAŞMASIZ)
# ==========================================
def render_mobile_navbar(user):
    is_ro = (user.get("role") == "OKUMA")

    st.markdown(
        f"""
        <div class="sy-app-header">
            <div class="sy-app-title">
                <span class="sy-live-dot"></span>
                <span>SAYAR YAPI</span>
            </div>
            <div class="sy-user-badge">👤 {user['username']}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if is_ro:
        tabs = ["📦 Siparişler", "📊 Özet", "⋯ Diğer"]
    else:
        tabs = ["📦 Siparişler", "➕ Yeni", "📊 Özet", "⋯ Diğer"]

    current = st.session_state.get("nav_tab", "📦 Siparişler")
    if current not in tabs:
        current = "📦 Siparişler"
        st.session_state["nav_tab"] = current

    selected = st.radio(
        "Menü",
        tabs,
        index=tabs.index(current),
        horizontal=True,
        label_visibility="collapsed",
        key="main_nav_radio",
    )
    if selected != current:
        st.session_state["nav_tab"] = selected
        st.rerun()

    return selected


# ==========================================
# 5. SAYFA 1: SİPARİŞ YÖNETİMİ & TAKİP
# ==========================================
def load_siparis_page_data(user, q_text, op_filter, firma_filter, fabrika_filter, tarih_mod):
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            tanimlar = {
                "FIRMA": get_tanimlar(cur, "FİRMA"),
                "MUSTERI": get_tanimlar(cur, "MÜŞTERİ"),
                "SANTIYE": get_tanimlar(cur, "ŞANTİYE"),
                "SEHIR": get_tanimlar(cur, "ŞEHİR"),
                "ARAC": get_tanimlar(cur, "ARAÇ"),
                "FABRIKA": get_tanimlar(cur, "FABRİKA"),
                "NAKLIYE": get_tanimlar(cur, "NAKLİYE"),
                "SIPARIS_VEREN": get_tanimlar(cur, "SİPARİŞ VEREN"),
                "FIRMA_YETKILI": get_tanimlar(cur, "FİRMA YETKİLİ"),
                "SIPARIS_GECEN": get_tanimlar(cur, "SİPARİŞ GEÇEN"),
                "DURUM": [format_durum_text(x) for x in get_tanimlar(cur, "SİPARİŞ DURUMU")],
                "OPERASYON": get_tanimlar(cur, "OPERASYON"),
                "URUN": get_tanimlar(cur, "ÜRÜN", sadece_aktif=True),
                "BIRIM": get_tanimlar(cur, "BİRİM"),
            }
            defaults = {
                "FIRMA": get_default_tanim(cur, "FİRMA"),
                "ARAC": get_default_tanim(cur, "ARAÇ"),
                "FABRIKA": get_default_tanim(cur, "FABRİKA"),
                "NAKLIYE": get_default_tanim(cur, "NAKLİYE"),
                "SIPARIS_VEREN": get_default_tanim(cur, "SİPARİŞ VEREN"),
                "FIRMA_YETKILI": get_default_tanim(cur, "FİRMA YETKİLİ"),
                "DURUM": format_durum_text(get_default_tanim(cur, "SİPARİŞ DURUMU")),
                "OPERASYON": get_default_tanim(cur, "OPERASYON"),
                "URUN": get_default_tanim(cur, "ÜRÜN"),
                "BIRIM": get_default_tanim(cur, "BİRİM"),
            }

            base_where = "WHERE 1=1"
            base_params = []
            if user.get("kendi_siparisleri_gor") == 1 and user.get("siparis_veren"):
                base_where += " AND siparis_veren = %s"
                base_params.append(user["siparis_veren"])

            cur.execute(
                f"""
                SELECT
                    COUNT(*) AS toplam,
                    SUM(CASE WHEN UPPER(TRIM(COALESCE(operasyon, ''))) = 'ONAY BEKLİYOR' THEN 1 ELSE 0 END) AS bekleyen,
                    SUM(CASE WHEN UPPER(TRIM(COALESCE(operasyon, ''))) IN ('ONAYLANDI', 'ONAYLANDİ') THEN 1 ELSE 0 END) AS onayli,
                    SUM(CASE WHEN UPPER(TRIM(COALESCE(operasyon, ''))) = 'TAMAMLANDI' THEN 1 ELSE 0 END) AS tamam
                FROM siparisler {base_where}
                """,
                base_params,
            )
            krow = cur.fetchone()
            kpi = {
                "toplam": krow["toplam"] or 0,
                "bekleyen": krow["bekleyen"] or 0,
                "onayli": krow["onayli"] or 0,
                "tamam": krow["tamam"] or 0,
            }

            sql = f"SELECT * FROM siparisler {base_where}"
            params = list(base_params)

            if op_filter == "Aktifler":
                sql += " AND COALESCE(operasyon, '') NOT IN ('TAMAMLANDI', 'İPTAL EDİLDİ') AND UPPER(COALESCE(durum, '')) != 'İPTAL'"
            elif op_filter != "Tümü":
                sql += " AND operasyon = %s"
                params.append(op_filter)

            if firma_filter and firma_filter != "Tümü":
                sql += " AND firma = %s"
                params.append(firma_filter)

            if fabrika_filter and fabrika_filter != "Tümü":
                sql += " AND fabrika = %s"
                params.append(fabrika_filter)

            bugun = date.today()
            if tarih_mod == "Bugün":
                sql += " AND tarih = %s"
                params.append(bugun.strftime("%Y-%m-%d"))
            elif tarih_mod == "Son 7 Gün":
                sql += " AND tarih >= %s"
                params.append((bugun - timedelta(days=7)).strftime("%Y-%m-%d"))
            elif tarih_mod == "Bu Ay":
                sql += " AND tarih >= %s"
                params.append(bugun.replace(day=1).strftime("%Y-%m-%d"))

            if q_text.strip():
                sql += (
                    " AND (CAST(siparis_no AS TEXT) ILIKE %s OR firma ILIKE %s OR musteri ILIKE %s "
                    "OR santiye ILIKE %s OR fabrika ILIKE %s OR ted_sip_no ILIKE %s OR plaka ILIKE %s)"
                )
                like = f"%{q_text.strip()}%"
                params.extend([like] * 7)

            sql += " ORDER BY siparis_no DESC LIMIT 80"
            cur.execute(sql, params)
            siparisler = [dict(r) for r in cur.fetchall()]

            if siparisler:
                nos = [s["siparis_no"] for s in siparisler]
                cur.execute(
                    "SELECT siparis_no, urun, birim, miktar FROM siparis_kalemleri WHERE siparis_no = ANY(%s) ORDER BY id ASC",
                    (nos,),
                )
                kalem_map = {}
                for k in cur.fetchall():
                    kalem_map.setdefault(k["siparis_no"], []).append(dict(k))
                for s in siparisler:
                    s["kalemler"] = kalem_map.get(s["siparis_no"], [])
            return tanimlar, defaults, kpi, siparisler
    finally:
        conn.close()


def render_siparisler_page(user):
    q_val = st.session_state.get("f_q", "")
    op_val = st.session_state.get("f_op", "Aktifler")
    firma_val = st.session_state.get("f_firma", "Tümü")
    fab_val = st.session_state.get("f_fab", "Tümü")
    tarih_val = st.session_state.get("f_tarih", "Tüm Zamanlar")

    tanimlar, defaults, kpi, siparisler = load_siparis_page_data(
        user, q_val, op_val, firma_val, fab_val, tarih_val
    )

    st.markdown(
        f"""
        <div class="sy-kpi-grid">
            <div class="sy-kpi"><span class="sy-kpi-val" style="color:#0284c7;">{kpi['toplam']}</span><span class="sy-kpi-lbl">Toplam</span></div>
            <div class="sy-kpi"><span class="sy-kpi-val" style="color:#d97706;">{kpi['bekleyen']}</span><span class="sy-kpi-lbl">Onay Bek.</span></div>
            <div class="sy-kpi"><span class="sy-kpi-val" style="color:#0d9488;">{kpi['onayli']}</span><span class="sy-kpi-lbl">Onaylı</span></div>
            <div class="sy-kpi"><span class="sy-kpi-val" style="color:#059669;">{kpi['tamam']}</span><span class="sy-kpi-lbl">Tamam</span></div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.text_input(
        "Ara",
        key="f_q",
        placeholder="🔍 Sipariş no, müşteri, şantiye, plaka...",
        label_visibility="collapsed",
    )

    with st.expander("🎛 Filtreler (Durum / Firma / Fabrika / Tarih)", expanded=False):
        st.selectbox("Operasyon", ["Aktifler", "Tümü"] + tanimlar["OPERASYON"], key="f_op")
        st.selectbox("Firma", ["Tümü"] + tanimlar["FIRMA"], key="f_firma")
        st.selectbox("Fabrika", ["Tümü"] + tanimlar["FABRIKA"], key="f_fab")
        st.selectbox("Tarih Aralığı", ["Tüm Zamanlar", "Bugün", "Son 7 Gün", "Bu Ay"], key="f_tarih")

    op_colors = {
        "İŞLENDİ": "#0284c7",
        "ONAY BEKLİYOR": "#d97706",
        "ONAYLANDI": "#0d9488",
        "REVİZE İSTENDİ": "#ca8a04",
        "REDDEDİLDİ": "#b91c1c",
        "TAMAMLANDI": "#059669",
        "İPTAL EDİLDİ": "#dc2626",
        "KISMİ EVRAK": "#7c3aed",
    }

    st.caption(f"Listelenen: {len(siparisler)} sipariş")

    if not siparisler:
        st.info("Seçili kriterlere uygun sipariş kaydı bulunamadı.")
        return

    for s in siparisler:
        sip_no = s["siparis_no"]
        op_txt = str(s.get("operasyon") or "İŞLENDİ").upper()
        badge_col = op_colors.get(op_txt, "#475569")
        kalem_ozet = ""
        if s.get("kalemler"):
            ilk = s["kalemler"][0]
            ek_sayi = f" +{len(s['kalemler']) - 1}" if len(s["kalemler"]) > 1 else ""
            kalem_ozet = f" • {format_miktar_text(ilk.get('miktar'))} {ilk.get('birim') or ''}{ek_sayi}"
        baslik = f"#{sip_no} • {s.get('musteri') or '-'} ({s.get('santiye') or '-'}){kalem_ozet} [{op_txt}]"

        with st.expander(baslik, expanded=False):
            st.markdown(
                f"""
                <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:4px; margin-bottom:6px;">
                    <span class="sy-badge" style="background:{badge_col};">{op_txt}</span>
                    <span style="font-size:11px; font-weight:700; color:#475569;">📅 {s.get('tarih') or '-'} → Sevk: {s.get('sevk_tarihi') or '-'}</span>
                </div>
                <div class="sy-meta-grid">
                    <div><span>Firma</span><strong>{s.get('firma') or '-'}</strong></div>
                    <div><span>Durum</span><strong>{format_durum_text(s.get('durum')) or '-'}</strong></div>
                    <div><span>Fabrika</span><strong>{s.get('fabrika') or '-'}</strong></div>
                    <div><span>Şehir</span><strong>{s.get('sehir') or '-'}</strong></div>
                    <div><span>Nakliye / Araç</span><strong>{s.get('nakliye') or '-'} / {s.get('arac') or '-'}</strong></div>
                    <div><span>Plaka / Ted. No</span><strong>{s.get('plaka') or '-'} / {s.get('ted_sip_no') or '-'}</strong></div>
                    <div><span>Yetkili / Tel</span><strong>{s.get('yetkili') or '-'} ({s.get('telefon') or '-'})</strong></div>
                    <div><span>Sipariş Veren</span><strong>{s.get('siparis_veren') or '-'}</strong></div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            if s.get("notlar"):
                st.markdown(
                    f"<div style='background:#fffbeb; border:1px solid #fde68a; border-radius:8px; "
                    f"padding:6px 9px; font-size:11.5px; color:#92400e; margin-bottom:6px; word-break:break-word;'>"
                    f"<b>Not:</b> {s['notlar']}</div>",
                    unsafe_allow_html=True,
                )

            if s.get("kalemler"):
                for k in s["kalemler"]:
                    st.markdown(
                        f"<div class='sy-item-row'><span>🧱 {k.get('urun') or ''}</span>"
                        f"<strong>{format_miktar_text(k.get('miktar'))} {k.get('birim') or ''}</strong></div>",
                        unsafe_allow_html=True,
                    )

            with st.expander("📋 WhatsApp / Lojistik Metinleri", expanded=False):
                arac_talep_txt = f"{s.get('firma') or '-'} | {s.get('fabrika') or '-'} | {s.get('musteri') or '-'} | {s.get('santiye') or '-'} | {s.get('nakliye') or '-'}"
                stok_sorgu_txt = f"SİPARİŞ NO: {s.get('ted_sip_no') or '-'} | MÜŞTERİ: {s.get('musteri') or '-'}\nYUKARIDA BELİRTİLEN SİPARİŞLERİN ARAÇ YÖNLENDİRMESİ İÇİN STOK UYGUNLUĞU VAR MIDIR?"
                plaka_ilet_txt = f"SİPARİŞ NO: {s.get('ted_sip_no') or '-'} | PLAKA: {s.get('plaka') or '-'}\nYUKARIDA BELİRTİLEN SİPARİŞLER İÇİN PLAKA TANIMLANMASINI RİCA EDERİZ"
                lojistik_metin = (
                    f"ARAÇ TALEP:\n{arac_talep_txt}\n\n"
                    f"STOK SORGU:\n{stok_sorgu_txt}\n\n"
                    f"PLAKA İLET:\n{plaka_ilet_txt}"
                )
                st.code(lojistik_metin, language=None)

            if user.get("role") != "OKUMA":
                if st.button("⧉ Bu Siparişi Kopyala", key=f"copy_{sip_no}"):
                    st.session_state["copy_source_siparis"] = s
                    st.session_state["mobil_kalemler"] = [
                        {"urun": k["urun"], "birim": k["birim"], "miktar": format_miktar_text(k["miktar"])}
                        for k in s.get("kalemler", [])
                    ]
                    st.session_state["nav_tab"] = "➕ Yeni"
                    st.rerun()

                if st.button("✓ Tamamlandı Yap", key=f"done_{sip_no}"):
                    conn = get_conn()
                    try:
                        with conn.cursor() as cur:
                            cur.execute(
                                "UPDATE siparisler SET operasyon='TAMAMLANDI', durum='SEVK EDİLDİ' WHERE siparis_no=%s",
                                (sip_no,),
                            )
                        conn.commit()
                    finally:
                        conn.close()
                    st.success(f"#{sip_no} TAMAMLANDI olarak işaretlendi.")
                    st.rerun()

                with st.form(key=f"upd_form_{sip_no}"):
                    op_opts = tanimlar["OPERASYON"] or ["İŞLENDİ"]
                    dr_opts = tanimlar["DURUM"] or ["Beklemede", "SEVK EDİLDİ", "İPTAL"]

                    new_op = st.selectbox(
                        "Operasyon",
                        op_opts,
                        index=_select_index(op_opts, s.get("operasyon")),
                        key=f"op_{sip_no}",
                    )
                    new_dr = st.selectbox(
                        "Sipariş Durumu",
                        dr_opts,
                        index=_select_index(dr_opts, s.get("durum")),
                        key=f"dr_{sip_no}",
                    )
                    new_plaka = st.text_input("Plaka", value=s.get("plaka") or "", key=f"plk_{sip_no}")
                    new_ted = st.text_input("Ted. Sip. No", value=s.get("ted_sip_no") or "", key=f"ted_{sip_no}")
                    new_fat = st.text_input("Nakliye Fatura", value=s.get("nakliye_fatura") or "", key=f"fat_{sip_no}")

                    if st.form_submit_button("💾 Değişiklikleri Kaydet", type="primary"):
                        fin_op = new_op.strip()
                        fin_dr = format_durum_text(new_dr)
                        if fin_op.upper() == "TAMAMLANDI":
                            fin_dr = "SEVK EDİLDİ"
                        elif fin_op.upper() == "İPTAL EDİLDİ" or fin_dr == "İPTAL":
                            fin_op = "İPTAL EDİLDİ"
                            fin_dr = "İPTAL"

                        conn = get_conn()
                        try:
                            with conn.cursor() as cur:
                                cur.execute(
                                    "UPDATE siparisler SET operasyon=%s, durum=%s, plaka=%s, ted_sip_no=%s, nakliye_fatura=%s WHERE siparis_no=%s",
                                    (fin_op, fin_dr, new_plaka.strip(), new_ted.strip(), new_fat.strip(), sip_no),
                                )
                            conn.commit()
                        finally:
                            conn.close()
                        st.success(f"Sipariş #{sip_no} güncellendi.")
                        st.rerun()


# ==========================================
# 6. SAYFA 2: TEK SÜTUNLU HIZLI YENİ SİPARİŞ
# ==========================================
def render_yeni_siparis_page(user):
    if user.get("role") == "OKUMA":
        st.warning("Okuma yetkisine sahip kullanıcılar yeni sipariş oluşturamaz.")
        return

    if "mobil_kalemler" not in st.session_state:
        st.session_state["mobil_kalemler"] = []

    copy_src = st.session_state.get("copy_source_siparis")
    if copy_src:
        st.info(f"⧉ #{copy_src['siparis_no']} numaralı siparişten kopyalanıyor.")
        if st.button("Kopyalamayı İptal Et / Temizle", key="clr_copy"):
            st.session_state.pop("copy_source_siparis", None)
            st.session_state["mobil_kalemler"] = []
            st.rerun()

    conn = get_conn()
    try:
        with conn.cursor() as cur:
            tanimlar = {
                "FIRMA": get_tanimlar(cur, "FİRMA"),
                "MUSTERI": get_tanimlar(cur, "MÜŞTERİ"),
                "SANTIYE": get_tanimlar(cur, "ŞANTİYE"),
                "SEHIR": get_tanimlar(cur, "ŞEHİR"),
                "ARAC": get_tanimlar(cur, "ARAÇ"),
                "FABRIKA": get_tanimlar(cur, "FABRİKA"),
                "NAKLIYE": get_tanimlar(cur, "NAKLİYE"),
                "SIPARIS_VEREN": get_tanimlar(cur, "SİPARİŞ VEREN"),
                "FIRMA_YETKILI": get_tanimlar(cur, "FİRMA YETKİLİ"),
                "SIPARIS_GECEN": get_tanimlar(cur, "SİPARİŞ GEÇEN"),
                "DURUM": [format_durum_text(x) for x in get_tanimlar(cur, "SİPARİŞ DURUMU")],
                "OPERASYON": get_tanimlar(cur, "OPERASYON"),
                "URUN": get_tanimlar(cur, "ÜRÜN", sadece_aktif=True),
                "BIRIM": get_tanimlar(cur, "BİRİM"),
            }
            defaults = {
                "FIRMA": (copy_src.get("firma") if copy_src else None) or get_default_tanim(cur, "FİRMA"),
                "ARAC": (copy_src.get("arac") if copy_src else None) or get_default_tanim(cur, "ARAÇ"),
                "FABRIKA": (copy_src.get("fabrika") if copy_src else None) or get_default_tanim(cur, "FABRİKA"),
                "NAKLIYE": (copy_src.get("nakliye") if copy_src else None) or get_default_tanim(cur, "NAKLİYE"),
                "SIPARIS_VEREN": (copy_src.get("siparis_veren") if copy_src else None) or user.get("siparis_veren") or get_default_tanim(cur, "SİPARİŞ VEREN"),
                "FIRMA_YETKILI": (copy_src.get("firma_yetkili") if copy_src else None) or get_default_tanim(cur, "FİRMA YETKİLİ"),
                "DURUM": format_durum_text((copy_src.get("durum") if copy_src else None) or get_default_tanim(cur, "SİPARİŞ DURUMU")),
                "OPERASYON": (copy_src.get("operasyon") if copy_src else None) or get_default_tanim(cur, "OPERASYON"),
                "URUN": get_default_tanim(cur, "ÜRÜN"),
                "BIRIM": get_default_tanim(cur, "BİRİM"),
            }
    finally:
        conn.close()

    # ADIM 1: ÜRÜN KALEMİ (Tam genişlik, taşma imkansız)
    st.markdown(
        f"<div class='sy-sec-title'><span>1. Ürün & Miktar</span>"
        f"<span>{len(st.session_state['mobil_kalemler'])} kalem</span></div>",
        unsafe_allow_html=True,
    )
    urun_opts = [""] + tanimlar["URUN"]
    birim_opts = tanimlar["BIRIM"] or ["TON", "ADET", "PALET", "DÖKME"]

    sel_urun = st.selectbox("Ürün", urun_opts, index=_select_index(urun_opts, defaults["URUN"]), key="new_inp_urun")
    inp_miktar = st.text_input("Miktar / Tonaj", placeholder="Örn: 25", key="new_inp_miktar")
    sel_birim = st.selectbox("Birim", birim_opts, index=_select_index(birim_opts, defaults["BIRIM"]), key="new_inp_birim")

    if st.button("＋ Çoklu Ürün İçin Listeye Ekle", key="btn_add_kalem"):
        if sel_urun.strip() and inp_miktar.strip():
            st.session_state["mobil_kalemler"].append({
                "urun": sel_urun.strip(),
                "birim": sel_birim.strip(),
                "miktar": format_miktar_text(inp_miktar.strip()),
            })
            st.rerun()
        else:
            st.warning("Lütfen ürün seçin ve miktar girin.")

    if st.session_state["mobil_kalemler"]:
        for idx, k in enumerate(st.session_state["mobil_kalemler"]):
            st.markdown(
                f"<div class='sy-item-chip'><span>🧱 {k['urun']}</span>"
                f"<strong>{k['miktar']} {k['birim']}</strong></div>",
                unsafe_allow_html=True,
            )
            if st.button(f"🗑 Kalemi Sil ({k['urun'][:18]})", key=f"del_k_{idx}"):
                st.session_state["mobil_kalemler"].pop(idx)
                st.rerun()

    # ADIM 2: ZORUNLU TESLİMAT BİLGİLERİ (Tam genişlik, tek sütun)
    st.markdown("<div class='sy-sec-title'><span>2. Müşteri & Sevkiyat</span><span>* Zorunlu</span></div>", unsafe_allow_html=True)

    yeni_musteri_mod = st.toggle(
        "Listede olmayan yeni müşteri yaz",
        value=bool(copy_src and copy_src.get("musteri") not in tanimlar["MUSTERI"]),
        key="tog_yeni_m",
    )
    yeni_santiye_mod = st.toggle(
        "Listede olmayan yeni şantiye yaz",
        value=bool(copy_src and copy_src.get("santiye") not in tanimlar["SANTIYE"]),
        key="tog_yeni_s",
    )

    with st.form("yeni_siparis_form", clear_on_submit=False):
        firma_opts = [""] + tanimlar["FIRMA"]
        firma_val = st.selectbox("Firma *", firma_opts, index=_select_index(firma_opts, defaults["FIRMA"]))

        fabrika_opts = [""] + tanimlar["FABRIKA"]
        fabrika_val = st.selectbox("Fabrika *", fabrika_opts, index=_select_index(fabrika_opts, defaults["FABRIKA"]))

        if yeni_musteri_mod:
            musteri_sec = "[Yeni Yaz]"
            musteri_yaz = st.text_input(
                "Müşteri Adı *",
                value=(copy_src.get("musteri") or "") if copy_src else "",
                placeholder="Müşteri ünvanını yazın",
            )
        else:
            musteri_opts = [""] + tanimlar["MUSTERI"]
            musteri_sec = st.selectbox(
                "Müşteri *",
                musteri_opts,
                index=_select_index(musteri_opts, copy_src.get("musteri") if copy_src else ""),
            )
            musteri_yaz = ""

        if yeni_santiye_mod:
            santiye_sec = "[Yeni Yaz]"
            santiye_yaz = st.text_input(
                "Şantiye Adı *",
                value=(copy_src.get("santiye") or "") if copy_src else "",
                placeholder="Şantiye adını yazın",
            )
        else:
            santiye_opts = [""] + tanimlar["SANTIYE"]
            santiye_sec = st.selectbox(
                "Şantiye *",
                santiye_opts,
                index=_select_index(santiye_opts, copy_src.get("santiye") if copy_src else ""),
            )
            santiye_yaz = ""

        nakliye_opts = [""] + tanimlar["NAKLIYE"]
        nakliye_val = st.selectbox("Nakliye *", nakliye_opts, index=_select_index(nakliye_opts, defaults["NAKLIYE"]))

        arac_opts = [""] + tanimlar["ARAC"]
        arac_val = st.selectbox("Araç *", arac_opts, index=_select_index(arac_opts, defaults["ARAC"]))

        veren_opts = [""] + tanimlar["SIPARIS_VEREN"]
        veren_val = st.selectbox("Sipariş Veren *", veren_opts, index=_select_index(veren_opts, defaults["SIPARIS_VEREN"]))

        sevk_val = st.date_input("Sevk Tarihi", value=date.today())

        not_val = st.text_input(
            "Teslimat Notu",
            value=copy_src.get("notlar") or "" if copy_src else "",
            placeholder="Varsa kısa şantiye / teslimat notu...",
        )

        # ADIM 3: İSTEĞE BAĞLI EK DETAYLAR
        with st.expander("⚙️ Ek Detaylar (Şehir / Yetkili / Tel / Durum)", expanded=False):
            sehir_opts = [""] + tanimlar["SEHIR"]
            sehir_val = st.selectbox("Şehir", sehir_opts, index=_select_index(sehir_opts, copy_src.get("sehir") if copy_src else ""))
            tarih_val = st.date_input("Sipariş Tarihi", value=date.today())
            yetkili_val = st.text_input("Şantiye Yetkili", value=copy_src.get("yetkili") or "" if copy_src else "", placeholder="Ad Soyad")
            telefon_val = st.text_input("Telefon", value=copy_src.get("telefon") or "" if copy_src else "", placeholder="05XX...")
            fy_opts = [""] + tanimlar["FIRMA_YETKILI"]
            fy_val = st.selectbox("Firma Yetkili", fy_opts, index=_select_index(fy_opts, defaults["FIRMA_YETKILI"]))
            dr_opts = tanimlar["DURUM"] or ["Beklemede"]
            dr_val = st.selectbox("Sipariş Durumu", dr_opts, index=_select_index(dr_opts, defaults["DURUM"] or "Beklemede"))
            op_opts = tanimlar["OPERASYON"] or ["İŞLENDİ"]
            op_val = st.selectbox("Operasyon", op_opts, index=_select_index(op_opts, defaults["OPERASYON"] or "İŞLENDİ"))

        kaydet_btn = st.form_submit_button("✓ Siparişi Kaydet", type="primary")
        if kaydet_btn:
            musteri_final = musteri_yaz.strip() if musteri_sec == "[Yeni Yaz]" else musteri_sec.strip()
            santiye_final = santiye_yaz.strip() if santiye_sec == "[Yeni Yaz]" else santiye_sec.strip()

            kalem_listesi = list(st.session_state["mobil_kalemler"])
            if sel_urun.strip() and inp_miktar.strip():
                ekli_mi = any(
                    k["urun"] == sel_urun.strip() and k["miktar"] == format_miktar_text(inp_miktar.strip())
                    for k in kalem_listesi
                )
                if not ekli_mi:
                    kalem_listesi.append({
                        "urun": sel_urun.strip(),
                        "birim": sel_birim.strip(),
                        "miktar": format_miktar_text(inp_miktar.strip()),
                    })

            if not (firma_val and musteri_final and santiye_final and arac_val and fabrika_val and nakliye_val and veren_val):
                st.error("Lütfen (*) ile işaretli zorunlu alanları doldurun.")
            else:
                fin_op = op_val.strip() or "İŞLENDİ"
                fin_dr = format_durum_text(dr_val) or "Beklemede"
                if fin_op.upper() == "TAMAMLANDI":
                    fin_dr = "SEVK EDİLDİ"
                elif fin_op.upper() == "İPTAL EDİLDİ" or fin_dr == "İPTAL":
                    fin_op = "İPTAL EDİLDİ"
                    fin_dr = "İPTAL"

                conn = get_conn()
                try:
                    with conn.cursor() as cur:
                        ensure_tanim(cur, "MÜŞTERİ", musteri_final)
                        ensure_tanim(cur, "ŞANTİYE", santiye_final)
                        if sehir_val:
                            ensure_tanim(cur, "ŞEHİR", sehir_val)

                        cur.execute(
                            """
                            INSERT INTO siparisler (
                                tarih, firma, musteri, santiye, sehir, telefon, yetkili, arac, fabrika,
                                nakliye, notlar, sevk_tarihi, ted_sip_no, plaka, nakliye_fatura,
                                siparis_veren, firma_yetkili, siparis_gecen, durum, operasyon
                            ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'','','',%s,%s,%s,%s,%s)
                            RETURNING siparis_no
                            """,
                            (
                                tarih_val.strftime("%Y-%m-%d"),
                                firma_val.strip(),
                                musteri_final,
                                santiye_final,
                                sehir_val.strip(),
                                telefon_val.strip(),
                                yetkili_val.strip(),
                                arac_val.strip(),
                                fabrika_val.strip(),
                                nakliye_val.strip(),
                                not_val.strip(),
                                sevk_val.strftime("%Y-%m-%d"),
                                veren_val.strip(),
                                fy_val.strip(),
                                user["username"],
                                fin_dr,
                                fin_op,
                            ),
                        )
                        sip_no = cur.fetchone()["siparis_no"]

                        for k in kalem_listesi:
                            cur.execute(
                                "INSERT INTO siparis_kalemleri (siparis_no, urun, birim, miktar) VALUES (%s,%s,%s,%s)",
                                (sip_no, k["urun"], k["birim"], k["miktar"]),
                            )
                    conn.commit()
                finally:
                    conn.close()

                st.session_state["mobil_kalemler"] = []
                st.session_state.pop("copy_source_siparis", None)
                send_ntfy_notification(sip_no, firma_val.strip(), musteri_final, fin_op)
                st.success(f"Sipariş #{sip_no} kaydedildi!")
                st.session_state["nav_tab"] = "📦 Siparişler"
                st.rerun()


# ==========================================
# 7. SAYFA 3: CANLI DASHBOARD
# ==========================================
def render_dashboard_page(user):
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) AS c FROM siparisler")
            toplam = cur.fetchone()["c"] or 0
            cur.execute("SELECT COUNT(*) AS c FROM siparisler WHERE operasyon='ONAY BEKLİYOR'")
            bekleyen = cur.fetchone()["c"] or 0
            cur.execute("SELECT COUNT(*) AS c FROM siparisler WHERE operasyon='ONAYLANDI'")
            onayli = cur.fetchone()["c"] or 0
            cur.execute("SELECT COUNT(*) AS c FROM siparisler WHERE operasyon='TAMAMLANDI'")
            tamam = cur.fetchone()["c"] or 0

            cur.execute("SELECT COALESCE(operasyon, 'BELİRSİZ') AS op, COUNT(*) AS cnt FROM siparisler GROUP BY operasyon ORDER BY cnt DESC")
            op_rows = cur.fetchall()

            cur.execute("SELECT fabrika, COUNT(*) AS cnt FROM siparisler WHERE COALESCE(fabrika, '') != '' GROUP BY fabrika ORDER BY cnt DESC LIMIT 6")
            fab_rows = cur.fetchall()

            cur.execute("SELECT firma, COUNT(*) AS cnt FROM siparisler WHERE COALESCE(firma, '') != '' GROUP BY firma ORDER BY cnt DESC LIMIT 6")
            firma_rows = cur.fetchall()

            cur.execute("SELECT siparis_veren, COUNT(*) AS cnt FROM siparisler WHERE COALESCE(siparis_veren, '') != '' GROUP BY siparis_veren ORDER BY cnt DESC LIMIT 6")
            veren_rows = cur.fetchall()
    finally:
        conn.close()

    st.markdown(
        f"""
        <div class="sy-kpi-grid">
            <div class="sy-kpi"><span class="sy-kpi-val" style="color:#0284c7;">{toplam}</span><span class="sy-kpi-lbl">Toplam</span></div>
            <div class="sy-kpi"><span class="sy-kpi-val" style="color:#d97706;">{bekleyen}</span><span class="sy-kpi-lbl">Onay Bek.</span></div>
            <div class="sy-kpi"><span class="sy-kpi-val" style="color:#0d9488;">{onayli}</span><span class="sy-kpi-lbl">Onaylı</span></div>
            <div class="sy-kpi"><span class="sy-kpi-val" style="color:#059669;">{tamam}</span><span class="sy-kpi-lbl">Tamam</span></div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    def _render_progress_card(title, rows, label_key, color_hex):
        max_v = max([r["cnt"] for r in rows], default=1)
        html = f"<div class='sy-card'><div class='sy-card-title'>{title}</div>"
        if not rows:
            html += "<div style='font-size:11.5px; color:#64748b;'>Kayıt bulunamadı.</div>"
        for r in rows:
            pct = int((r["cnt"] / max_v) * 100) if max_v else 0
            html += (
                f"<div class='sy-bar-wrap'>"
                f"<div class='sy-bar-head'><span>{r[label_key]}</span><span>{r['cnt']} adet</span></div>"
                f"<div class='sy-bar-bg'><div class='sy-bar-fill' style='width:{pct}%; background:{color_hex};'></div></div>"
                f"</div>"
            )
        html += "</div>"
        st.markdown(html, unsafe_allow_html=True)

    _render_progress_card("📌 Operasyon Aşama Dağılımı", op_rows, "op", "#0284c7")
    _render_progress_card("🏭 Fabrika Sipariş Yoğunluğu (Top 6)", fab_rows, "fabrika", "#8b5cf6")
    _render_progress_card("🏢 Firma Bazlı Sipariş Yoğunluğu (Top 6)", firma_rows, "firma", "#0d9488")
    _render_progress_card("👤 Sipariş Veren Personel Yoğunluğu (Top 6)", veren_rows, "siparis_veren", "#f59e0b")


# ==========================================
# 8. SAYFA 4: DİĞER MODÜLLER HUB + ALT SAYFALAR
# ==========================================
def render_diger_hub(user):
    is_admin = (user.get("role") == "YÖNETİCİ")
    alt_sayfa = st.session_state.get("diger_subpage", "menu")

    if alt_sayfa != "menu":
        if st.button("← Diğer Menüye Dön", key="back_diger_hub"):
            st.session_state["diger_subpage"] = "menu"
            st.rerun()

    if alt_sayfa == "raporlar":
        render_raporlar_page(user)
    elif alt_sayfa == "nakliye":
        render_nakliye_page(user)
    elif alt_sayfa == "urunler":
        render_urunler_page(user)
    elif alt_sayfa == "tanimlar":
        render_tanimlar_page(user)
    elif alt_sayfa == "profil":
        render_profil_page(user)
    else:
        st.markdown(
            f"""
            <div class="sy-card">
                <div class="sy-card-title">👤 {user['username']}</div>
                <div style="font-size:11.5px; color:#475569; font-weight:700;">Yetki Rolü: {user['role']}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("📈 Detaylı Raporlar & CSV İndir", key="go_rapor"):
            st.session_state["diger_subpage"] = "raporlar"
            st.rerun()
        if st.button("🚛 Nakliye Fiyat Tarifeleri", key="go_nakliye"):
            st.session_state["diger_subpage"] = "nakliye"
            st.rerun()
        if st.button("🧱 Ürünler & Palet Kataloğu", key="go_urunler"):
            st.session_state["diger_subpage"] = "urunler"
            st.rerun()
        if is_admin:
            if st.button("🗂 Tanımlamalar Yönetimi", key="go_tanimlar"):
                st.session_state["diger_subpage"] = "tanimlar"
                st.rerun()
        if st.button("🔐 Şifre & Hesap Ayarları", key="go_profil"):
            st.session_state["diger_subpage"] = "profil"
            st.rerun()
        st.divider()
        if st.button("⏻ Güvenli Çıkış Yap", key="btn_logout_hub"):
            st.session_state.pop("mobil_user", None)
            st.session_state.pop("nav_tab", None)
            st.session_state.pop("diger_subpage", None)
            st.rerun()


def render_raporlar_page(user):
    bugun = date.today()
    dt_bas = st.date_input("Başlangıç Tarihi", value=bugun.replace(day=1), key="rap_bas")
    dt_bit = st.date_input("Bitiş Tarihi", value=bugun, key="rap_bit")

    conn = get_conn()
    try:
        with conn.cursor() as cur:
            firmalar = ["Tümü"] + get_tanimlar(cur, "FİRMA")
            fabrikalar = ["Tümü"] + get_tanimlar(cur, "FABRİKA")
            sel_firma = st.selectbox("Firma", firmalar, key="rap_firma")
            sel_fab = st.selectbox("Fabrika", fabrikalar, key="rap_fab")

            where = "WHERE s.tarih BETWEEN %s AND %s"
            params = [dt_bas.strftime("%Y-%m-%d"), dt_bit.strftime("%Y-%m-%d")]
            if sel_firma != "Tümü":
                where += " AND s.firma = %s"
                params.append(sel_firma)
            if sel_fab != "Tümü":
                where += " AND s.fabrika = %s"
                params.append(sel_fab)

            cur.execute(f"SELECT COUNT(*) AS c FROM siparisler s {where}", params)
            toplam_sip = cur.fetchone()["c"] or 0

            cur.execute(
                f"SELECT COUNT(*) AS c FROM siparisler s {where} AND UPPER(COALESCE(s.operasyon,'')) = 'TAMAMLANDI'",
                params,
            )
            sevk_sip = cur.fetchone()["c"] or 0

            cur.execute(
                f"""
                SELECT COALESCE(k.birim, 'BELİRSİZ') AS birim,
                       SUM(
                           CASE
                               WHEN REPLACE(TRIM(COALESCE(k.miktar, '')), ',', '.') ~ '^-?[0-9]+(\.[0-9]+)?$'
                               THEN CAST(REPLACE(TRIM(k.miktar), ',', '.') AS NUMERIC)
                               ELSE 0
                           END
                       ) AS toplam_miktar
                FROM siparis_kalemleri k
                INNER JOIN siparisler s ON s.siparis_no = k.siparis_no
                {where}
                GROUP BY k.birim
                ORDER BY toplam_miktar DESC
                """,
                params,
            )
            birim_ozet = cur.fetchall()

            cur.execute(
                f"""
                SELECT k.urun, k.birim,
                       COUNT(DISTINCT s.siparis_no) AS sip_sayisi,
                       SUM(
                           CASE
                               WHEN REPLACE(TRIM(COALESCE(k.miktar, '')), ',', '.') ~ '^-?[0-9]+(\.[0-9]+)?$'
                               THEN CAST(REPLACE(TRIM(k.miktar), ',', '.') AS NUMERIC)
                               ELSE 0
                           END
                       ) AS miktar_top
                FROM siparis_kalemleri k
                INNER JOIN siparisler s ON s.siparis_no = k.siparis_no
                {where}
                GROUP BY k.urun, k.birim
                ORDER BY miktar_top DESC
                LIMIT 25
                """,
                params,
            )
            urun_rapor = cur.fetchall()

            cur.execute(
                f"""
                SELECT s.musteri, COUNT(*) AS sip_sayisi
                FROM siparisler s
                {where} AND COALESCE(s.musteri, '') != ''
                GROUP BY s.musteri
                ORDER BY sip_sayisi DESC
                LIMIT 15
                """,
                params,
            )
            musteri_rapor = cur.fetchall()

            cur.execute(f"SELECT * FROM siparisler s {where} ORDER BY s.siparis_no DESC", params)
            export_rows = [dict(r) for r in cur.fetchall()]
    finally:
        conn.close()

    ton_toplam = sum(float(b["toplam_miktar"] or 0) for b in birim_ozet if str(b["birim"]).upper() == "TON")
    st.markdown(
        f"""
        <div class="sy-kpi-grid" style="grid-template-columns: repeat(3, minmax(0, 1fr));">
            <div class="sy-kpi"><span class="sy-kpi-val" style="color:#0284c7;">{toplam_sip}</span><span class="sy-kpi-lbl">Dönem Sipariş</span></div>
            <div class="sy-kpi"><span class="sy-kpi-val" style="color:#059669;">{sevk_sip}</span><span class="sy-kpi-lbl">Tamamlanan</span></div>
            <div class="sy-kpi"><span class="sy-kpi-val" style="color:#8b5cf6;">{format_miktar_text(ton_toplam)}</span><span class="sy-kpi-lbl">Toplam Tonaj</span></div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if birim_ozet:
        html_b = "<div class='sy-card'><div class='sy-card-title'>⚖️ Birim Bazlı Sevkiyat Hacmi</div>"
        for b in birim_ozet:
            html_b += (
                f"<div class='sy-item-row'><span>{b['birim']}</span>"
                f"<strong>{format_miktar_text(b['toplam_miktar'])} {b['birim']}</strong></div>"
            )
        html_b += "</div>"
        st.markdown(html_b, unsafe_allow_html=True)

    tab_u, tab_m = st.tabs(["🧱 Ürün Bazlı", "🏗 Müşteri Bazlı"])
    with tab_u:
        if not urun_rapor:
            st.info("Bu tarih aralığında ürün hareketi bulunamadı.")
        else:
            for u in urun_rapor:
                st.markdown(
                    f"<div class='sy-item-row'><span>{u['urun']} <small style='color:#64748b;'>({u['sip_sayisi']} sip.)</small></span>"
                    f"<strong>{format_miktar_text(u['miktar_top'])} {u['birim']}</strong></div>",
                    unsafe_allow_html=True,
                )
    with tab_m:
        if not musteri_rapor:
            st.info("Bu tarih aralığında müşteri kaydı bulunamadı.")
        else:
            for m in musteri_rapor:
                st.markdown(
                    f"<div class='sy-item-row'><span>{m['musteri']}</span>"
                    f"<strong>{m['sip_sayisi']} sipariş</strong></div>",
                    unsafe_allow_html=True,
                )

    if export_rows:
        df_exp = pd.DataFrame(export_rows)
        csv_data = df_exp.to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            "📥 Dönem Raporunu İndir (CSV)",
            data=csv_data,
            file_name=f"SayarYapi_Rapor_{dt_bas}_{dt_bit}.csv",
            mime="text/csv",
        )


def render_nakliye_page(user):
    is_ro = (user.get("role") == "OKUMA")
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            fabrikalar = get_tanimlar(cur, "FABRİKA")
            santiyeler = get_tanimlar(cur, "ŞANTİYE")

            q_nak = st.text_input("Ara", placeholder="🔍 Fabrika veya teslimat ara...", key="nak_ara", label_visibility="collapsed")
            fab_filtre = st.selectbox("Fabrika Filtresi", ["Tümü"] + fabrikalar, key="nak_fab_f")

            sql = "SELECT id, fabrika, teslimat, ton, tir, kirkayak, on_teker FROM nakliye_fiyat WHERE 1=1"
            params = []
            if fab_filtre != "Tümü":
                sql += " AND fabrika = %s"
                params.append(fab_filtre)
            if q_nak.strip():
                sql += " AND (fabrika ILIKE %s OR teslimat ILIKE %s)"
                like = f"%{q_nak.strip()}%"
                params.extend([like, like])
            sql += " ORDER BY fabrika ASC, teslimat ASC LIMIT 100"
            cur.execute(sql, params)
            fiyatlar = [dict(r) for r in cur.fetchall()]
    finally:
        conn.close()

    if not is_ro:
        with st.expander("➕ Yeni Nakliye Fiyatı Ekle / Güncelle", expanded=False):
            with st.form("nakliye_ekle_form"):
                f_fab = st.selectbox("Fabrika *", [""] + fabrikalar)
                f_tes_sec = st.selectbox("Teslimat / Şantiye (Listeden)", ["[Yeni Yaz]"] + santiyeler)
                f_tes_yaz = st.text_input("Teslimat Adı (Listede yoksa yazın)", placeholder="Şantiye / Bölge adı")
                f_ton = st.text_input("TON Fiyatı", placeholder="0,00")
                f_tir = st.text_input("TIR Fiyatı", placeholder="0,00")
                f_kirk = st.text_input("KIRKAYAK Fiyatı", placeholder="0,00")
                f_10t = st.text_input("10TEKER Fiyatı", placeholder="0,00")

                if st.form_submit_button("💾 Tarifeyi Kaydet", type="primary"):
                    tes_final = f_tes_yaz.strip() if f_tes_sec == "[Yeni Yaz]" else f_tes_sec.strip()
                    if not f_fab or not tes_final:
                        st.error("Fabrika ve Teslimat alanları zorunludur.")
                    else:
                        conn = get_conn()
                        try:
                            with conn.cursor() as cur:
                                cur.execute(
                                    """
                                    INSERT INTO nakliye_fiyat (fabrika, teslimat, ton, tir, kirkayak, on_teker)
                                    VALUES (%s, %s, %s, %s, %s, %s)
                                    ON CONFLICT (fabrika, teslimat)
                                    DO UPDATE SET ton=EXCLUDED.ton, tir=EXCLUDED.tir, kirkayak=EXCLUDED.kirkayak, on_teker=EXCLUDED.on_teker
                                    """,
                                    (
                                        f_fab.strip(),
                                        tes_final,
                                        parse_tutar(f_ton),
                                        parse_tutar(f_tir),
                                        parse_tutar(f_kirk),
                                        parse_tutar(f_10t),
                                    ),
                                )
                            conn.commit()
                        finally:
                            conn.close()
                        st.success("Nakliye fiyat tarifesi kaydedildi.")
                        st.rerun()

    st.caption(f"Listelenen tarife: {len(fiyatlar)}")
    if not fiyatlar:
        st.info("Kayıtlı nakliye fiyat tarifesi bulunamadı.")
        return

    for f in fiyatlar:
        st.markdown(
            f"""
            <div class="sy-card">
                <div class="sy-card-title">🚛 {f['fabrika']} → {f['teslimat']}</div>
                <div class="sy-meta-grid" style="margin-bottom:0;">
                    <div><span>TON</span><strong>{format_tutar(f['ton'])}</strong></div>
                    <div><span>TIR</span><strong>{format_tutar(f['tir'])}</strong></div>
                    <div><span>KIRKAYAK</span><strong>{format_tutar(f['kirkayak'])}</strong></div>
                    <div><span>10TEKER</span><strong>{format_tutar(f['on_teker'])}</strong></div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_urunler_page(user):
    is_admin = (user.get("role") == "YÖNETİCİ")
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            firmalar = ["Tümü"] + get_tanimlar(cur, "FİRMA")
            q_urun = st.text_input("Ara", placeholder="🔍 Ürün adı veya firma ara...", key="urn_ara", label_visibility="collapsed")
            f_firma = st.selectbox("Firma Filtresi", firmalar, key="urn_firma")
            sadece_aktif = st.checkbox("Sadece Aktifler", value=True, key="urn_aktif")

            sql = """
                SELECT id, deger, COALESCE(firma, '') AS firma,
                       COALESCE(palet, 'YOK') AS palet,
                       COALESCE(palet_fiyati, '') AS palet_fiyati,
                       COALESCE(birim_agirlik, '') AS birim_agirlik,
                       COALESCE(palet_adet, '') AS palet_adet,
                       COALESCE(aktif, 1) AS aktif
                FROM tanimlar WHERE kategori='ÜRÜN'
            """
            params = []
            if sadece_aktif:
                sql += " AND COALESCE(aktif, 1) = 1"
            if f_firma != "Tümü":
                sql += " AND firma = %s"
                params.append(f_firma)
            if q_urun.strip():
                sql += " AND (deger ILIKE %s OR firma ILIKE %s)"
                like = f"%{q_urun.strip()}%"
                params.extend([like, like])
            sql += " ORDER BY deger ASC LIMIT 120"
            cur.execute(sql, params)
            urunler = [dict(r) for r in cur.fetchall()]
    finally:
        conn.close()

    if is_admin:
        with st.expander("➕ Yeni Ürün Tanımla", expanded=False):
            with st.form("yeni_urun_form"):
                u_ad = st.text_input("Ürün Adı *")
                u_firma = st.selectbox("Bağlı Firma", firmalar)
                u_palet = st.selectbox("Palet Durumu", ["YOK", "VAR"])
                u_pfiyat = st.text_input("Palet Fiyatı", placeholder="Örn: 350")
                u_agirlik = st.text_input("Birim Ağırlık", placeholder="Örn: 25 kg")
                u_padet = st.text_input("Palet Adet", placeholder="Örn: 64")
                u_aktif = st.checkbox("Ürün Aktif", value=True)

                if st.form_submit_button("💾 Ürünü Kaydet", type="primary"):
                    if not u_ad.strip():
                        st.error("Ürün adı zorunludur.")
                    else:
                        conn = get_conn()
                        try:
                            with conn.cursor() as cur:
                                cur.execute(
                                    """
                                    INSERT INTO tanimlar (kategori, deger, is_default, firma, palet, palet_fiyati, birim_agirlik, palet_adet, aktif)
                                    VALUES ('ÜRÜN', %s, 0, %s, %s, %s, %s, %s, %s)
                                    ON CONFLICT (kategori, deger) DO UPDATE SET
                                        firma=EXCLUDED.firma, palet=EXCLUDED.palet, palet_fiyati=EXCLUDED.palet_fiyati,
                                        birim_agirlik=EXCLUDED.birim_agirlik, palet_adet=EXCLUDED.palet_adet, aktif=EXCLUDED.aktif
                                    """,
                                    (
                                        u_ad.strip(),
                                        "" if u_firma == "Tümü" else u_firma,
                                        u_palet,
                                        u_pfiyat.strip() if u_palet == "VAR" else "",
                                        u_agirlik.strip(),
                                        u_padet.strip(),
                                        1 if u_aktif else 0,
                                    ),
                                )
                            conn.commit()
                        finally:
                            conn.close()
                        st.success("Ürün kaydedildi.")
                        st.rerun()

    st.caption(f"Listelenen ürün: {len(urunler)}")
    if not urunler:
        st.info("Kriterlere uygun ürün bulunamadı.")
        return

    for u in urunler:
        aktif_mi = (u["aktif"] == 1)
        durum_badge = "<span class='sy-badge' style='background:#059669;'>AKTİF</span>" if aktif_mi else "<span class='sy-badge' style='background:#dc2626;'>PASİF</span>"
        palet_bilgi = f"VAR ({u['palet_fiyati']} ₺)" if str(u["palet"]).upper() == "VAR" and u["palet_fiyati"] else str(u["palet"]).upper()
        st.markdown(
            f"""
            <div class="sy-card">
                <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:6px; margin-bottom:5px;">
                    <div class="sy-card-title" style="margin:0;">🧱 {u['deger']}</div>
                    {durum_badge}
                </div>
                <div class="sy-meta-grid" style="margin-bottom:0;">
                    <div><span>Firma</span><strong>{u['firma'] or '-'}</strong></div>
                    <div><span>Palet / Fiyat</span><strong>{palet_bilgi}</strong></div>
                    <div><span>Birim Ağırlık</span><strong>{u['birim_agirlik'] or '-'}</strong></div>
                    <div><span>Palet Adet</span><strong>{u['palet_adet'] or '-'}</strong></div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_tanimlar_page(user):
    if user.get("role") != "YÖNETİCİ":
        st.warning("Bu sayfaya yalnızca YÖNETİCİ yetkisine sahip kullanıcılar erişebilir.")
        return

    kategoriler = [
        "FİRMA", "MÜŞTERİ", "ŞANTİYE", "ŞEHİR", "ARAÇ",
        "FABRİKA", "NAKLİYE", "SİPARİŞ VEREN", "FİRMA YETKİLİ",
        "SİPARİŞ GEÇEN", "SİPARİŞ DURUMU", "OPERASYON", "BİRİM"
    ]
    sec_kat = st.selectbox("Kategori Seçin", kategoriler, key="tan_kat")

    with st.form("tanim_ekle_form"):
        yeni_val = st.text_input(f"Yeni {sec_kat} Değeri")
        if st.form_submit_button("＋ Listeye Ekle", type="primary"):
            val = format_durum_text(yeni_val) if sec_kat == "SİPARİŞ DURUMU" else yeni_val.strip()
            if val:
                conn = get_conn()
                try:
                    with conn.cursor() as cur:
                        cur.execute(
                            "INSERT INTO tanimlar (kategori, deger, aktif) VALUES (%s, %s, 1) ON CONFLICT DO NOTHING",
                            (sec_kat, val),
                        )
                    conn.commit()
                finally:
                    conn.close()
                st.success(f"'{val}' eklendi.")
                st.rerun()

    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id, deger, COALESCE(firma, '') AS firma FROM tanimlar WHERE kategori=%s ORDER BY deger ASC", (sec_kat,))
            items = [dict(r) for r in cur.fetchall()]
    finally:
        conn.close()

    st.caption(f"{sec_kat} kategorisinde {len(items)} kayıt")
    for it in items:
        ek = f" ({it['firma']})" if it["firma"] else ""
        st.markdown(f"<div class='sy-item-row'><strong>{it['deger']}{ek}</strong></div>", unsafe_allow_html=True)
        if st.button(f"🗑 Sil: {it['deger'][:22]}", key=f"del_tan_{it['id']}"):
            conn = get_conn()
            try:
                with conn.cursor() as cur:
                    cur.execute("DELETE FROM tanimlar WHERE id=%s", (it["id"],))
                conn.commit()
            finally:
                conn.close()
            st.rerun()


def render_profil_page(user):
    st.markdown(
        f"""
        <div class="sy-card">
            <div class="sy-card-title">👤 Hesap Bilgileri</div>
            <div class="sy-meta-grid" style="margin-bottom:0;">
                <div><span>Kullanıcı Adı</span><strong>{user['username']}</strong></div>
                <div><span>Yetki Rolü</span><strong>{user['role']}</strong></div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.form("sifre_degistir_form"):
        eski_sifre = st.text_input("Mevcut Şifre", type="password")
        yeni_sifre = st.text_input("Yeni Şifre", type="password")
        yeni_tekrar = st.text_input("Yeni Şifre (Tekrar)", type="password")
        if st.form_submit_button("🔐 Şifreyi Güncelle", type="primary"):
            if not eski_sifre or not yeni_sifre or yeni_sifre != yeni_tekrar:
                st.error("Lütfen alanları kontrol edin; yeni şifreler eşleşmelidir.")
            else:
                conn = get_conn()
                try:
                    with conn.cursor() as cur:
                        cur.execute("SELECT sifre FROM kullanicilar WHERE id=%s", (user["id"],))
                        row = cur.fetchone()
                        if not row or not verify_password(row["sifre"], eski_sifre):
                            st.error("Mevcut şifreniz hatalı!")
                        else:
                            cur.execute(
                                "UPDATE kullanicilar SET sifre=%s WHERE id=%s",
                                (hash_password(yeni_sifre), user["id"]),
                            )
                            conn.commit()
                            st.success("Şifreniz başarıyla güncellendi.")
                finally:
                    conn.close()


# ==========================================
# 9. ANA UYGULAMA AKIŞI
# ==========================================
def main():
    inject_mobile_css()

    user = st.session_state.get("mobil_user")
    if not user:
        render_login()
        return

    selected_tab = render_mobile_navbar(user)

    if selected_tab == "📦 Siparişler":
        render_siparisler_page(user)
    elif selected_tab == "➕ Yeni":
        render_yeni_siparis_page(user)
    elif selected_tab == "📊 Özet":
        render_dashboard_page(user)
    elif selected_tab == "⋯ Diğer":
        render_diger_hub(user)
    else:
        render_siparisler_page(user)


if __name__ == "__main__":
    main()