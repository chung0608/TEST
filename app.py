"""
네이버 금융 당일 급등주(등락률) 상위 20 웹앱
- 데이터: finance.naver.com/sise/sise_rise.naver (코스피 sosok=0, 코스닥 sosok=1)
- 실행:  pip install flask requests beautifulsoup4
         python naver_top_gainers.py
- 접속:  http://localhost:5000   (?market=ALL|KOSPI|KOSDAQ)
"""
import re
import time
from datetime import datetime

import requests
from bs4 import BeautifulSoup
from flask import Flask, jsonify, render_template_string, request

app = Flask(__name__)

URL = "https://finance.naver.com/sise/sise_rise.naver"
HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                   "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"),
    "Referer": "https://finance.naver.com/",
}
MARKETS = {"KOSPI": 0, "KOSDAQ": 1}
TOP_N = 20
CACHE_SEC = 30
_cache = {}  # market -> (timestamp, data)


def _num(text):
    """'12,345' / '+29.97%' / '상승 1,200' -> float"""
    s = re.sub(r"[^\d.\-]", "", text.replace("하락", "-").replace("하한가", "-"))
    try:
        return float(s) if s not in ("", "-", ".") else 0.0
    except ValueError:
        return 0.0


def fetch_market(market):
    r = requests.get(URL, params={"sosok": MARKETS[market]}, headers=HEADERS, timeout=10)
    r.encoding = "euc-kr"
    soup = BeautifulSoup(r.text, "html.parser")
    table = soup.select_one("table.type_2")
    rows = []
    if table is None:
        return rows
    for tr in table.select("tr"):
        a = tr.select_one("a.tltle")  # 네이버 원본 클래스명(오타 아님)
        tds = tr.find_all("td")
        if not a or len(tds) < 6:
            continue
        m = re.search(r"code=(\d{6})", a.get("href", ""))
        rows.append({
            "market": market,
            "code": m.group(1) if m else "",
            "name": a.get_text(strip=True),
            "price": int(_num(tds[2].get_text())),
            "change": int(abs(_num(tds[3].get_text()))),
            "rate": _num(tds[4].get_text()),
            "volume": int(_num(tds[5].get_text())),
        })
    return rows


def get_top(market="ALL"):
    now = time.time()
    if market in _cache and now - _cache[market][0] < CACHE_SEC:
        return _cache[market][1]
    targets = list(MARKETS) if market == "ALL" else [market]
    data = []
    for mk in targets:
        data.extend(fetch_market(mk))
    data.sort(key=lambda x: x["rate"], reverse=True)
    data = data[:TOP_N]
    for i, d in enumerate(data, 1):
        d["rank"] = i
    result = {"updated": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
              "market": market, "items": data}
    _cache[market] = (now, result)
    return result


PAGE = """<!doctype html>
<html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>급등주 TOP 20</title>
<style>
 body{font-family:'Malgun Gothic',sans-serif;margin:0;background:#f4f5f7;color:#222}
 header{background:#03c75a;color:#fff;padding:14px 20px;display:flex;align-items:center;gap:16px;flex-wrap:wrap}
 h1{font-size:20px;margin:0}
 .tabs a{color:#fff;text-decoration:none;padding:6px 12px;border-radius:14px;margin-right:4px;font-size:14px}
 .tabs a.on{background:#fff;color:#03c75a;font-weight:bold}
 .meta{margin-left:auto;font-size:13px}
 main{max-width:1000px;margin:20px auto;padding:0 12px}
 table{width:100%;border-collapse:collapse;background:#fff;box-shadow:0 1px 3px rgba(0,0,0,.1)}
 th,td{padding:10px;border-bottom:1px solid #eee;font-size:14px;text-align:right}
 th{background:#fafafa;color:#555}
 td.l,th.l{text-align:left}
 .up{color:#e22;font-weight:bold}
 .tag{font-size:11px;padding:2px 6px;border-radius:4px;background:#eef;color:#336}
 a.nm{color:#222;text-decoration:none} a.nm:hover{text-decoration:underline}
 .err{color:#e22;padding:20px}
</style></head><body>
<header>
 <h1>📈 당일 급등주 TOP 20</h1>
 <div class="tabs">
  {% for m in ['ALL','KOSPI','KOSDAQ'] %}
   <a href="?market={{m}}" class="{{'on' if m==market}}">{{ '전체' if m=='ALL' else m }}</a>
  {% endfor %}
 </div>
 <div class="meta">갱신 <span id="upd">-</span> · 30초 자동새로고침</div>
</header>
<main>
<table>
 <thead><tr><th>순위</th><th class="l">시장</th><th class="l">종목명</th><th>현재가</th>
 <th>전일비</th><th>등락률</th><th>거래량</th></tr></thead>
 <tbody id="tb"><tr><td colspan="7" class="l">불러오는 중...</td></tr></tbody>
</table>
</main>
<script>
const market = "{{market}}";
const f = n => n.toLocaleString('ko-KR');
async function load(){
  try{
    const r = await fetch('/api/top?market=' + market);
    const d = await r.json();
    if(d.error) throw new Error(d.error);
    document.getElementById('upd').textContent = d.updated;
    document.getElementById('tb').innerHTML = d.items.length ? d.items.map(x => `
      <tr><td>${x.rank}</td>
      <td class="l"><span class="tag">${x.market}</span></td>
      <td class="l"><a class="nm" target="_blank"
          href="https://finance.naver.com/item/main.naver?code=${x.code}">${x.name}</a>
          <small style="color:#999">${x.code}</small></td>
      <td>${f(x.price)}</td>
      <td class="up">▲ ${f(x.change)}</td>
      <td class="up">+${x.rate.toFixed(2)}%</td>
      <td>${f(x.volume)}</td></tr>`).join('')
      : '<tr><td colspan="7" class="l">데이터 없음 (장 시작 전/휴장일 가능)</td></tr>';
  }catch(e){
    document.getElementById('tb').innerHTML = `<tr><td colspan="7" class="err">오류: ${e.message}</td></tr>`;
  }
}
load(); setInterval(load, 30000);
</script>
</body></html>"""


@app.route("/")
def index():
    market = request.args.get("market", "ALL").upper()
    if market not in ("ALL", *MARKETS):
        market = "ALL"
    return render_template_string(PAGE, market=market)


@app.route("/api/top")
def api_top():
    market = request.args.get("market", "ALL").upper()
    if market not in ("ALL", *MARKETS):
        market = "ALL"
    try:
        return jsonify(get_top(market))
    except Exception as e:
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
