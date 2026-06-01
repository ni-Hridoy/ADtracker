import streamlit as st
import pandas as pd
import sqlite3
from datetime import datetime
import io
import requests
from bs4 import BeautifulSoup
import yt_dlp

# ডাটাবেজ ফাইল সেটআপ (সার্ভার ফ্রেন্ডলি)
DB_FILE = "tracker_database.db"

def init_db():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute('''CREATE TABLE IF NOT EXISTS companies (name TEXT PRIMARY KEY)''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS records (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        company TEXT,
                        date TEXT,
                        link TEXT,
                        platform TEXT,
                        caption TEXT,
                        FOREIGN KEY(company) REFERENCES companies(name))''')
    conn.commit()
    conn.close()

init_db()

def get_companies():
    conn = sqlite3.connect(DB_FILE)
    df = pd.read_sql_query("SELECT name FROM companies ORDER BY name ASC", conn)
    conn.close()
    return df['name'].tolist()

def get_records(company):
    conn = sqlite3.connect(DB_FILE)
    df = pd.read_sql_query("SELECT date AS 'আপলোডের তারিখ', link AS 'পোস্টের লিঙ্ক', platform AS 'প্ল্যাটফর্ম', caption AS 'পোস্টের ক্যাপশন' FROM records WHERE company = ? ORDER BY id DESC", conn)
    conn.close()
    return df

def fetch_youtube_data(url):
    ydl_opts = {'skip_download': True, 'quiet': True}
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        try:
            info = ydl.extract_info(url, download=False)
            title = info.get('title', 'No Title')
            description = info.get('description', '')
            caption = f"{title}\n\n{description}"[:300] + "..." if description else title
            
            upload_date_raw = info.get('upload_date', '')
            if upload_date_raw:
                upload_date = datetime.strptime(upload_date_raw, '%Y%m%d').strftime('%Y-%m-%d')
            else:
                upload_date = datetime.today().strftime('%Y-%m-%d')
            return upload_date, caption
        except Exception:
            return datetime.today().strftime('%Y-%m-%d'), "ক্যাপশন পাওয়া যায়নি (ম্যানুয়ালি চেক করুন)"

def fetch_facebook_data(url):
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"}
    try:
        res = requests.get(url, headers=headers, timeout=10)
        soup = BeautifulSoup(res.text, 'html.parser')
        og_desc = soup.find("meta", property="og:description")
        title_tag = soup.find("title")
        caption = og_desc["content"] if og_desc and og_desc.get("content") else (title_tag.text if title_tag else "ম্যানুয়ালি চেক করুন")
        return datetime.today().strftime('%Y-%m-%d'), caption
    except Exception:
        return datetime.today().strftime('%Y-%m-%d'), "ক্যাপশন পাওয়া যায়নি (ম্যানুয়ালি চেক করুন)"

st.set_page_config(page_title="অফিস বিজ্ঞাপন ট্র্যাকার", layout="wide")

st.markdown("""
    <style>
    .main { background-color: #fffaf5; }
    h1, h2, h3 { color: #ff6600 !important; font-family: 'Segoe UI', sans-serif; }
    .stButton>button { background-color: #ff6600 !important; color: white !important; border-radius: 8px; font-weight: bold; }
    .stButton>button:hover { background-color: #e65c00 !important; }
    </style>
""", unsafe_allow_value=True)

st.title("🍊 সেন্ট্রাল বিজ্ঞাপন লিঙ্ক ট্র্যাকার (অফিস সার্ভার সংস্করণ)")

companies = get_companies()

st.subheader("🏢 কোম্পানি ম্যানেজমেন্ট")
col1, col2 = st.columns([3, 1])
with col1:
    new_company = st.text_input("নতুন কোম্পানির নাম লিখুন:", placeholder="কোম্পানির নাম...")
with col2:
    st.write("##")
    if st.button("＋ কোম্পানি যোগ করুন", use_container_width=True):
        if new_company and new_company not in companies:
            conn = sqlite3.connect(DB_FILE)
            cursor = conn.cursor()
            try:
                cursor.execute("INSERT INTO companies (name) VALUES (?)", (new_company,))
                conn.commit()
                st.success(f"'{new_company}' সফলভাবে যুক্ত হয়েছে!")
                st.rerun()
            except sqlite3.IntegrityError:
                st.error("কোম্পানিটি ইতিমধ্যে আছে!")
            finally:
                conn.close()

st.divider()

left_col, right_col = st.columns([1, 1.8])

with left_col:
    st.subheader("📝 ডাটা এন্ট্রি ফর্ম")
    if not companies:
        st.warning("দয়া করে প্রথমে উপরে একটি কোম্পানি যোগ করুন।")
    else:
        selected_company = st.selectbox("কোম্পানি সিলেক্ট করুন:", companies)
        post_link = st.text_input("পোস্টের লিঙ্ক পেস্ট করুন (Facebook / YouTube):", placeholder="https://...")
        
        if st.button("🚀 ডাটা এন্ট্রি করুন (অটো-ক্যাপশন)", use_container_width=True):
            if post_link:
                with st.spinner("ডাটা প্রসেস হচ্ছে..."):
                    platform = "অন্যান্য"
                    if "youtube.com" in post_link or "youtu.be" in post_link:
                        platform = "YouTube"
                        date, caption = fetch_youtube_data(post_link)
                    elif "facebook.com" in post_link or "fb.com" in post_link or "fb.watch" in post_link:
                        platform = "Facebook"
                        date, caption = fetch_facebook_data(post_link)
                    else:
                        date = datetime.today().strftime('%Y-%m-%d')
                        caption = "ম্যানুয়ালি চেক করুন"
                    
                    conn = sqlite3.connect(DB_FILE)
                    cursor = conn.cursor()
                    cursor.execute("INSERT INTO records (company, date, link, platform, caption) VALUES (?, ?, ?, ?, ?)",
                                   (selected_company, date, post_link, platform, caption))
                    conn.commit()
                    conn.close()
                    st.success("✓ রেকর্ড সফলভাবে সার্ভারে জমা হয়েছে!")
                    st.rerun()
            else:
                st.error("দয়া করে লিঙ্কটি দিন।")

with right_col:
    st.subheader("📊 লাইভ রেকর্ড এবং এক্সেল ডাউনলোড")
    if companies:
        active_tab = st.radio("কোম্পানি রেকর্ড দেখুন:", companies, horizontal=True)
        df_display = get_records(active_tab)
        
        if df_display.empty:
            st.info("এই কোম্পানির আন্ডারে এখনো কোনো রেকর্ড নেই।")
        else:
            st.dataframe(df_display, use_container_width=True, hide_index=True)
            
            buffer = io.BytesIO()
            with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
                df_display.to_excel(writer, sheet_name=active_tab[:30], index=False)
            
            st.download_button(
                label=f"📥 শুধুমাত্র {active_tab}-এর এক্সেল ডাউনলোড করুন",
                data=buffer.getvalue(),
                file_name=f"{active_tab}_Records.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True
            )
            
            st.write("---")
            all_buffer = io.BytesIO()
            with pd.ExcelWriter(all_buffer, engine='openpyxl') as writer:
                for comp in companies:
                    comp_df = get_records(comp)
                    if not comp_df.empty:
                        comp_df.to_excel(writer, sheet_name=comp[:30], index=False)
            
            st.download_button(
                label="📥 সব কোম্পানির মাস্টার এক্সেল একসাথে ডাউনলোড করুন",
                data=all_buffer.getvalue(),
                file_name="All_Companies_Master_Records.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True
            )