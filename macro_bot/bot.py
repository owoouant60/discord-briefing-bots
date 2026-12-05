import os
import asyncio

import discord
from discord.ext import commands, tasks
from dotenv import load_dotenv

import yfinance as yf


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


# 수집할 주요 매크로 지표 티커 목록
TICKERS = {
    "원/달러 환율": "KRW=X",
    "S&P 500": "^GSPC",
    "나스닥 (NASDAQ)": "^IXIC",
    "코스피 (KOSPI)": "^KS11",
    "나스닥 100 선물": "NQ=F"
}


# 금융 지표 데이터 수집 함수
def get_macro_data():
    summary_data = []

    for name, ticker_symbol in TICKERS.items():
        try:
            ticker = yf.Ticker(ticker_symbol)

            hist = ticker.history(
                period="2d"
            )

            if len(hist) >= 2:
                prev_close = hist["Close"].iloc[-2]
                curr_close = hist["Close"].iloc[-1]

                change = curr_close - prev_close
                pct_change = (
                    change / prev_close
                ) * 100

                sign = "+" if change > 0 else ""

                summary_data.append({
                    "name": name,
                    "price": f"{curr_close:,.2f}",
                    "change": (
                        f"{sign}{change:,.2f} "
                        f"({sign}{pct_change:.2f}%)"
                    )
                })

        except Exception as e:
            print(
                f"⚠️ {name} 지표 수집 실패: {e}"
            )

    return summary_data


# 봇 로그인 성공 이벤트
@bot.event
async def on_ready():
    print(
        f"✅ 로그인 성공: {bot.user.name}"
    )

    print(
        "자산 매크로 봇(macro_bot)이 가동되었습니다."
    )


# 수동 시장 브리핑 명령어
# !매크로
@bot.command(name="매크로")
async def macro_briefing(ctx):
    await ctx.send(
        "📊 글로벌 금융 시장 및 주요 매크로 "
        "지표를 수집 중입니다..."
    )

    loop = asyncio.get_running_loop()

    data = await loop.run_in_executor(
        None,
        get_macro_data
    )

    if not data:
        await ctx.send(
            "❌ 지표 데이터를 가져오지 못했습니다."
        )
        return

    embed = discord.Embed(
        title="📈 실시간 글로벌 자산 매크로 브리핑",
        description="주요 환율 및 주가 지수 현황입니다.",
        color=discord.Color.gold()
    )

    for item in data:
        embed.add_field(
            name=f"🔹 {item['name']}",
            value=(
                f"**현재가:** {item['price']}\n"
                f"**변동:** {item['change']}"
            ),
            inline=True
        )

    embed.set_footer(
        text="자산 매크로 정보 제공 봇 | yfinance"
    )

    await ctx.send(
        embed=embed
    )


# 봇 실행
if __name__ == "__main__":
    bot.run(DISCORD_TOKEN)