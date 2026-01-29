import streamlit as st
import pandas as pd
import requests
import os
import time
import re
import zipfile
from io import BytesIO
from bs4 import BeautifulSoup

# --- 1. 設定區域 ---
BASE_URL = "https://www.sci-hub.mk/" 
OUTPUT_FOLDER = 'downloaded_pdfs'

headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
}

# --- 2. 核心功能函式 ---

def clean_filename(year, title):
    """
    依照要求建立檔名：年份 + 篇名
    1. 將篇名中的 : 替換為 _ (底線+空格)
    2. 移除作業系統不允許的字元 \ / * ? " < > |
    """
    # 處理年份與篇名的空白
    year = str(year).strip()
    title = str(title).strip()
    
    # 處理冒號：根據使用者要求將 ":" 變為 "_ "
    name = f"{year} {title}"
    name = name.replace(":", "_ ")
    
    # 處理其他非法字元，避免程式出錯
    name = re.sub(r'[\\/*?#\"<>|]', '', name)
    
    # 限制字數長度，避免檔名過長
    return name[:150] + ".pdf"

def get_pdf_link(doi):
    """從 sci-hub.mk 獲取 PDF 真實連結"""
    doi_clean = re.sub(r'https?://doi\.org/', '', doi).strip()
    search_url = BASE_URL + doi_clean
    
    try:
        response = requests.get(search_url, headers=headers, timeout=25)
        if response.status_code == 200:
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # 策略 A: onclick 跳轉
            buttons = soup.find_all('button', onclick=True)
            for btn in buttons:
                onclick_text = btn['onclick']
                if '.pdf' in onclick_text.lower():
                    match = re.search(r"'(//.*?)'", onclick_text)
                    if match:
                        pdf_url = match.group(1)
                        return "https:" + pdf_url if pdf_url.startswith('//') else pdf_url

            # 策略 B: iframe/embed
            pdf_element = soup.find('iframe', id='pdf') or soup.find('embed', id='pdf')
            if pdf_element:
                pdf_url = pdf_element.get('src')
                if pdf_url:
                    return 'https:' + pdf_url if pdf_url.startswith('//') else pdf_url
        return None
    except:
        return None

def download_file(url, filename):
    """執行下載"""
    try:
        if not os.path.exists(OUTPUT_FOLDER):
            os.makedirs(OUTPUT_FOLDER)
            
        response = requests.get(url, headers=headers, stream=True, timeout=60)
        if response.status_code == 200:
            filepath = os.path.join(OUTPUT_FOLDER, filename)
            with open(filepath, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            return True
        return False
    except:
        return False

# --- 3. Streamlit 介面 ---

def main():
    st.set_page_config(page_title="Sci-Hub 批次命名下載", page_icon="🦅")
    st.title("🦅 論文下載器 (自訂命名版)")

    uploaded_file = st.file_uploader("選擇包含 DOI、年份與篇名的 CSV 檔案", type=["csv"])

    if uploaded_file is not None:
        df = pd.read_csv(uploaded_file)
        st.write("### 檔案預覽", df.head(3))

        columns = df.columns.tolist()
        col_doi = st.selectbox("請指定 DOI 欄位：", columns, index=0)
        col_year = st.selectbox("請指定 年份 欄位：", columns, index=0)
        col_title = st.selectbox("請指定 篇名 欄位：", columns, index=0)

        if st.button("🚀 開始批次命名下載"):
            if not os.path.exists(OUTPUT_FOLDER):
                os.makedirs(OUTPUT_FOLDER)
            
            progress_bar = st.progress(0)
            status_text = st.empty()
            results = []

            for index, row in df.iterrows():
                doi = str(row[col_doi]).strip()
                year = row[col_year]
                title = row[col_title]
                
                # --- 使用新命名規則 ---
                target_filename = clean_filename(year, title)
                
                status_text.text(f"正在下載 ({index+1}/{len(df)}): {target_filename}")
                
                pdf_link = get_pdf_link(doi)
                if pdf_link:
                    if download_file(pdf_link, target_filename):
                        results.append({"檔名": target_filename, "狀態": "✅ 成功"})
                    else:
                        results.append({"檔名": target_filename, "狀態": "❌ 存取失敗"})
                else:
                    results.append({"檔名": target_filename, "狀態": "🔍 找不到資源"})
                
                progress_bar.progress((index + 1) / len(df))
                time.sleep(1.5)

            st.success("任務結束！")
            st.table(pd.DataFrame(results))

            # --- ZIP 打包 ---
            files_in_folder = [f for f in os.listdir(OUTPUT_FOLDER) if f.endswith('.pdf')]
            if files_in_folder:
                zip_buffer = BytesIO()
                with zipfile.ZipFile(zip_buffer, "w") as zf:
                    for f in files_in_folder:
                        zf.write(os.path.join(OUTPUT_FOLDER, f), f)
                
                st.download_button(
                    label="📥 下載所有 PDF (ZIP 打包)",
                    data=zip_buffer.getvalue(),
                    file_name="paper_downloads.zip",
                    mime="application/x-zip-compressed"
                )
                
                # 清除暫存檔
                for f in files_in_folder:
                    os.remove(os.path.join(OUTPUT_FOLDER, f))

if __name__ == "__main__":
    main()
