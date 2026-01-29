import streamlit as st
import pandas as pd
import requests
import os
import time
import re
import zipfile
from io import BytesIO
from bs4 import BeautifulSoup

# --- 1. 基本設定 ---
BASE_URL = "https://sci-hub.se/" 
OUTPUT_FOLDER = 'downloaded_pdfs'

headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
}

# --- 2. 功能函式 ---
def get_pdf_link(doi):
    search_url = BASE_URL + doi
    try:
        response = requests.get(search_url, headers=headers, timeout=20)
        if response.status_code == 200:
            soup = BeautifulSoup(response.text, 'html.parser')
            pdf_element = soup.find('iframe', id='pdf') or soup.find('embed', id='pdf')
            if pdf_element:
                pdf_url = pdf_element.get('src')
                if pdf_url.startswith('//'):
                    pdf_url = 'https:' + pdf_url
                elif pdf_url.startswith('/'):
                    pdf_url = BASE_URL.rstrip('/') + pdf_url
                return pdf_url
        return None
    except:
        return None

def download_file(url, filename):
    try:
        response = requests.get(url, headers=headers, stream=True, timeout=60)
        if response.status_code == 200:
            if not os.path.exists(OUTPUT_FOLDER):
                os.makedirs(OUTPUT_FOLDER)
            filepath = os.path.join(OUTPUT_FOLDER, filename)
            with open(filepath, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            return True
        return False
    except:
        return False

# --- 3. Streamlit 主畫面 ---
def main():
    st.set_page_config(page_title="論文自動下載器", page_icon="📚")
    st.title("📚 論文自動下載器 (互動版)")
    st.info("上傳 CSV 檔，程式將自動嘗試從 Sci-Hub 獲取 PDF。")

    # 檔案上傳組件
    uploaded_file = st.file_uploader("請選擇 CSV 檔案", type=["csv"])

    if uploaded_file is not None:
        df = pd.read_csv(uploaded_file)
        st.write("### 預覽上傳的資料")
        st.dataframe(df.head())

        # 欄位選擇
        columns = df.columns.tolist()
        doi_col = st.selectbox("請選擇包含 DOI 的欄位：", columns, index=0 if 'doi' not in columns else columns.index('doi'))

        if st.button("🚀 開始批次下載"):
            # 清理舊檔案
            if not os.path.exists(OUTPUT_FOLDER):
                os.makedirs(OUTPUT_FOLDER)
            
            progress_bar = st.progress(0)
            status_text = st.empty()
            results = []

            for index, row in df.iterrows():
                doi = str(row[doi_col]).strip()
                # 清理檔名中的非法字元
                clean_filename = re.sub(r'[\\/*?:"<>|]', '_', doi) + ".pdf"
                
                status_text.text(f"正在處理 ({index+1}/{len(df)}): {doi}")
                
                pdf_url = get_pdf_link(doi)
                if pdf_url:
                    if download_file(pdf_url, clean_filename):
                        results.append({"DOI": doi, "狀態": "✅ 成功"})
                    else:
                        results.append({"DOI": doi, "狀態": "❌ 下載失敗"})
                else:
                    results.append({"DOI": doi, "狀態": "🔍 找不到資源"})
                
                progress_bar.progress((index + 1) / len(df))
                time.sleep(2) # 避免過快被封鎖

            st.success("✅ 處理完成！")
            st.write("### 下載結果總結")
            st.table(pd.DataFrame(results))

            # --- 提供 ZIP 下載功能 ---
            if os.listdir(OUTPUT_FOLDER):
                zip_buffer = BytesIO()
                with zipfile.ZipFile(zip_buffer, "w") as zf:
                    for root, _, files in os.walk(OUTPUT_FOLDER):
                        for file in files:
                            zf.write(os.path.join(root, file), file)
                
                st.download_button(
                    label="📥 下載所有 PDF (ZIP)",
                    data=zip_buffer.getvalue(),
                    file_name="articles_download.zip",
                    mime="application/x-zip-compressed"
                )

if __name__ == "__main__":
    main()
