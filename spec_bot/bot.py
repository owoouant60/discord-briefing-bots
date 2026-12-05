import discord
from discord.ext import tasks, commands
import requests
from bs4 import BeautifulSoup
import re
import os
import datetime
import asyncio

from dotenv import load_dotenv

# --- 사용자 설정 변수 (.env 파일에서 읽음) ---
load_dotenv()
BOT_TOKEN = os.getenv("DISCORD_TOKEN")
CHANNEL_ID = int(os.getenv("CHANNEL_ID", "0"))

# 디스코드 봇 기본 설정
intents = discord.Intents.default()
bot = commands.Bot(command_prefix="!", intents=intents)

def crawl_daegu_notice(url):
    """(1) 개별 공지사항 상세 내용 크롤링 (이미지 및 빈 텍스트 예외 처리 통합)"""
    headers = {'User-Agent': 'Mozilla/5.0'}
    try:
        response = requests.get(url, headers=headers, timeout=10)
        if response.status_code != 200: return None
    except Exception:
        return None

    soup = BeautifulSoup(response.text, 'html.parser')
    
    # 제목 추출
    title_element = soup.find('th', class_='view_title')
    title = title_element.text.strip() if title_element else "제목 없음"
    
    # 작성일 추출
    info_element = soup.find('th', class_='view_title_right')
    date_text = info_element.text.strip().replace('\n', '').replace('\t', '') if info_element else "작성일 없음"
        
    # 첨부파일 추출
    file_element = soup.select_one('span.files1 a')
    file_name = file_element.text.strip() if file_element else "첨부파일 없음"

    # 본문 내용 및 이미지 추출
    content_element = soup.find('div', class_='contentArea')
    content = "본문 내용 없음"
    image_url = None
    
    if content_element:
        content = content_element.get_text(separator='\n', strip=True)
        
        img_tag = content_element.find('img')
        if img_tag and 'src' in img_tag.attrs:
            raw_src = img_tag['src']
            if raw_src.startswith('/'):
                image_url = f"https://daegu.ac.kr{raw_src}"
            else:
                image_url = raw_src

    # 텍스트가 아예 없거나 너무 짧은 경우 예외 처리
    summary = content[:500] + ("..." if len(content) > 500 else "")
    if not summary.strip():
        summary = "본문 텍스트가 없습니다. 첨부된 포스터 이미지나 본문 링크를 확인해 주세요."

    return {
        'title': title,
        'url': url,
        'date_info': date_text,
        'file_name': file_name,
        'content_summary': summary, 
        'image_url': image_url 
    }

def get_new_notices():
    """(2) 학사공지 목록에서 고정 공지를 제외하고 새 글의 URL만 수집"""
    list_url = 'https://daegu.ac.kr/article/DG159/list'
    headers = {'User-Agent': 'Mozilla/5.0'}
    try:
        response = requests.get(list_url, headers=headers, timeout=10)
    except Exception as e:
        print(f"목록 접속 오류: {e}")
        return []

    soup = BeautifulSoup(response.text, 'html.parser')
    last_num_file = 'last_notice_num.txt'
    
    if os.path.exists(last_num_file):
        with open(last_num_file, 'r') as f:
            last_read_num = int(f.read().strip())
    else:
        last_read_num = 0

    new_urls = []
    max_num_in_current_page = 0
    rows = soup.select('table.board_tbl_list tbody tr')
    
    for row in rows:
        first_td = row.find('td')
        if not first_td: continue
            
        num_text = first_td.text.strip()
        if not num_text.isdigit(): continue 
            
        current_num = int(num_text)
        if current_num > max_num_in_current_page:
            max_num_in_current_page = current_num
            
        if current_num <= last_read_num:
            break
            
        title_td = row.find('td', class_='list_left')
        if title_td:
            a_tag = title_td.find('a')
            if a_tag and 'onclick' in a_tag.attrs:
                match = re.search(r'goDetail\(\'?(\d+)\'?\)', a_tag['onclick'])
                if match:
                    new_urls.append(f"https://daegu.ac.kr/article/DG159/detail/{match.group(1)}")

    new_urls.reverse()
    if new_urls:
        with open(last_num_file, 'w') as f:
            f.write(str(max_num_in_current_page))
            
    return new_urls

# --- 디스코드 봇 이벤트 및 스케줄러 ---

# 한국 시간(KST) 기준 9시, 12시, 15시, 18시 작동 설정 (UTC 기준 0, 3, 6, 9시)
kst_times = [
    datetime.time(hour=0, minute=0, tzinfo=datetime.timezone.utc),
    datetime.time(hour=3, minute=0, tzinfo=datetime.timezone.utc),
    datetime.time(hour=6, minute=0, tzinfo=datetime.timezone.utc),
    datetime.time(hour=9, minute=0, tzinfo=datetime.timezone.utc)
]

@tasks.loop(time=kst_times)
async def scheduled_crawler():
    """(3) 정해진 시간에 실행되는 백그라운드 크롤링 태스크"""
    channel = bot.get_channel(CHANNEL_ID)
    if not channel:
        print("에러: 설정된 CHANNEL_ID를 찾을 수 없습니다.")
        return

    print(f"[{datetime.datetime.now()}] 스케줄러 작동: 새 공지사항 확인 중...")
    
    new_urls = await asyncio.to_thread(get_new_notices)
    
    if new_urls:
        print(f"✅ 새로운 공지사항 {len(new_urls)}건 발견!")
        for url in new_urls:
            notice_data = await asyncio.to_thread(crawl_daegu_notice, url)
            if notice_data:
                # Embed 카드 생성
                embed = discord.Embed(
                    title=f"📢 {notice_data['title']}",
                    description=notice_data['content_summary'],
                    url=notice_data['url'],
                    color=0x3498db
                )
                embed.add_field(name="작성 정보", value=notice_data['date_info'], inline=False)
                
                if notice_data['file_name'] != "첨부파일 없음":
                    embed.add_field(name="첨부파일", value=notice_data['file_name'], inline=False)
                
                # 이미지 링크가 있을 경우 Embed 썸네일/이미지로 추가
                if notice_data['image_url']:
                    embed.set_image(url=notice_data['image_url'])
                
                embed.set_footer(text="대구대학교 학사공지 자동 알림 봇")
                
                await channel.send(embed=embed)
                await asyncio.sleep(2) 
    else:
        print("새로 올라온 글이 없습니다.")

@bot.event
async def on_ready():
    """(4) 봇 로그인 시 초기 설정"""
    print(f'✅ 봇 로그인 성공: {bot.user.name} (온라인 상태)')
    await bot.change_presence(activity=discord.Game(name="학사공지 감시"))
    
    if not scheduled_crawler.is_running():
        scheduled_crawler.start()
        print("▶️ 자동 감시 스케줄러 시작 완료.")

if __name__ == "__main__":
    bot.run(BOT_TOKEN)