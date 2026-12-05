import os
import asyncio
import requests

from bs4 import BeautifulSoup

import discord
from discord.ext import commands, tasks
from dotenv import load_dotenv


# 1. 환경변수(.env) 로드
load_dotenv()

DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")


# 2. 디스코드 봇 설정
intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(
    command_prefix="!",
    intents=intents
)


# 이미 처리한 논문 기록 파일
PROCESSED_FILE = "processed_papers.txt"


# arXiv 로보틱스(cs.RO) 최신 논문 URL
ARXIV_URL = "https://arxiv.org/list/cs.RO/recent"


# 이미 처리한 논문 목록 불러오기
def load_processed_papers():
    if not os.path.exists(PROCESSED_FILE):
        return set()

    with open(
        PROCESSED_FILE,
        "r",
        encoding="utf-8"
    ) as f:
        return set(
            line.strip()
            for line in f
            if line.strip()
        )


# 처리한 논문 ID 저장
def save_processed_paper(paper_id):
    with open(
        PROCESSED_FILE,
        "a",
        encoding="utf-8"
    ) as f:
        f.write(f"{paper_id}\n")


# arXiv 최신 로봇 논문 크롤링 함수
def crawl_latest_papers():
    processed_ids = load_processed_papers()

    headers = {
        "User-Agent": (
            "Mozilla/5.0 "
            "(Windows NT 10.0; Win64; x64)"
        )
    }

    new_papers = []

    try:
        res = requests.get(
            ARXIV_URL,
            headers=headers,
            timeout=10
        )

        if res.status_code == 200:
            soup = BeautifulSoup(
                res.text,
                "html.parser"
            )

            dt_list = soup.find_all("dt")
            dd_list = soup.find_all("dd")

            for dt, dd in zip(
                dt_list[:5],
                dd_list[:5]
            ):
                # 논문 링크 및 ID 추출
                link_tag = dt.find(
                    "a",
                    title="Abstract"
                )

                if not link_tag:
                    continue

                paper_id = link_tag.get_text(
                    strip=True
                )

                paper_url = (
                    f"https://arxiv.org"
                    f"{link_tag['href']}"
                )

                # 논문 제목 추출
                title_div = dd.find(
                    "div",
                    class_="list-title"
                )

                title = (
                    title_div
                    .get_text(strip=True)
                    .replace("Title:", "")
                    .strip()
                    if title_div
                    else "제목 없음"
                )

                if paper_id not in processed_ids:
                    new_papers.append({
                        "id": paper_id,
                        "title": title,
                        "url": paper_url
                    })

                    save_processed_paper(
                        paper_id
                    )

                    processed_ids.add(
                        paper_id
                    )

    except Exception as e:
        print(
            f"⚠️ arXiv 크롤링 중 오류: {e}"
        )

    return new_papers


# 봇 로그인 성공 이벤트
@bot.event
async def on_ready():
    print(
        f"✅ 로그인 성공: {bot.user.name}"
    )

    print(
        "로봇·기계 R&D 동향 봇(rnd_bot)이 가동되었습니다."
    )

    if not auto_crawl_task.is_running():
        auto_crawl_task.start()


# 수동 논문 수집 명령어
# !논문수집
@bot.command(name="논문수집")
async def manual_crawl(ctx):
    await ctx.send(
        "🤖 arXiv에서 최신 로보틱스(Robotics) "
        "연구 논문을 수집 중입니다..."
    )

    loop = asyncio.get_running_loop()

    papers = await loop.run_in_executor(
        None,
        crawl_latest_papers
    )

    if not papers:
        await ctx.send(
            "ℹ️ 새로 업데이트된 신규 논문이 없습니다."
        )
        return

    for paper in papers:
        embed = discord.Embed(
            title=(
                f"📄 [arXiv 로보틱스] "
                f"{paper['title']}"
            ),
            description=(
                f"🆔 **ID:** {paper['id']}\n"
                f"🔗 [논문 초록(Abstract) 바로가기]"
                f"({paper['url']})"
            ),
            url=paper["url"],
            color=discord.Color.purple()
        )

        embed.set_footer(
            text="로봇·기계 R&D 동향 수집 봇"
        )

        await ctx.send(
            embed=embed
        )

        await asyncio.sleep(1)


# 1시간 주기 자동 수집 백그라운드 루프
@tasks.loop(hours=1)
async def auto_crawl_task():
    for guild in bot.guilds:

        channel = (
            guild.text_channels[0]
            if guild.text_channels
            else None
        )

        if channel:
            loop = asyncio.get_running_loop()

            papers = await loop.run_in_executor(
                None,
                crawl_latest_papers
            )

            for paper in papers:
                try:
                    embed = discord.Embed(
                        title=(
                            f"📄 [arXiv 로보틱스] "
                            f"{paper['title']}"
                        ),
                        description=(
                            f"🆔 **ID:** {paper['id']}\n"
                            f"🔗 [논문 초록 바로가기]"
                            f"({paper['url']})"
                        ),
                        url=paper["url"],
                        color=discord.Color.purple()
                    )

                    embed.set_footer(
                        text="자동 R&D 논문 알림"
                    )

                    await channel.send(
                        embed=embed
                    )

                    await asyncio.sleep(1)

                except Exception as e:
                    print(
                        f"자동 전송 오류: {e}"
                    )


# 봇 실행
if __name__ == "__main__":
    bot.run(DISCORD_TOKEN)