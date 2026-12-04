%%writefile stock_app.py
import urllib.request
from bs4 import BeautifulSoup
import pandas as pd
import gradio as gr
import os
import tempfile

def 급등주_가져오기():
    url = "https://finance.naver.com/sise/sise_rise.naver"
    try:
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req) as response:
            html = response.read().decode('cp949', errors='ignore')
        
        soup = BeautifulSoup(html, 'html.parser')
        table = soup.select_one('table.type_2')
        
        if not table:
            raise ValueError("급등주 테이블을 찾을 수 없습니다.")
            
        rows = table.select('tr')
        stock_data = []
        
        for row in rows:
            cols = row.select('td')
            if len(cols) >= 12 and cols[0].text.strip().isdigit():
                rank = cols[0].text.strip()
                name = cols[1].text.strip()
                price = cols[2].text.strip().replace(',', '')
                change_dir = cols[3].text.strip()
                change_val = cols[4].text.strip().replace(',', '')
                change_rate = cols[5].text.strip().replace('%', '').strip()
                volume = cols[6].text.strip().replace(',', '')
                
                stock_data.append({
                    "순위": int(rank),
                    "종목명": name,
                    "현재가(원)": int(price),
                    "전일비": f"{change_dir} {change_val}",
                    "등락률(%)": float(change_rate),
                    "거래량": int(volume)
                })
        
        df = pd.DataFrame(stock_data)
        df_top20 = df.head(20).copy()
        
        저장경로 = os.path.join(tempfile.mkdtemp(), "급등주_상위20.xlsx")
        df_top20.to_excel(저장경로, index=False)
        
        return df_top20, 저장경로
        
    except Exception as e:
        raise gr.Error(f"데이터를 가져오는 중 오류가 발생했습니다: {str(e)}")

with gr.Blocks(title="국내 주식 급등주 TOP 20") as 앱:
    gr.Markdown("# 📈 국내 주식 급등주 실시간 TOP 20\n네이버 금융 정보를 실시간으로 파싱하여 상승률 상위 20개 종목을 보여줍니다.")
    조회버튼 = gr.Button("급등주 실시간 조회하기", variant="primary")
    결과표 = gr.Dataframe(label="상승률 상위 20개 종목")
    엑셀파일 = gr.File(label="엑셀 데이터 다운로드")
    조회버튼.click(급등주_가져오기, outputs=[결과표, 엑셀파일])

if __name__ == "__main__":
    앱.launch(
        server_name="0.0.0.0",
        server_port=int(os.environ.get("PORT", 7860))
    )
