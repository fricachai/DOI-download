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
# 使用你指定的網域
BASE_URL = "https://www.sci-hub.mk/" 
OUTPUT_FOLDER = 'downloaded_pdfs'

headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
}

# --- 2. 核心功能函式 ---

def get_pdf_link(doi):
    """
    模擬在 sci-hub.mk 貼上 DOI 並獲取 PDF 的行為
    支援從按鈕 onclick、iframe 或直接連結中提取
    """
    # 清理 DOI：移除 URL 前綴，只保留 10.xxx 部分
    doi_clean = re.sub(r'https?://doi\.org/', '', doi).strip()
    search_url = BASE_URL + doi_clean
    
    try:
        response = requests.get(search_url, headers=headers, timeout=25)
        if response.status_code == 200:
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # 策略 A: 尋找按鈕上的 onclick 跳轉 (sci-hub.mk 常用)
            buttons = soup.find_all('button', onclick=True)
            for btn in buttons:
                onclick_text = btn['onclick']
                if '.pdf' in onclick_text.lower():
                    # 提取引號內的 URL
                    match = re.search(r"'(//.*?)'", onclick_text)
                    if match:
                        pdf_url = match.group(1)
                        return "https:" + pdf_url if pdf_url.startswith('//') else pdf_url

            # 策略 B: 尋找嵌入式 PDF 標籤
            pdf_element = soup.find('iframe', id='pdf') or soup.find('embed', id='pdf')
            if pdf_element:
                pdf_url = pdf_element.get('src')
                if pdf_url:
                    if pdf_url.startswith('//'):
                        return 'https:' + pdf_url
                    return pdf_url
            
            # 策略 C: 尋找所有包含 .pdf 的超連結
            links = soup.find_all('a', href=True)
            for link in links:
                href = link['href']
                if '.pdf' in href.lower():
                    if href.startswith('//'):
                        return "https:" + href
                    return href
        return None
    except Exception:
        return None

def download_file(url, filename):
    """執行檔案串流下載"""
    try:
        # 再次確認路徑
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
    except Exception:
        return False

# --- 3. Streamlit 介面與邏輯 ---

def main():
    st.set_page_config(page_title="Sci-Hub 論文批次下載", page_icon="🦅")
    st.title("🦅 Sci-Hub 論文自動下載器")
    st.markdown(f"當前解析站點：`{BASE_URL}`")

    # 上傳檔案
    uploaded_file = st.file_uploader("選擇包含 DOI 的 CSV 檔案", type=["csv"])

    if uploaded_file is not None:
        df = pd.read_csv(uploaded_file)
        st.write("### 檔案預覽", df.head(3))

        columns = df.columns.tolist()
        doi_col = st.selectbox("請指定 DOI 所在的欄位：", columns, 
                               index=0 if 'doi' not in [c.lower() for c in columns] else columns.index('doi'))

        if st.button("🚀 開始批次執行"):
            # 初始化環境與進度條
            if not os.path.exists(OUTPUT_FOLDER):
                os.makedirs(OUTPUT_FOLDER)
            
            progress_bar = st.progress(0)
            status_text = st.empty()
            results = []

            for index, row in df.iterrows():
                raw_doi = str(row[doi_col]).strip()
                # 建立合法的檔名
                safe_filename = re.sub(r'[\\/*?:"<>|]', '_', raw_doi.split('/')[-1]) + ".pdf"
                
                status_text.text(f"正在搜尋 ({index+1}/{len(df)}): {raw_doi}")
                
                pdf_link = get_pdf_link(raw_doi)
                
                if pdf_link:
                    if download_file(pdf_link, safe_filename):
                        results.append({"DOI": raw_doi, "狀態": "✅ 下載成功"})
                    else:
                        results.append({"DOI": raw_doi, "狀態": "❌ 檔案存取失敗"})
                else:
                    results.append({"DOI": raw_doi, "狀態": "🔍 找不到資源"})
                
                # 進度更新
                progress_bar.progress((index + 1) / len(df))
                time.sleep(1.5) # 適度停頓避免觸發封鎖

            st.success("任務處理完成！")
            st.table(pd.DataFrame(results))

            # --- 打包成 ZIP ---
            files_to_zip = [f for f in os.listdir(OUTPUT_FOLDER) if f.endswith('.pdf')]
            
            if files_to_zip:
                zip_buffer = BytesIO()
                with zipfile.ZipFile(zip_buffer, "w") as zf:
                    for f in files_to_zip:
                        file_path = os.path.join(OUTPUT_FOLDER, f)
                        zf.write(file_path, f)
                
                st.download_button(
                    label="📥 下載所有 PDF (ZIP 打包)",
                    data=zip_buffer.getvalue(),
                    file_name="sci_hub_downloads.zip",
                    mime="application/x-zip-compressed"
                )
                
                # 清理伺服器空間（選用）
                for f in files_to_zip:
                    os.remove(os.path.join(OUTPUT_FOLDER, f))
            else:
                st.warning("本次任務沒有成功下載任何 PDF。")

if __name__ == "__main__":
    main()
