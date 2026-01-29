import streamlit as st
import pandas as pd
import requests
import os
import time
import re
from bs4 import BeautifulSoup
from tqdm import tqdm

# 檢查 CSV 是否存在
if not os.path.exists(CSV_FILE):
    st.error(f"找不到檔案：{CSV_FILE}，請確認已將檔案上傳至 GitHub。")
    st.stop() # 停止執行後續程式碼，避免空白

# --- 設定參數 ---
CSV_FILE = 'your_articles.csv'  # CSV 檔案路徑
OUTPUT_FOLDER = 'downloaded_pdfs'
DOI_COLUMN = 'doi'              # CSV 中的 DOI 欄位名
BASE_URL = "https://sci-hub.se/" # 建議使用較穩定的網域

# --- 初始化環境 ---
if not os.path.exists(OUTPUT_FOLDER):
    os.makedirs(OUTPUT_FOLDER)

headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
}

def get_pdf_link(doi):
    """解析 Sci-Hub 頁面以獲取真實 PDF 下載連結"""
    search_url = BASE_URL + doi
    try:
        response = requests.get(search_url, headers=headers, timeout=20)
        if response.status_code == 200:
            soup = BeautifulSoup(response.text, 'html.parser')
            # 尋找特定的嵌入標籤或下載按鈕
            # Sci-Hub 通常將連結放在 iframe 的 src 或按鈕的 onclick 中
            pdf_element = soup.find('iframe', id='pdf') or soup.find('embed', id='pdf')
            
            if pdf_element:
                pdf_url = pdf_element.get('src')
                # 處理相對路徑 //sci-hub.se/... 或 /downloads/...
                if pdf_url.startswith('//'):
                    pdf_url = 'https:' + pdf_url
                elif pdf_url.startswith('/'):
                    pdf_url = BASE_URL.rstrip('/') + pdf_url
                return pdf_url
        return None
    except Exception as e:
        print(f"\n[錯誤] 無法解析 DOI {doi}: {e}")
        return None

def download_file(url, filename):
    """執行檔案下載並儲存"""
    try:
        response = requests.get(url, headers=headers, stream=True, timeout=60)
        if response.status_code == 200:
            filepath = os.path.join(OUTPUT_FOLDER, filename)
            with open(filepath, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            return True
        return False
    except Exception as e:
        print(f"\n[錯誤] 下載檔案失敗 {url}: {e}")
        return False

# --- 主程式執行 ---
def main():
    # 讀取資料
    try:
        df = pd.read_csv(CSV_FILE)
    except FileNotFoundError:
        print(f"錯誤：找不到檔案 {CSV_FILE}")
        return

    print(f"開始處理任務，預計下載 {len(df)} 篇文獻...")

    # 使用 tqdm 顯示進度條
    for index, row in tqdm(df.iterrows(), total=len(df), desc="下載進度"):
        doi = str(row[DOI_COLUMN]).strip()
        
        # 建立乾淨的檔名（移除不合法字元）
        clean_filename = re.sub(r'[\\/*?:"<>|]', '_', doi) + ".pdf"
        
        # 1. 獲取真實連結
        real_pdf_url = get_pdf_link(doi)
        
        if real_pdf_url:
            # 2. 執行下載
            success = download_file(real_pdf_url, clean_filename)
            if not success:
                print(f"\n[失敗] 無法下載: {doi}")
        else:
            print(f"\n[跳過] 找不到對應的 PDF 資源: {doi}")
        
        # 3. 禮貌性停頓，避免被封鎖
        time.sleep(3)

    print("\n任務完成！請檢查目錄：", os.path.abspath(OUTPUT_FOLDER))

if __name__ == "__main__":

    main()
