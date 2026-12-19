# -*- coding: utf-8 -*-
"""
주식·ETF 테마 뉴스 알림 봇
- 내가 정한 테마(반도체, AI, 2차전지 …)의 한국·미국·세계 뉴스를 모아서
  휴대폰(ntfy 앱)으로 테마별 요약 알림을 보냅니다.
- 이미 보낸 기사는 seen.json 에 기록해서 다시 보내지 않습니다.
- 한국어가 아닌 기사(영어·중국어 등)는 제목을 한국어로 번역해서 보여줍니다.
- 알림은 한 번만 오고, 누르면 기사 목록 페이지가 열립니다 (기사마다 눌러서 원문으로 이동).

★ 테마를 바꾸고 싶으면 아래 '1) 내 관심 테마' 부분만 고치면 됩니다.
"""
import hashlib
import json
import os
import re
import sys
import time
import email.utils
from datetime import datetime, timezone, timedelta
from urllib.parse import quote
import xml.etree.ElementTree as ET

import requests

# ─────────────────────────────────────────────
# 1) 내 관심 테마
#    name : 알림에 보일 테마 이름
#    kr   : 한국 뉴스 검색어 (한글)
#    en   : 미국·세계 뉴스 검색어 (영어)
#    zh   : 홍콩·대만 뉴스 검색어 (중국어 번체)
#    ja   : 일본 뉴스 검색어 (일본어)   ※ 싱가포르는 영어(en) 검색어를 씀
#    cn   : 중국 뉴스 검색어 (중국어 간체)
#    검색어는 여러 개 넣을 수 있고, 하나라도 들어간 기사를 찾습니다.
#    etfs : 이 테마와 연결된 내 ETF (알림 맨 위에 표시)
#    rel  : 관련성 검사 단어 — 기사 제목에 이 단어나 검색어가 하나도 없으면 테마와 상관없는 기사로 보고 뺌
# ─────────────────────────────────────────────
THEMES = [
    {"name": "🇺🇸 미국 S&P500",
     "etfs": "TIGER 미국S&P500",
     "kr": ["S&P500", "뉴욕증시", "미국 증시", "연준 금리"],
     "en": ["S&P 500", "Wall Street stocks", "Federal Reserve rate", "US stock market"],
     "zh": ["美股", "標普500", "聯準會", "美聯儲", "華爾街"],
     "ja": ["米国株", "S&P500", "米連邦準備制度", "FRB 利下げ", "ウォール街", "ナスダック"],
     "cn": ["美股", "标普500", "美联储", "华尔街", "纳斯达克"],
     "rel": ["S&P", "뉴욕증시", "미국 증시", "미 증시", "美증시", "美 증시", "나스닥", "다우", "연준", "월가", "stock", "stocks", "shares", "equities", "stock market", "Wall Street", "Fed", "Federal Reserve", "Nasdaq", "Dow", "Treasury yields", "bond yields", "rate cut", "rate hike", "inflation", "earnings", "美股", "標普", "道瓊", "道琼", "納斯達克", "聯準會", "美聯儲", "華爾街", "米国株", "米株", "ダウ", "FRB", "米連邦", "NY株"]},
    {"name": "🧬 나스닥 바이오",
     "etfs": "TIGER 미국나스닥바이오",
     "kr": ["나스닥 바이오", "미국 바이오주", "바이오 ETF", "FDA 승인"],
     "en": ["biotech stocks", "Nasdaq Biotechnology", "IBB ETF", "XBI", "FDA approval"],
     "zh": ["生技股", "生物科技股", "納斯達克生技", "FDA 批准"],
     "ja": ["バイオ株", "米バイオテック", "創薬ベンチャー", "FDA 承認"],
     "cn": ["生物科技股", "美国生物医药", "创新药", "FDA 批准"],
     "rel": ["바이오", "제약", "신약", "FDA", "임상", "biotech", "pharma", "pharmaceutical", "drugmaker", "drug approval", "new drug", "clinical", "gene therapy", "cell therapy", "vaccine", "XBI", "IBB", "生技", "生物科技", "醫藥", "医药", "新藥", "新药", "創新藥", "臨床", "临床", "バイオ", "創薬", "新薬", "製薬", "治験"]},
    {"name": "🔋 2차전지",
     "etfs": "TIGER 2차전지테마 · KODEX 2차전지산업 · TIGER 2차전지소재Fn",
     "kr": ["2차전지", "이차전지", "LG에너지솔루션", "에코프로비엠", "포스코퓨처엠", "양극재", "리튬 가격"],
     "en": ["EV battery", "lithium price", "battery makers", "CATL", "cathode materials"],
     "zh": ["電池股", "鋰電池", "寧德時代", "鋰價", "正極材料"],
     "ja": ["車載電池", "リチウムイオン電池", "電池メーカー", "リチウム価格", "正極材"],
     "cn": ["动力电池", "锂电池", "宁德时代", "碳酸锂 价格", "正极材料"],
     "rel": ["배터리", "2차전지", "이차전지", "양극재", "음극재", "리튬", "전해질", "분리막", "에코프로", "엘앤에프", "포스코퓨처엠", "LG에너지", "엔솔", "삼성SDI", "SK온", "전기차", "battery", "batteries", "lithium", "cathode", "anode", "EV", "CATL", "電池", "电池", "鋰", "锂", "正極", "正极", "負極", "负极", "寧德", "宁德", "比亞迪", "比亚迪", "電動車", "电动车", "リチウム", "電気自動車"]},
    {"name": "⚡ 전고체배터리·ESS",
     "etfs": "KODEX 전고체배터리ESS TOP2플러스",
     "kr": ["전고체 배터리", "전고체 전지", "ESS 배터리", "에너지저장장치", "삼성SDI 전고체"],
     "en": ["solid-state battery", "energy storage system", "ESS battery", "grid-scale storage"],
     "zh": ["固態電池", "全固態電池", "儲能", "儲能系統"],
     "ja": ["全固体電池", "蓄電池", "蓄電システム", "系統用蓄電池"],
     "cn": ["固态电池", "全固态电池", "储能", "储能系统"],
     "rel": ["전고체", "ESS", "에너지저장", "에너지 저장", "배터리", "LFP", "삼성SDI", "solid-state", "energy storage", "battery storage", "grid-scale", "battery", "batteries", "固態", "固态", "儲能", "储能", "電池", "电池", "全固体", "蓄電"]},
    {"name": "🏭 AI 전력",
     "etfs": "ACE 코리아AI전력TOP10",
     "kr": ["AI 전력", "전력기기", "변압기 수출", "HD현대일렉트릭", "효성중공업", "LS ELECTRIC", "두산에너빌리티"],
     "en": ["AI power demand", "data center power", "transformer shortage", "power grid investment"],
     "zh": ["AI 電力", "重電股", "變壓器", "資料中心 電力", "電網"],
     "ja": ["データセンター 電力", "AI 電力需要", "変圧器", "送電網", "重電株"],
     "cn": ["AI 电力", "变压器", "数据中心 电力", "电网 投资", "算力 电力"],
     "rel": ["전력망", "전력기기", "전력 수요", "전력난", "전력 인프라", "전력주", "전력 설비", "변압기", "송전", "전선", "원전", "SMR", "전력망", "배전", "초고압", "LS전선", "대한전선", "데이터센터", "현대일렉트릭", "효성중공업", "LS ELECTRIC", "LS일렉트릭", "두산에너빌리티", "산일전기", "가스터빈", "power grid", "power demand", "power supply", "power plant", "power prices", "grid", "transformer", "electricity", "data center", "data centers", "datacenter", "utility", "utilities", "nuclear", "電力", "电力", "變壓器", "变压器", "電網", "电网", "資料中心", "數據中心", "数据中心", "算力", "核電", "核电", "重電", "変圧器", "送電", "データセンター", "原発"]},
    {"name": "🤖 로봇",
     "etfs": "",
     "kr": ["로봇 관련주", "휴머노이드", "레인보우로보틱스", "두산로보틱스", "로봇 ETF", "협동로봇"],
     "en": ["humanoid robot", "robotics stocks", "Tesla Optimus", "BOTZ ETF", "Figure AI", "industrial robots"],
     "zh": ["人形機器人", "機器人概念股", "機器人股", "優必選"],
     "ja": ["ヒューマノイド", "ロボット株", "産業用ロボット", "ファナック", "安川電機"],
     "cn": ["人形机器人", "机器人概念股", "工业机器人", "优必选", "宇树科技"],
     "rel": ["로봇", "휴머노이드", "로보틱스", "자동화", "보스턴다이내믹스", "아틀라스", "옵티머스", "robot", "robotics", "humanoid", "Optimus", "automation", "Boston Dynamics", "Figure AI", "Unitree", "機器人", "机器人", "人形", "宇樹", "宇树", "優必選", "优必选", "ロボット", "ヒューマノイド", "ファナック", "安川"]},
]

# ─────────────────────────────────────────────
# 2) 어느 지역 뉴스를 볼지
#    필요 없는 지역은 줄 앞에 # 을 붙이면 꺼집니다.
# ─────────────────────────────────────────────
REGIONS = [   # 이 순서대로 국가 버튼이 보여요
    {"key": "kr", "label": "🇰🇷 한국", "words": "kr", "hl": "ko", "gl": "KR", "ceid": "KR:ko"},
    {"key": "us", "label": "🇺🇸 미국", "words": "en", "hl": "en-US", "gl": "US", "ceid": "US:en"},
    {"key": "cn", "label": "🇨🇳 중국", "words": "cn", "hl": "zh-CN", "gl": "CN", "ceid": "CN:zh-Hans"},
    {"key": "tw", "label": "🇹🇼 대만", "words": "zh", "hl": "zh-TW", "gl": "TW", "ceid": "TW:zh-Hant"},
    {"key": "hk", "label": "🇭🇰 홍콩", "words": "zh", "hl": "zh-HK", "gl": "HK", "ceid": "HK:zh-Hant"},
    {"key": "jp", "label": "🇯🇵 일본", "words": "ja", "hl": "ja", "gl": "JP", "ceid": "JP:ja"},
    {"key": "sg", "label": "🇸🇬 싱가포르", "words": "en", "hl": "en-SG", "gl": "SG", "ceid": "SG:en"},
    {"key": "world", "label": "🌍 세계", "words": "en", "hl": "en-GB", "gl": "GB", "ceid": "GB:en"},
]

# ─────────────────────────────────────────────
# 3) 기타 설정
# ─────────────────────────────────────────────
MAX_PER_REGION = 6        # 한 번 실행할 때 테마·지역별로 최대 몇 개의 소식을 모을지 (화제성 높은 순)
SHOW_PER_THEME = 8        # 목록 페이지에서 테마마다 처음에 보여줄 기사 수 (나머지는 '더보기')
MAX_AGE_HOURS = 24        # 이보다 오래된 기사는 무시
TRANSLATE_EN = True       # 영어 제목을 한국어로 번역 (False 로 바꾸면 원문 그대로)
KEEP_DAYS = 7             # 보낸 기사 기록을 며칠 동안 보관할지
PAGE_DAYS = 3             # 뉴스 목록 페이지에 며칠치 기사를 보여줄지
THEME_KEEP = 80           # 테마마다 페이지에 남길 최대 기사 수 (최근 24시간 기사는 모두 남김)
# 제목이 이만큼 비슷하면 같은 소식으로 묶음 (0~1, 낮을수록 더 많이 묶음)
SIMILAR = 0.3

# 이런 단어가 제목에 있으면 제외 (광고성·무관한 기사 걸러내기)
EXCLUDE = re.compile(r"리딩방|무료\s*추천|급등주\s*추천|카톡방|sponsored|press release"
                     r"|\b(?:call|put)\s*\([A-Z0-9]+\)"                 # 옵션 시세 페이지 (예: XBI Jun 2027 153.000 put (XBI…))
                     r"|\b\d+\.\d{3}\s+(?:call|put)\b"
                     r"|stock price,? news,? quote|quote & history|historical prices"
                     r"|real[- ]time stock quote|實時股票報價|即時股票報價"         # 시세 안내 페이지 (예: '03750 CATL 寧德時代- Free Real Time Stock Quote - etnet', 2026-12-19)
                     r"|^【[^】]*株式会社[^】]*】"                          # 일본 기업 보도자료 형식
                     r"|年収\s*[0-9,]+万|【原則|◆大手"                       # 구인 공고
                     r"|특별공급|견본주택|모델하우스|분양가|분양 일정", re.I)     # 아파트 분양 소식 (예: '효성중공업 해링턴 플레이스 특별공급'이 AI 전력에 들어가던 것, 2026-11-25)

# ─────────────────────────────────────────────
# 믿을 만한 언론사만 (나라별)
#   - 점(.)이 들어간 건 사이트 주소, 아니면 언론사 이름
#   - 목록에 없는 곳의 기사는 가져오지 않습니다. 추가·삭제는 여기서.
# ─────────────────────────────────────────────
TRUSTED = {
    "kr": [
        "연합뉴스", "yna.co.kr", "연합뉴스TV", "yonhapnewstv.co.kr", "연합인포맥스", "einfomax.co.kr",
        "한국경제", "hankyung.com", "매일경제", "mk.co.kr", "서울경제", "sedaily.com",
        "머니투데이", "mt.co.kr", "이데일리", "edaily.co.kr", "파이낸셜뉴스", "fnnews.com",
        "아시아경제", "asiae.co.kr", "헤럴드경제", "heraldcorp.com",
        "조선일보", "조선비즈", "Chosunbiz", "chosun.com", "중앙일보", "joongang.co.kr", "동아일보", "donga.com",
        "한겨레", "hani.co.kr", "경향신문", "khan.co.kr", "한국일보", "hankookilbo.com",
        "뉴스1", "news1.kr", "뉴시스", "newsis.com",
        "KBS", "kbs.co.kr", "MBC", "imbc.com", "SBS", "sbs.co.kr", "SBS Biz", "sbsbiz", "YTN", "ytn.co.kr",
        "전자신문", "etnews.com", "디지털타임스", "dt.co.kr",
    ],
    "us": [
        "Reuters", "reuters.com", "Bloomberg", "bloomberg.com", "Wall Street Journal", "WSJ", "wsj.com",
        "CNBC", "cnbc.com", "AP News", "Associated Press", "apnews.com",
        "New York Times", "nytimes.com", "Washington Post", "washingtonpost.com",
        "Financial Times", "ft.com", "MarketWatch", "marketwatch.com", "Barron's", "barrons.com",
        "Yahoo Finance", "finance.yahoo.com", "Fortune", "fortune.com", "Axios", "axios.com",
        "Investor's Business Daily", "investors.com", "NPR", "npr.org", "CNN", "cnn.com",
        "Fox Business", "foxbusiness.com", "Politico", "politico.com", "Los Angeles Times", "latimes.com",
    ],
    "world": [
        "Reuters", "reuters.com", "Bloomberg", "bloomberg.com", "Financial Times", "ft.com",
        "The Economist", "economist.com", "BBC", "bbc.com", "bbc.co.uk",
        "The Guardian", "theguardian.com", "The Telegraph", "telegraph.co.uk", "The Times", "thetimes.co.uk",
        "Nikkei Asia", "asia.nikkei.com", "South China Morning Post", "scmp.com",
        "Al Jazeera", "aljazeera.com", "Deutsche Welle", "dw.com", "Sky News", "news.sky.com",
        "CNBC", "cnbc.com", "AP News", "apnews.com", "Wall Street Journal", "wsj.com",
    ],
    "hk": [
        "南華早報", "South China Morning Post", "SCMP", "scmp.com", "明報", "mingpao.com",
        "經濟日報", "hket.com", "信報", "hkej.com", "香港電台", "RTHK", "rthk.hk",
        "星島", "stheadline.com", "now新聞", "news.now.com", "TVB", "無綫新聞", "tvb.com",
        "經濟通", "etnet", "etnet.com.hk", "AASTOCKS", "aastocks.com", "香港01", "hk01.com",
    ],
    "cn": [
        "财新", "Caixin", "caixin.com", "第一财经", "yicai.com", "证券时报", "stcn.com", "中国证券报", "cs.com.cn",
        "上海证券报", "cnstock.com", "21世纪经济报道", "21jingji.com", "经济观察", "eeo.com.cn",
        "界面新闻", "jiemian.com", "澎湃新闻", "thepaper.cn", "每日经济新闻", "nbd.com.cn", "财联社", "cls.cn",
        "新华社", "新华网", "xinhuanet.com", "news.cn", "人民日报", "人民网", "people.com.cn", "央视", "cctv.com",
        "中国新闻网", "chinanews.com.cn", "36氪", "36kr.com",
    ],
    "jp": [
        "日本経済新聞", "日経", "nikkei.com", "NHK", "nhk.or.jp", "共同通信", "kyodonews.jp", "時事通信", "時事ドットコム", "jiji.com",
        "朝日新聞", "asahi.com", "読売新聞", "yomiuri.co.jp", "毎日新聞", "mainichi.jp", "産経新聞", "産経ニュース", "sankei.com",
        "東洋経済", "toyokeizai.net", "ダイヤモンド", "diamond.jp", "日刊工業新聞", "nikkan.co.jp", "テレ東", "tv-tokyo.co.jp",
        "ロイター", "jp.reuters.com", "ブルームバーグ", "bloomberg.co.jp", "ウォール・ストリート・ジャーナル", "jp.wsj.com",
        "ITmedia", "itmedia.co.jp", "株探", "kabutan.jp", "QUICK", "Nikkei Asia", "asia.nikkei.com", "Japan Times", "japantimes.co.jp",
    ],
    "sg": [
        "The Straits Times", "straitstimes.com", "The Business Times", "businesstimes.com.sg",
        "CNA", "channelnewsasia.com", "The Edge Singapore", "theedgesingapore.com", "TODAY", "todayonline.com",
        "Reuters", "reuters.com", "Bloomberg", "bloomberg.com", "Nikkei Asia", "asia.nikkei.com",
        "South China Morning Post", "scmp.com", "CNBC", "cnbc.com", "Financial Times", "ft.com",
    ],
    "tw": [
        "中央社", "CNA", "cna.com.tw", "經濟日報", "money.udn.com", "聯合新聞網", "udn.com",
        "工商時報", "ctee.com.tw", "自由時報", "自由財經", "ltn.com.tw",
        "中時新聞網", "中國時報", "chinatimes.com", "公視", "pts.org.tw",
        "天下雜誌", "cw.com.tw", "商業周刊", "businessweekly.com.tw", "今周刊", "businesstoday.com.tw",
        "鉅亨網", "news.cnyes.com", "DIGITIMES", "digitimes.com.tw", "財訊", "wealth.com.tw", "TVBS", "tvbs.com.tw", "MoneyDJ", "moneydj.com",
    ],
}


def _domain(url):
    m = re.match(r"https?://([^/:]+)", url or "")
    return m.group(1).lower() if m else ""


# ── 해외 주요 외신 (미국·세계 뉴스에 함께 적용) ──
GLOBAL_PRESS = [
    "AFP", "afp.com", "France 24", "france24.com", "Nikkei", "nikkei.com", "Kyodo", "kyodonews.net",
    "Japan Times", "japantimes.co.jp", "Le Monde", "lemonde.fr", "Les Echos", "lesechos.fr",
    "Handelsblatt", "handelsblatt.com", "FAZ", "faz.net", "Spiegel", "spiegel.de",
    "El País", "elpais.com", "Il Sole 24 Ore", "ilsole24ore.com", "Globe and Mail", "theglobeandmail.com",
    "Australian Financial Review", "afr.com", "Straits Times", "straitstimes.com",
    "Business Times", "businesstimes.com.sg", "Economic Times", "economictimes.indiatimes.com",
    "Mint", "livemint.com", "Caixin", "caixinglobal.com", "Yicai", "yicaiglobal.com",
    "Korea Herald", "koreaherald.com", "Korea JoongAng Daily", "koreajoongangdaily.joins.com",
    "Semafor", "semafor.com", "The Atlantic", "theatlantic.com", "TIME", "time.com",
]
# ── 애널리스트·업계 전문지 (미국·세계 뉴스에 함께 적용) ──
EXPERT_PRESS = [
    # 리서치·투자
    "S&P Global", "spglobal.com", "FactSet", "factset.com",
    "Kiplinger", "kiplinger.com", "Breakingviews",
    # 바이오
    "STAT", "statnews.com", "Endpoints News", "endpts.com", "Fierce Biotech", "fiercebiotech.com",
    "Fierce Pharma", "fiercepharma.com", "BioPharma Dive", "biopharmadive.com", "BioSpace", "biospace.com",
    # 배터리·소재·에너지
    "Benchmark Mineral", "benchmarkminerals.com", "Fastmarkets", "fastmarkets.com", "Electrek", "electrek.co",
    "electrive", "electrive.com", "Energy-Storage.news", "energy-storage.news", "Utility Dive", "utilitydive.com",
    "Canary Media", "canarymedia.com", "POWER Magazine", "powermag.com", "Argus", "argusmedia.com",
    # 데이터센터·AI·로봇·테크
    "DatacenterDynamics", "datacenterdynamics.com", "The Robot Report", "therobotreport.com",
    "IEEE Spectrum", "spectrum.ieee.org", "TechCrunch", "techcrunch.com", "The Information", "theinformation.com",
    "The Verge", "theverge.com", "Ars Technica", "arstechnica.com", "Wired", "wired.com",
]
# ── 한국 전문지 ──
KR_EXPERT = [
    "더벨", "thebell.co.kr", "인베스트조선", "investchosun.com", "뉴스핌", "newspim.com",
    "이투데이", "etoday.co.kr", "비즈니스포스트", "businesspost.co.kr",
    "디일렉", "thelec.kr", "전기신문", "electimes.com", "에너지경제", "ekn.kr",
    "로봇신문", "irobotnews.com", "바이오스펙테이터", "biospectator.com", "약업신문", "yakup.com",
    "데일리팜", "dailypharm.com", "히트뉴스", "hitnews.co.kr",
]
TRUSTED["us"] += GLOBAL_PRESS + EXPERT_PRESS
TRUSTED["world"] += GLOBAL_PRESS + EXPERT_PRESS
TRUSTED["kr"] += KR_EXPERT

# ── 자동 추가에서 제외할 곳 (다른 기사 퍼 나르기·개인 투고·광고성) ──
BLOCKED = [
    "investing.com", "tradingview", "moomoo", "msn", "line today", "biggo", "ad-hoc-news", "kalkine",
    "gurufocus", "seeking alpha", "motley fool", "fool.com", "zacks", "investorplace", "24/7 wall st",
    "ainvest", "marketbeat", "simply wall st", "stocktwits", "nasdaq.com", "nasdaq", "benzinga",
    "yahoo新聞", "yahoo奇摩", "yahoo 財經", "yahoo股市", "cmoney", "鉅亨號", "pchome",
    "네이버", "naver", "다음", "daum", "블로그", "blog", "카페", "medium", "substack", "reddit",
    "youtube", "facebook", "x.com", "twitter", "newsbreak", "ground news", "flipboard",
    "epoch times", "大紀元", "新唐人", "zerohedge",
    "pr newswire", "prnewswire", "business wire", "businesswire", "globe newswire", "globenewswire",
    "accesswire", "newsfile", "einpresswire", "보도자료", "aol", "morningstar",
    "證券", "증권", "securities", "期貨", "投信",          # 증권사 자체 콘텐츠는 언론 보도가 아니라서 제외
    "転職", "career.nikkei", "求人", "채용",                # 구인 공고
]
# 자동 추가 기준: 최근 14일 동안
AUTO_MIN_STORIES = 10      # 이 언론사가 보도한 소식이 10개 이상이고
AUTO_MIN_CO = 6            # 그중 주요 언론사 2곳 이상도 함께 보도한 소식이 6개 이상이며
AUTO_MIN_RATIO = 0.5       # 그 비율이 절반 이상이고
AUTO_MIN_FIRST = 3         # 주요 언론사보다 먼저 보도한 소식이 3개 이상이면 → 믿을 만한 곳으로 자동 추가
                           # (남의 기사를 받아 쓰기만 하는 곳은 먼저 보도하는 일이 거의 없어서 걸러짐)
SOURCES_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sources.json")


def load_sources():
    try:
        with open(SOURCES_FILE, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


_AUTO = load_sources().get("auto", {})


# 언론사 사이트 안의 보도자료 코너 등 (원문 주소로 확인)
PR_URL = re.compile(r"[?&]g=prt\b|prtimes\.|prnewswire|businesswire|globenewswire|newswire\.|/press-?release", re.I)


def is_pr(url):
    return bool(url and PR_URL.search(url))


def is_blocked(source, url=""):
    s = (source or "").lower() + " " + _domain(url)
    return any(b in s for b in BLOCKED)


def is_trusted(region_key, source, url=""):
    names = TRUSTED.get(region_key)
    if names is None:      # 목록이 없는 지역은 거르지 않음
        return True
    if re.search(r"転職|求人|career\.|jobs\.|채용", (source or "") + " " + (url or "")):   # 구인 사이트
        return False
    src = (source or "").lower()
    dom = _domain(url)
    for e in names:
        el = e.lower()
        if "." in el:
            if dom and (dom == el or dom.endswith("." + el)):
                return True
        elif el and len(el) <= 5:          # 짧은 이름은 단어가 정확히 맞을 때만 (예: STAT ≠ Statista)
            if re.search(r"(?<![0-9a-z가-힣])" + re.escape(el) + r"(?![0-9a-z가-힣])", src):
                return True
        elif el and el in src:
            return True
    # 인용·공동 보도 기준으로 자동 추가된 언론사
    if src and src in (x.lower() for x in _AUTO.get(region_key, [])) and not is_blocked(source, url):
        return True
    return False

NTFY_TOPIC = os.environ.get("NTFY_TOPIC", "").strip()
REPORT_MODE = os.environ.get("REPORT_MODE", "") == "true"
HERE = os.path.dirname(os.path.abspath(__file__))
STATE_FILE = os.path.join(HERE, "seen.json")
NEWS_FILE = os.path.join(HERE, "docs", "news.json")
PAGE_FILE = os.path.join(HERE, "docs", "index.html")
MD_FILE = os.path.join(HERE, "NEWS.md")
SUMMARY_FILE = os.path.join(HERE, ".summary.json")
REPO = os.environ.get("GITHUB_REPOSITORY", "inwonc4524-code/Investment_NotiBot")
KST = timezone(timedelta(hours=9))
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; Investment-NotiBot/1.0)"}


# ─────────────────────────────────────────────
# 뉴스 가져오기
# ─────────────────────────────────────────────
def build_query(words):
    parts = []
    for w in words:
        w = w.strip()
        if not w:
            continue
        parts.append(f'"{w}"' if " " in w else w)
    return "(" + " OR ".join(parts) + ")"


def site_filters(region_key, chunk=20):
    """주요 언론사 사이트로 검색 범위 좁히기: (site:a.com OR site:b.com ...) — 너무 길면 여러 묶음으로"""
    doms = list(dict.fromkeys(e for e in TRUSTED.get(region_key, []) if "." in e))
    return ["(" + " OR ".join(f"site:{d}" for d in doms[i:i + chunk]) + ")" for i in range(0, len(doms), chunk)]


def search_url(region, words, when="1d", rss=True, sites=""):
    q = build_query(words) + (" " + sites if sites else "") + (f" when:{when}" if when else "")
    path = "rss/search" if rss else "search"
    return (f"https://news.google.com/{path}?q={quote(q)}"
            f"&hl={region['hl']}&gl={region['gl']}&ceid={region['ceid']}")


def parse_rss(xml_text):
    """구글 뉴스 RSS → [{title, source, link, published}]"""
    items = []
    root = ET.fromstring(xml_text)
    for it in root.iter("item"):
        title = (it.findtext("title") or "").strip()
        link = (it.findtext("link") or "").strip()
        src_el = it.find("source")
        source = (src_el.text or "").strip() if src_el is not None and src_el.text else ""
        src_url = (src_el.get("url") or "") if src_el is not None else ""
        # 구글 뉴스 제목 끝의 " - 언론사" 떼기
        if source and title.endswith(" - " + source):
            title = title[: -len(" - " + source)].strip()
        elif not source and " - " in title:
            title, source = title.rsplit(" - ", 1)
        pub = None
        pd = it.findtext("pubDate")
        if pd:
            try:
                pub = email.utils.parsedate_to_datetime(pd)
                if pub.tzinfo is None:
                    pub = pub.replace(tzinfo=timezone.utc)
            except Exception:
                pub = None
        if title and link:
            items.append({"title": title, "source": source, "src_url": src_url, "link": link, "published": pub})
    return items


_RSS_FAILS = [0]      # 연달아 실패한 검색 수 — 구글이 깃허브 서버를 막으면(503) 수백 개가 줄줄이 실패해
_RSS_BLOCKED = [False]  # 실행이 1시간 넘게 걸리고 다음 알림까지 막았음 → 연달아 8번 실패하면 이번엔 그만 묻기


def _get_rss(url, label):
    if _RSS_BLOCKED[0]:
        return None
    for attempt in range(3):
        try:
            r = requests.get(url, headers=HEADERS, timeout=30)
            r.raise_for_status()
            _RSS_FAILS[0] = 0
            return parse_rss(r.text)
        except Exception as e:
            print(f"  ! {label} 가져오기 실패 ({attempt + 1}/3): {e}")
            time.sleep(3)
    _RSS_FAILS[0] += 1
    if _RSS_FAILS[0] >= 8:
        _RSS_BLOCKED[0] = True
        print("  ⛔ 구글 뉴스가 연달아 8번 안 열려서(깃허브 서버가 잠깐 막힌 듯) 이번 실행은 여기까지만 모아요")
    return None


def fetch_news(region, words):
    # ① 주요 언론사 사이트 안에서 검색(여러 묶음) + ② 일반 검색 → 합침 (뒤에서 믿을 만한 곳만 남김)
    results = [_get_rss(search_url(region, words, sites=f), region["label"]) for f in site_filters(region["key"])]
    results.append(_get_rss(search_url(region, words), region["label"]))
    if all(r is None for r in results):
        return None
    seen_links, out = set(), []
    for it in [x for r in results for x in (r or [])]:
        if it["link"] not in seen_links:
            seen_links.add(it["link"])
            out.append(it)
    return out


# ─────────────────────────────────────────────
# 번역 (실패하면 원문 그대로)
# ─────────────────────────────────────────────
_translate_cache = {}


_translate_fail = {"n": 0}     # 연속 실패 수 — 번역 서버가 막혔을 때 계속 붙잡고 있지 않게


# ─────────────────────────────────────────────
# 번역 다듬기 (glossary.json 용어집 + 이번 주 번역 기록)
# ─────────────────────────────────────────────
GLOSSARY_FILE = os.path.join(HERE, "glossary.json")
TRLOG_FILE = os.path.join(HERE, "translate_log.json")
try:
    with open(GLOSSARY_FILE, encoding="utf-8") as _f:
        GLOSSARY = json.load(_f)
except Exception:
    GLOSSARY = {}
_trlog = []


# 번자체(대만·홍콩)에만 있는 글자 — 간체(중국 본토) 기사와 구별하는 데 써요
_HANT_ONLY = set("貝稱這們對個來時說會從還與為於當將經過開關門長東車書無業務產發線電氣學國際價體點應實現團隊員場議導機構銷戶廠記讓設變認權進聯準鷹漲購債銀資幣則輝達週報陸灣調區傳統態勢續擴盤險據蘭費騰訊擬華爾漢詢兌億萬總營較頭創劃層藥醫療環齊並圍歸險飆錄贏虧買賣節財稅標")
_HANS_ONLY = set("贝称这们对个来时说会从还与为于当将经过开关门长东车书无业务产发线电气学国际价体点应实现团队员场议导机构销户厂记让设变认权进联准鹰涨购债银资币则辉达报陆湾调区传统态势续扩盘险据兰费腾讯拟华尔汉询兑亿万总营较头创划层药医疗环齐并围归飙录赢亏买卖节财税标")
_TW_MARK = re.compile(r"台股|台積電|臺股|上市櫃|櫃買|新台幣|台幣|台灣|臺灣|加權指數|鉅亨|MoneyDJ|工商時報|經濟日報|自由時報|[(（][1-9]\d{3}(?:-TW)?[)）]")   # (2483) 같은 대만 종목 번호
_NOT_NTD = re.compile(r"港股|港元|港幣|港紙|恒指|恒生|人民幣|美元|日圓|日元|歐元")
# '新台幣'·'台幣'이 제목에 직접 나오면 '美元'이 같이 있어도 元은 대만달러 (환율 기사: '新台幣…暫收33.05元' 이 '33.05위안'으로 나오던 것 — 2026-12-12 점검)
_NTD_SURE = re.compile(r"新台幣|台幣")
_NOT_NTD_SURE = re.compile(r"港股|港元|港幣|港紙|恒指|恒生|人民幣|日圓|日元|歐元")


def _is_ntd(text):
    if _NTD_SURE.search(text) and not _NOT_NTD_SURE.search(text):
        return True
    return bool(_TW_MARK.search(text) and not _NOT_NTD.search(text))


def _lang(text):
    """원문이 어느 나라 말인지: ja(일본어) / hant(대만·홍콩 번자체) / hans(중국 간체) / 그 밖은 ''"""
    if re.search(r"[\u3040-\u30ff]", text):
        return "ja"
    han = re.findall(r"[\u4e00-\u9fff]", text)
    if not han:
        return ""
    t = sum(c in _HANT_ONLY for c in han)
    h = sum(c in _HANS_ONLY for c in han)
    return "hant" if t > h else "hans"


def _pre_fix(text):
    """번역 전에 원문을 번역기가 잘 알아듣는 말로 바꿔요 (예: the Fed → the Federal Reserve).
    pre 는 모든 기사에, pre_ja / pre_hant / pre_hans 는 그 나라 말 기사에만 써요
    (같은 '国内'도 중국 기사면 중국 국내, 일본 기사면 일본 국내라서)."""
    lang = _lang(text)
    if lang:
        for a, b in (GLOSSARY.get("pre_" + lang) or {}).items():
            if b.endswith(a) and len(b) > len(a):     # '国内'→'中国国内' 인데 이미 '中国国内'면 그대로 두기
                text = re.sub("(?<!" + re.escape(b[:-len(a)]) + ")" + re.escape(a), b, text)
            else:
                text = text.replace(a, b)
    # 대만 기사의 '元'은 위안화가 아니라 대만달러 (예: 台積電收2350元 → 'TSMC 2,350위안'으로 잘못 번역되던 것)
    if lang == "hant" and _is_ntd(text):
        text = re.sub(r"(\d[\d,.]*\s*(?:萬|億)?)元", r"\1新台幣", text)
    # 홍콩 말 '插'(곤두박질) + 숫자: '京東插8%'·'急插2%' 가 '8% 추가'·'2% 급등'으로 거꾸로 번역되던 것 (2026-11-21 3차 점검)
    if lang == "hant":
        text = re.sub(r"插(?=\s*\d)", "跌", text)
    for a, b in (GLOSSARY.get("pre") or {}).items():
        if a.strip().isalpha() or re.fullmatch(r"[A-Za-z/'.]+", a.strip()):
            text = re.sub(r"(?<![A-Za-z])" + re.escape(a.strip()) + r"(?![A-Za-z])" + (" " if a.endswith(" ") else ""),
                          b.strip() + (" " if a.endswith(" ") else ""), text)
        else:
            text = text.replace(a, b)
    return text


def polish(ko):
    """번역된 한국어를 용어집으로 다듬어요 (영어로 남은 이름 → 한국어, 어색한 표현 → 신문 표현)."""
    if not ko:
        return ko
    for en, k in sorted((GLOSSARY.get("names") or {}).items(), key=lambda x: -len(x[0])):
        # 'Cboe'→'시카고옵션거래소(Cboe)' 처럼 바꾼 말 안에 원래 이름이 괄호로 남는 경우, 다시 다듬을 때
        # 괄호 속 이름을 또 바꾸지 않게 함 (예전: '시카고옵션거래소(시카고옵션거래소(Cboe))' — 2026-12-12 점검)
        pre = r"(?<![A-Za-z(])" if ("(" + en + ")") in k else r"(?<![A-Za-z])"
        ko = re.sub(pre + re.escape(en) + r"(?![A-Za-z])", k, ko)
    ko = re.sub(r"([가-힣]{2,})\(\1\(([^()]*)\)\)", r"\1(\2)", ko)   # 이미 겹친 것 풀기
    for a, b in sorted((GLOSSARY.get("post") or {}).items(), key=lambda x: -len(x[0])):
        ko = ko.replace(a, b)
    for pat, rep in GLOSSARY.get("regex_post") or []:
        if rep == "BP2PCT":      # 25bp → 0.25%포인트
            ko = re.sub(pat, lambda m: f"{float(m.group(1)) / 100:g}%포인트", ko)
        elif rep == "YARD2PCT":  # 대만·홍콩 '1碼'(=0.25%p)가 '1야드'로 번역된 것 → 0.25%포인트
            ko = re.sub(pat, lambda m: f"{float(m.group(1)) * 0.25:g}%포인트", ko)
        else:
            ko = re.sub(pat, rep, ko)
    return ko.strip()


def easy(text, max_n=2):
    """기사 요약 속 어려운 경제 낱말 뒤에 쉬운 풀이를 괄호로 붙여요 (요약마다 처음 나온 낱말 max_n 개까지).
    예) '금리 인하' → '금리(돈을 빌릴 때 내는 이자 비율) 인하'
    붙인 풀이 안의 낱말에는 또 풀이를 붙이지 않아요 (예전: '매파적(금리(…)를 올리자는 쪽)' 처럼 겹치던 문제)."""
    if not text:
        return text
    done, used, notes = 0, set(), []
    easy_words = list((GLOSSARY.get("easy") or {}).keys())
    for w, e in sorted((GLOSSARY.get("easy") or {}).items(), key=lambda x: -len(x[0])):
        if done >= max_n:
            break
        if e in used or re.search(r"\(" + re.escape(e) + r"\)", text):   # 같은 풀이는 한 번만
            continue
        # 더 긴 풀이 낱말 안에 들어 있는 곳은 건너뛰고 다음에 나온 곳을 찾음
        # (예: '약세장' 에 풀이를 붙였는데 그 안의 '약세' 에도 붙어 '약세(…)장(…)' 으로 두 번 쪼개지던 문제)
        longer = [k for k in easy_words if len(k) > len(w) and w in k]

        def inside(i):                         # i 자리의 w 를 품은 더 긴 풀이 낱말의 끝 위치 (없으면 -1)
            for k in longer:
                for o in range(len(k) - len(w) + 1):
                    p = i - o
                    if k[o:o + len(w)] == w and p >= 0 and text[p:p + len(k)] == k:
                        return p + len(k)
            return -1
        i = text.find(w)
        while i >= 0:
            end = inside(i)
            # 짧은 한글 낱말이 다른 낱말 끝에 붙은 곳은 건너뜀 (예: '간펑리튬'의 '리튬', '광다선물'의 '선물', '신호가'의 '호가', 2026-11-25)
            glued = len(w) <= 3 and re.match(r"[가-힣]", w) and i > 0 and re.match(r"[가-힣]", text[i - 1])
            if end < 0 and not glued:
                break
            if glued and end < 0:
                i = text.find(w, i + 1)
                continue
            if text[end:end + 1] == "\x00":       # 더 긴 낱말에 이미 풀이를 붙였으면 이 낱말은 건너뜀 (예전과 같음)
                i = -1
                break
            i = text.find(w, i + 1)
        if i < 0:
            continue
        j = i + len(w)
        if text[j:j + 1] in ("(", "\x00"):     # 이미 풀이가 있으면 건너뛰기
            continue
        text = text[:j] + f"\x00{len(notes)}\x00" + text[j:]
        notes.append(e)
        used.add(e)
        done += 1
    for k, e in enumerate(notes):
        text = text.replace(f"\x00{k}\x00", f"({e})")
    return text


def log_translation(src, ko):
    _trlog.append({"t": int(time.time()), "en": src[:300], "ko": ko[:300]})


def save_translate_log():
    """이번 주 번역 기록 (토요일 점검이 어색한 번역을 찾아 용어집에 추가하는 데 써요)."""
    if not _trlog:
        return
    try:
        with open(TRLOG_FILE, encoding="utf-8") as f:
            old = json.load(f)
    except Exception:
        old = []
    week = time.time() - 8 * 86400
    seen, out = set(), []
    for e in old + _trlog:
        if e["t"] >= week and e["en"] not in seen:
            seen.add(e["en"])
            out.append(e)
    with open(TRLOG_FILE, "w", encoding="utf-8") as f:
        json.dump(out[-600:], f, ensure_ascii=False, indent=0)


def _limit_fix(src, ko):
    """원문이 跌停(하한가)뿐인데 번역이 '상한가'로 나오면 바로잡기 (반대도) — 2026-12-12 점검:
    '台股狂洩逾2000點！18檔千金股跌停' 이 '…상한가인 18개 종목'으로 거꾸로 번역됨"""
    down = re.search(r"跌停|limit-down", src)
    up = re.search(r"漲停|涨停|limit-up", src)
    if down and not up:
        ko = ko.replace("상한가", "하한가")
    elif up and not down:
        ko = ko.replace("하한가", "상한가")
    return ko


def translate_ko(text, tries=3):
    if not TRANSLATE_EN or not text or re.search(r"[가-힣]", text):
        return text
    if text in _translate_cache:
        return _translate_cache[text]
    if _translate_fail["n"] >= 6:  # 연속 6번 실패하면 이번 실행에서는 번역을 쉬고 다음 실행 때 다시 시도
        return text
    result = text
    api_ok = False                # 번역 서버가 응답했는지 (번역 결과가 원문과 같아도 성공)
    for attempt in range(tries):
        try:
            if attempt % 2 == 0:      # 기본 번역 주소
                r = requests.get("https://translate.googleapis.com/translate_a/single",
                                 params={"client": "gtx", "sl": "auto", "tl": "ko", "dt": "t", "q": _pre_fix(text)},
                                 headers=HEADERS, timeout=15)
                r.raise_for_status()
                out = "".join(seg[0] for seg in r.json()[0] if seg and seg[0]).strip()
            else:                     # 예비 번역 주소 (기본 주소가 막혔을 때)
                r = requests.get("https://clients5.google.com/translate_a/t",
                                 params={"client": "dict-chrome-ex", "sl": "auto", "tl": "ko", "q": _pre_fix(text)},
                                 headers=HEADERS, timeout=15)
                r.raise_for_status()
                j = r.json()
                first = j[0] if isinstance(j, list) and j else j
                out = (first[0] if isinstance(first, list) else first if isinstance(first, str) else "").strip()
            if out:
                result = _limit_fix(text, polish(out))
                log_translation(text, result)
                api_ok = True
                break
        except Exception as e:
            print(f"  ! 번역 실패 ({attempt + 1}/{tries}): {e}")
        time.sleep(2 + attempt * 3)   # 2초 → 5초 쉬고 다시 시도
    if api_ok:                        # 실패한 건 기억하지 않음 → 다음 실행 때 다시 시도
        _translate_cache[text] = result
        _translate_fail["n"] = 0
    else:
        _translate_fail["n"] += 1
        if _translate_fail["n"] == 6:
            print("  ! 번역 서버가 계속 실패해서 이번 실행에서는 번역을 멈춥니다 (다음 실행 때 자동으로 다시 번역)")
    time.sleep(0.2)
    return result


def refresh_translations(items, redo_limit=60):
    """용어집이 바뀌면 예전에 번역한 기사(뉴스·속보)도 다시 다듬기."""
    pre_ver = hashlib.md5(json.dumps({k: v for k, v in GLOSSARY.items() if k.startswith("pre")},
                                     sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:8]
    redo = 0
    for n in items:
        if n.get("sum") and JUNK_SUM.search(n["sum"]):
            n["sum"] = ""
        if not is_korean(n.get("title", "")):
            # 원문 나라에 맞춰 다듬기: 중국 기사의 '우리나라'(我国)는 중국, 일본 기사는 일본 / 대만 기사의 '위안'(元)은 대만달러
            lang = _lang(n["title"])
            for f in ("show", "sum"):
                v = n.get(f)
                if not v or v == n["title"]:
                    continue
                if lang in ("hans", "ja"):
                    v = v.replace("우리나라", "중국" if lang == "hans" else "일본")
                if lang == "hant" and _is_ntd(n["title"]):
                    v = re.sub(r"(\d[\d,.]*(?:[천백십]?[억만])?) ?위안", r"\1대만달러", v)   # '4억 2천만 위안' 도
                n[f] = v
            # 번역 '전' 규칙(pre)이 바뀌었고 그 규칙이 이 제목에 걸리면 제목을 새로 번역 (한 번에 60개까지)
            if (redo < redo_limit and n.get("pv") != pre_ver and n.get("show") and n["show"] != n["title"]
                    and _pre_fix(n["title"]) != n["title"]):
                ko = translate_ko(n["title"])
                if ko != n["title"]:
                    n["show"] = ko
                    redo += 1
            n["pv"] = pre_ver
            if n.get("show") and n["show"] != n.get("title"):
                n["show"] = _limit_fix(n["title"], polish(n["show"]))   # 저장된 제목도 상한가·하한가 거꾸로 된 것 바로잡기
                if "科指" in n["title"]:               # 홍콩 科指(항셍테크지수)가 'KCI'로 번역돼 저장된 것 (2026-12-12)
                    n["show"] = n["show"].replace("KCI", "항셍테크지수")
            if n.get("sum") and is_korean(n["sum"]):
                n["sum"] = polish(n["sum"])


def retranslate_failed(items, limit=150):
    """예전에 번역에 실패해서 원문 그대로 남은 제목을 다시 번역"""
    done = fixed = 0
    for n in items:
        if done >= limit:
            break
        if not is_korean(n["title"]) and n.get("show") == n["title"] and not n.get("tr_same"):
            done += 1
            ko = translate_ko(n["title"])
            if ko != n["title"]:
                n["show"] = ko
                fixed += 1
            elif n["title"] in _translate_cache:   # 번역은 됐는데 원문과 같음 (예: 회사 이름) → 다시 안 함
                n["tr_same"] = True
    if done:
        print(f"번역 다시 시도: {fixed}/{done}건 성공")


# ─────────────────────────────────────────────
# 외국어 기사: 구글 뉴스 주소 → 실제 기사 주소 → 한국어 번역 링크
# ─────────────────────────────────────────────
def is_korean(text):
    return bool(re.search(r"[가-힣]", text or ""))


def decode_gnews(link):
    """news.google.com/rss/articles/... 주소에서 실제 언론사 기사 주소를 알아냄 (실패하면 None)"""
    m = re.search(r"news\.google\.com/(?:rss/)?(?:articles|read)/([^?/]+)", link or "")
    if not m:
        return link if link and "news.google.com" not in link else None
    gid = m.group(1)
    cookies = {"CONSENT": "YES+cb.20240101-00-p0.en+FX+000", "SOCS": "CAESEwgDEgk0ODE3Nzk3MjQaAmVuIAEaBgiA_LyaBg"}
    try:
        r = requests.get(f"https://news.google.com/rss/articles/{gid}", headers=HEADERS,
                         cookies=cookies, timeout=20)
        sg = re.search(r'data-n-a-sg="([^"]+)"', r.text)
        ts = re.search(r'data-n-a-ts="([^"]+)"', r.text)
        if not (sg and ts):
            return None
        inner = json.dumps(["garturlreq",
                            [["X", "X", ["X", "X"], None, None, 1, 1, "US:en", None, 1, None, None, None,
                              None, None, 0, 1], "X", "X", 1, [1, 1, 1], 1, 1, None, 0, 0, None, 0],
                            gid, int(ts.group(1)), sg.group(1)])
        req = json.dumps([[["Fbv4je", inner, None, "generic"]]])
        r = requests.post("https://news.google.com/_/DotsSplashUi/data/batchexecute",
                          data={"f.req": req}, cookies=cookies, timeout=20,
                          headers=dict(HEADERS, **{"Content-Type": "application/x-www-form-urlencoded;charset=UTF-8"}))
        part = r.text.split("\n\n", 1)[1]
        data = json.loads(part)
        url = json.loads(data[0][2])[1]
        return url if isinstance(url, str) and url.startswith("http") else None
    except Exception as e:
        print(f"  ! 기사 주소 찾기 실패: {e}")
        return None


def add_real_urls(items, limit=200):
    """기사에 실제 언론사 주소(url) 붙이기 — 요약 가져오기 + 누르면 원문으로 바로 이동"""
    done = ok = 0
    for n in items:
        if n.get("url") or n.get("url_tried", 0) >= 2 or done >= limit:
            continue
        done += 1
        u = decode_gnews(n["link"])
        if u:
            n["url"] = u
            ok += 1
        else:
            n["url_tried"] = n.get("url_tried", 0) + 1
        time.sleep(0.25)
    if done:
        print(f"기사 원문 주소 찾기: {ok}/{done}건 성공")


# ─────────────────────────────────────────────
# 기사 요약 (누르면 먼저 한국어 요약 → 원문 볼지 선택)
#   언론사가 직접 쓴 기사 소개 문구(og:description) → 짧으면 본문 앞부분
#   외국어는 한국어로 번역
# ─────────────────────────────────────────────
import html as _html
from concurrent.futures import ThreadPoolExecutor

SUMMARY_MAX = 400          # 요약 최대 글자 수
BROWSER_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/130.0 Safari/537.36")


def _meta(page, *names):
    for nm in names:
        for pat in (rf'<meta[^>]+(?:property|name)=["\']{nm}["\'][^>]*content=["\']([^"\']+)["\']',
                    rf'<meta[^>]+content=["\']([^"\']+)["\'][^>]*(?:property|name)=["\']{nm}["\']'):
            m = re.search(pat, page, re.I)
            if m:
                return _html.unescape(_html.unescape(m.group(1))).strip()   # 두 번 감싼 것(&amp;middot;)까지 풀기
    return ""


def _lead_text(page):
    """본문 앞부분 2~3문장 (trafilatura 가 있으면 사용)"""
    try:
        import trafilatura
        text = trafilatura.extract(page, include_comments=False, include_tables=False) or ""
    except Exception:
        paras = re.findall(r"<p[^>]*>(.*?)</p>", page, re.S | re.I)
        text = " ".join(re.sub(r"<[^>]+>", "", _html.unescape(p)) for p in paras[:6])
    text = re.sub(r"\s+", " ", text).strip()
    out = ""
    for sent in re.split(r"(?<=[.!?。！？다])\s+", text):
        if len(out) + len(sent) > SUMMARY_MAX:
            break
        out += (" " if out else "") + sent
        if len(out) > 220:
            break
    return out


def fetch_summary(url):
    if not url or "news.google.com" in url:
        return ""
    try:
        r = requests.get(url, headers={"User-Agent": BROWSER_UA, "Accept-Language": "ko,en;q=0.8,zh;q=0.6"},
                         timeout=12)
        if r.status_code >= 400:
            return ""
        if not r.encoding or r.encoding.lower() == "iso-8859-1":
            r.encoding = r.apparent_encoding
        page = r.text[:1_500_000]
    except Exception:
        return ""
    desc = _meta(page, "og:description", "twitter:description", "description")
    desc = re.sub(r"\s+", " ", desc).strip()
    if len(desc) < 60:
        lead = _lead_text(page)
        if len(lead) > len(desc):
            desc = lead
    return desc[:SUMMARY_MAX]


# 기사 내용이 아니라 '보안 점검 중' 같은 접속 확인 화면 글 → 요약으로 쓰지 않기
JUNK_SUM = re.compile(r"安全检查|安全檢查|安全检测|安全檢測|人机验证|人機驗證|正在检查|正在检测|Just a moment|Checking your browser|"
                      r"Enable JavaScript|보안 점검을 진행 중|접속 보안을 보장|네트워크 환경을 점검|"
                      r"关于我们 网站声明|网站地图 帮助|商城 订阅 数据|网上有害信息举报|Detailed price information for|"
                      r"The latest company information, including net asset|抱歉，我們並不支援你正使用的瀏覽器|"
                      r"쇼핑몰 구독 데이터 내 뉴스|회사 소개 웹사이트 성명", re.I)


def add_summaries(items, limit=120):
    """요약이 없는 기사에 한국어 요약 붙이기 (여러 개 동시에 가져옴)"""
    todo = [n for n in items if not n.get("sum") and n.get("sum_tried", 0) < 2 and n.get("url")][:limit]
    if not todo:
        return
    with ThreadPoolExecutor(max_workers=8) as ex:
        raw = list(ex.map(lambda n: fetch_summary(n["url"]), todo))
    # 같은 언론사의 여러 기사에 똑같은 문구가 붙으면 사이트 기본 소개문이라 버림
    dup = {}
    for n, d in zip(todo, raw):
        if d:
            dup.setdefault((n["source"], d), 0)
            dup[(n["source"], d)] += 1
    ok = 0
    for n, d in zip(todo, raw):
        if (d and dup[(n["source"], d)] == 1 and title_key(d) != title_key(n["title"])
                and len(d) >= 30 and not re.search(r"https?://", d) and not JUNK_SUM.search(d)):
            n["sum"] = translate_ko(d)
            ok += 1
        else:
            n["sum_tried"] = n.get("sum_tried", 0) + 1
    print(f"기사 요약: {ok}/{len(todo)}건 성공")


# ─────────────────────────────────────────────
# 기록 (중복 방지)
# ─────────────────────────────────────────────
_REL_CACHE = {}


def _rel_terms(theme):
    name = theme["name"]
    if name not in _REL_CACHE:
        terms = set()
        for key in ("kr", "en", "zh", "ja", "cn", "rel"):
            for w in theme.get(key, []):
                terms.add(w.lower())              # 검색어 전체 그대로 (쪼개면 "AI" 같은 흔한 단어까지 통과해서)
        _REL_CACHE[name] = sorted(terms)
    return _REL_CACHE[name]


# 관련 단어를 품고 있지만 뜻이 전혀 다른 말 (예: 'ダウ'(다우) ⊂ '水ダウ'(일본 예능), 'ダウンロード'(다운로드) / 'バイオ'(바이오) ⊂ 'バイオリン'(바이올린))
FALSE_FRIENDS = ["水ダウ", "水曜日のダウンタウン", "ダウンタウン", "ダウンロード", "ダウン", "バイオリン", "バイオハザード"]


def is_relevant(theme, title):
    """기사 제목에 테마 관련 단어가 있는지 (영어는 단어 단위로, 한·중·일은 글자 포함으로 확인)"""
    t = (title or "").lower()
    for ff in FALSE_FRIENDS:
        t = t.replace(ff.lower(), " ")
    for w in _rel_terms(theme):
        if re.fullmatch(r"[a-z0-9&.\- ]+", w):     # 영어·숫자: 단어 단위 (예: "dow" ≠ "down")
            if re.search(r"(?<![a-z0-9])" + re.escape(w) + r"(?![a-z])", t):   # 뒤에 숫자는 허용 (HBM4, SMR2)
                return True
        elif w in t:
            return True
    return False


def title_key(title):
    return re.sub(r"[^0-9a-z가-힣\u3040-\u30ff\u4e00-\u9fff\u3400-\u4dbf]", "", title.lower())[:80]


def load_state():
    try:
        with open(STATE_FILE, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) and "seen" in data else {"seen": {}}
    except Exception:
        return {"seen": {}}


def save_state(state):
    cutoff = time.time() - KEEP_DAYS * 86400
    state["seen"] = {k: v for k, v in state["seen"].items() if v >= cutoff}
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=0, sort_keys=True)


# ─────────────────────────────────────────────
# 휴대폰 알림
# ─────────────────────────────────────────────
def notify(title, message, click=None, actions=None, tags=None, priority=3, card=None):
    """신문처럼 보이는 알림 (newscard.py): 제목·본문 + 조선일보 명조체 신문 카드 그림."""
    import newscard
    return newscard.send(NTFY_TOPIC, title, message, click=click, tags=tags, priority=priority,
                         actions=actions, card=card)


# ─────────────────────────────────────────────
# 같은 소식 묶기 (화제성 = 같은 소식을 보도한 언론사 수)
# ─────────────────────────────────────────────
_STOP = {"the", "a", "an", "of", "to", "in", "on", "for", "and", "as", "at", "by", "is", "are",
         "with", "from", "after", "its", "it", "be", "will", "says", "say", "new", "over"}


def _stem(w):
    w = w[:-2] if w.endswith("'s") else w
    return w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w


def _words(title):
    return {_stem(w) for w in re.findall(r"[a-z0-9'가-힣\u3040-\u30ff\u4e00-\u9fff]+", title.lower())
            if w not in _STOP and len(w) > 1}


def _bigrams(title):
    s = re.sub(r"[^0-9a-z가-힣\u3040-\u30ff\u4e00-\u9fff\u3400-\u4dbf]", "", title.lower())
    return {s[i:i + 2] for i in range(len(s) - 1)}


_CJK = re.compile(r"[가-힣\u3040-\u30ff\u4e00-\u9fff]")


def same_story(a, b):
    ca, cb = bool(_CJK.search(a)), bool(_CJK.search(b))
    if ca and cb:
        # 한국어·중국어: 글자 2개씩 묶어서 비교
        ba, bb = _bigrams(a), _bigrams(b)
        return bool(ba and bb) and 2 * len(ba & bb) / (len(ba) + len(bb)) >= SIMILAR
    if ca != cb:
        return False
    # 영어: 단어로 비교 (짧은 단어·흔한 단어 제외)
    wa, wb = _words(a), _words(b)
    if min(len(wa), len(wb)) < 3:
        return False
    common = len(wa & wb)
    return common >= 3 and common / min(len(wa), len(wb)) >= 0.6


def cluster(items):
    """비슷한 제목끼리 묶기. items 는 최신순이어야 함 → 묶음의 첫 기사가 가장 최신"""
    groups = []
    for it in items:
        for g in groups:
            if any(same_story(it["title"], m["title"]) for m in g[:6]):
                g.append(it)
                break
        else:
            groups.append([it])
    return groups


def n_sources(group):
    return len({(m["source"] or m["link"]).lower() for m in group})


# ─────────────────────────────────────────────
# 뉴스 목록 페이지 만들기
# ─────────────────────────────────────────────
def esc(t):
    return (t or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def load_news():
    try:
        with open(NEWS_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def save_news(news):
    os.makedirs(os.path.dirname(NEWS_FILE), exist_ok=True)
    with open(NEWS_FILE, "w", encoding="utf-8") as f:
        json.dump(news, f, ensure_ascii=False, indent=0)


def _added(n):
    """기사가 봇에 들어온 시각 (레드닷·NEW 표시용)"""
    if n.get("added"):
        return int(n["added"])
    r = n.get("run", "")
    if r.isdigit() and len(r) == 12:
        try:
            return int(datetime.strptime(r, "%Y%m%d%H%M").replace(tzinfo=timezone.utc).timestamp())
        except Exception:
            pass
    return int(n.get("pub", 0))


def _pack(n, rkey):
    """페이지에 넣을 기사 정보 (짧은 이름으로 줄여서 페이지를 가볍게)"""
    d = {"s": n["show"], "so": n.get("source", ""), "tm": n.get("time", ""), "c": n.get("count", 1),
         "r": n.get("rk") or rkey.get(n["region"], "us"), "u": n.get("url") or n["link"], "p": int(n["pub"]), "a": _added(n)}
    if n["show"] != n["title"]:
        d["t"] = n["title"]
    if n.get("sum"):
        d["su"] = easy(n["sum"])
    return d


STATS_TAB = "📊 통계"
STATS_JS = r"""// ───────── 📊 통계 탭 ─────────
var ST = null, STLOAD = false;
S.sp = load('sp', 'yday'); S.qn = load('qn', ''); S.open = {};
function kdate(off){ var d = new Date(Date.now() + 9*3600e3 - off*86400e3); return d.toISOString().slice(0,10); }
function loadStats(){
  if(STLOAD) return; STLOAD = true;
  fetch(D.stats_url + '?t=' + Date.now(), {cache:'no-store'}).then(function(r){ return r.json(); })
    .then(function(j){ ST = j; if(D.themes[S.tab].stats) renderMain(); })
    .catch(function(){ ST = {err:1}; if(D.themes[S.tab].stats) renderMain(); });
}
function cnt(day, th){                     // 하루·테마의 뉴스 수 (국가 필터 반영) — 봇이 세기 전 날은 GDELT 원본으로 센 추정치(ST.hist)
  var src = (ST.days||{})[day] ? ST.days : ((ST.hist||{})[day] ? ST.hist : {});
  var v = (src[day]||{})[th] || {}, n = 0;
  for(var k in v){ if(S.region==='all' || k===S.region) n += v[k]; }
  return n;
}
// 분기 (2026-11-24 사용자 요청): 달력 분기(1~3월·4~6월·7~9월·10~12월), 바로 앞 분기와 비교
function qDays(y, n){ var out = [], a = Date.UTC(y, (n-1)*3, 1), b = Date.UTC(n===4 ? y+1 : y, n===4 ? 0 : n*3, 1), last = kdate(1);
  for(var t=a; t<b; t+=86400e3){ var d = new Date(t).toISOString().slice(0,10); if(d > last) break; out.push(d); } return out; }
function qList(){ var out = [], y = 2026, n = 1, ty = +kdate(1).slice(0,4), tn = Math.floor((+kdate(1).slice(5,7)-1)/3)+1;
  while(y < ty || (y === ty && n <= tn)){ out.push(y+'-'+n); n++; if(n > 4){ n = 1; y++; } } return out; }
function period(){                         // [이번 기간 날짜들, 비교할 이전 기간 날짜들, 이름]
  if(S.sp === 'q'){ var ql = qList(); if(ql.indexOf(S.qn) < 0) S.qn = ql[ql.length-1];
    var y = +S.qn.split('-')[0], n = +S.qn.split('-')[1], cur = qDays(y, n), full = qDays(y, n).length === Math.round((Date.UTC(n===4?y+1:y, n===4?0:n*3, 1) - Date.UTC(y,(n-1)*3,1))/86400e3);
    var py = n===1 ? y-1 : y, pn = n===1 ? 4 : n-1, prev = qDays(py, pn);
    if(!full) prev = prev.slice(0, cur.length);                       // 진행 중인 분기는 앞 분기도 같은 날 수만큼만 비교
    return [cur, prev, y+'년 '+n+'분기'+(full ? '' : ' (진행 중)')]; }
  var L = {today:[0,1,'오늘(진행 중)'], yday:[1,1,'어제'], w:[1,7,'최근 7일'], m:[1,30,'최근 30일'],
           h:[1,182,'최근 6개월'], y:[1,365,'최근 1년']}[S.sp] || [1,1,'어제'];
  var cur = [], prev = [];
  for(var i=0;i<L[1];i++){ cur.push(kdate(L[0]+i)); prev.push(kdate(L[0]+L[1]+i)); }
  return [cur, prev, L[2]];
}
function have(days){ var n=0; days.forEach(function(d){ if((ST.days||{})[d] || (ST.hist||{})[d]) n++; }); return n; }   // 기간 안에 실제로 모인 날 수
function firstDay(){ var k = Object.keys(ST.days||{}).sort(); return k[0] || ''; }
function sum(days, th){ var n=0; days.forEach(function(d){ n += cnt(d, th); }); return n; }
// 긍정·부정·중립 (2026-11-22~): [긍정, 부정, 중립, 판정 다름] — 낱말 판정과 AI 모델 판정이 같거나, 규칙(sentiment.RESOLVE)으로 정해진 기사를 셈
function scnt(d, th){ var o = (((ST.senti||{})[d])||{})[th] || {}, v = [0,0,0,0];
  for(var k in o){ if(S.region==='all' || k===S.region){ for(var i=0;i<4;i++) v[i] += o[k][i]||0; } } return v; }
function ssum(days, th){ var v = [0,0,0,0]; days.forEach(function(d){ var x = scnt(d, th); for(var i=0;i<4;i++) v[i] += x[i]; }); return v; }
function sentHtml(v){
  if(!(v[0]+v[1]+v[2]+v[3])) return '<span class="sent"></span>';
  return '<span class="sent" title="좋은 소식 '+v[0]+' · 나쁜 소식 '+v[1]+' · 그냥 소식 '+v[2]+' · 판단 엇갈림 '+v[3]+'">'+
    '<i class="s-p">'+v[0].toLocaleString()+'</i><i class="s-n">'+v[1].toLocaleString()+'</i><i class="s-u">'+v[2].toLocaleString()+'</i></span>';
}
// 1월~11/14 긍정·부정·중립 비율 (월별 표본 약 40건 · Claude 판정) — 그 기간은 기사 수를 믿을 수 없어 비율만
function mratio(months, th){
  var acc = [0,0,0], k = 0;
  months.forEach(function(m){ var o = (((ST.senti_month||{})[m])||{})[th] || {}, v = [0,0,0];
    for(var r in o){ if(S.region==='all' || r===S.region){ for(var i=0;i<3;i++) v[i] += o[r][i]||0; } }
    var n = v[0]+v[1]+v[2]; if(n >= 5){ for(var i=0;i<3;i++) acc[i] += v[i]/n; k++; } });
  return k ? [acc[0]/k, acc[1]/k, acc[2]/k, k] : null;
}
function monthRatio(days, f, rows){
  if(!ST.senti_month || !f) return '';
  var ms = []; days.forEach(function(d){ var m = d.slice(0,7); if(d < f && ms.indexOf(m) < 0 && ST.senti_month[m]) ms.push(m); });
  if(!ms.length) return '';
  ms.sort();
  var lab = function(m){ return m.slice(2).replace('-','.'); };
  var h = '<h3 class="mrh">🟢🔴⚪ '+lab(ms[0])+(ms.length>1?'~'+lab(ms[ms.length-1]):'')+' 좋은·나쁜·그냥 소식 비율</h3>'+
          '<p class="note">'+f.slice(5).replace('-','/')+' 전 기사는 달마다 테마별로 약 40개씩 다시 모아 Claude가 직접 읽었어요. 좋은·나쁜·그냥 소식이 <b>몇 %</b>였는지 보여 줘요.</p>';
  h += rows.map(function(r){ var v = mratio(ms, r.th); if(!v) return '';
    var p = Math.round(v[0]*100), n = Math.round(v[1]*100), u = Math.max(0, 100 - p - n);
    return '<div class="mrow"><span class="sn">'+esc(r.th)+'</span><span class="rbar"><i class="b-p" style="width:'+p+'%"></i><i class="b-n" style="width:'+n+'%"></i><i class="b-u" style="width:'+u+'%"></i></span>'+
      '<span class="rpct"><i class="s-p">'+p+'%</i><i class="s-n">'+n+'%</i><i class="s-u">'+u+'%</i></span></div>'; }).join('');
  return h;
}
// 화제·쟁점 테마 (관심도 = 위키백과 조회수·구글 트렌드를 테마마다 '자기 평소'와 비교한 배수) — attention.py / news_stats.apply_attn
function heatBg(x){
  if(x >= 1) return 'rgba(249,115,22,'+Math.min(1, 0.12 + (x-1)*0.9).toFixed(2)+')';
  return 'rgba(96,165,250,'+Math.min(0.85, (1-x)*1.6).toFixed(2)+')';
}
function attnHtml(days, rows){
  var A = ST.attn; if(!A || !A.heat) return '';
  var ms = []; days.forEach(function(d){ var m = d.slice(0,7); if(ms.indexOf(m) < 0) ms.push(m); });
  ms = ms.filter(function(m){ return A.months[m]; }).sort();
  if(!ms.length) return '';
  var lab = function(m){ return (+m.slice(5))+'월'; };
  var h = '<h3 class="mrh">🔥 화제·쟁점 테마 '+m2(ms[0])+(ms.length>1?'~'+m2(ms[ms.length-1]):'')+'</h3>'+
    '<p class="note">관심도 = 사람들이 그 테마를 얼마나 찾아봤는지예요 (위키백과 조회수'+(A.trends?', 구글 검색량':'')+'). 그 테마의 <b>평소보다 몇 배</b>였는지로 보여 줘요. 모든 테마가 다 같이 오르내린 건 빼고, <b>유독 더 뜬 것</b>만 봐요.<br>'+
    '<b>🔥 화제</b> = 관심이 평소의 1.2배 넘은 달 · <b>⚡ 쟁점</b> = 관심도 높고, 나쁜 소식도 평소보다 많았던 달 · 아래 기사는 그 달 예시예요</p>';
  // 달력판
  var ord = rows.map(function(r){ return r.th; }).filter(function(th){ return A.heat[th]; });
  h += '<div class="hmap"><div class="hrow hhead"><span class="sn"></span>'+ms.map(function(m){ return '<span class="hc">'+(+m.slice(5))+'</span>'; }).join('')+'</div>';
  h += ord.map(function(th){
    return '<div class="hrow"><span class="sn">'+esc(th)+'</span>'+ms.map(function(m){ var x = A.heat[th][m];
      return x == null ? '<span class="hc"></span>' : '<span class="hc" style="background:'+heatBg(x)+'" title="'+esc(th)+' · '+lab(m)+' · 평소의 '+x.toFixed(2)+'배">'+(x>=1.5?x.toFixed(1):'')+'</span>'; }).join('')+'</div>';
  }).join('');
  h += '<div class="hleg"><span class="hc" style="background:'+heatBg(0.6)+'"></span>평소보다 적음 <span class="hc" style="background:'+heatBg(1)+'"></span>평소 <span class="hc" style="background:'+heatBg(1.5)+'"></span>1.5배 <span class="hc" style="background:'+heatBg(2.1)+'"></span>2배 이상 (숫자 = 1.5배 이상)</div></div>';
  // 달별 화제·쟁점
  var mk = function(v){ return '<span class="hd s-'+(v[1]||'u')+'">'+esc(v[0])+'</span>'; };
  h += ms.slice().reverse().map(function(m, i){ var o = A.months[m];
    var hot = o.hot.map(function(r){ return '<li><b>🔥 '+esc(r.th)+'</b> <span class="hx">평소의 '+r.x.toFixed(1)+'배 · 가장 뜨거웠던 주 '+r.peak.slice(5).replace('-','/')+'~ ('+r.px.toFixed(1)+'배)</span>'+
      (r.heads.length ? '<div class="hds">'+r.heads.map(mk).join('')+'</div>' : '')+'</li>'; }).join('');
    var iss = o.issue.map(function(r){ return '<li><b>⚡ '+esc(r.th)+'</b> <span class="hx">관심 '+r.x.toFixed(1)+'배 · 나쁜 소식 <b class="s-n">'+r.neg+'%</b> (평소 '+r.avg+'%)</span>'+
      (r.heads.length ? '<div class="hds">'+r.heads.map(mk).join('')+'</div>' : '')+'</li>'; }).join('');
    return '<details class="hmon"'+(i===0?' open':'')+'><summary>'+m.slice(0,4)+'년 '+lab(m)+' <span class="hx">화제 '+o.hot.length+' · 쟁점 '+o.issue.length+'</span></summary>'+
      (hot ? '<ul>'+hot+'</ul>' : '<p class="hx">평소보다 크게 뜬 테마가 없었어요</p>')+(iss ? '<ul>'+iss+'</ul>' : '')+'</details>';
  }).join('');
  return h;
}
function m2(m){ return m.slice(2).replace('-','.'); }
// 최근 7일 급상승 (11/15부터 실제로 센 기사 수)
function risingHtml(){
  var A = ST.attn; if(!A) return '';
  var h = '<h3 class="mrh">🚀 이번 주 갑자기 늘어난 테마</h3>';
  if(!A.rising || !A.rising.length)
    return h + '<p class="note">최근 7일 기사 수를 그 전 7일과 비교해요. 2주치가 모이는 <b>11/29</b>부터 보여요.</p>';
  return h + '<p class="note">최근 7일 기사 수가 그 전 7일의 몇 배인지예요 (봇이 직접 센 숫자)</p>' + A.rising.map(function(r){
    return '<div class="mrow"><span class="sn">'+esc(r[0])+'</span><span class="hx">'+r[3].toLocaleString()+' → <b>'+r[2].toLocaleString()+'</b>건</span><b class="'+(r[1]>=1?'s-n':'s-u')+'" style="margin-left:auto">×'+r[1].toFixed(2)+'</b></div>'; }).join('');
}
// 🇺🇸 미국 ↔ 🇰🇷 한국 (2026-11-24 사용자: 한국 시장은 미국을 많이 따라간다 → 미국 위주로)
function rcnt(day, th, rk){ var src = (ST.days||{})[day] ? ST.days : ((ST.hist||{})[day] ? ST.hist : {}); return (((src[day]||{})[th]||{})[rk]) || 0; }
function weeksOf(days){ var d = days.slice().sort(), out = []; for(var i=0;i<d.length;i+=7) out.push(d.slice(i, i+7)); return out.filter(function(w){ return w.length >= 4; }); }
function corr(a, b){ var n = a.length; if(n < 4) return null; var ma=0, mb=0; for(var i=0;i<n;i++){ ma+=a[i]; mb+=b[i]; } ma/=n; mb/=n;
  var sab=0, saa=0, sbb=0; for(var i=0;i<n;i++){ sab+=(a[i]-ma)*(b[i]-mb); saa+=(a[i]-ma)*(a[i]-ma); sbb+=(b[i]-mb)*(b[i]-mb); }
  return (saa && sbb) ? sab/Math.sqrt(saa*sbb) : null; }
function usKr(th, days){
  days = days.filter(function(d){ return (ST.days||{})[d] || (ST.hist||{})[d]; });   // 자료 없는 날(0)은 빼야 상관이 부풀지 않음
  var W = weeksOf(days), u = W.map(function(w){ var n=0; w.forEach(function(d){ n += rcnt(d, th, 'us'); }); return n*7/w.length; }),
      k = W.map(function(w){ var n=0; w.forEach(function(d){ n += rcnt(d, th, 'kr'); }); return n*7/w.length; });
  return {u:u, k:k, w:W, c:corr(u, k)};
}
function usKrChart(th){
  var r = usKr(th, period()[0]); if(r.u.length < 4) return '';
  var avg = function(a){ var s=0; a.forEach(function(x){ s+=x; }); return s/a.length || 1; }, au = avg(r.u), ak = avg(r.k);
  var U = r.u.map(function(x){ return x/au; }), K = r.k.map(function(x){ return x/ak; });
  var mx = Math.max.apply(null, U.concat(K).concat([1.5])), W = chartW(), H = 96, n = U.length;
  var pt = function(a){ return a.map(function(v,i){ return (i*(W/(n-1))).toFixed(1)+','+(H-14-(v/mx)*(H-24)).toFixed(1); }).join(' '); };
  var y1 = (H-14-(1/mx)*(H-24)).toFixed(1);
  var c = r.c == null ? '' : ' · 따라가는 정도 <b>'+r.c.toFixed(2)+'</b> ('+(r.c >= .5 ? '많이 따라감' : r.c >= .25 ? '조금 따라감' : '따로 움직임')+')';
  return '<div class="dt">🇺🇸 미국 vs 🇰🇷 한국 주마다 기사 수 (각자 평소 = 1)'+c+'</div>'+
    '<svg class="bars" viewBox="0 0 '+W+' '+H+'" role="img" aria-label="'+esc(th)+' 미국 한국 비교">'+
    '<line x1="0" y1="'+y1+'" x2="'+W+'" y2="'+y1+'" stroke="var(--line)" stroke-dasharray="3 3"/>'+
    '<polyline points="'+pt(U)+'" fill="none" stroke="#60a5fa" stroke-width="2"/>'+
    '<polyline points="'+pt(K)+'" fill="none" stroke="#f472b6" stroke-width="2"/>'+
    '<text x="0" y="'+(H-2)+'" class="ax">'+r.w[0][0].slice(5).replace('-','/')+'</text><text x="'+W+'" y="'+(H-2)+'" class="ax" text-anchor="end">'+r.w[n-1][r.w[n-1].length-1].slice(5).replace('-','/')+'</text>'+
    '<text x="0" y="9" class="ax"><tspan fill="#60a5fa">━ 미국</tspan>  <tspan fill="#f472b6">━ 한국</tspan></text></svg>';
}
function syncHtml(days){
  var rows = (ST.themes||[]).map(function(th){ var r = usKr(th, days); return {th:th, c:r.c, u:r.u.reduce(function(a,b){return a+b;},0)}; })
                            .filter(function(r){ return r.c != null; }).sort(function(a,b){ return b.c - a.c; });
  if(!rows.length) return '';
  return '<h3 class="mrh">🇺🇸→🇰🇷 한국 뉴스가 미국 뉴스를 따라가는 정도</h3>'+
    '<p class="note">미국 기사가 늘 때 한국 기사도 같이 늘었는지 봐요. <b>1에 가까우면 많이 따라가고, 0이면 상관없어요.</b> 높은 테마는 미국 뉴스만 봐도 한국 분위기를 짐작할 수 있어요. 위 목록에서 테마 줄을 누르면 두 선을 겹친 그래프가 나와요.</p>'+
    rows.map(function(r){ var w = Math.max(0, r.c)*100, col = r.c >= .5 ? '#60a5fa' : r.c >= .25 ? '#93c5fd' : 'var(--sub)';
      return '<div class="mrow"><span class="sn">'+esc(r.th)+'</span><span class="rbar"><i style="width:'+w.toFixed(0)+'%;background:'+col+'"></i></span>'+
        '<span class="rpct" style="width:96px">'+r.c.toFixed(2)+' '+(r.c >= .5 ? '많이 따라감' : r.c >= .25 ? '조금' : '따로')+'</span></div>'; }).join('');
}
// 참고 메모 접기: 노란 메모가 있으면 '📝 참고 (N)' 제목 하나로 접어 둠 (누르면 펼침, 펼친 상태는 기억)
function notesBox(W){
  if(!W) return '';
  var n = (W.match(/class="warn"/g) || []).length;
  return '<details class="notes"'+(load('notes_open', '') === '1' ? ' open' : '')+' ontoggle="save(\'notes_open\', this.open ? \'1\' : \'\')">'+
         '<summary>📝 참고 <span class="hx">'+n+'개 · 어림한 숫자, 자료가 있는 기간 안내 (누르면 열려요)</span></summary>'+W+'</details>';
}
// ❓ 보는 법 (2026-11-24 사용자: 초등학생도 이해하기 쉽게)
function helpBox(){
  return '<details class="notes help"'+(load('help_open', '1') === '1' ? ' open' : '')+' ontoggle="save(\'help_open\', this.open ? \'1\' : \'0\')">'+
    '<summary>❓ 보는 법 <span class="hx">(누르면 접혀요)</span></summary><ul class="helpl">'+
    '<li><b>숫자</b> = 그 기간에 나온 기사 수예요. 많을수록 사람들이 많이 다룬 테마예요.</li>'+
    '<li>순위 옆 <b style="color:#f87171">▲</b> = 바로 전 기간보다 순위가 올랐어요. <b style="color:#60a5fa">▼</b> = 내려갔어요.</li>'+
    '<li>숫자 옆 <b>▲▼%</b> = 바로 전 기간보다 기사가 몇 % 늘었는지 줄었는지예요.</li>'+
    '<li><span style="color:#4ade80">●</span>좋은 소식 <span style="color:#f87171">●</span>나쁜 소식 <span style="color:#a8a29e">●</span>그냥 소식 기사 수예요.</li>'+
    '<li><b>≈ 어림한 숫자</b> = 정확히 센 게 아니라 어림잡은 숫자예요. 자세한 건 📝 참고를 눌러 보세요.</li>'+
    '<li>테마 줄을 누르면 큰 그래프가 열려요.</li></ul></details>';
}
function capped(days, th){
  var c = ST.capped || {}, hit = false;
  days.forEach(function(d){ (c[d]||[]).forEach(function(s){ var p = s.split('|');
    if(p[0]===th && (S.region==='all' || p[1]===S.region)) hit = true; }); });
  return hit;
}
function byN(a,b){ return b.n - a.n || (a.th < b.th ? -1 : 1); }        // 많은 순 (같으면 이름순으로 고정)
function ranks(rows, ok){                  // 이전 기간 순위 (r.pr) — 이전 기간 자료가 없으면 표시 안 함
  rows.forEach(function(r){ r.pr = null; });
  if(!ok) return;
  rows.slice().sort(function(a,b){ return b.p - a.p || (a.th < b.th ? -1 : 1); }).forEach(function(r, i){ r.pr = i; });
}
function mv(r, i){                         // 순위 변동: 🔺 빨강 몇 계단 오름 · 🔻 파랑 몇 계단 내림
  if(r.pr === null) return '<span class="mv"></span>';                       // 비교할 이전 기간 자료 없음
  if(!r.n && !r.p) return '<span class="mv same" title="두 기간 모두 0건">-</span>';
  var d = r.pr - i;
  if(d > 0) return '<span class="mv up" title="이전 기간 '+(r.pr+1)+'위 → '+d+'계단 상승">▲<i class="gap"></i>'+d+'</span>';
  if(d < 0) return '<span class="mv dn" title="이전 기간 '+(r.pr+1)+'위 → '+(-d)+'계단 하락">▼<i class="gap"></i>'+(-d)+'</span>';
  return '<span class="mv same" title="순위 그대로 ('+(i+1)+'위)">-</span>';   // 변동 없음
}
function chg(n, p, hc, hp){
  if(hp === 0) return '<span class="chg">·</span>';          // 비교할 이전 기간 자료가 아직 없음
  if(hc && hp && hc !== hp){ n = n/hc; p = p/hp; }            // 모인 날 수가 다르면 하루 평균끼리 비교
  if(!p) return n ? '<span class="chg">신규</span>' : '';
  var pct = Math.round((n-p)/p*100);
  if(pct > 0) return '<span class="chg up">▲'+pct+'%</span>';
  if(pct < 0) return '<span class="chg dn">▼'+(-pct)+'%</span>';
  return '<span class="chg">–</span>';
}
function spark(th, days){                  // 최근 14일 흐름 (작은 선)
  var vals = []; for(var i=days-1;i>=0;i--) vals.push(cnt(kdate(i+1), th));
  var mx = Math.max.apply(null, vals.concat([1])), w = 64, h = 20;
  var pts = vals.map(function(v,i){ return (i*(w/(days-1))).toFixed(1)+','+(h-2-(v/mx)*(h-4)).toFixed(1); }).join(' ');
  return '<svg class="spark" viewBox="0 0 '+w+' '+h+'" width="'+w+'" height="'+h+'" aria-hidden="true"><polyline points="'+pts+'" fill="none" stroke="var(--acc)" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/></svg>';
}
function chartW(){                        // 그래프 폭 = 실제 화면 폭 (늘려 붙이지 않아야 글자가 안 찌그러짐)
  var w = ($('main') && $('main').clientWidth) || 360;
  return Math.max(260, Math.round(w - 44));
}
var _cw = 0, _rt = 0;                     // 화면을 돌리거나 창 크기가 바뀌면 그래프를 새 폭으로 다시 그림
window.addEventListener('resize', function(){
  clearTimeout(_rt); _rt = setTimeout(function(){
    var w = chartW(); if(w !== _cw && D.themes[S.tab] && D.themes[S.tab].stats && document.querySelector('.bars')) renderMain(); _cw = w; }, 200);
});
function detail(th){                       // 30일(또는 6개월·1년은 주별) 막대 그래프 + 나라별 구성
  var vals = [], labels = [], wk = (S.sp==='h' || S.sp==='y' || S.sp==='q'), PD = period()[0].slice().sort(), NB = wk ? Math.ceil(PD.length/7) : 30, nowLbl = wk ? (S.sp==='q' ? '분기 끝' : '이번 주') : '오늘';
  if(wk){ for(var w=0; w<NB; w++){ var ch = PD.slice(w*7, w*7+7), v = 0; ch.forEach(function(d){ v += cnt(d, th); });
            vals.push(v); labels.push(ch[0].slice(5).replace('-','/')+'~'+ch[ch.length-1].slice(5).replace('-','/')); } }
  else for(var i=29;i>=0;i--){ var d = kdate(i); vals.push(cnt(d, th)); labels.push(d.slice(5).replace('-','/')); }
  var mx = Math.max.apply(null, vals.concat([1])), W = chartW(), H = 110, bw = W/NB;
  var bars = vals.map(function(v,i){
    var bh = Math.max(v ? 2 : 0, (v/mx)*(H-30)), x = i*bw + 1, y = H-14-bh;
    return '<g class="bar"><rect x="'+x.toFixed(1)+'" y="0" width="'+(bw-2).toFixed(1)+'" height="'+(H-14)+'" fill="transparent"/>'+
      '<rect x="'+x.toFixed(1)+'" y="'+y.toFixed(1)+'" width="'+(bw-2).toFixed(1)+'" height="'+bh.toFixed(1)+'" rx="'+(wk?1:2)+'" fill="var(--acc)"'+(i===NB-1?' opacity=".55"':'')+'/>'+
      '<title>'+labels[i]+(i===NB-1?' ('+nowLbl+', 진행 중)':'')+' · '+v.toLocaleString()+'건</title></g>';
  }).join('');
  var axis = '<text x="0" y="'+(H-2)+'" class="ax">'+labels[0]+'</text><text x="'+W+'" y="'+(H-2)+'" class="ax" text-anchor="end">'+nowLbl+'</text>'+
             '<line x1="0" y1="'+(H-14)+'" x2="'+W+'" y2="'+(H-14)+'" stroke="var(--line)"/>'+
             '<text x="0" y="9" class="ax">최대 '+mx.toLocaleString()+'건'+(wk?' (1주)':'')+'</text>';
  if(wk) axis = axis.replace('>'+labels[0]+'<', '>'+labels[0].split('~')[0]+'<');
  var P = period(), parts = D.regions.map(function(r){
    var n = 0; P[0].forEach(function(d){ var src = (ST.days||{})[d] ? ST.days : (ST.hist||{}); n += ((src[d]||{})[th]||{})[r.k] || 0; }); return [r, n];
  }).filter(function(x){ return x[1] > 0; }).sort(function(a,b){ return b[1]-a[1]; });
  var pm = parts.length ? parts[0][1] : 1;
  var rows = parts.map(function(x){
    return '<div class="crow"><span class="cl">'+esc(x[0].l)+'</span><span class="cb"><i style="width:'+Math.max(2, x[1]/pm*100)+'%"></i></span><span class="cn">'+x[1].toLocaleString()+'</span></div>';
  }).join('') || '<div class="note">이 기간 기사 없음</div>';
  return '<div class="det"><div class="dt">'+(wk ? (S.sp==='q' ? period()[2] : '최근 '+(S.sp==='h'?'6개월':'1년'))+' 주별 뉴스 수' : '최근 30일 하루 뉴스 수')+(S.region==='all'?'':' · '+esc(RL[S.region]))+'</div>'+
    '<svg class="bars" viewBox="0 0 '+W+' '+H+'" role="img" aria-label="'+esc(th)+' 뉴스 수 그래프">'+bars+axis+'</svg>'+
    (wk ? usKrChart(th) : '')+
    '<div class="dt">'+esc(P[2])+' 나라별 기사 수</div>'+rows+'</div>';
}
function renderStats(t){
  var h = '<h2>📊 테마별 뉴스 통계</h2>';
  h += '<div class="seg sm">' + [['d','📊 일별 집계'],['l','📈 장기 추이 (2021~)']].map(function(x){
    return '<button data-sm="'+x[0]+'" class="'+(S.sm===x[0]?'on':'')+'">'+x[1]+'</button>'; }).join('') + '</div>';
  if(S.sm === 'l') return renderLong(h);
  if(!ST){ loadStats(); $('main').innerHTML = h + '<p class="none">통계를 불러오는 중…</p>'; return; }
  if(ST.err || !ST.days){ $('main').innerHTML = h + '<p class="none">아직 모인 통계가 없어요. 1시간마다 모이니 잠시 후 다시 확인해 주세요.</p>'; return; }
  var P = period();
  if(S.sp==='yday' && !Object.keys((ST.days||{})[P[0][0]]||{}).length){ S.sp = 'today'; P = period(); }
  h += '<p class="note">제목에 테마 단어가 들어간 기사 수예요. 1시간마다 새로 세요. 같은 기사는 한 번만 세요. · 마지막으로 센 시각 '+esc(ST.updated||'')+'</p>';
  h += helpBox();
  h += '<div class="seg sp">' + [['yday','어제'],['today','오늘'],['w','7일'],['m','30일'],['q','분기'],['h','6개월'],['y','1년']].map(function(x){
    return '<button data-sp="'+x[0]+'" class="'+(S.sp===x[0]?'on':'')+'">'+x[1]+'</button>'; }).join('') + '</div>';
  if(S.sp === 'q') h += '<div class="seg qn">' + qList().map(function(q){
    return '<button data-qn="'+q+'" class="'+(S.qn===q?'on':'')+'">'+(+q.split('-')[1])+'분기</button>'; }).join('') + '</div>';
  var hc = have(P[0]), hp = have(P[1]), f = firstDay();
  var rows = (ST.themes||[]).map(function(th){ return {th:th, n:sum(P[0], th), p:sum(P[1], th), cap:capped(P[0], th), s:ssum(P[0], th)}; })
                            .sort(byN);
  var W = '';                                 // 노란 참고 메모는 모아서 접어 둠 (2026-11-24 사용자 요청)
  if(S.sp === 'today'){                      // 오늘(진행 중)은 어제 하루 전체가 아니라 '어제 같은 시각까지'와 비교
    var td = P[0][0], ys = (ST.snap||{})[P[1][0]] || {}, tk = Object.keys((ST.snap||{})[td] || {}).sort().pop() || (ST.updated||'').slice(6);
    var yk = Object.keys(ys).filter(function(k){ return k <= tk; }).sort().pop();
    if(yk){ rows.forEach(function(r){ var v = ys[yk][r.th] || {}, n = 0; for(var k in v){ if(S.region==='all' || k===S.region) n += v[k]; } r.p = n; });
            rows.forEach(function(r){ r.pr = undefined; }); hp = 1;
            W += '<div class="warn">🕐 오늘은 아직 안 끝났어요. 그래서 ▲▼는 어제 하루 전체가 아니라 <b>어제 '+yk+'까지</b> 센 수와 비교해요. (오늘은 '+esc(tk)+'까지 셈)</div>'; }
    else { hp = 0; W += '<div class="warn">🕐 오늘은 아직 안 끝났어요. 어제 같은 시각 기록이 아직 없어서, ▲▼는 내일부터 보여요.</div>'; }
  }
  ranks(rows, hp > 0);
  var ST0 = [0,0,0,0]; rows.forEach(function(r){ for(var i=0;i<4;i++) ST0[i] += r.s[i]; });
  var ss = ST.senti_since || '', se = (ST.senti_est||[]).slice().sort();
  if(se.length && se[0] < ss) ss = se[0];                     // 지난주는 표본으로 추정한 값이 들어 있음
  var est = P[0].filter(function(d){ return se.indexOf(d) >= 0; }).length;
  var xf = P[0].filter(function(d){ return (ST.xfill||[]).indexOf(d) >= 0; });
  var mx = rows.length ? Math.max(1, rows[0].n) : 1, total = 0; rows.forEach(function(r){ total += r.n; });
  h += '<div class="tot">'+esc(P[2])+(S.region==='all'?' · 전체 나라':' · '+esc(RL[S.region]))+' · 총 <b>'+total.toLocaleString()+'</b>건 <span class="chgnote">'+(hp ? '(▲▼ = 바로 전 기간과 비교)' : '')+'</span></div>';
  var p0 = P[0].slice().sort()[0];             // 기간 첫날 (최근 N일은 날짜가 거꾸로 들어 있음)
  if(ss && p0 && p0 < ss && (ST0[0]+ST0[1]+ST0[2]+ST0[3]))
    W += '<div class="warn">🟢🔴⚪ 좋은·나쁜·그냥 소식은 '+ss.slice(5).replace('-','/')+'부터 세기 시작했어요. 그 전 기사에는 이 표시가 없어요. (기사 수는 다 있어요)</div>';
  if(ss && !(ST0[0]+ST0[1]+ST0[2]+ST0[3]))
    W += '<div class="warn">🟢🔴⚪ 좋은·나쁜·그냥 소식은 '+ss.slice(5).replace('-','/')+'부터 세기 시작했어요. 이 기간에는 아직 없어요.</div>';
  if(ST0[0]+ST0[1]+ST0[2]+ST0[3])
    h += '<div class="tot sentot">'+sentHtml(ST0)+' <span class="chgnote">좋은 소식 · 나쁜 소식 · 그냥 소식 (판단이 엇갈린 '+ST0[3].toLocaleString()+'건은 빼고)</span></div>';
  if(xf.length && (ST0[0]+ST0[1]+ST0[2]+ST0[3]))
    W += '<div class="warn">≈ '+xf.map(function(d){ return d.slice(5).replace('-','/'); }).join(', ')+'의 기사 일부는 판단이 엇갈렸어요. 그래서 Claude가 비슷한 기사를 직접 읽고 나눈 비율로 <b>어림한 숫자</b>예요.</div>';
  if(est && (ST0[0]+ST0[1]+ST0[2]+ST0[3]))
    W += '<div class="warn">≈ 이 기간 중 <b>'+est+'일</b>('+se[0].slice(5).replace('-','/')+'~'+se[se.length-1].slice(5).replace('-','/')+')은 기사 제목이 남아 있지 않아요. 그래서 하루에 테마마다 기사 약 40개를 다시 모아 읽고, 그 비율로 <b>어림한 숫자</b>예요.</div>';
  var hd = P[0].filter(function(d){ return (ST.hist||{})[d]; }).length;
  if(hd)
    W += '<div class="warn">≈ 이 기간 중 <b>'+hd+'일</b>('+(ST.hist_span||['',''])[0].slice(5).replace('-','/')+'~'+(ST.hist_span||['',''])[1].slice(5).replace('-','/')+')은 봇이 세기 전이에요. 그래서 <b>전 세계 뉴스를 모아 두는 곳(GDELT)</b>의 기사 제목을 봇과 같은 방법으로 셌어요. 그다음 '+
         '봇이 직접 센 날('+(ST.hist_ov||['',''])[0].slice(5).replace('-','/')+'~'+(ST.hist_ov||['',''])[1].slice(5).replace('-','/')+')과 크기를 맞춘 <b>어림한 숫자</b>예요. 나라 구분도 대략이에요.</div>';
  var de = ST.days_est || [], nde = de.length ? P[0].filter(function(d){ return d >= de[0] && d <= de[1]; }).length : 0;
  if(nde)
    W += '<div class="warn">≈ 이 기간 중 <b>'+nde+'일</b>('+de[0].slice(5).replace('-','/')+'~'+de[1].slice(5).replace('-','/')+')은 1시간마다 세기 전이에요. 구글 뉴스로 다시 센 뒤 크기를 맞춘 <b>어림한 숫자</b>예요.</div>';
  if(P[0].length > 1 && hc < P[0].length)
    W += '<div class="warn">⚠️ 기사 수는 '+((ST.hist_span||[])[0] || f).slice(5).replace('-','/')+'부터 있어요. 그래서 이 기간은 '+P[0].length+'일 중 <b>'+hc+'일치</b>만 있어요.'+(ST.hist_span ? '' : ' 날이 지나면 저절로 채워져요.')+
         (hp ? '' : ' 그 전 기간 자료가 없어서 ▲▼는 아직 안 보여요.')+'</div>';
  h += notesBox(W);
  h += rows.map(function(r, i){
    var open = S.open[r.th];
    return '<div class="srow'+(open?' open':'')+'" data-th="'+esc(r.th)+'">'+
      '<div class="sline">'+mv(r, i)+'<span class="rk">'+(i+1)+'</span><span class="sn">'+esc(r.th)+'</span>'+
      '<span class="sb"><i style="width:'+Math.max(r.n?2:0, r.n/mx*100)+'%"></i></span>'+
      '<span class="sc">'+r.n.toLocaleString()+(r.cap?'+':'')+'</span>'+sentHtml(r.s)+chg(r.n, r.p, hc, hp)+spark(r.th, 14)+'</div>'+
      (open ? detail(r.th) : '') + '</div>';
  }).join('');
  h += monthRatio(P[0], f, rows);
  if(S.sp==='q' || S.sp==='h' || S.sp==='y') h += syncHtml(P[0]);
  if(S.sp==='q' || S.sp==='h' || S.sp==='y') h += attnHtml(P[0], rows);
  if(S.sp==='w' || S.sp==='m') h += risingHtml();
  h += '<footer>· 순위 옆 <span style="color:#f87171">▲</span> = 바로 전 기간보다 순위가 올랐어요, <span style="color:#60a5fa">▼</span> = 내려갔어요 (숫자 = 몇 칸)<br>· 막대 = 기사 수. 오른쪽 작은 선 = 최근 14일 동안 늘었는지 줄었는지. 줄을 누르면 큰 그래프와 나라별 숫자가 나와요<br>'+
       '· 숫자 오른쪽 <span style="color:#4ade80">●</span>좋은 소식 <span style="color:#f87171">●</span>나쁜 소식 <span style="color:#a8a29e">●</span>그냥 소식 = 기사 제목을 단어 사전과 무료 AI가 따로 읽고 정해요. 둘의 생각이 다르면 Claude가 만든 규칙으로 정하고, 정반대로 엇갈리면 빼요. 빼 둔 기사는 Claude가 다시 읽고 고쳐요<br>'+
       '· 숫자 옆 + = 기사가 너무 많아서 다 못 셌을 수도 있다는 뜻이에요 (구글 뉴스는 한 번에 100개까지만 보여 줘요)<br>'+
       '· 숫자 옆 ▲▼% = 바로 전 기간보다 기사가 몇 % 늘었는지 줄었는지 (오늘은 어제 같은 시각까지와 비교 · 모인 날 수가 다르면 하루 평균끼리 비교)<br>'+
       '· 봇은 '+esc(f)+'부터 1시간마다 직접 셌어요 (첫날은 일부만 셌어요)'+(ST.hist_span ? ' · 그 전('+esc(ST.hist_span[0])+'~)은 어림한 숫자예요' : '')+' · 2년치까지 보관해요</footer>';
  $('main').innerHTML = h;
}
document.addEventListener('click', function(e){
  var b = e.target.closest('.seg.sp button');
  if(b){ S.sp = b.dataset.sp; save('sp', S.sp); renderMain(); return; }
  var qb = e.target.closest('.seg.qn button');
  if(qb){ S.qn = qb.dataset.qn; save('qn', S.qn); renderMain(); return; }
  var r = e.target.closest('.srow .sline');
  if(r){ var th = (r.parentNode.dataset.l ? 'L' : '') + r.parentNode.dataset.th; S.open[th] = !S.open[th]; renderMain(); }
});
// ───────── 📈 장기 추이 (2021.1~, GDELT) ─────────
var HI = null, HILOAD = false;
S.sm = load('sm', 'd'); S.lp = load('lp', 'all'); S.ly = load('ly', 0);
if(S.lp === 'ly') S.lp = 'yr';          // 예전 '작년' 버튼 → 연도별
function loadHist(){
  if(HILOAD) return; HILOAD = true;
  fetch(D.history_url + '?t=' + Date.now(), {cache:'no-store'}).then(function(r){ return r.json(); })
    .then(function(j){ HI = j; prepHist(); if(D.themes[S.tab].stats) renderMain(); })
    .catch(function(){ HI = {err:1}; if(D.themes[S.tab].stats) renderMain(); });
}
function dIdx(s){ return Math.round((Date.parse(s+'T00:00:00Z') - Date.parse(HI.since+'T00:00:00Z'))/86400e3); }
function iDate(i){ return new Date(Date.parse(HI.since+'T00:00:00Z') + i*86400e3).toISOString().slice(0,10); }
function prepHist(){                       // 달 경계(배열 위치) 미리 계산
  if(!HI || !HI.s || !HI.end) return;
  HI.n = dIdx(HI.end) + 1; HI.months = []; HI.av = [];
  for(var i=0;i<HI.n;i++){ var ok = false;      // GDELT 자료가 있는 날 (서버가 멈춰 통째로 빠진 날은 false)
    for(var t in HI.s){ for(var k in HI.s[t]){ if(HI.s[t][k][i] != null){ ok = true; break; } } if(ok) break; }
    HI.av.push(ok); }
  var y = +HI.since.slice(0,4), m = +HI.since.slice(5,7), ey = +HI.end.slice(0,4), em = +HI.end.slice(5,7);
  while(y < ey || (y === ey && m <= em)){
    var a = dIdx(y+'-'+('0'+m).slice(-2)+'-01'), ny = m===12 ? y+1 : y, nm = m===12 ? 1 : m+1;
    var b = Math.min(HI.n, dIdx(ny+'-'+('0'+nm).slice(-2)+'-01'));
    HI.months.push({y:y, m:m, a:a, b:b, full: b - a === dIdx(ny+'-'+('0'+nm).slice(-2)+'-01') - a});
    y = ny; m = nm;
  }
}
function hsum(th, a, b, rk){               // [a, b) 날짜 칸의 합 (국가 필터 반영) · 자료 없는 날(null)은 건너뜀
  var s = (HI.s||{})[th] || {}, n = 0;
  for(var k in s){ if(rk ? k !== rk : !(S.region==='all' || k===S.region)) continue;
    var arr = s[k]; for(var i=Math.max(0,a); i<Math.min(b, arr.length); i++) if(arr[i] != null) n += arr[i]; }
  return n;
}
function avn(a, b){ var n=0; for(var i=Math.max(0,a); i<Math.min(b, HI.n); i++) if(HI.av[i]) n++; return n; }   // 자료 있는 날 수
function years(){ var a = [], y0 = +HI.since.slice(0,4), ty = +HI.end.slice(0,4); for(var y=ty-1; y>=y0; y--) a.push(y); return a; }   // 다 지난 해 (최근 먼저)
function pickYear(){ var ys = years(); return ys.indexOf(S.ly) >= 0 ? S.ly : (ys[0] || +HI.end.slice(0,4)); }
function lperiod(){                        // [이번 a,b] [비교 a,b 또는 null] 이름
  var M = HI.months, last = M[M.length-1], lf = last.full ? M.length-1 : M.length-2, ty = +HI.end.slice(0,4);
  if(S.lp === 'lm' && lf >= 0){ var x = M[lf], p = M[lf-1];
    return [[x.a, x.b], p ? [p.a, p.b] : null, x.y+'년 '+x.m+'월', '지난달과 비교']; }
  if(S.lp === 'ty'){ var a = dIdx(ty+'-01-01'), pa = dIdx((ty-1)+'-01-01'), len = HI.n - a;
    return [[a, HI.n], pa >= 0 ? [pa, pa+len] : null, ty+'년 (1월 1일~'+HI.end.slice(5).replace('-','/')+')', '작년 같은 때와 비교']; }
  if(S.lp === 'yr'){ var yy = pickYear(), ya = Math.max(0, dIdx(yy+'-01-01')), yb = Math.min(HI.n, dIdx((yy+1)+'-01-01')), pa = dIdx((yy-1)+'-01-01');
    return [[ya, yb], pa >= 0 ? [pa, ya] : null, yy+'년 전체', yy-1+'년과 비교']; }
  return [[0, HI.n], null, HI.since.slice(0,7).replace('-','.')+' ~ '+HI.end.replace(/-/g,'.')+' 전체', ''];
}
function mspark(th){                       // 달별 흐름 (작은 선, 진행 중인 달은 빼고)
  var M = HI.months.filter(function(x){ return x.full; }), vals = M.map(function(x){ var d = avn(x.a, x.b); return d ? hsum(th, x.a, x.b)/d : 0; });
  if(vals.length < 2) return '';
  var mx = Math.max.apply(null, vals.concat([1])), w = 64, h = 20;
  var pts = vals.map(function(v,i){ return (i*(w/(vals.length-1))).toFixed(1)+','+(h-2-(v/mx)*(h-4)).toFixed(1); }).join(' ');
  return '<svg class="spark" viewBox="0 0 '+w+' '+h+'" width="'+w+'" height="'+h+'" aria-hidden="true"><polyline points="'+pts+'" fill="none" stroke="var(--acc)" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/></svg>';
}
function ldetail(th){                      // 달별 막대 + 나라별 구성
  var M = HI.months, dn = M.map(function(x){ return avn(x.a, x.b); });
  var vals = M.map(function(x, i){ return dn[i] ? hsum(th, x.a, x.b)/dn[i] : 0; });   // 하루 평균 (자료 빠진 날 영향 없게)
  var mx = Math.max.apply(null, vals.concat([1])), W = chartW(), H = 120, bw = W/M.length;
  var bars = vals.map(function(v,i){
    var x = M[i], bh = Math.max(v ? 2 : 0, (v/mx)*(H-32)), bx = i*bw + 1, y = H-14-bh;
    return '<g class="bar"><rect x="'+bx.toFixed(1)+'" y="0" width="'+(bw-2).toFixed(1)+'" height="'+(H-14)+'" fill="transparent"/>'+
      '<rect x="'+bx.toFixed(1)+'" y="'+y.toFixed(1)+'" width="'+(bw-2).toFixed(1)+'" height="'+bh.toFixed(1)+'" rx="2" fill="var(--acc)"'+(x.full?'':' opacity=".55"')+'/>'+
      '<title>'+x.y+'년 '+x.m+'월'+(x.full?'':' (진행 중)')+' · 하루 평균 '+Math.round(v).toLocaleString()+'건 · 한 달 '+hsum(th, x.a, x.b).toLocaleString()+'건'+
      (dn[i] < x.b - x.a ? ' (자료 '+dn[i]+'일치)' : '')+'</title></g>';
  }).join('');
  var ticks = M.map(function(x,i){ return x.m===1 ? '<line x1="'+(i*bw).toFixed(1)+'" y1="'+(H-14)+'" x2="'+(i*bw).toFixed(1)+'" y2="'+(H-9)+'" stroke="var(--sub)"/>'+
      '<text x="'+(i*bw+2).toFixed(1)+'" y="'+(H-1)+'" class="ax">'+x.y+'</text>' : ''; }).join('');
  var axis = ticks + '<line x1="0" y1="'+(H-14)+'" x2="'+W+'" y2="'+(H-14)+'" stroke="var(--line)"/>'+
             '<text x="0" y="9" class="ax">최대 하루 평균 '+Math.round(mx).toLocaleString()+'건</text>';
  var P = lperiod(), parts = D.regions.filter(function(r){ return (HI.regions||[]).indexOf(r.k) >= 0; }).map(function(r){
    return [r, hsum(th, P[0][0], P[0][1], r.k)]; }).filter(function(x){ return x[1] > 0; }).sort(function(a,b){ return b[1]-a[1]; });
  var pm = parts.length ? parts[0][1] : 1;
  var rows = parts.map(function(x){
    return '<div class="crow"><span class="cl">'+esc(x[0].l)+'</span><span class="cb"><i style="width:'+Math.max(2, x[1]/pm*100)+'%"></i></span><span class="cn">'+x[1].toLocaleString()+'</span></div>';
  }).join('') || '<div class="note">이 기간 기사 없음</div>';
  return '<div class="det"><div class="dt">달별 하루 평균 뉴스 수 ('+HI.since.slice(0,4)+'년 1월~)'+(S.region==='all'?'':' · '+esc(RL[S.region]))+'</div>'+
    '<svg class="bars" viewBox="0 0 '+W+' '+H+'" role="img" aria-label="'+esc(th)+' 달별 뉴스 수">'+bars+axis+'</svg>'+
    '<div class="dt">'+esc(P[2])+' 나라별 기사 수</div>'+rows+'</div>';
}
function renderLong(h){
  if(!HI){ loadHist(); $('main').innerHTML = h + '<p class="none">장기 추이를 불러오는 중…</p>'; return; }
  if(HI.err || !HI.s || !HI.months || !HI.months.length){ $('main').innerHTML = h + '<p class="none">장기 추이를 아직 받는 중이에요. 처음 한 번은 몇 시간 걸려요. 조금 뒤에 다시 열어 주세요.</p>'; return; }
  if(S.region === 'world'){ $('main').innerHTML = h + '<p class="none">장기 추이는 나라별(한국·미국·중국·대만·홍콩·일본·싱가포르)로만 셀 수 있어요. 위에서 \'전체\'나 다른 나라를 골라 주세요.</p>'; return; }
  var P = lperiod();
  h += '<p class="note">전 세계 뉴스를 모아 두는 곳(GDELT)의 자료예요. 기사 본문에 테마 단어가 나온 기사 수예요. 일주일에 한 번 새로 받아요 · '+esc(HI.end.slice(5).replace('-','/'))+'까지 · 마지막 업데이트 '+esc(HI.updated||'')+'</p>';
  var W = '';
  if(!HI.complete) W += '<div class="warn">⏳ '+HI.since.slice(0,4)+'년 1월부터 자료를 아직 받는 중이에요. 다 받기 전에는 일부 칸이 0이나 빈칸이에요. 하루쯤 걸려요. (봇이 알아서 이어 받아요)</div>';
  h += '<div class="seg lp">' + [['all','전체'],['lm','지난달'],['ty','올해'],['yr','연도별']].map(function(x){
    return '<button data-lp="'+x[0]+'" class="'+(S.lp===x[0]?'on':'')+'">'+x[1]+'</button>'; }).join('') + '</div>';
  if(S.lp === 'yr') h += '<div class="seg ly">' + years().slice().reverse().map(function(y){   // 옛날 → 최근 순서로 (기본 선택은 최근 해)
    return '<button data-ly="'+y+'" class="'+(pickYear()===y?'on':'')+'">'+y+'</button>'; }).join('') + '</div>';
  var dc = avn(P[0][0], P[0][1]), dp = P[1] ? avn(P[1][0], P[1][1]) : 0, span = P[0][1] - P[0][0];
  if(span - dc > 0) W += '<div class="warn">ℹ️ 이 기간 중 '+(span-dc)+'일은 자료가 비어 있어요 ('+span+'일 중 '+dc+'일치만 있음). 그래서 합계가 그만큼 적어요. ▲▼는 하루 평균끼리 비교해요.</div>';
  h += notesBox(W);
  var rows = (HI.themes||[]).map(function(th){ return {th:th, n:hsum(th, P[0][0], P[0][1]), p: P[1] ? hsum(th, P[1][0], P[1][1]) : null}; })
                            .sort(byN);
  ranks(rows, !!P[1] && dp > 0);
  var mx = rows.length ? Math.max(1, rows[0].n) : 1, total = 0; rows.forEach(function(r){ total += r.n; });
  h += '<div class="tot">'+esc(P[2])+(S.region==='all'?' · 7개 나라':' · '+esc(RL[S.region]))+' · 총 <b>'+total.toLocaleString()+'</b>건 <span class="chgnote">'+(P[1]?'('+P[3]+')':'')+'</span></div>';
  h += rows.map(function(r, i){
    var open = S.open['L'+r.th];
    return '<div class="srow'+(open?' open':'')+'" data-th="'+esc(r.th)+'" data-l="1">'+
      '<div class="sline">'+mv(r, i)+'<span class="rk">'+(i+1)+'</span><span class="sn">'+esc(r.th)+'</span>'+
      '<span class="sb"><i style="width:'+Math.max(r.n?2:0, r.n/mx*100)+'%"></i></span>'+
      '<span class="sc">'+r.n.toLocaleString()+'</span>'+(r.p===null ? '<span class="chg"></span>' : chg(r.n, r.p, dc, dp))+mspark(r.th)+'</div>'+
      (open ? ldetail(r.th) : '') + '</div>';
  }).join('');
  h += '<footer>· 순위 옆 <span style="color:#f87171">▲</span>/<span style="color:#60a5fa">▼</span> = 비교 기간(지난달·작년 같은 때·지난해)보다 순위가 몇 칸 올랐는지 내렸는지<br>· 오른쪽 작은 선 = '+HI.since.slice(0,4)+'년 1월부터 달마다 늘었는지 줄었는지. 줄을 누르면 달별 그래프와 나라별 숫자가 나와요<br>'+
       '· 일별 집계와 세는 방법이 달라요. 두 화면의 숫자 크기는 비교하지 말고, 오르내리는 흐름만 보세요<br>'+
       '· 외국 기사는 GDELT가 영어로 바꿔 둔 것을 영어 단어로 세요 · 자료가 빠진 날은 0이 아니라 빈칸이에요</footer>';
  $('main').innerHTML = h;
}
document.addEventListener('click', function(e){
  var b = e.target.closest('.seg.lp button');
  if(b){ S.lp = b.dataset.lp; save('lp', S.lp); renderMain(); return; }
  var yb = e.target.closest('.seg.ly button');
  if(yb){ S.ly = +yb.dataset.ly; save('ly', S.ly); renderMain(); return; }
  var m = e.target.closest('.seg.sm button');
  if(m){ S.sm = m.dataset.sm; save('sm', S.sm); renderMain(); return; }
}, true);
"""
STATS_CSS = r""".seg{display:flex;gap:4px;margin:6px 4px 10px}.seg button{flex:1;min-width:0;border:1px solid var(--line);background:transparent;color:var(--sub);border-radius:8px;padding:7px 0;font:inherit;font-size:12.5px;white-space:nowrap}
.seg.ly{margin-top:-4px}.seg.ly button{padding:5px 0;font-size:12px}.seg.ly button.on{background:var(--card2);border-color:var(--acc);color:var(--text);font-weight:600}
.seg.sm{margin-bottom:8px}.seg.sm button{padding:9px 0;font-size:13px}.seg.sm button.on{background:var(--card2);border-color:var(--acc);color:var(--text)}
.notes{margin:0 4px 10px}.helpl{margin:4px 0 0;padding:8px 10px 8px 26px;border-radius:8px;background:var(--card2);font-size:12.5px;line-height:1.6;color:var(--text)}.helpl li{margin:2px 0}.notes summary{cursor:pointer;font-size:13px;color:var(--sub);padding:6px 10px;border-radius:8px;background:rgba(250,204,21,.08);list-style:none}.notes summary::-webkit-details-marker{display:none}.notes summary:before{content:"▸ ";}.notes[open] summary:before{content:"▾ ";}.notes[open] summary{margin-bottom:6px}.notes .warn{margin:0 0 6px}.warn{margin:0 4px 10px;padding:8px 10px;border-radius:8px;background:rgba(250,204,21,.08);color:var(--sub);font-size:12.5px;line-height:1.5}.warn b{color:var(--text)}
.seg button.on{background:var(--acc);border-color:var(--acc);color:#1f1e1d;font-weight:600}
.tot{margin:2px 4px 10px;color:var(--sub);font-size:13px}.tot b{color:var(--text)}.chgnote{font-size:11px}
.srow{background:var(--card);border-radius:12px;margin:6px 0;padding:10px 12px;cursor:pointer}.srow.open{background:var(--card2)}
.sline{display:flex;align-items:center;gap:8px}
.rk{width:18px;color:var(--sub);font-size:12px;text-align:right;flex:none}
.mv .gap{display:inline-block;width:3px}.mv{width:30px;flex:none;font-size:11px;font-weight:600;text-align:left;font-variant-numeric:tabular-nums;margin-right:-4px}.mv.up{color:#f87171}.mv.dn{color:#60a5fa}.mv.same{color:#a8a29e;font-size:15px;font-weight:700;line-height:1;padding-left:3px}
.sn{width:86px;flex:none;font-size:14px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.sb{flex:1;height:10px;background:rgba(255,255,255,.05);border-radius:5px;overflow:hidden;min-width:30px}.sb i{display:block;height:100%;background:var(--acc);border-radius:0 4px 4px 0}
.sc{width:54px;flex:none;text-align:right;font-size:14px;font-variant-numeric:tabular-nums}
.sent{flex:none;display:flex;gap:4px;font-size:10.5px;font-variant-numeric:tabular-nums;width:104px;justify-content:flex-start}.sent i{font-style:normal;white-space:nowrap}
.sent i::before{content:'●';font-size:8px;margin-right:1px;vertical-align:1px}.s-p::before{color:#4ade80}.s-n::before{color:#f87171}.s-u::before{color:#a8a29e}
.hmap{margin:6px 0 10px;overflow-x:auto}.hrow{display:flex;align-items:center;gap:2px;padding:1px 0}.hrow .sn{width:92px;flex:none;font-size:12px}.hc{flex:1;min-width:18px;height:18px;border-radius:3px;background:var(--card2);font-size:9.5px;line-height:18px;text-align:center;color:var(--text);font-variant-numeric:tabular-nums}.hhead .hc{background:none;color:var(--sub);font-size:10px}.hleg{display:flex;flex-wrap:wrap;align-items:center;gap:4px 6px;font-size:10.5px;color:var(--sub);margin-top:6px}.hleg .hc{flex:none;width:14px;height:12px;min-width:0}.hmon{border-bottom:1px solid var(--line);padding:6px 2px}.hmon summary{cursor:pointer;font-size:13.5px;font-weight:600}.hmon ul{margin:6px 0 4px;padding-left:4px;list-style:none}.hmon li{margin:6px 0;font-size:13px}.hx{color:var(--sub);font-size:11.5px;font-weight:400}.hds{display:flex;flex-direction:column;gap:2px;margin:3px 0 0 18px}.hd{font-size:11.5px;line-height:1.35}.hd:before{content:"· "}.hd.s-p:before{content:"🟢 "}.hd.s-n:before{content:"🔴 "}.hd.s-u:before{content:"⚪ "}.hd{color:var(--text)!important}@media(max-width:520px){.hrow .sn{width:74px;font-size:11px}.hc{min-width:0}}.mrh{font-size:14px;margin:18px 0 4px}.mrow{display:flex;align-items:center;gap:8px;padding:5px 2px;border-bottom:1px solid var(--line)}.mrow .sn{width:92px;flex:none;font-size:13px}.rbar{flex:1;display:flex;height:8px;border-radius:4px;overflow:hidden;background:var(--card2)}.rbar i{display:block;height:100%}.b-p{background:#4ade80}.b-n{background:#f87171}.b-u{background:#a8a29e}.rpct{flex:none;display:flex;gap:6px;font-size:11px;font-variant-numeric:tabular-nums;width:132px}.rpct i{font-style:normal}@media(max-width:520px){.rpct{width:auto;flex-direction:column;gap:0;font-size:9.5px;line-height:1.15}.mrow .sn{width:74px}}.sentot{margin-top:-4px}.sentot .sent{display:inline-flex;font-size:12px;gap:8px;width:auto}
@media(max-width:520px){.srow .spark{display:none}.srow .sent{flex-direction:column;gap:0;font-size:9.5px;line-height:1.15;width:36px}}
.chg{width:48px;flex:none;text-align:right;font-size:11.5px;color:var(--sub)}.chg.up{color:#f87171}.chg.dn{color:#60a5fa}
.spark{flex:none}
.det{margin-top:10px;padding-top:10px;border-top:1px solid var(--line)}
.dt{color:var(--sub);font-size:12px;margin:6px 0 4px}
.bars{width:100%;height:auto;display:block}.bars .ax{fill:var(--sub);font-size:10px}.bars .bar:hover rect+rect{opacity:.8}
.crow{display:flex;align-items:center;gap:8px;margin:3px 0;font-size:12.5px}.cl{width:86px;flex:none}.cb{flex:1;height:8px;background:rgba(255,255,255,.05);border-radius:4px;overflow:hidden}
.cb i{display:block;height:100%;background:var(--acc);opacity:.8;border-radius:0 3px 3px 0}.cn{width:50px;text-align:right;flex:none;font-variant-numeric:tabular-nums}
@media(max-width:400px){.spark{display:none}.sn{width:74px}}
"""


def build_pages(news, run_id, updated):
    by_theme = {BREAKING_NAME: [], GLOBAL_BREAKING_NAME: []}
    by_theme.update({t["name"]: [] for t in THEMES})
    brk = sorted(load_breaking().get("items", []), key=lambda n: -n["pub"])
    rk = {r["label"]: r["key"] for r in REGIONS}
    news = [n for n in brk + list(news)
            if any(is_trusted(k, n.get("source", ""), n.get("src_url") or n.get("url", ""))
                   for k in (["us", "world"] if n.get("theme") == BREAKING_NAME else [rk.get(n["region"], "")]))]
    brk_names = (BREAKING_NAME, GLOBAL_BREAKING_NAME)
    for n in news:
        by_theme.setdefault(n["theme"], []).append(n)
    etfs = {t["name"]: t.get("etfs", "") for t in THEMES}
    etfs[BREAKING_NAME] = etfs[GLOBAL_BREAKING_NAME] = ""
    rkey = {r["label"]: r["key"] for r in REGIONS}

    # ① 예쁜 페이지 (GitHub Pages) — 탭을 눌러야 그 테마 뉴스가 보이고, 새 뉴스가 있으면 탭에 레드닷
    data = {
        "updated": updated,
        "regions": [{"k": r["key"], "l": r["label"]} for r in REGIONS],
        "themes": [{"name": STATS_TAB, "note": "", "stats": True, "items": []}] + [{"name": name,
                    "note": ("평일 12분마다 확인 · 여러 언론이 동시에 보도한 큰 소식 · 휴대폰 알림"
                             if name == BREAKING_NAME else
                             "한국·중국·대만·홍콩·일본·싱가포르·세계 · 여러 언론이 동시에 보도했거나 언론사가 속보로 표시한 소식"
                             if name == GLOBAL_BREAKING_NAME else (f"보유: {etfs[name]}" if etfs.get(name) else "")),
                    "breaking": name in brk_names,
                    "items": [_pack(n, rkey) for n in items]}
                   for name, items in by_theme.items()],
        "auto": {r["label"]: v for r in REGIONS for k, v in load_sources().get("auto", {}).items()
                 if k == r["key"] and v},
        "breaking_url": f"https://raw.githubusercontent.com/{REPO}/main/breaking.json",
        "show": SHOW_PER_THEME,
        "stats_url": f"https://raw.githubusercontent.com/{REPO}/main/stats.json",
        "history_url": f"https://raw.githubusercontent.com/{REPO}/main/history.json",
    }
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html = """<!DOCTYPE html>
<html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#262624">
<title>투자 테마별 뉴스</title>
<style>
@font-face{font-family:'ChosunIlboMyungjo';src:url('https://cdn.jsdelivr.net/gh/projectnoonnu/noonfonts_one@1.0/Chosunilbo_myungjo.woff') format('woff');font-weight:normal;font-display:swap}
:root{color-scheme:dark;--bg:#262624;--card:#30302e;--card2:#3a3a37;--text:#faf9f5;--sub:#a6a39a;--line:#3e3e3a;--acc:#d97757;--red:#ef4444}
*{box-sizing:border-box}[hidden]{display:none!important}
body{margin:0;background:var(--bg);color:var(--text);font:15px/1.55 'ChosunIlboMyungjo',Georgia,"Noto Serif KR",serif;-webkit-font-smoothing:antialiased}
.wrap{max-width:760px;margin:auto}
header{padding:20px 16px 8px}
h1{font:600 22px/1.3 'ChosunIlboMyungjo',Georgia,serif;margin:0 0 4px}
.upd{color:var(--sub);font-size:12.5px}
/* 테마 탭 */
.tabs{position:sticky;top:0;z-index:3;background:rgba(38,38,36,.96);backdrop-filter:blur(8px);border-bottom:1px solid var(--line)}
.tabrow{display:flex;gap:8px;overflow-x:auto;padding:12px 16px 10px;scrollbar-width:none}.tabrow::-webkit-scrollbar{display:none}
.tab{position:relative;flex:none;padding:9px 15px;border-radius:12px;border:1px solid var(--line);background:var(--card);
  color:var(--sub);font:inherit;font-size:14px;cursor:pointer}
.tab b{margin-left:5px;color:var(--sub);font-weight:400;font-size:12px}
.tab.on{background:var(--acc);border-color:var(--acc);color:#1f1e1d;font-weight:600}.tab.on b{color:#1f1e1d}
.dot{position:absolute;top:-3px;right:-3px;width:11px;height:11px;border-radius:50%;background:var(--red);border:2px solid var(--bg)}
/* 정렬·국가 */
.ctrl{display:flex;gap:6px;overflow-x:auto;padding:0 16px 10px;scrollbar-width:none}.ctrl::-webkit-scrollbar{display:none}
.ctrl button{flex:none;border:1px solid var(--line);background:transparent;color:var(--sub);border-radius:8px;padding:5px 11px;font:inherit;font-size:12.5px}
.ctrl button.on{background:var(--card2);border-color:var(--card2);color:var(--text)}
.ctrl .sep{flex:none;width:1px;background:var(--line);margin:2px 4px}
main{padding:6px 12px 48px}
h2{font:600 19px/1.3 'ChosunIlboMyungjo',Georgia,serif;margin:16px 4px 2px}
.note{margin:0 4px 10px;color:var(--sub);font-size:12px}
.none{color:var(--sub);margin:24px 4px;text-align:center}
.card{display:block;background:var(--card);border-radius:12px;padding:12px 14px;margin:8px 0;color:var(--text);text-decoration:none;transition:background .15s}
.card:hover{background:var(--card2)}.card:active{opacity:.75}
.meta{color:var(--sub);font-size:12px}
.title{font-weight:500;margin-top:3px}
.orig{color:var(--sub);font-size:12px;margin-top:3px}
.new{margin-left:4px;color:var(--red);font-size:11px;font-weight:700;letter-spacing:.3px}
.hot{display:inline-block;margin-right:6px;padding:0 6px;border-radius:4px;background:rgba(217,119,87,.16);color:var(--acc);font-weight:600}
.hot.big{background:var(--acc);color:#1f1e1d}
.newbar{display:block;width:100%;margin:2px 0 6px;padding:9px;border:0;border-radius:10px;background:rgba(239,68,68,.14);color:#fca5a5;font:inherit;font-size:13px;text-align:left}
.more{display:block;width:100%;margin:4px 0 0;padding:10px;border:1px dashed var(--line);border-radius:12px;background:transparent;color:var(--sub);font:inherit;font-size:13px}
footer{margin:36px 4px 0;padding-top:14px;border-top:1px solid var(--line);color:var(--sub);font-size:12px;line-height:1.7}
footer b{color:var(--text);font-weight:600}
/* 요약 창 */
#dim{position:fixed;inset:0;background:rgba(0,0,0,.55);z-index:5}
#sheet{position:fixed;left:0;right:0;bottom:0;z-index:6;max-width:760px;margin:auto;max-height:82vh;overflow-y:auto;
  background:var(--card);border-radius:16px 16px 0 0;padding:10px 18px calc(18px + env(safe-area-inset-bottom));box-shadow:0 -8px 30px rgba(0,0,0,.4)}
.grab{width:38px;height:4px;border-radius:2px;background:var(--line);margin:0 auto 12px}
.s-title{font-size:17px;font-weight:600;margin:4px 0 2px;line-height:1.45}
.s-label{margin:16px 0 4px;color:var(--acc);font-size:12px;font-weight:700;letter-spacing:.5px}
.s-sum{font-size:15px;line-height:1.75}.s-sum.empty{color:var(--sub);font-size:13.5px}
.s-btns{display:flex;gap:8px;margin-top:20px}
.s-btns a{flex:1;display:flex;align-items:center;justify-content:center;text-align:center;padding:11px 6px;border-radius:10px;font:inherit;font-size:13.5px;line-height:1.3;text-decoration:none;
  background:var(--acc);color:#1f1e1d;font-weight:600}
.s-btns a.cl{background:transparent;border:1px solid var(--acc);color:var(--acc)}
.s-close button{width:100%;margin-top:8px;padding:11px;border-radius:10px;background:transparent;border:1px solid var(--line);color:var(--sub);font:inherit;font-size:14px}
.s-cnote{margin-top:8px;color:var(--sub);font-size:11.5px;text-align:center}
#toast{position:fixed;left:50%;bottom:28px;transform:translateX(-50%);z-index:9;max-width:90%;padding:10px 16px;border-radius:10px;background:#faf9f5;color:#1f1e1d;font-size:13.5px;box-shadow:0 6px 20px rgba(0,0,0,.4)}
__STATS_CSS__</style></head><body>
<div class="wrap">
<header><h1>📰 투자 테마별 뉴스</h1><div class="upd" id="upd"></div></header>
</div>
<div class="tabs"><div class="wrap">
  <div class="tabrow" id="tabs"></div>
  <div class="ctrl" id="ctrl"></div>
</div></div>
<div class="wrap"><main id="main"></main></div>
<div id="dim" onclick="closeSheet()" hidden></div>
<div id="sheet" role="dialog" aria-modal="true" hidden>
  <div class="grab"></div>
  <div id="s-meta" class="meta"></div>
  <div id="s-title" class="s-title"></div>
  <div id="s-orig" class="orig"></div>
  <div class="s-label">요약</div>
  <div id="s-sum" class="s-sum"></div>
  <div class="s-btns"><a id="s-go" target="_blank" rel="noopener" onclick="closeSheet()">원문 보기 ↗</a><a id="s-cs" class="cl" target="_blank" rel="noopener" onclick="askAI(this)">✦ 원문 + Gemini 요약</a><a id="s-ct" class="cl" target="_blank" rel="noopener" onclick="askAI(this)">✦ 원문 + Gemini 쉬운 번역</a></div>
  <div class="s-close"><button onclick="closeSheet()">닫기</button></div>
  <div id="s-cnote" class="s-cnote">✦ 버튼: 요청 문장이 복사되고 원문이 열려요 → 크롬에서 측면 버튼 길게 → Gemini의 「이 페이지에 관해 질문하기」 → 붙여넣기 → 보내기 (기사 전체를 읽어요)</div>
<div id="toast" hidden></div>
</div>
<script id="data" type="application/json">__DATA__</script>
<script>
var D = JSON.parse(document.getElementById('data').textContent);
var RL = {}; D.regions.forEach(function(r){ RL[r.k] = r.l; });
function $(id){ return document.getElementById(id); }
function esc(t){ return String(t==null?'':t).replace(/[&<>"]/g, function(c){ return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]; }); }
// 휴대폰에 기억해 두는 값 (마지막 탭, 탭별로 마지막에 본 시각, 정렬, 국가)
function load(k, d){ try { var v = localStorage.getItem('nb_'+k); return v===null ? d : JSON.parse(v); } catch(e){ return d; } }
function save(k, v){ try { localStorage.setItem('nb_'+k, JSON.stringify(v)); } catch(e){} }
var S = { tab: (D.themes[0] && D.themes[0].stats && D.themes.length > 1) ? 1 : 0, seen: load('seen', null), sort: load('sort', 'c'), region: load('region', 'all'), shown: D.show, prev: {} };
function newest(t){ var m = 0; t.items.forEach(function(n){ if(n.a > m) m = n.a; }); return m; }
if(S.seen === null){ S.seen = {}; D.themes.forEach(function(t){ S.seen[t.name] = newest(t); }); save('seen', S.seen); }  // 처음 방문: 레드닷 없이 시작
(function(){ var nm = load('tabname', ''); D.themes.forEach(function(t, i){ if(t.name === nm) S.tab = i; }); })();  // 마지막에 본 탭 (이름으로 기억)
if(location.hash && /^#t\\d+$/.test(location.hash)) S.tab = +location.hash.slice(2);
if(location.hash === '#stats') D.themes.forEach(function(t, i){ if(t.stats) S.tab = i; });
if(S.tab >= D.themes.length) S.tab = D.themes.length > 1 ? 1 : 0;
// 통계 탭은 나라 선택을 따로 기억 (기본 = 미국 · 2026-11-24 사용자 요청: 미국 위주로) — 뉴스 탭의 나라 선택과 섞이지 않게
function regKey(){ return (D.themes[S.tab] && D.themes[S.tab].stats) ? 'sregion' : 'region'; }
function regLoad(){ S.region = load(regKey(), regKey()==='sregion' ? 'us' : 'all'); }
regLoad();

function visible(t){
  return t.items.filter(function(n){ return S.region==='all' || n.r===S.region; });
}
function sorted(list, breaking){
  var k = breaking ? 'p' : S.sort;
  return list.slice().sort(function(x,y){
    var c = y.c - x.c, p = y.p - x.p; return k==='c' ? (c||p) : (p||c);
  });
}
function renderTabs(){
  $('tabs').innerHTML = D.themes.map(function(t, i){
    var sn = S.seen[t.name] || 0;           // 지금 고른 나라에서 보이는 기사 중 새 기사가 있을 때만 (0개인데 레드닷 뜨던 문제)
    var dot = i !== S.tab && !t.stats && visible(t).some(function(n){ return n.a > sn; });
    return '<button class="tab'+(i===S.tab?' on':'')+'" onclick="openTab('+i+')">'+esc(t.name)+
           (t.stats ? '' : '<b>'+visible(t).length+'</b>')+(dot?'<span class="dot" title="새 뉴스"></span>':'')+'</button>';
  }).join('');
  var on = $('tabs').children[S.tab]; if(on && on.scrollIntoView) on.scrollIntoView({block:'nearest', inline:'center'});
}
function renderCtrl(){
  var br = D.themes[S.tab].breaking || D.themes[S.tab].stats;
  var h = '';
  if(!br){
    h += '<button class="'+(S.sort==='c'?'on':'')+'" onclick="setSort(\\'c\\')">🔥 화제순</button>';
    h += '<button class="'+(S.sort==='p'?'on':'')+'" onclick="setSort(\\'p\\')">🕒 최신순</button><span class="sep"></span>';
  }
  h += '<button class="'+(S.region==='all'?'on':'')+'" onclick="setRegion(\\'all\\')">전체</button>';
  D.regions.forEach(function(r){
    h += '<button class="'+(S.region===r.k?'on':'')+'" onclick="setRegion(\\''+r.k+'\\')">'+esc(r.l)+'</button>';
  });
  $('ctrl').innerHTML = h;
}
function card(n, prev){
  var hot = n.c > 1 ? '<span class="hot'+(n.c>=5?' big':'')+'">🔥 언론 '+n.c+'곳</span>' : '';
  var isNew = prev && n.a > prev ? ' <span class="new">NEW</span>' : '';
  return '<a class="card" href="'+esc(n.u)+'" target="_blank" rel="noopener" data-s="'+esc(n.su||'')+'" data-so="'+esc(n.so)+'">'+
    '<div class="meta">'+hot+esc(RL[n.r]||'')+' · '+esc(n.so)+' · '+esc(n.tm)+isNew+'</div>'+
    '<div class="title">'+esc(n.s)+'</div>'+(n.t?'<div class="orig">'+esc(n.t)+'</div>':'')+'</a>';
}
function renderMain(){
  if(D.themes[S.tab].stats){ renderStats(D.themes[S.tab]); return; }
  var t = D.themes[S.tab], list = sorted(visible(t), t.breaking), prev = S.prev[t.name] || 0;
  var h = '<h2>'+esc(t.name)+'</h2>' + (t.note ? '<p class="note">'+esc(t.note)+'</p>' : '');
  var fresh = prev ? list.filter(function(n){ return n.a > prev; }).length : 0;
  if(S.onlyNew){                                // '새 기사만 보기' 중
    list = list.filter(function(n){ return n.a > prev; });
    h += '<button class="newbar" onclick="onlyNew(false)">🆕 새 기사 '+list.length+'개만 보는 중 · 전체 보기</button>';
  } else if(fresh && !t.breaking){              // 새 기사가 정렬 때문에 아래로 밀려도 바로 찾을 수 있게
    h += '<button class="newbar" onclick="onlyNew(true)">🆕 새 기사 '+fresh+'개 · 새 기사만 보기</button>';
  }
  if(!list.length) h += '<p class="none">'+(S.region==='all' ? '최근 ' + (t.breaking?'속보':'기사') + ' 없음' : esc(RL[S.region])+' 기사 없음')+'</p>';
  h += list.slice(0, S.shown).map(function(n){ return card(n, prev); }).join('');
  var extra = list.length - S.shown;
  if(extra > 0) h += '<button class="more" onclick="more()">더보기 ▾  ('+extra+'개 더)</button>';
  else if(S.shown > D.show) h += '<button class="more" onclick="less()">접기 ▴</button>';
  var auto = Object.keys(D.auto);
  h += '<footer>업데이트 '+esc(D.updated)+' · 최근 3일 · 믿을 만한 언론사 기사만 · 기사를 누르면 한국어 요약 → 원문 보기<br>'+
       '🔥 언론 N곳 = 같은 소식을 보도한 언론사 수예요 (많을수록 큰 소식) · <span style="color:var(--red)">●</span> = 새 뉴스'+
       '<br><br><b>봇이 스스로 추가한 언론사</b> (큰 언론사보다 먼저 보도하고, 큰 언론사도 따라 보도한 소식이 많은 곳 · 최근 14일)'+
       (auto.length ? auto.map(function(k){ return '<div>'+esc(k)+': '+esc(D.auto[k].join(', '))+'</div>'; }).join('') : '<div>아직 없음</div>')+
       '</footer>';
  $('main').innerHTML = h;
}
function openTab(i){
  var t = D.themes[i];
  S.tab = i; S.shown = D.show; S.onlyNew = false; save('tabname', t.name); regLoad();
  if(!(t.name in S.prev)) S.prev[t.name] = S.seen[t.name] || 0;     // 이 탭에서 NEW 로 보여줄 기준
  S.seen[t.name] = Math.max(S.seen[t.name] || 0, newest(t)); save('seen', S.seen);  // 탭에 들어오면 레드닷 지움
  history.replaceState(null, '', t.stats ? '#stats' : '#t'+i);
  renderTabs(); renderCtrl(); renderMain(); window.scrollTo(0, 0);
}
function setSort(k){ S.sort = k; save('sort', k); S.shown = D.show; renderCtrl(); renderMain(); }
function setRegion(k){ S.region = k; save(regKey(), k); S.shown = D.show; renderTabs(); renderCtrl(); renderMain(); }
function more(){ S.shown += 20; renderMain(); }
function onlyNew(on){ S.onlyNew = on; S.shown = D.show; renderMain(); }
function less(){ S.shown = D.show; renderMain(); window.scrollTo(0, 0); }
$('upd').textContent = '업데이트 ' + D.updated + ' · 탭을 눌러 테마별 뉴스 보기';

// 🚨 미국 속보 · 🌏 해외 속보는 페이지를 새로 올리지 않아도 최신 내용을 바로 가져옴
function refreshBreaking(){
  if(!window.fetch) return;
  fetch(D.breaking_url + '?t=' + Date.now(), {cache:'no-store'}).then(function(r){ return r.json(); }).then(function(b){
    var all = b.items || [];
    D.themes.forEach(function(t, i){
      if(!t.breaking) return;
      var items = all.filter(function(n){ return n.theme === t.name; }).map(function(n){
        var d = {s:n.show, so:n.source||'', tm:n.time||'', c:n.count||1, r:n.rk||'us', u:n.url||n.link, p:Math.floor(n.pub), a:Math.floor(n.added||n.pub)};
        if(n.show !== n.title) d.t = n.title; if(n.sum) d.su = n.sum; return d;
      });
      if(!items.length && t.items.length) return;
      t.items = items;
      if(S.tab === i){ S.seen[t.name] = Math.max(S.seen[t.name]||0, newest(t)); save('seen', S.seen); renderMain(); }
    });
    renderTabs();
  }).catch(function(){});
}
__STATS_JS__
openTab(S.tab);
refreshBreaking();
setInterval(refreshBreaking, 5 * 60 * 1000);
document.addEventListener('visibilitychange', function(){ if(!document.hidden) refreshBreaking(); });

// 기사를 누르면 먼저 한국어 요약 → 원문 볼지 선택
document.addEventListener('click', function(e){
  var c = e.target.closest('a.card'); if(!c) return;
  if(e.ctrlKey||e.metaKey||e.shiftKey) return;
  e.preventDefault();
  $('s-meta').innerHTML = c.querySelector('.meta').innerHTML;
  $('s-title').textContent = c.querySelector('.title').textContent;
  var o = c.querySelector('.orig'); $('s-orig').textContent = o ? o.textContent : '';
  var sm = c.dataset.s || '';
  $('s-sum').textContent = sm || '이 기사는 요약을 가져오지 못했어요. (사이트가 자동 접속을 막았거나 아직 준비 중)';
  $('s-sum').className = 's-sum' + (sm ? '' : ' empty');
  $('s-go').href = c.href;
  // 외국어 기사면 ✦ Gemini 버튼 보이기 (한국어 기사는 숨김)
  var foreign = !!o || !/[가-힣]/.test(c.querySelector('.title').textContent);   // 번역이 안 됐어도 외국 기사면 버튼 표시
  $('s-cs').hidden = $('s-ct').hidden = $('s-cnote').hidden = !foreign;
  if(foreign){
    // 원문을 열고, Gemini 가 '지금 화면'의 기사를 읽고 답하도록 요청 문장만 복사
    $('s-cs').href = $('s-ct').href = c.href;
    $('s-cs').dataset.q = '이 페이지의 기사 전체를 처음부터 끝까지 읽고 한국어로 요약해 줘. 핵심 내용 3~5줄, 그리고 투자자 입장에서 중요한 숫자와 의미를 짧게 정리해 줘.';
    $('s-ct').dataset.q = "너는 어려운 경제 뉴스를 초등학생도 이해할 수 있게 풀어 주는 친절한 번역가야.\\n이 페이지의 뉴스 기사 전체를 쉬운 한국어로 번역해 줘.\\n\\n[가장 중요한 규칙]\\n- 쉽게 쓰더라도 기사 내용은 정확해야 해. 사실을 빼거나, 바꾸거나, 지어내지 마.\\n- 기사 순서대로, 빠지는 내용 없이 번역해 줘.\\n\\n[쉽게 쓰는 방법]\\n1. 한 문장에는 한 가지 내용만 써 줘. 문장은 짧게.\\n2. \\"~습니다/~해요\\"체로 친절하게 써 줘.\\n3. 어려운 말은 쉬운 말로 바꾸고, 꼭 필요한 전문 용어는 처음 나올 때 괄호로 뜻을 풀어 줘.\\n   (예: 금리(돈을 빌릴 때 내는 이자의 비율), 실적(회사가 번 돈과 성과), 주가(회사 주식 한 주의 가격))\\n4. 한자어·외래어보다 쉬운 우리말을 먼저 써 줘. (예: 하락 → 떨어졌어요, 상승 → 올랐어요)\\n5. 큰 숫자는 읽기 쉽게 바꾸되 정확한 값은 지켜 줘. (예: $2.5 billion → 25억 달러(약 3조 5천억 원쯤))\\n   환율로 바꾼 값은 \\"약\\"을 붙여서 대략이라는 걸 알려 줘.\\n6. 회사·사람 이름은 한국에서 부르는 이름으로 쓰고, 처음 나올 때만 괄호에 영어 이름을 적어 줘. (예: 엔비디아(Nvidia))\\n7. 누가 한 말인지 분명하게 써 줘. (예: 젠슨 황 대표는 \\"…\\"라고 말했어요.)\\n\\n[출력 형식]\\n① 한 줄 요약: 이 기사가 무슨 이야기인지 한 문장으로\\n② 쉬운 번역: 기사 순서대로\\n③ 어려운 말 풀이: 기사에 나온 경제 용어 3~5개를 한 줄씩 쉽게 설명\\n④ 그래서 무슨 뜻이야?: 이 소식이 주식 투자하는 사람에게 왜 중요한지 2~3줄\\n   (기사에 나온 사실만 근거로, 내 생각이나 예측은 넣지 마)\\n\\n기사가 길어서 한 번에 다 못 하면, 어디까지 했는지 알려 주고 내가 \\"계속\\"이라고 하면 이어서 해 줘.";
  }
  $('dim').hidden = false; $('sheet').hidden = false; $('sheet').scrollTop = 0;
  document.body.style.overflow = 'hidden';
});
// ✦ 버튼: Gemini 요청 문장을 복사하고 원문을 엶 → 원문 화면에서 Gemini 를 불러 붙여넣기
function askAI(a){
  var q = a.dataset.q || '';
  try { if(navigator.clipboard) navigator.clipboard.writeText(q); } catch(e){}
  toast('요청 문장을 복사했어요 · 원문에서 측면 버튼 길게 → 「이 페이지에 관해 질문하기」 → 붙여넣기');
  setTimeout(closeSheet, 50);
}
function toast(msg){ var t = $('toast'); t.textContent = msg; t.hidden = false; clearTimeout(toast._t); toast._t = setTimeout(function(){ t.hidden = true; }, 4000); }
function closeSheet(){ $('dim').hidden = true; $('sheet').hidden = true; document.body.style.overflow = ''; }
document.addEventListener('keydown', function(e){ if(e.key==='Escape') closeSheet(); });
</script></body></html>""".replace("__DATA__", blob).replace("__STATS_CSS__", STATS_CSS).replace("__STATS_JS__", STATS_JS)
    os.makedirs(os.path.dirname(PAGE_FILE), exist_ok=True)
    with open(PAGE_FILE, "w", encoding="utf-8") as f:
        f.write(html)

    # ② 예비 페이지 (GitHub Pages 를 안 켰을 때 GitHub 화면에서 바로 보기)
    md = [f"# 📰 투자 테마별 뉴스\n\n업데이트 {updated} · 최근 {PAGE_DAYS}일\n"]
    for name, items in by_theme.items():
        md.append(f"\n## {name}\n")
        if etfs.get(name):
            md.append(f"보유: {etfs[name]}\n")
        for n in items:
            new = " 🆕" if n.get("run") == run_id else ""
            t = n["show"].replace("[", "(").replace("]", ")")
            hot = f"🔥{n.get('count', 1)} " if n.get("count", 1) > 1 else ""
            md.append(f"- {hot}[{t}]({n.get('url') or n['link']}) — {n['region']} · {n['source']} · {n['time']}{new}")
    with open(MD_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(md) + "\n")


# ─────────────────────────────────────────────
# 🚨 미국 속보 (12분마다 따로 확인 → 큰 속보면 바로 알림)
# ─────────────────────────────────────────────
BREAKING_NAME = "🚨 미국 속보"
BREAKING_WINDOW_MIN = 90      # 최근 몇 분 안의 기사만 속보로 봄
BREAKING_MIN_SOURCES = 3      # 같은 소식을 이만큼 많은 언론이 보도하면 속보로 봄
BREAKING_MAX_ALERTS = 3       # 한 번 확인할 때 최대 몇 개까지 알림
BREAKING_WORDS = ["stock market", "Wall Street", "Fed", "Dow Jones", "Nasdaq", "S&P 500",
                  "Treasury yields", "oil prices", "tariffs", "Nvidia", "Tesla", "Apple"]
# 제목에 이런 표시가 있으면 보도 수와 상관없이 속보로 봄
# (제목 맨 앞 'BREAKING:'·'Just In:' 같은 표시만. 예전엔 record-breaking·Breaking Up·Sell Alert:·flash PMI 도 속보로 봄 — 2026-11-21)
_EN_MARK = (r"^\W*(?:breaking(?: news)?|just in|flash|alert)\b\s*[:\-–—|]|[\[(【]\s*(?:breaking|just in)\s*[\])】]"
            r"|\bbreaking news\b|\bbreaking:|\bjust in:")
BREAKING_MARK = re.compile(_EN_MARK, re.I)
BREAKING_TOPIC = "https://news.google.com/rss/headlines/section/topic/BUSINESS?hl=en-US&gl=US&ceid=US:en"
BREAKING_FILE = os.path.join(HERE, "breaking.json")
US = next(r for r in REGIONS if r["key"] == "us") if any(r["key"] == "us" for r in REGIONS) else \
    {"key": "us", "label": "🇺🇸 미국", "words": "en", "hl": "en-US", "gl": "US", "ceid": "US:en"}


def load_breaking():
    try:
        with open(BREAKING_FILE, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {"items": [], "seen": {}}
    except Exception:
        return {"items": [], "seen": {}}


# ── 🌏 해외 속보 (한국·중국·대만·홍콩·일본·싱가포르·세계) ──
GLOBAL_BREAKING_NAME = "🌏 해외 속보"
GLOBAL_BREAKING_PUSH = False   # True 로 바꾸면 해외 속보도 휴대폰 알림 (기본은 탭에만 쌓임)
GLOBAL_BREAKING_MAX = 3        # 한 번 확인할 때 지역마다 최대 몇 개까지
# 지역별 시장 검색어
GLOBAL_BREAKING_WORDS = {
    "kr": ["코스피", "코스닥", "증시", "환율", "한국은행", "반도체"],
    "cn": ["A股", "股市", "人民币", "央行", "沪指"],
    "tw": ["台股", "加權指數", "台積電", "央行", "新台幣"],
    "hk": ["港股", "恒指", "恒生指數", "港元"],
    "jp": ["日経平均", "株式市場", "日銀", "円相場", "東証"],
    "sg": ["Singapore stocks", "STI", "MAS", "Singapore dollar", "SGX"],
    "world": ["global markets", "European stocks", "ECB", "oil prices", "China economy"],
}
# 언론사가 제목에 직접 속보라고 단 경우 (나라별 표기)
# (월차·결산·실적 '속보'는 회사 공시 이름이라 뺌: 예) ランドネット 月次実績速報)
GLOBAL_BREAKING_MARK = re.compile(r"\[속보\]|【速報】|(?<!月次)(?<!決算)(?<!実績)(?<!業績)速報|快訊|快讯|突發|突发|即時|" + _EN_MARK, re.I)


def _topic_url(region):
    return (f"https://news.google.com/rss/headlines/section/topic/BUSINESS"
            f"?hl={region['hl']}&gl={region['gl']}&ceid={region['ceid']}")


def _breaking_round(data, seen, region, words, theme, mark, min_src, max_new, push):
    """한 지역의 최근 90분 기사에서 속보를 골라 data 에 추가. 새로 추가한 개수를 돌려줌"""
    now = datetime.now(timezone.utc)
    since = now - timedelta(minutes=BREAKING_WINDOW_MIN)
    trust_keys = ["us", "world"] if region["key"] == "us" else [region["key"]]
    items = []
    for url in (_topic_url(region), search_url(region, words, when="1h")):
        try:
            r = requests.get(url, headers=HEADERS, timeout=30)
            r.raise_for_status()
            items += parse_rss(r.text)
        except Exception as e:
            print(f"  ! {region['label']} 속보 가져오기 실패: {e}")
    uniq = {}
    for it in items:
        k = title_key(it["title"])
        if (k and it["published"] and it["published"] >= since and not EXCLUDE.search(it["title"])
                and any(is_trusted(t, it["source"], it["src_url"]) for t in trust_keys)):
            uniq.setdefault(k + (it["source"] or ""), it)
    items = sorted(uniq.values(), key=lambda x: x["published"], reverse=True)
    groups = cluster(items)
    cands = [g for g in groups if n_sources(g) >= min_src or any(mark.search(m["title"]) for m in g)]
    cands.sort(key=lambda g: (n_sources(g), g[0]["published"]), reverse=True)
    print(f"  {region['label']}: 최근 {BREAKING_WINDOW_MIN}분 기사 {len(items)}건 → 소식 {len(groups)}개 → 속보 후보 {len(cands)}개")

    recent = [x for x in data["items"] if x.get("theme") == theme and x["pub"] >= time.time() - 12 * 3600]
    added = 0
    for g in cands:
        keys = list(dict.fromkeys(title_key(m["title"]) for m in g))
        if any(k in seen for k in keys) or any(same_story(g[0]["title"], x["title"]) for x in recent):
            for k in keys:
                seen[k] = time.time()
            continue
        if added >= max_new:
            break
        rep = next((m for m in g if mark.search(m["title"])), g[0])
        cnt = n_sources(g)
        show = translate_ko(rep["title"])
        real = decode_gnews(rep["link"]) or rep["link"]
        if is_pr(real):                     # 보도자료는 속보가 아님
            for k in keys:
                seen[k] = time.time()
            continue
        summ = fetch_summary(real)
        pub = rep["published"]
        item = {"key": keys[0], "keys": keys[:60], "count": cnt, "theme": theme, "rk": region["key"],
                "region": region["label"], "title": rep["title"], "show": show, "source": rep["source"],
                "src_url": rep.get("src_url", ""), "sum": translate_ko(summ) if summ else "",
                "link": rep["link"], "url": real, "pub": pub.timestamp(),
                "time": pub.astimezone(KST).strftime("%m/%d %H:%M"), "run": "breaking",
                "added": int(time.time())}
        if push:
            meta = " · ".join(x for x in [rep["source"], item["time"], f"언론 {cnt}곳" if cnt > 1 else ""] if x)
            label = "🚨 미국 속보" if region["key"] == "us" else f"🌏 {region['label']} 속보"
            card = {"paper": "주식뉴스 속보", "kicker": label.split(" ", 1)[-1], "headline": show,
                    "lines": [meta] + ([easy(item["sum"])] if item.get("sum") else []), "footer": "눌러서 기사 원문 보기"}
            if not notify(f"{label} | {show}"[:120], f"\u200b\n{show}\n\n{meta}", click=real, tags=["rotating_light"],
                          priority=4, card=card):
                continue   # 알림 실패 → 다음 확인 때 다시 시도
            time.sleep(1)
        data["items"].append(item)
        recent.append(item)
        for k in keys:
            seen[k] = time.time()
        added += 1
        print(f"    {'🚨' if push else '•'} {show}")
    return added


def check_breaking():
    data = load_breaking()
    seen = data.setdefault("seen", {})
    print("속보 확인:")
    us_new = _breaking_round(data, seen, US, BREAKING_WORDS, BREAKING_NAME, BREAKING_MARK,
                             BREAKING_MIN_SOURCES, BREAKING_MAX_ALERTS, push=True)
    gl_new = 0
    for region in REGIONS:
        if region["key"] == "us" or region["key"] not in GLOBAL_BREAKING_WORDS:
            continue
        gl_new += _breaking_round(data, seen, region, GLOBAL_BREAKING_WORDS[region["key"]], GLOBAL_BREAKING_NAME,
                                  GLOBAL_BREAKING_MARK, BREAKING_MIN_SOURCES, GLOBAL_BREAKING_MAX,
                                  push=GLOBAL_BREAKING_PUSH)

    retranslate_failed(data["items"], limit=20)   # 번역 서버가 막혀 원문 그대로 남은 속보 제목 다시 번역
    refresh_translations(data["items"], redo_limit=20)
    cutoff = time.time() - PAGE_DAYS * 86400
    data["items"] = [x for x in data["items"] if x["pub"] >= cutoff]
    data["seen"] = {k: v for k, v in seen.items() if v >= time.time() - 2 * 86400}
    with open(BREAKING_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=0)

    print(f"미국 속보 알림 {us_new}건 · 해외 속보 {gl_new}건 추가")
    if us_new or gl_new:
        open(os.path.join(HERE, ".breaking_new"), "w").close()   # 새 속보 있음 → 이번에 기록 저장


def score_sources(region_key, raw_items, sc):
    """공동 보도 점수: 목록에 없는 언론사가 주요 언론사(2곳 이상)와 같은 소식을 얼마나 함께 보도했는지"""
    day = datetime.now(KST).strftime("%Y-%m-%d")
    bucket = sc.setdefault("days", {}).setdefault(day, {}).setdefault(region_key, {})
    for g in cluster(raw_items):
        trusted = [m for m in g if is_trusted(region_key, m["source"], m["src_url"])]
        trusted_n = len({m["source"] for m in trusted})
        first_trusted = min((m["published"] for m in trusted if m["published"]), default=None)
        for m in g:
            if not m["source"] or is_trusted(region_key, m["source"], m["src_url"]) or is_blocked(m["source"], m["src_url"]):
                continue
            # 언론사별로 기사 하나당 한 번만 셈 (여러 번 실행돼도 중복 안 됨)
            #   1 = 주요 언론사 2곳 이상과 공동 보도
            #   2 = 게다가 주요 언론사들보다 먼저 보도 (받아 쓴 게 아니라 먼저 취재했다는 신호)
            arts = bucket.setdefault(m["source"], {})
            k = title_key(m["title"])[:24]
            v = 0
            if trusted_n >= 2:
                v = 2 if (m["published"] and first_trusted and m["published"] < first_trusted) else 1
            arts[k] = max(arts.get(k, 0), v)


def update_auto(sc):
    """최근 14일 점수로 자동 추가 목록 다시 만들기"""
    cutoff = (datetime.now(KST) - timedelta(days=14)).strftime("%Y-%m-%d")
    sc["days"] = {d: v for d, v in sc.get("days", {}).items() if d >= cutoff}
    total = {}
    for regs in sc["days"].values():
        for rk, srcs in regs.items():
            for src, arts in srcs.items():
                if not isinstance(arts, dict):
                    continue
                t = total.setdefault(rk, {}).setdefault(src, [0, 0, 0])
                t[0] += len(arts)
                t[1] += sum(1 for v in arts.values() if v >= 1)
                t[2] += sum(1 for v in arts.values() if v >= 2)
    auto = {}
    for rk, srcs in total.items():
        auto[rk] = sorted(src for src, (n, co, first) in srcs.items()
                          if n >= AUTO_MIN_STORIES and co >= AUTO_MIN_CO and co / n >= AUTO_MIN_RATIO
                          and first >= AUTO_MIN_FIRST)
    sc["auto"] = auto
    with open(SOURCES_FILE, "w", encoding="utf-8") as f:
        json.dump(sc, f, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    added = sum(len(v) for v in auto.values())
    print(f"자동 추가된 언론사: {added}곳 " + str({k: v for k, v in auto.items() if v}))


def clean_news(news):
    """같은 원문 주소 중복 제거 + 사이트 소개문 같은 엉터리 요약 지우기"""
    out, by_url = [], {}
    pr = sum(1 for n in news if is_pr(n.get("url")))
    news = [n for n in news if not is_pr(n.get("url"))]
    if pr:
        print(f"정리: 보도자료 {pr}건 제외")
    for n in sorted(news, key=lambda n: (-n.get("count", 1), n["pub"])):
        u = n.get("url")
        if u and u in by_url:
            keep = by_url[u]
            keep["count"] = max(keep.get("count", 1), n.get("count", 1))
            keep["keys"] = list(dict.fromkeys((keep.get("keys") or [keep["key"]]) + (n.get("keys") or [n["key"]])))[:60]
            continue
        if u:
            by_url[u] = n
        out.append(n)
    # 같은 테마 안에서 제목만 조금 다른 같은 소식은 하나로 합침 (화제성 높은 쪽을 남김)
    merged, kept = 0, []
    for n in out:
        twin = next((k for k in kept if k["theme"] == n["theme"] and same_story(k["title"], n["title"])), None)
        if twin is not None:
            twin["count"] = max(twin.get("count", 1), n.get("count", 1))
            twin["keys"] = list(dict.fromkeys((twin.get("keys") or [twin["key"]]) + (n.get("keys") or [n["key"]])))[:60]
            merged += 1
            continue
        kept.append(n)
    out = kept
    # 같은 언론사 기사 여러 개에 똑같은 요약 → 사이트 소개문이라 지움 / 너무 짧거나 주소가 든 요약도 지움
    same = {}
    for n in out:
        if n.get("sum"):
            same[(n["source"], n["sum"])] = same.get((n["source"], n["sum"]), 0) + 1
    removed = 0
    for n in out:
        sm = n.get("sum", "")
        if sm and (same[(n["source"], sm)] > 1 or len(sm) < 30 or re.search(r"https?://", sm)):
            n.pop("sum", None)
            n["sum_tried"] = 2
            removed += 1
    if len(out) != len(news) or removed:
        print(f"정리: 중복 {len(news) - len(out)}건 합침(같은 원문 주소·비슷한 제목 {merged}건 포함), 엉터리 요약 {removed}건 지움")
    return out


# ─────────────────────────────────────────────
# 1단계: 뉴스 모으기 + 페이지 만들기
# ─────────────────────────────────────────────
def collect():
    state = load_state()
    seen = state["seen"]
    now = datetime.now(timezone.utc)
    oldest = now - timedelta(hours=MAX_AGE_HOURS)
    run_id = now.strftime("%Y%m%d%H%M")
    new_items = []
    counts = {}
    failed = []
    taken = set()           # 이번에 고른 기사 (테마끼리도 중복 안 되게)
    sc = load_sources()     # 언론사 공동 보도 점수

    # 페이지에 이미 있는 기사 (최근 PAGE_DAYS 일) — 같은 소식 보도가 늘면 화제성 숫자만 올려줌
    cutoff = time.time() - PAGE_DAYS * 86400
    theme_of = {t["name"]: t for t in THEMES}
    old_news = [n for n in load_news() if n.get("pub", 0) >= cutoff and not EXCLUDE.search(n.get("title", ""))
                and n.get("theme") in theme_of and is_relevant(theme_of[n["theme"]], n.get("title", ""))]
    key_to_old = {}
    old_by_theme = {}
    for n in old_news:
        for k in n.get("keys") or [n["key"]]:
            key_to_old[k] = n
        old_by_theme.setdefault(n["theme"], []).append(n)

    for theme in THEMES:
        name = theme["name"]
        print(f"■ {name}")
        counts[name] = 0
        groups_by_region = {}
        fetched = {}
        for region in REGIONS:
            words = theme.get(region["words"]) or []
            if not words:
                continue
            items = fetch_news(region, words)
            if items is None:
                failed.append(f"{name}/{region['label']}")
                continue
            raw = [it for it in items
                   if not (it["published"] and it["published"] < oldest)
                   and not EXCLUDE.search(it["title"]) and title_key(it["title"])]
            raw.sort(key=lambda x: x["published"] or now, reverse=True)
            score_sources(region["key"], raw, sc)
            items = [it for it in raw if is_trusted(region["key"], it["source"], it["src_url"])
                     and is_relevant(theme, it["title"])]
            items.sort(key=lambda x: x["published"] or now, reverse=True)
            fetched[region["key"]] = len(items)
            groups_by_region[region["key"]] = cluster(items)

        # 뒤 지역의 소식이 앞 지역(예: 세계→미국, 대만→홍콩)과 같으면 앞 지역 쪽으로 합침
        # (화제성 숫자에는 더해짐)
        merged = {}
        earlier = []
        for region in REGIONS:
            groups = groups_by_region.get(region["key"])
            if groups is None:
                continue
            left = []
            for g in groups:
                target = next((eg for eg in earlier
                               if any(same_story(g[0]["title"], m["title"]) for m in eg[:6])), None)
                if target is not None:
                    target.extend(g)
                    merged[region["key"]] = merged.get(region["key"], 0) + 1
                else:
                    left.append(g)
            groups_by_region[region["key"]] = left
            earlier.extend(left)

        for region in REGIONS:
            groups = groups_by_region.get(region["key"])
            if groups is None:
                continue
            # 화제성(보도한 언론사 수) 높은 순 → 같으면 최신순
            groups.sort(key=lambda g: (n_sources(g), max((m["published"] or now) for m in g)), reverse=True)
            picked = 0
            for g in groups:
                keys = list(dict.fromkeys(title_key(m["title"]) for m in g))
                cnt = n_sources(g)
                old = next((key_to_old[k] for k in keys if k in key_to_old), None)
                if old is None:       # 제목이 조금 달라도 같은 테마에 이미 있는 소식이면 같은 걸로 봄
                    old = next((o for o in old_by_theme.get(name, [])
                                if any(same_story(m["title"], o["title"]) for m in g[:4])), None)
                if old is not None:   # 이미 보낸 소식 → 숫자만 갱신
                    if cnt > old.get("count", 1):
                        old["count"] = cnt
                    old["keys"] = list(dict.fromkeys((old.get("keys") or [old["key"]]) + keys))[:60]
                    for k in keys:
                        seen[k] = time.time()
                        key_to_old[k] = old
                    continue
                if any(k in seen or k in taken for k in keys):
                    continue
                if picked >= MAX_PER_REGION:
                    continue
                rep = g[0]
                show = translate_ko(rep["title"])   # 한국어가 아닌 제목은 모두 번역
                pub = rep["published"] or now
                new_items.append({
                    "key": keys[0], "keys": keys[:60], "count": cnt,
                    "theme": name, "region": region["label"], "title": rep["title"],
                    "show": show, "source": rep["source"], "src_url": rep.get("src_url", ""), "link": rep["link"],
                    "pub": pub.timestamp(), "time": pub.astimezone(KST).strftime("%m/%d %H:%M"),
                    "run": run_id, "added": int(time.time())})
                taken.update(keys)
                old_by_theme.setdefault(name, []).append(new_items[-1])
                picked += 1
            counts[name] += picked
            extra = f", 앞 지역과 겹친 소식 {merged[region['key']]}건은 합침" if merged.get(region["key"]) else ""
            print(f"  {region['label']}: 기사 {fetched.get(region['key'], 0)}건 → 소식 {len(groups)}개 → 새 소식 {picked}개{extra}")

    update_auto(sc)

    # 기록 저장
    for n in new_items:
        for k in n["keys"]:
            seen[k] = time.time()
    save_state(state)

    # 페이지용 기사 목록: 테마 순서 → 화제성 높은 순 → 최신순
    news = old_news + new_items
    # 믿을 만한 언론사 기사만 남기고, 테마마다 너무 많이 쌓이지 않게 정리
    #   최근 24시간 기사는 모두 유지 + 그보다 오래된 건 화제성 높은 순으로 테마당 최대 THEME_KEEP 개
    rk = {r["label"]: r["key"] for r in REGIONS}
    news = [n for n in news if is_trusted(rk.get(n["region"], ""), n.get("source", ""), n.get("src_url") or n.get("url", ""))]
    day_ago = time.time() - 86400
    kept = []
    for t in THEMES:
        items = [n for n in news if n["theme"] == t["name"]]
        recent = [n for n in items if n.get("added", n["pub"]) >= day_ago]
        older = sorted((n for n in items if n.get("added", n["pub"]) < day_ago),
                       key=lambda n: (-n.get("count", 1), -n["pub"]))
        kept += recent + older[:max(0, THEME_KEEP - len(recent))]
    news = kept
    shown = list(news)
    shown.sort(key=lambda n: (n.get("run") != run_id, -n.get("count", 1), -n["pub"]))
    add_real_urls(shown, limit=300)
    retranslate_failed(shown)
    add_summaries(shown, limit=300)
    news = clean_news(news)
    refresh_translations(news)
    save_translate_log()
    order = {t["name"]: i for i, t in enumerate(THEMES)}
    news.sort(key=lambda n: (order.get(n["theme"], 99), -n.get("count", 1), -n["pub"]))
    save_news(news)
    updated = datetime.now(KST).strftime("%m/%d %H:%M")
    build_pages(news, run_id, updated)

    # 알림 단계에 넘겨줄 요약 (테마별 가장 화제인 새 소식)
    top = {}
    top_items = {}          # 신문 카드용: 테마마다 화제 기사 2개 (제목 + 기사 요약 + 출처)
    for n in sorted(new_items, key=lambda n: (-n["count"], -n["pub"])):
        if n["theme"] not in top:
            top[n["theme"]] = n["show"] + (f" (언론 {n['count']}곳)" if n["count"] > 1 else "")
        lst = top_items.setdefault(n["theme"], [])
        if len(lst) < 2:
            lst.append({"t": n["show"], "s": easy(n.get("sum", "")), "src": n.get("source", ""),
                        "c": n.get("count", 1), "time": n.get("time", "")})
    with open(SUMMARY_FILE, "w", encoding="utf-8") as f:
        json.dump({"counts": counts, "top": top, "top_items": top_items, "failed": failed, "updated": updated,
                   "total": len(new_items)}, f, ensure_ascii=False)
    print(f"완료 {updated} — 새 소식 {len(new_items)}개")

    total_regions = sum(1 for t in THEMES for r in REGIONS if t.get(r["words"]))
    if total_regions and len(failed) == total_regions:
        sys.exit(1)


# ─────────────────────────────────────────────
# 2단계: 알림 한 번 보내기
# ─────────────────────────────────────────────
def news_card_lines(sm, max_items=8):
    """신문 카드 본문: 기사가 많은 테마부터, 테마마다 화제 기사(제목 + 실제 기사 내용 요약 + 출처)."""
    ti = sm.get("top_items") or {}
    if not ti:      # 예전 형식 요약 파일이면 제목만
        return [f"{n} {c}개 — {sm['top'].get(n, '')}" for n, c in sm["counts"].items() if c]
    themes = [n for n, c in sorted(sm["counts"].items(), key=lambda x: -x[1]) if c and ti.get(n)]
    out = []
    # 1바퀴: 테마마다 1개씩, 자리가 남으면 2바퀴: 두 번째 기사
    for rnd in (0, 1):
        for n in themes:
            if len(out) >= max_items:
                break
            arts = ti[n]
            if rnd < len(arts):
                a = arts[rnd]
                meta = " · ".join(x for x in [n, a.get("src", ""), a.get("time", ""),
                                               f"언론 {a['c']}곳" if a.get("c", 1) > 1 else ""] if x)
                out.append({"head": a["t"], "body": a.get("s", ""), "meta": meta})
    return out


def send_summary():
    try:
        with open(SUMMARY_FILE, encoding="utf-8") as f:
            sm = json.load(f)
    except Exception:
        print("요약 파일 없음 — 알림 생략")
        return
    page = os.environ.get("PAGE_URL", "").strip()
    if not page:
        # 페이지 올리기가 그 순간 실패해도(깃허브 일시 오류) 늘 보던 뉴스 페이지로 보냄.
        # 예전엔 여기서 GitHub 의 NEWS.md 화면으로 보내서, 가끔 엉뚱한 깃허브 링크가 갔음.
        owner, name = REPO.split("/")
        page = f"https://{owner.lower()}.github.io/{name}/"
    page += ("&" if "?" in page else "?") + "t=" + str(int(time.time()))

    total = sm["total"]
    if total == 0 and not REPORT_MODE:
        print("새 기사 없음 — 알림 생략")
        return
    lines = []
    for name, c in sm["counts"].items():
        if c:
            first = sm["top"].get(name, "")
            lines.append(f"{name} {c}개\n  🔥 {first}")
    if not lines:
        lines.append("새 소식이 없어요.")
    if sm["failed"]:
        lines.append("\n⚠️ 가져오기 실패: " + ", ".join(sm["failed"]))
    # 가장 많이 나온 테마의 대표 기사를 헤드라인으로
    best = max(((c, n) for n, c in sm["counts"].items() if c), default=(0, ""))
    top_head = sm["top"].get(best[1], "") if best[0] else ""
    card = {"paper": "주식뉴스", "kicker": f"뉴스 {total}개 · {sm['updated']}",
            # 큰 제목: 기사 수가 많은 테마 3개 (첫 기사 제목은 본문에 요약과 함께 나와서 겹치지 않게)
            "headline": " · ".join(f"{n} {c}개" for n, c in sorted(sm["counts"].items(), key=lambda x: -x[1])[:3] if c)
                        or f"투자 뉴스 {total}개",
            "lines": news_card_lines(sm),
            "footer": "눌러서 뉴스 목록 보기"}
    # 제목 앞머리는 테마 이름(예: 🇺🇸 미국 S&P500) 대신 늘 '뉴스 알림' (사용자 요청 2026-11-18)
    title = f"📰 뉴스 알림 · {top_head}"[:120] if top_head else f"📰 뉴스 알림 · 투자 뉴스 {total}개 ({sm['updated']})"
    notify(title, "\u200b\n" + f"총 {total}개 ({sm['updated']})\n━━━━━━━━━━\n" + "\n\n".join(lines) + "\n\n👉 눌러서 뉴스 목록 보기",
           click=page, actions=[{"action": "view", "label": "뉴스 목록 열기", "url": page}],
           tags=["newspaper"], priority=3, card=card)


# ─────────────────────────────────────────────
# 정기 뉴스 시간 맞추기 (GitHub 예약 실행이 30~70분씩 늦어서)
#   속보 확인 작업이 12분마다 "정기 뉴스 시간이 지났는데 아직 안 돌았나?" 확인해서 바로 시작시킴
# ─────────────────────────────────────────────
MAIN_SLOTS = ["07:40", "08:55", "12:10", "15:55", "20:55", "22:10"]   # 한국 시간


def latest_slot(now=None):
    """지금 기준 가장 최근에 지난 정기 뉴스 시각 (한국 시간)"""
    now = now or datetime.now(KST)
    cands = []
    for back in (0, 1):
        day = (now - timedelta(days=back)).date()
        for hm in MAIN_SLOTS:
            h, m = map(int, hm.split(":"))
            t = datetime(day.year, day.month, day.day, h, m, tzinfo=KST)
            if t <= now:
                cands.append(t)
    return max(cands)


def slot_check(last_run_iso):
    """마지막 정기 뉴스 실행이 가장 최근 정기 시각보다 전이면 'due' (지금 돌려야 함), 아니면 'done'"""
    try:
        last = datetime.fromisoformat(last_run_iso.replace("Z", "+00:00"))
    except Exception:
        return "due"
    return "due" if last < latest_slot() else "done"


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "slot":
        print(slot_check(sys.argv[2]))
        sys.exit(0)
    if len(sys.argv) > 1 and sys.argv[1] == "notify":
        send_summary()
    elif len(sys.argv) > 1 and sys.argv[1] == "breaking":
        check_breaking()
    else:
        collect()
