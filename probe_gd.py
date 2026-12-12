# 임시 GDELT 대조 (점검 끝나면 지움)
import sys, json, calendar
from datetime import date
import news_history as nh
W = dict(nh.THEMES); C = dict(nh.REGIONS)
out = {}
for c in sys.argv[1].split(","):
    th, rk, ym = c.split("|"); y, m = map(int, ym.split("-"))
    r = nh.fetch(W[th], C[rk], date(y, m, 1), date(y, m, calendar.monthrange(y, m)[1]))
    out[c] = r
    print("GD", c, json.dumps(r))
