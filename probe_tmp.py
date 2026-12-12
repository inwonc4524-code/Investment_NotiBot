# 임시 점검 스크립트 (점검 끝나면 지움)
import sys, time, news_stats as ns, news_bot as nb
cells = sys.argv[1].split(",")
R = {r["key"]: r for r in nb.REGIONS}
T = {t["name"]: t for t in ns.STAT_THEMES}
for c in cells:
    th, rk = c.split("|")
    theme, region = T[th], R[rk]
    items, sat = ns.fetch_theme(region, theme.get(region["words"]) or [], "1d")
    if items is None:
        print("FAIL", c); continue
    seen = set(); acc = []; rej = 0
    for it in items:
        title = it["title"]; k = nb.title_key(title)[:40]
        if k in seen: continue
        seen.add(k)
        src = (it.get("source") or "")
        bad = nb.EXCLUDE.search(title) or ns.SPAM.search(title) or ns.SHOP.search(title) or ns.NOT_NEWS.search(title) \
            or src.strip().lower() in ns.STAT_SRC_SKIP or nb.is_blocked(src, it.get("src_url", "")) or not ns.relevant(theme, title)
        if bad: rej += 1
        else: acc.append(f"{title} [{src}]")
    print(f"=== {c} accepted {len(acc)} rejected {rej} sat {sat}")
    for a in acc: print("  +", a)
    time.sleep(1)
