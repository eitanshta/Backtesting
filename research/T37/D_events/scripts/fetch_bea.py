"""Scrape BEA news archive (bea.gov/news/archive) for Personal Income & Outlays (product 476) and
GDP (product 451) release titles + dates, 2020-2024; 2025-2026 from FRED release calendars
(rid 54 = Personal Income and Outlays, rid 53 = GDP) fetched to data/fredcal_*.html. Output data/bea_titles.csv."""
import re, time, urllib.request, csv, os, html as H
D = os.path.join(os.path.dirname(__file__), "..", "data")
UA = {"User-Agent": "Mozilla/5.0"}
rows = []
for prod in (476, 451):
    for ycode, y in zip((5, 4, 3, 2, 1), (2020, 2021, 2022, 2023, 2024)):
        for page in range(0, 4):
            url = f"https://www.bea.gov/news/archive?field_related_product_target_id={prod}&created_1={ycode}&title=&page={page}"
            h = urllib.request.urlopen(urllib.request.Request(url, headers=UA)).read().decode("utf8", "ignore")
            time.sleep(0.3)
            trs = re.findall(r"<tr.*?</tr>", h, re.S)
            got = 0
            for tr in trs:
                tds = [H.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", td))).strip() for td in re.findall(r"<td.*?</td>", tr, re.S)]
                if len(tds) >= 2 and re.search(r"[A-Z][a-z]+ \d{1,2}, 20\d\d", tds[-1]):
                    rows.append(("bea", prod, tds[0], tds[-1])); got += 1
            if got == 0: break
for rid in (54, 53):
    for y in (2025, 2026):
        h = open(os.path.join(D, f"fredcal_{rid}_{y}.html")).read()
        for d in sorted(set(re.findall(r"[A-Z][a-z]+ \d{2}, %d" % y, h))):
            rows.append(("fred", rid, "rid%d" % rid, d))
with open(os.path.join(D, "bea_titles.csv"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["src", "prod", "title", "date"]); w.writerows(rows)
print(len(rows))
