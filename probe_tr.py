# 임시 번역 시험 (점검 끝나면 지움)
import news_bot as nb, copy
T = ["台股狂洩逾2000點！18檔千金股跌停", "台積電秒填息 跳空以2,160元開盤", "台股收盤／台積電秒填息後翻黑！漲逾600點又吐回失守3萬9大關",
     "恒指走勢丨港股低開144點 華潤置地挫一成", "盤中速報 - 華星光(4979)股價殺至跌停，跌停價297.0元，成交1,220張", "高僑(6234)股價拉至漲停，漲停價44.25元"]
base = copy.deepcopy(nb.GLOSSARY)
V = {"A": {"千金股": "股價1000元以上股票", "秒填息": "除息當天股價立即回到除息前價位", "填息": "股價回到除息前價位"},
     "B": {"千金股": "股價1000元以上股票", "秒填息": "迅速完成填息（股價回升至除息前水準）", "填息": "填息（股價回升至除息前水準）"},
     "C": {"千金股": "股價1000元以上股票", "秒填息": "除權息當日即填息", "填息": "填息"}}
for k, v in V.items():
    nb.GLOSSARY = copy.deepcopy(base); nb._translate_cache.clear()
    for a in ["秒填息", "填息"]: nb.GLOSSARY["pre_hant"].pop(a, None)
    nb.GLOSSARY["pre_hant"].update(v)
    for t in T:
        print(k, t, "=>", nb.translate_ko(t))
