import os
import json
import requests
from bs4 import BeautifulSoup
from flask import Flask, render_template, request
from datetime import datetime
import firebase_admin
from firebase_admin import credentials, firestore

# --- 1. Firebase 初始化 ---
if os.path.exists('serviceAccountKey.json'):
    # 本地環境
    cred = credentials.Certificate('serviceAccountKey.json')
else:
    # 雲端環境 (Vercel)：從環境變數讀取 JSON 字串
    firebase_config = os.getenv('FIREBASE_CONFIG')
    if firebase_config:
        cred_dict = json.loads(firebase_config)
        cred = credentials.Certificate(cred_dict)
    else:
        print("警報：找不到 Firebase 配置變數")

firebase_admin.initialize_app(cred)
db = firestore.client()

app = Flask(__name__)

# --- 2. 路由定義 ---

@app.route("/")
def index():
    link = "<h1>歡迎來到魏郁倫的網站20260326</h1>"
    link += "<a href=/spidermovie style='color:red'> (1) 執行爬蟲：爬取電影並存入資料庫</a><br>"
    link += "<a href=/searchMovie style='color:blue'> (2) 搜尋系統：從資料庫查詢電影</a><hr>"
    link += "<a href=/movie>即時爬取(不存庫)</a><br>"
    link += "<a href=/today>現在日期時間</a><br>"
    return link

# 功能 (1): 爬取即將上映電影並存入 Firestore
@app.route("/spidermovie")
def spidermovie():
    url = "http://www.atmovies.com.tw/movie/next/"
    data = requests.get(url)
    data.encoding = "utf-8"
    sp = BeautifulSoup(data.text, "html.parser")
    
    # 取得更新日期
    lastUpdate = sp.find(class_="smaller09").text.replace("更新時間：", "")

    result = sp.select(".filmListAllX li")
    total = 0
    
    for item in result:
        try:
            total += 1
            # 取得電影唯一 ID (例如: fien49164540)
            movie_id = item.find("a").get("href").replace("/movie/", "").replace("/", "")
            title = item.find(class_="filmtitle").text
            picture = "http://www.atmovies.com.tw" + item.find("img").get("src")
            hyperlink = "http://www.atmovies.com.tw" + item.find("a").get("href")
            # 擷取日期字串 
            showDate = item.find(class_="runtime").text[5:15]

            doc = {
                "title": title,
                "picture": picture,
                "hyperlink": hyperlink,
                "showDate": showDate,
                "lastUpdate": lastUpdate
            }
            # 寫入 Firestore，使用 movie_id 作為文件名稱避免重複
            db.collection("電影2B").document(movie_id).set(doc)
        except Exception as e:
            print(f"處理第 {total} 部時出錯: {e}")

    res = f"<h2>網站最新更新日期: {lastUpdate}</h2>"
    res += f"<h3>總共爬取了 {total} 部電影到資料庫</h3>"
    res += "<br><a href='/'>返回首頁</a>"
    return res

# 功能 (2): 從資料庫搜尋電影
@app.route("/searchMovie")
def searchMovie():
    keyword = request.args.get("keyword", "")
    
    R = "<h2>從資料庫搜尋電影</h2>"
    R += "<form action='/searchMovie' method='GET'>"
    R += f"請輸入片名關鍵字: <input type='text' name='keyword' value='{keyword}'> "
    R += "<input type='submit' value='開始查詢'>"
    R += "</form><hr>"

    if not keyword:
        R += "<p>請輸入關鍵字進行搜尋。</p>"
        return R

    # 搜尋資料庫
    collection_ref = db.collection("電影2B")
    docs = collection_ref.stream()

    found_count = 0
    results_html = ""
    
    for doc in docs:
        movie = doc.to_dict()
        title = movie.get("title", "")
        
        if keyword.lower() in title.lower():
            found_count += 1
            results_html += f"""
                <div style='border:1px solid #ccc; padding:10px; margin:10px 0;'>
                    <p><b>編號:</b> {doc.id}</p>
                    <p><b>片名:</b> {title}</p>
                    <p><b>上映日期:</b> {movie.get('showDate')}</p>
                    <p><a href='{movie.get('hyperlink')}' target='_blank'>電影介紹頁</a></p>
                    <img src='{movie.get('picture')}' width='150'>
                </div>
            """

    R += f"<h3>關鍵字「{keyword}」的查詢結果 (共 {found_count} 筆)：</h3>"
    R += results_html if found_count > 0 else "<p>查無符合的電影。</p>"
    R += "<br><a href='/'>返回首頁</a>"
    return R

# 其他原本的功能 (保留)
@app.route("/today")
def today():
    return f"<h1>現在時間: {datetime.now()}</h1><br><a href='/'>返回</a>"

if __name__ == "__main__":
    app.run(debug=True)