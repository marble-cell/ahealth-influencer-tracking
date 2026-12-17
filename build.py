#!/usr/bin/env python3
"""data/data.json 을 읽어 index.html 을 만든다. 숫자를 새로 조회하면 data.json 만 고치고 다시 돌린다."""
import json, html
from datetime import date, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
d = json.loads((HERE / "data/data.json").read_text(encoding="utf8"))
css = (HERE / "template.css").read_text(encoding="utf8")
WD = "월화수목금토일"
e = html.escape
DASH = '<span class="muted">-</span>'

def day(s):
    if not s: return "미정"
    y, m, dd = map(int, s[:10].split("-"))
    return f"{m}월 {dd}일({WD[date(y, m, dd).weekday()]})"

def clock(s):
    t = datetime.strptime(s, "%Y-%m-%d %H:%M")
    return f'{"오전" if t.hour < 12 else "오후"} {t.hour % 12 or 12}시 {t.minute:02d}분'

def stamp(s): return f"{day(s)} {clock(s)}"
def man(n): return f"{n / 10000:,.0f}만 원"          # 비용은 만 원 단위
def won(n): return f"{round(n):,}원"                  # 단가는 원 단위
def won1(n): return f"{n:,.1f}원"
def pct(a, b): return f"{a / b * 100:.3f}%" if b else "-"   # 조회당 가입 비율

infl, sign, kr = d["influencers"], d["signups"], d["kr_paid"]
for _i in infl:   # 추적용 회원 ID 가 아직 없는 사람은 이름으로 따로 센다(빈 ID 끼리 가입 수가 섞이지 않게)
    if not _i["user_id"]: _i["user_id"] = "_" + _i["name"]
# 2차는 큰 묶음 → 카테고리 → 금액 큰 순으로 보여 준다
ORDER = [("운동·건강", ["다이어트·감량·유지", "러닝·등산", "운동 강사·건강 정보"]),
         ("여성·엄마 일상", ["육아·워킹맘", "4050 여성 일상·자기관리", "살림·생활 절약"]),
         ("절약·재테크", ["짠테크·저축·돈 관리"]),
         ("가족·돌봄", ["부부·가족 이야기", "투병·부모 돌봄"])]
CATS = [(g, c) for g, cs in ORDER for c in cs]
def cat_key(i): return (CATS.index((i["group"], i["category"])) if (i.get("group"), i.get("category")) in CATS else 99, -i["cost"])
def views_txt(v): return "측정 전" if v is None else (f"{v / 10000:.1f}만" if v >= 10000 else f"{v:,}")
name_of = {i["user_id"]: i["name"] for i in infl}
# 가입 합계는 Mixpanel invite-regist-complete(초대 코드별 순 사용자)와 몽고 기록 중 큰 값.
# 링크 가입은 몽고 기록(event_meta random-point-referral)으로만 구분되므로 몽고 기록의 링크 수를 쓰고 나머지를 초대 코드로 센다.
mp = d.get("mixpanel", {}).get("by_code", {})
code_of = {i["user_id"]: i["code"] for i in infl}
def _mongo(uid, via=None): return sum(1 for s in sign if s["inviter"] == uid and via in (None, s["via"]))
def cnt(uid, via=None):
    link = _mongo(uid, "link"); tot = max(_mongo(uid), mp.get(code_of[uid], 0))
    return {"link": link, "code": tot - link, None: tot}[via]
mo, ma = d.get("mongo_as_of", ""), d.get("mixpanel", {}).get("as_of", "")
SRC = (f"가입은 앱 DB 조회({stamp(mo)} 기준)입니다." if mo >= ma else
       f"가입 합계는 앱 DB 조회({stamp(ma)} 기준)이고, 링크 가입 수는 {stamp(mo)} 기록 기준이라 나머지를 초대 코드로 셉니다.")
log = ""
for s in sorted(sign, key=lambda s: s["at"], reverse=True):
    via = '<span class="idx brand">링크</span>' if s["via"] == "link" else '<span class="idx mid">초대 코드</span>'
    log += f'<tr><td>{stamp(s["at"])}</td><td>{e(name_of[s["inviter"]])}</td><td>{via}</td><td>{e(s["os"])}</td></tr>'

kr_cpm1 = kr["spend"] / kr["impressions"]
media = "".join(f'<tr><td>{e(n)}</td><td class="n">{man(sp)}</td><td class="n">{im / 10000:,.0f}만 회</td><td class="n">{won1(sp / im)}</td></tr>' for n, sp, im in kr["media"])
media += f'<tr class="sum"><td><b>전체</b></td><td class="n"><b>{kr["spend"] / 1e8:.2f}억 원</b></td><td class="n"><b>{kr["impressions"] / 10000:,.0f}만 회</b></td><td class="n"><b>{won1(kr_cpm1)}</b></td></tr>'

def render(members):
    infl = members
    total = sum(cnt(i["user_id"]) for i in infl); n_link = sum(cnt(i["user_id"], "link") for i in infl); n_code = total - n_link
    up = [i for i in infl if i["uploaded"]]
    up_cost = sum(i["cost"] for i in up); up_views = sum(i["views"] for i in up)
    all_cost = sum(i["cost"] for i in infl)
    kr_cpm1 = kr["spend"] / kr["impressions"]; kr_cpa = kr["spend"] / kr["signups"]
    
    def who(i):
        n = f'<a href="{e(i["post"])}"><b>{e(i["name"])}</b></a>' if i.get("post") else f'<b>{e(i["name"])}</b>'
        if i.get("concept"):
            m = f' · 평소 조회 {views_txt(i.get("median"))}' if "median" in i else ""
            return f'{n}<br><span class="muted">{e(i["concept"])}{m}</span>'
        return f'{n}<br><span class="muted">{e(i["channel"])}</span>'
    
    rows = ""
    KEYS = ("views", "likes", "comments", "shares", "saves")
    group = None
    for i in infl:
        g = f'{i["group"]} · {i["category"]}' if i.get("category") else i["campaign"]
        if g != group:
            group = g
            rows += f'<tr class="grp"><td colspan="15">{e(group)}</td></tr>'
        c, l = cnt(i["user_id"], "code"), cnt(i["user_id"], "link")
        note = f'<br><span class="muted">{e(i["cost_note"])}</span>' if i["cost_note"] else ""
        if i["uploaded"]:
            n = c + l
            when = f'{day(i["upload"])}<br>' + (f'{clock(i["posted_at"])}<br>' if i.get("posted_at") else "") + '<span class="idx good">업로드 완료</span>'
            m = "".join((f'<td class="n">{i[k]:,}</td>' if not (k == "views" and i.get("views_src") == "화면" and i[k] >= 10000) else f'<td class="n">약 {views_txt(i[k])}</td>') if isinstance(i.get(k), int) else '<td class="n">-</td>' for k in KEYS)
            m += f'<td class="n g"><b>{c}명</b></td><td class="n"><b>{l}명</b></td><td class="n"><b>{n}명</b></td><td class="n"><b>{pct(n, i["views"])}</b></td>'
            m += f'<td class="n g"><b>{won1(i["cost"] / i["views"])}</b></td><td class="n"><b>{won(i["cost"] / n) if n else "-"}</b></td>'
        else:
            when = f'{day(i["upload"])}<br><span class="idx mid">업로드 예정</span>'
            m = "".join(f'<td class="n{" g" if k in (5, 9) else ""}">{DASH}</td>' for k in range(11))
        rows += (f'<tr><td>{who(i)}</td><td>{when}</td><td class="n">{man(i["cost"])}{note}</td>{m}'
                 + (f'<td><code>{e(i["code"])}</code><br><a href="{e(i["link"])}">{e(i["link"].replace("https://", ""))}</a></td></tr>' if i["code"] else '<td><span class="muted">코드 세팅 전</span></td></tr>'))
    rows += (f'<tr class="sum"><td><b>총합계</b><br><span class="muted">계약 {len(infl)}명 · 업로드 {len(up)}명</span></td><td></td><td class="n"><b>{man(all_cost)}</b><br><span class="muted">업로드분 {man(up_cost)}</span></td>'
             + "".join(f'<td class="n"><b>{sum(i.get(k) or 0 for i in up):,}</b></td>' for k in KEYS)
             + f'<td class="n g"><b>{n_code}명</b></td><td class="n"><b>{n_link}명</b></td><td class="n"><b>{total}명</b></td><td class="n"><b>{pct(total, up_views)}</b></td>'
             + f'<td class="n g"><b>{won1(up_cost / up_views) if up_views else "-"}</b></td><td class="n"><b>{won(up_cost / total) if total else "-"}</b></td><td><span class="muted">단가는 업로드분 비용 기준</span></td></tr>')
    
    camp_cards = ""
    for camp, (k1, s1, k2, s2) in GOAL.items():
        mem = [i for i in infl if i["campaign"] == camp]
        if not mem: continue
        done = [i for i in mem if i["uploaded"]]
        cost = sum(i["cost"] for i in done); views = sum(i["views"] for i in done); sg = sum(cnt(i["user_id"]) for i in done)
        if camp == "조회 캠페인":
            v1 = f"{views:,}회" if done else "-"; v2 = won1(cost / views) if views else "-"
        else:
            v1 = f"{sg}명" if done else "-"; v2 = won(cost / sg) if sg else "-"
        camp_cards += (f'<article><h3>{e(camp)}</h3><p class="muted">{e(" · ".join(i["name"] for i in mem))} · {len(mem)}명 중 {len(done)}명 업로드 · 업로드분 비용 {man(cost)}</p>'
                       f'<div class="pair"><div class="kpi"><div class="k">{k1}</div><div class="v brand">{v1}</div><div class="s">{s1}</div></div>'
                       f'<div class="kpi"><div class="k">{k2}</div><div class="v">{v2}</div><div class="s">{s2}</div></div></div></article>')
    
    return camp_cards, rows

def final1(mem):
    f = d.get("round1_final")
    if not f: return ""
    up = f["uplift"]; rows = []; C = S = 0
    for i in mem:
        c, l, a = cnt(i["user_id"], "code"), cnt(i["user_id"], "link"), up.get(i["name"], 0)
        t = c + l + a; C += i["cost"]; S += t
        rows.append((i["cost"] / t if t else 9e9, f'<tr><td><b>{e(i["name"])}</b><br><span class="muted">{day(i["upload"])}</span></td><td class="n">{man(i["cost"])}</td><td class="n g">{c}명</td><td class="n">{l}명</td><td class="n">{a}명</td><td class="n g"><b>{t}명</b></td><td class="n"><b>{won(i["cost"] / t) if t else "-"}</b></td></tr>'))
    body = "".join(r for _, r in sorted(rows))
    tc = sum(cnt(i["user_id"], "code") for i in mem); tl = sum(cnt(i["user_id"], "link") for i in mem); ta = sum(up.values())
    body += f'<tr class="sum"><td><b>합계</b></td><td class="n"><b>{man(C)}</b></td><td class="n g"><b>{tc}명</b></td><td class="n"><b>{tl}명</b></td><td class="n"><b>{ta}명</b></td><td class="n g"><b>{S}명</b></td><td class="n"><b>{won(C / S)}</b></td></tr>'
    top2 = sorted(mem, key=lambda i: -(cnt(i["user_id"]) + up.get(i["name"], 0)))[:2]
    t2 = sum(cnt(i["user_id"]) + up.get(i["name"], 0) for i in top2)
    sp = f["split"]; tcode = sum(x[2] for x in sp); tview = sum(x[1] for x in sp); x0 = sp[0]
    ex = f'{x0[0]} (코드 {x0[2] / tcode:.0%} + 조회수 {x0[1] / tview:.0%}) ÷ 2 = {x0[3]:.0%} → 코드 없이 들어온 {ta}명 × {x0[3]:.0%} = {x0[4]}명'
    b, sd = f["baseline"], f["sd"]; line = b + 2 * sd; mx = max(v for _, v in f["organic_daily"]) * 1.08
    ups = {i["upload"][5:]: i["name"] for i in mem}
    bars = "".join(f'<div style="flex:1;text-align:center;font-size:10px"><div class="muted">{v}</div><div style="height:{v / mx * 150:.0f}px;background:{"var(--brand)" if v > line else "#cfd4da"};border-radius:3px 3px 0 0"></div><div class="muted">{k[3:] if k[3:] != "01" else k.replace("-", "/")}</div><div style="height:28px;color:var(--brand-ink);font-size:10px;line-height:1.2">{e(ups.get(k, ""))}</div></div>' for k, v in f["organic_daily"])
    hl = lambda y, c, t: f'<div style="position:absolute;left:0;right:0;bottom:{y / mx * 150 + 58:.0f}px;border-top:1px dashed {c}"><span style="position:absolute;right:0;top:-17px;font-size:11px;color:{c};background:var(--bg,#fff);padding:0 4px">{t}</span></div>'
    chart = f'<div style="position:relative;display:flex;align-items:flex-end;gap:3px;min-width:760px;padding-top:8px">{hl(b, "#868e96", f"기준 {b:.0f}명")}{hl(line, "var(--brand-ink)", f"인정선 {line:.0f}명")}{bars}</div>'
    split = "".join(f'<tr><td>{e(n)}</td><td class="n">{v:,}회</td><td class="n">{c}명</td><td class="n">{r * 100:.1f}%</td><td class="n"><b>{a}명</b></td></tr>' for n, v, c, r, a in f["split"])
    days = " · ".join(f'{day(x)} {o}명(+{inc}명)' for x, o, inc in f["credited_days"])
    z = f["zister_af"]; pr = f["paid_reuse"]
    return f"""<section><h2>1차 최종 성과</h2><p class="muted">{stamp(f["as_of"])} 정리 · 금액은 협업 금액(3.3% 떼기 전, 고잉메리미는 VAT 별도)</p>
<div class="pair" style="grid-template-columns:repeat(3,minmax(0,1fr))"><div class="kpi"><div class="k">최종 기여 가입</div><div class="v brand">{S}명</div><div class="s">코드 {tc} · 링크 {tl} · 코드 없이 들어온 증분 {ta}</div></div>
<div class="kpi"><div class="k">가입 1명당 비용</div><div class="v">{won(C / S)}</div><div class="s">같은 기간 한국 유료 광고 약 {f["kr_paid_cpa"]:,}원의 {C / S / f["kr_paid_cpa"]:.1f}배</div></div>
<div class="kpi"><div class="k">상위 2명 비중</div><div class="v">{t2 / S * 100:.0f}%</div><div class="s">{e(" · ".join(i["name"] for i in top2))} {t2}명</div></div></div>
<div class="scroll" style="margin-top:16px"><table class="kr" style="min-width:640px"><thead><tr><th>인플루언서</th><th class="n">비용</th><th class="n g">초대 코드</th><th class="n">링크</th><th class="n">코드 없이 들어온 증분</th><th class="n g">최종 기여</th><th class="n">가입 1명당</th></tr></thead><tbody>{body}</tbody></table></div>
<p class="muted">{e(pr["name"])} 영상은 유료 광고 소재로도 따로 돌려 {pr["signups"]}명을 더 데려왔습니다({man(pr["cost"])}, 가입 1명당 {won(pr["cpa"])}). 이 수는 위 표에 넣지 않았습니다.</p>
<h3 style="margin-top:22px">계산 방법</h3>
<p>최종 기여 = 초대 코드 가입 + 링크 가입 + 코드 없이 들어온 증분</p>
<ol style="line-height:1.75">
<li>코드·링크 가입은 사람이 직접 남긴 증거라 기간 제한 없이 다 셉니다. 링크 가입은 AppsFlyer가 인플루언서 매체로 잡아 오가닉과 겹치지 않습니다.</li>
<li>오가닉 증분 = 그날 한국 오가닉 가입 − 기준 {b}명(급등 전 11/14~18 평균). 비율이 아니라 가입 수로 봐서 유료 예산이 바뀌어도 흔들리지 않습니다.</li>
<li>오가닉 가입은 아무 일 없어도 하루 ±{sd}명쯤 오르내려서 기준 + {sd} × 2 = {line:.0f}명을 넘은 날만 증분으로 인정합니다.</li>
<li>초대 코드는 앱에 가입한 뒤에 넣습니다. 그래서 코드를 넣은 사람도 위 증분 안에 이미 들어 있습니다. 이 사람들은 누구 코드인지 보이니 그 인플루언서 몫으로 먼저 뺍니다.</li>
<li>남은 사람은 영상을 보고 왔지만 코드를 안 넣어서 누구 영상을 봤는지 모르는 사람입니다. 이 사람들은 그날 조회수가 1만 회 넘게 늘어난 영상끼리 나눕니다. 나누는 비율은 (코드 가입 비중 + 조회수 비중) ÷ 2입니다.<br><span class="muted">예: {ex}</span></li>
<li>둘을 반씩 섞는 이유: 코드만 보면 조회는 많은데 코드를 덜 넣은 영상이 너무 적게 받고, 조회수만 보면 가입으로 덜 이어진 영상이 너무 많이 받습니다. 미국 UGC팀 오가닉 기여 규칙에 초대 코드를 더한 방식입니다.</li>
</ol>
<h3 style="margin-top:22px">인정된 날</h3>
<p>{days}. 두 날 증분에서 코드 가입 188명을 빼면 코드 없이 들어온 증분은 {ta}명입니다.</p>
<div class="scroll"><table class="kr"><thead><tr><th>11/20~21</th><th class="n">늘어난 조회수</th><th class="n">코드 가입</th><th class="n">몫</th><th class="n">코드 없이 들어온 증분</th></tr></thead><tbody>{split}</tbody></table></div>
<p class="muted" style="margin-top:14px">한국 오가닉 가입 · {e(f["organic_daily_source"])}</p>
<div class="scroll">{chart}</div>
<p class="muted">12/6(798명)도 인정선을 넘었지만 그날 조회수가 1만 회 넘게 늘어난 1차 영상이 없어 누구에게도 주지 않았습니다. 미연이·나도 산다·한결은 업로드 뒤 인정선을 넘은 날이 없어 코드와 링크만 셉니다.</p>
<p class="muted">지스터(12/14)는 Mixpanel이 12/11에 종료돼 AppsFlyer 한국 오가닉 가입으로 같은 규칙을 적용했습니다. 기준 {z["baseline"]:.0f}명, 인정선 {z["line"]:.0f}명에 {", ".join(f"{k.replace('-', '/')} {v}명" for k, v in z["days"])}으로 넘은 날이 없습니다.</p>
<p class="muted">춘자·건강봇 같은 온드미디어는 계산에서 뺐습니다. 11/20~21 한국 계정 조회는 하루 1.7만~1.9만 회로 평소와 같았고 춘자가 하루 30만~61만 회 늘어난 11/24~26·12/4에도 한국 오가닉 가입은 오르지 않았습니다.</p></section>"""

def med_of(xs):
    xs = sorted(x for x in xs if x is not None)
    if not xs: return None
    k = len(xs) // 2
    return xs[k] if len(xs) % 2 else (xs[k - 1] + xs[k]) / 2

def cat_perf(mem):
    """2차 카테고리별 성과. 조회·가입·단가는 업로드한 사람만 센다."""
    def row(label, ms, big):
        up = [i for i in ms if i["uploaded"]]
        cost = sum(i["cost"] for i in ms); uc = sum(i["cost"] for i in up)
        v = sum(i.get("views") or 0 for i in up); sg = sum(cnt(i["user_id"]) for i in up)
        md = med_of([i.get("median") for i in ms])
        tag = "b" if big else "span"
        return (f'<tr{" class=\"grp\"" if big else ""}><td><{tag}>{e(label)}</{tag}></td><td class="n">{len(ms)}명</td><td class="n">{man(cost)}</td>'
                f'<td class="n">{views_txt(round(md)) if md is not None else "-"}</td><td class="n g">{len(up)}명</td>'
                f'<td class="n">{f"{v:,}회" if up else DASH}</td><td class="n">{f"{sg}명" if up else DASH}</td>'
                f'<td class="n g">{won1(uc / v) if v else DASH}</td><td class="n">{won(uc / sg) if sg else DASH}</td></tr>')
    body = ""
    for g, cs in ORDER:
        gm = [i for i in mem if i.get("group") == g]
        if not gm: continue
        body += row(g, gm, True)
        for c in cs:
            cm = [i for i in gm if i.get("category") == c]
            if cm: body += row(c, cm, False)
    body += row("2차 전체", mem, False).replace("<tr>", '<tr class="sum">', 1)
    head = ('<thead><tr><th>묶음 · 카테고리</th><th class="n">인원</th><th class="n">계약 금액</th><th class="n" title="사람마다 최근 릴스 10개 조회 중앙값을 구하고, 그 값들의 중앙값">평소 조회</th>'
            '<th class="n g">업로드</th><th class="n">업로드분 조회</th><th class="n">가입</th><th class="n g">조회 1회당</th><th class="n">가입 1명당</th></tr></thead>')
    return (f'<section><h2>2차 카테고리별 성과</h2><p class="muted">조회·가입·단가는 업로드한 사람만 셉니다. 평소 조회는 사람마다 최근 릴스 10개 조회 중앙값을 구한 뒤 그 값들의 중앙값입니다.</p>'
            f'<div class="scroll"><table class="kr" style="min-width:820px">{head}<tbody>{body}</tbody></table></div></section>')

CPT_CSS = """
#r3{--t1:#202029;--t2:#474753;--sub:#787C92;--ln:#E8E8EE;--nt:#F0F0F3;--bl:#0096FA;color:var(--t1);font-size:14px;line-height:20px}
#r3 .num{font-family:Nunito,'SF Pro Rounded',-apple-system,sans-serif;font-weight:700}
#r3 .card{background:#fff;border:0.6px solid var(--ln);border-radius:20px;box-shadow:0 2px 8px #1D1D1F0A;color:var(--t1)}
#r3 .pad{padding:16px}
#r3 .kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:8px}
#r3 .kpi .cap{font-size:12px;line-height:16px;color:var(--sub);font-weight:500}
#r3 .kpi .val{font-size:24px;line-height:32px;margin-top:4px}
#r3 .kpi .unit{font-size:14px;color:var(--sub);font-weight:500;margin-left:2px}
#r3 .tag{display:inline-flex;align-items:center;height:26px;padding:0 10px;border-radius:999px;font-size:12px;line-height:16px;font-weight:600;white-space:nowrap}
#r3 .tag.green{background:#DBF6CE;color:#1F9A40}
#r3 .big{margin-top:44px}
#r3 .bigtitle{display:flex;align-items:center;gap:8px;margin:0 0 12px}
#r3 .bigtitle h2{font-size:20px;line-height:28px;font-weight:700;margin:0}
#r3 .meta{color:var(--sub);font-size:14px;font-weight:500}
#r3 .cat{margin-top:8px;overflow-x:auto}
#r3 .cathead{display:flex;align-items:baseline;gap:8px;padding:16px 16px 8px}
#r3 .cathead h3{font-size:16px;line-height:22px;font-weight:600;margin:0}
#r3 .cathead .meta{font-size:12px}
#r3 table{border-collapse:separate;border-spacing:0;width:100%;min-width:0;font-size:14px;background:transparent}
#r3 th{position:sticky;top:0;z-index:2;background:#fff;text-align:left;font-size:12px;line-height:16px;font-weight:600;color:var(--sub);padding:10px 12px;border-bottom:1px solid var(--ln);white-space:nowrap}
#r3 td{padding:12px;border-bottom:1px solid var(--nt);vertical-align:top;background:transparent}
#r3 tr:last-child td{border-bottom:none}
#r3 td.thumb{width:396px}
#r3 img.g{width:372px;border-radius:12px;display:block}
#r3 .name{font-size:16px;line-height:22px;font-weight:600;color:var(--t1);text-decoration:none}
#r3 .handle{font-size:12px;line-height:16px;color:var(--sub);margin-top:2px}
#r3 .amt{font-size:18px;line-height:24px;white-space:nowrap}
#r3 .medv{font-size:16px;line-height:22px;white-space:nowrap}
#r3 .small{font-size:12px;line-height:16px;color:var(--sub);font-weight:500;background:none;border-radius:0;padding:0;white-space:normal}
#r3 .concept{font-weight:600;white-space:nowrap}
#r3 .row2{margin-top:6px;display:flex;gap:6px;flex-wrap:wrap;align-items:center}
#r3 a.up{color:var(--bl);text-decoration:none;font-weight:600}
#r3 .sumt td,#r3 .sumt th{padding:10px 16px}
@media(max-width:700px){#r3 .kpis{grid-template-columns:repeat(2,1fr)}}
"""
BIGCOL = {"운동·건강": ("#FFE8CC", "#FF993D"), "여성·엄마 일상": ("#FCE4EE", "#FF2D55"), "절약·재테크": ("#FFF7D1", "#B38F00"), "가족·돌봄": ("#EBE1FF", "#CB30E0")}

def concept_tab(mem):
    """2차 계정·컨셉. 로컬 정리 페이지(2차_계정_컨셉_정리_1217.html)와 같은 화면."""
    n = len(mem); man_ = lambda ms: sum(i["cost"] for i in ms) // 10000
    tag = lambda g: f'<span class="tag" style="background:{BIGCOL[g][0]};color:{BIGCOL[g][1]}">{e(g)}</span>'
    nup = sum(1 for i in mem if i["uploaded"] or i.get("up_post"))
    def kpi(cap, v, u): return f'<div class="card pad kpi"><div class="cap">{cap}</div><div class="val num">{v}<span class="unit">{u}</span></div></div>'
    s = [f'<section style="background:none;box-shadow:none;padding:0"><h2>에이헬스 2차 캠페인 {n}명 · 계정과 컨셉</h2><p class="muted">큰 묶음 → 카테고리 → 금액순. 영상 주제로 나누고 나이·성별은 팔로워층 칸에 적었습니다. 썸네일은 12/17 릴스 탭 맨 위 8개, 중앙값은 고정 릴스를 뺀 최근 10개(괄호는 잡힌 개수). 나이대·팔로워층은 화면을 보고 추정했습니다.</p>'
         f'<div class="kpis" style="margin-top:20px">{kpi("인원", n, "명")}{kpi("합계", man_(mem), "만 원")}{kpi("큰 묶음", len(ORDER), "개")}{kpi("업로드 완료", nup, "명")}</div>']
    s.append('<div class="card" style="margin-top:20px;overflow-x:auto"><table class="sumt"><tr><th>큰 묶음</th><th>카테고리</th><th>인원</th><th>금액</th><th>사람(금액순)</th></tr>')
    for g, cs in ORDER:
        gm = [i for i in mem if i.get("group") == g]; subs = [(c, [i for i in gm if i.get("category") == c]) for c in cs]
        subs = [(c, ms) for c, ms in subs if ms]
        for k, (c, ms) in enumerate(subs):
            first = (f'<td rowspan="{len(subs)}"><a href="#cpt-{e(g)}" style="text-decoration:none">{tag(g)}</a><div class="small" style="margin-top:6px">{len(gm)}명 · {man_(gm)}만</div></td>' if k == 0 else "")
            ppl = " · ".join(f'{e(i["name"])} {i["cost"] // 10000}' for i in sorted(ms, key=lambda i: -i["cost"]))
            s.append(f'<tr>{first}<td style="font-weight:600">{e(c)}</td><td class="num">{len(ms)}</td><td class="num" style="white-space:nowrap">{man_(ms)}만</td><td class="small" style="color:var(--t2)">{ppl}</td></tr>')
    s.append('</table></div></section>')
    for g, cs in ORDER:
        gm = [i for i in mem if i.get("group") == g]
        if not gm: continue
        s.append(f'<div class="big" id="cpt-{e(g)}"><div class="bigtitle">{tag(g)}<h2>{e(g)}</h2><span class="meta">{len(gm)}명 · {man_(gm)}만 원</span></div>')
        for c in cs:
            ms = sorted([i for i in gm if i.get("category") == c], key=lambda i: (-i["cost"], i["name"]))
            if not ms: continue
            s.append(f'<div class="card cat"><div class="cathead"><h3>{e(c)}</h3><span class="meta">{len(ms)}명 · {man_(ms)}만 원</span></div><table><tr><th>릴스 맨 위 8개</th><th>계정</th><th>금액</th><th>조회 중앙값</th><th>나이대 · 팔로워층</th><th>컨셉 · 업로드본</th></tr>')
            for i in ms:
                h = i.get("handle", ""); link = f"https://www.instagram.com/{h}/reels/"
                img = f'<img class="g" src="{e(i["thumb"])}" loading="lazy" alt="{e(i["name"])} 릴스 맨 위 8개">' if i.get("thumb") else '<span class="small">화면 찍기 전</span>'
                post = i.get("post") or i.get("up_post")
                pv = ((f'약 {views_txt(i["views"])}' if i.get("views_src") == "화면" and i["views"] >= 10000 else f'{i["views"]:,}') if i["uploaded"] and isinstance(i.get("views"), int) else i.get("up_views", ""))
                post = post if i["uploaded"] else None
                up = (f'<div class="row2"><span class="tag green">업로드 완료</span><a class="up" href="{e(post)}">업로드본 보기</a><span class="small">조회 {e(pv)}</span></div>' if post else "")
                v, k = i.get("median"), i.get("median_n") or 0
                md = "측정 전" if v is None else views_txt(v) + ("" if k >= 10 else f'<div class="small">({k}개 기준)</div>')
                fol = i.get("followers") or "-"
                s.append(f'<tr><td class="thumb"><a href="{link}">{img}</a></td>'
                         f'<td><a class="name" href="{link}">{e(i["name"])}</a><div class="handle">@{e(h)} · 팔로워 {e(fol)}</div><div class="small" style="margin-top:6px;max-width:220px">{e(i.get("account", ""))}</div></td>'
                         f'<td class="amt num">{i["cost"] // 10000}<span class="small">만</span></td><td class="medv num">{md}</td>'
                         f'<td><div style="font-weight:600">{e(i.get("persona", ""))}</div><div class="small" style="margin-top:2px">{e(i.get("audience", ""))}</div></td>'
                         f'<td><div class="concept">{e(i.get("concept", ""))}</div>{up}</td></tr>')
            s.append('</table></div>')
        s.append('</div>')
    return "".join(s)

GOAL = {"조회 캠페인": ("조회수", "목표 누적 500만 회", "조회 1회당 비용", "목표 1원 안팎"),
        "전환 캠페인": ("가입", "초대 코드와 링크 합계", "가입 1명당 비용", "목표 3,000원 이하")}
page = f"""<title>인플루언서 가입 트래킹</title><meta name="claude:viewport-fit-sides" content="cover"><link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;600;700;800&display=swap"><style>{css}
td.n,th.n{{text-align:right;white-space:nowrap}}
.idx.brand{{color:var(--brand-ink);background:var(--brand-soft)}}
code{{font:600 13.5px/1.4 ui-monospace,SFMono-Regular,Menlo,monospace;background:var(--card);border-radius:6px;padding:2px 7px}}
table.all{{min-width:1380px;font-size:14px}}table.all th,table.all td{{padding:11px 10px}}th.c{{text-align:center}}.g{{border-left:1px solid var(--line)}}table.all td:first-child,table.all td:nth-child(2){{white-space:nowrap}}table.log{{min-width:520px}}table.kr{{min-width:480px}}
.camps{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}}.camps article{{background:transparent;padding:0}}.camps h3{{margin-bottom:2px}}.pair{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin-top:12px}}@media(max-width:900px){{.camps{{grid-template-columns:1fr}}}}@media(max-width:480px){{.pair{{grid-template-columns:1fr}}}}
tr.sum td{{background:var(--head)}}tr.grp td{{background:var(--brand-soft);color:var(--brand-ink);font-weight:700;font-size:13.5px;padding:8px 10px}}
</style>
<main>
<header class="top"><span class="eyebrow">에이헬스 인플루언서 캠페인</span><h1>인플루언서 가입 트래킹</h1><p class="muted">{stamp(d["as_of"])} 기준 · 시각은 모두 한국 시간</p></header>
<nav>{{tabs}}</nav>
{{panes}}
</main>
<script>
document.querySelectorAll('nav button').forEach(b=>b.onclick=()=>{{document.querySelectorAll('nav button').forEach(x=>x.classList.toggle('active-section',x===b));document.querySelectorAll('.pane').forEach(p=>p.hidden=p.id!==b.dataset.p);}});
</script>
"""
HEAD = '''<thead><tr><th rowspan="2">인플루언서</th><th rowspan="2">업로드</th><th rowspan="2" class="n">비용</th><th colspan="5" class="c">게시물 반응</th><th colspan="4" class="c g">가입</th><th colspan="2" class="c g">비용 효율</th><th rowspan="2">초대 코드 · 링크</th></tr>
<tr><th class="n">조회</th><th class="n">좋아요</th><th class="n">댓글</th><th class="n">공유</th><th class="n">저장</th><th class="n g">초대 코드</th><th class="n">링크</th><th class="n">합계</th><th class="n" title="조회 대비 가입 비율">CVR</th><th class="n g">조회 1회당</th><th class="n">가입 1명당</th></tr></thead>'''
tabs = panes = ""
for k, rnd in enumerate(("1차", "2차")):
    mem = [i for i in infl if i.get("round") == rnd]
    if rnd == "2차": mem.sort(key=cat_key)
    cc, rr = render(mem)
    tot = sum(cnt(i["user_id"]) for i in mem); nup = sum(1 for i in mem if i["uploaded"])
    tabs += f'<button data-p="r{k+1}" class="{"active-section" if k == 0 else ""}">{rnd} 캠페인 · {len(mem)}명</button>'
    panes += (f'<div class="pane" id="r{k+1}"{"" if k == 0 else " hidden"}>' + (final1(mem) if rnd == "1차" else "") + f'<section><h2>{rnd} 핵심</h2><p class="muted">계약 {len(mem)}명 · 업로드 {nup}명 · 가입 합계 {tot}명</p><div class="camps">{cc}</div></section>'
              + (cat_perf(mem) if rnd == "2차" else "") + f'<section><h2>{rnd} 인플루언서별</h2><p class="muted">이름을 누르면 올라간 게시물이 열립니다. CVR은 조회 대비 가입 비율입니다. {SRC}</p>'
              f'<div class="scroll"><table class="all">{HEAD}<tbody>{rr}</tbody></table></div></section></div>')
mem2 = sorted([i for i in infl if i.get("round") == "2차"], key=cat_key)
tabs += f'<button data-p="r3" class="">2차 계정·컨셉 · {len(mem2)}명</button>'
panes += f'<div class="pane" id="r3" hidden>{concept_tab(mem2)}</div>'
page = page.replace("</style>", CPT_CSS + "</style>", 1)
page = page.format(tabs=tabs, panes=panes) if False else page.replace("{tabs}", tabs).replace("{panes}", panes)
(HERE / "index.html").write_text(page, encoding="utf8")
print("ok", sum(cnt(i["user_id"]) for i in infl), len(infl))
