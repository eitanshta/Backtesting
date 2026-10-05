"""Fetch SEC EDGAR submissions for 8 mega-caps; keep 8-K filings with item 2.02 (Results of Operations).
Output data/edgar_802.csv: ticker, filingDate, acceptanceDateTime (as EDGAR gives it), items."""
import json, time, urllib.request, csv, os
UA = {"User-Agent": "BacktestResearch research-bot (personal non-commercial)"}
CIK = dict(AAPL=320193, MSFT=789019, NVDA=1045810, AMZN=1018724, GOOGL=1652044,
           META=1326801, AVGO=1730168, TSLA=1318605)
D = os.path.join(os.path.dirname(__file__), "..", "data")
def get(url):
    time.sleep(0.25)
    return json.loads(urllib.request.urlopen(urllib.request.Request(url, headers=UA)).read())
rows = []
for t, c in CIK.items():
    j = get(f"https://data.sec.gov/submissions/CIK{c:010d}.json")
    blocks = [j["filings"]["recent"]] + [get("https://data.sec.gov/submissions/" + f["name"]) for f in j["filings"].get("files", []) if f["filingTo"] >= "2019-06-01"]
    for b in blocks:
        for form, fd, acc, items in zip(b["form"], b["filingDate"], b["acceptanceDateTime"], b["items"]):
            if form in ("8-K", "8-K/A") and "2.02" in items and fd >= "2019-10-01":
                rows.append((t, form, fd, acc, items))
    print(t, sum(r[0] == t for r in rows))
rows.sort(key=lambda r: (r[2], r[0]))
with open(os.path.join(D, "edgar_802.csv"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["ticker", "form", "filingDate", "acceptanceDateTime", "items"]); w.writerows(rows)
