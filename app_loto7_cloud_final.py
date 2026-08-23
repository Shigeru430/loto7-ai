# -*- coding: utf-8 -*-
"""
app_loto7_cloud_canonical_v2_5_fixed.py

LOTO7 AI v2.5 Canonical Cloud

目的:
  - loto.db なしで Streamlit Cloud 上で動く
  - 楽天×宝くじからロト7過去結果を取得
  - 取得した過去結果から v2.5 予想を生成
  - 宝くじ公式サイトから次回回号・抽選日を取得
  - UIは「今日の予想 / 実績 / シミュレーション」の3タブ

起動:
  streamlit run app_loto7_cloud_canonical_v2_5_fixed.py

requirements:
  streamlit
  pandas
  requests
  beautifulsoup4
"""

from __future__ import annotations

import itertools
import re
from datetime import date
from pathlib import Path
from typing import Iterable

import pandas as pd
import requests
import streamlit as st
from bs4 import BeautifulSoup


RAKUTEN_MONTH_URL = "https://takarakuji.rakuten.co.jp/backnumber/loto7/{yyyymm}/"
RAKUTEN_LATEST_URL = "https://takarakuji.rakuten.co.jp/backnumber/loto7/"
OFFICIAL_LOTO7_URL = "https://www.takarakuji-official.jp/ec/loto7/?knyschm=0&kujiprdShbt=61"

K = 7
MAX_NUMBER = 37
MIN_TICKETS = 2
MAX_TICKETS = 5

CANONICAL_MODEL = "LOTO7_V2_5_CANONICAL"
CANONICAL_CONTRACT = "BASE_V25_NO_EXTRA_DIVERSIFICATION"
NEXT_ROUND_CONTRACT = "LATEST_DRAW_PLUS_ONE; OFFICIAL_DATE_ONLY"


# =========================
# CSS
# =========================

def inject_css() -> None:
    st.markdown(
        """
<style>
.stApp {
  background:
    radial-gradient(circle at 12% 10%, rgba(155,124,255,.24), transparent 28%),
    radial-gradient(circle at 88% 18%, rgba(0,229,255,.15), transparent 28%),
    linear-gradient(180deg,#060711,#0b1020 55%,#060711);
  color:#f7f7fb;
}
.block-container { max-width:1180px; padding-top:1.2rem; padding-bottom:3rem; }
[data-testid="stHeader"] { background: rgba(0,0,0,0); }

.hero {
  border:1px solid rgba(255,255,255,.14);
  background:linear-gradient(135deg,rgba(255,255,255,.10),rgba(255,255,255,.045));
  border-radius:30px;
  padding:28px;
  box-shadow:0 24px 90px rgba(0,0,0,.34);
}
.kicker {
  display:inline-flex;
  border:1px solid rgba(255,255,255,.16);
  background:rgba(255,255,255,.08);
  padding:7px 13px;
  border-radius:999px;
  color:#dfe2ff;
  font-size:13px;
  letter-spacing:.08em;
}
.title {
  margin:18px 0 10px;
  font-size:clamp(34px,7vw,72px);
  font-weight:950;
  line-height:.92;
  letter-spacing:-.065em;
}
.glow {
  background:linear-gradient(90deg,#fff,#a898ff 40%,#00e5ff 70%,#fff);
  -webkit-background-clip:text;
  -webkit-text-fill-color:transparent;
}
.subtitle { color:#aeb5c9; max-width:760px; line-height:1.75; font-size:16px; }

.card {
  border:1px solid rgba(255,255,255,.13);
  background:rgba(255,255,255,.065);
  border-radius:26px;
  padding:22px;
  box-shadow:0 18px 70px rgba(0,0,0,.25);
}
.metric-card {
  border:1px solid rgba(255,255,255,.13);
  background:linear-gradient(135deg,rgba(255,255,255,.105),rgba(255,255,255,.045));
  border-radius:22px;
  padding:18px;
  min-height:112px;
}
.metric-label { color:#aeb5c9; font-size:13px; margin-bottom:8px; }
.metric-value { color:white; font-size:29px; font-weight:900; letter-spacing:-.03em; }
.metric-note { color:#c8cede; font-size:12px; margin-top:8px; }

.section-title { font-size:25px; font-weight:900; letter-spacing:-.035em; margin-bottom:10px; }
.small-muted { color:#aeb5c9; font-size:13px; line-height:1.65; }

.status-strong {
  display:inline-flex;
  padding:7px 12px;
  border-radius:999px;
  color:white;
  font-weight:850;
  background:linear-gradient(90deg,#ff4d8d,#9b7cff);
}
.status-normal {
  display:inline-flex;
  padding:7px 12px;
  border-radius:999px;
  color:#03120b;
  font-weight:850;
  background:linear-gradient(90deg,#37f29b,#00e5ff);
}

.ticket {
  border:1px solid rgba(255,255,255,.14);
  background:linear-gradient(135deg,rgba(155,124,255,.16),rgba(255,255,255,.05));
  border-radius:25px;
  padding:18px;
  margin:14px 0;
}
.ticket.hot {
  border-color:rgba(255,77,141,.38);
  background:
    radial-gradient(circle at 0% 0%, rgba(255,77,141,.25), transparent 38%),
    linear-gradient(135deg,rgba(155,124,255,.18),rgba(255,255,255,.05));
}
.ticket-header {
  display:flex;
  justify-content:space-between;
  gap:12px;
  flex-wrap:wrap;
  align-items:center;
  margin-bottom:14px;
}
.ticket-name { font-size:18px; font-weight:900; }
.ticket-score {
  font-size:12px;
  color:#dfe2ff;
  background:rgba(0,0,0,.18);
  border:1px solid rgba(255,255,255,.14);
  border-radius:999px;
  padding:5px 10px;
}

.balls { display:flex; flex-wrap:wrap; gap:9px; align-items:center; }
.balls.mini { max-width:188px; gap:7px; }
.balls.mini .ball { width:36px; height:36px; font-size:14px; }
.balls.nowrap { flex-wrap:nowrap; }
.ball {
  width:42px;
  height:42px;
  border-radius:999px;
  display:inline-flex;
  align-items:center;
  justify-content:center;
  color:white;
  font-size:16px;
  font-weight:950;
  background:
    radial-gradient(circle at 30% 24%, rgba(255,255,255,.65), transparent 22%),
    linear-gradient(135deg,#8c6bff,#00c8ff);
  box-shadow:0 10px 24px rgba(0,0,0,.34), inset 0 -8px 16px rgba(0,0,0,.18);
}
.ball.alt {
  background:
    radial-gradient(circle at 30% 24%, rgba(255,255,255,.60), transparent 22%),
    linear-gradient(135deg,#ff4d8d,#9b7cff);
}
.ball.hit {
  background:
    radial-gradient(circle at 30% 24%, rgba(255,255,255,.70), transparent 22%),
    linear-gradient(135deg,#37f29b,#00e5ff);
  box-shadow:
    0 0 16px rgba(55,242,155,.78),
    0 0 34px rgba(0,229,255,.48),
    inset 0 -8px 16px rgba(0,0,0,.18);
}
.ball.miss { opacity:.45; filter:saturate(.7); }

.pill {
  display:inline-flex;
  border:1px solid rgba(255,255,255,.14);
  background:rgba(255,255,255,.075);
  color:#e8eaff;
  border-radius:999px;
  padding:6px 10px;
  margin:4px 4px 0 0;
  font-size:12px;
}
.grade {
  display:inline-flex;
  align-items:center;
  justify-content:center;
  width:38px;
  height:38px;
  border-radius:999px;
  font-size:20px;
  font-weight:950;
  background:rgba(255,255,255,.10);
  border:1px solid rgba(255,255,255,.15);
}
.grade.good { background:linear-gradient(135deg,#37f29b,#00e5ff); color:#03120b; }
.grade.hot { background:linear-gradient(135deg,#ff4d8d,#9b7cff); color:white; }

.effect-banner {
  border:1px solid rgba(255,255,255,.16);
  border-radius:28px;
  padding:22px;
  margin:0 0 18px 0;
  text-align:center;
  background:
    radial-gradient(circle at 50% 0%, rgba(255,255,255,.16), transparent 36%),
    linear-gradient(135deg, rgba(255,255,255,.09), rgba(255,255,255,.04));
  box-shadow:0 18px 70px rgba(0,0,0,.25);
  animation: popIn .56s cubic-bezier(.2,.9,.22,1.25);
}
.effect-title {
  font-size:clamp(34px, 7vw, 64px);
  line-height:1.05;
  font-weight:1000;
  letter-spacing:-.06em;
  margin-bottom:8px;
}
.effect-sub { color:#cdd3e6; font-size:14px; }
.effect-near .effect-title { background:linear-gradient(90deg,#7dd3fc,#22d3ee); -webkit-background-clip:text; -webkit-text-fill-color:transparent; }
.effect-hit .effect-title { background:linear-gradient(90deg,#37f29b,#00e5ff); -webkit-background-clip:text; -webkit-text-fill-color:transparent; }
.effect-hot .effect-title { background:linear-gradient(90deg,#ffd166,#ff4d8d); -webkit-background-clip:text; -webkit-text-fill-color:transparent; }
.effect-super .effect-title { background:linear-gradient(90deg,#ff4d8d,#9b7cff,#00e5ff); -webkit-background-clip:text; -webkit-text-fill-color:transparent; }
.effect-jackpot .effect-title { background:linear-gradient(90deg,#fff7ad,#ffd166,#ff4d8d,#9b7cff); -webkit-background-clip:text; -webkit-text-fill-color:transparent; }
@keyframes popIn {
  0% { transform:scale(.82) translateY(14px); opacity:0; }
  70% { transform:scale(1.04) translateY(0); opacity:1; }
  100% { transform:scale(1); opacity:1; }
}
@keyframes hitFlash {
  0% { opacity:0; }
  28% { opacity:.22; }
  100% { opacity:0; }
}
.hit-flash { position:fixed; inset:0; pointer-events:none; z-index:9999; animation:hitFlash .9s ease-out forwards; }
.hit-flash.near { background:#38bdf8; }
.hit-flash.hit { background:#37f29b; }
.hit-flash.hot { background:#ffd166; }
.hit-flash.super { background:#ff4d8d; }
.hit-flash.jackpot { background:white; }

.history-card {
  border:1px solid rgba(255,255,255,.12);
  background:rgba(255,255,255,.055);
  border-radius:22px;
  padding:16px;
  margin-bottom:12px;
}

.stTabs [data-baseweb="tab-list"] { gap:10px; }
.stTabs [data-baseweb="tab"] {
  border-radius:999px;
  background:rgba(255,255,255,.07);
  border:1px solid rgba(255,255,255,.10);
  padding:10px 16px;
}
.stTabs [aria-selected="true"] {
  background:linear-gradient(90deg,rgba(155,124,255,.36),rgba(0,229,255,.18));
  border:1px solid rgba(255,255,255,.22);
}
div[data-testid="stDataFrame"] { border-radius:18px; overflow:hidden; }

@media (max-width:700px) {
  .hero { padding:22px; border-radius:24px; }
  .ball { width:38px; height:38px; font-size:15px; }
  .balls.mini .ball { width:32px; height:32px; font-size:13px; }
  .metric-value { font-size:24px; }
}
</style>
        """,
        unsafe_allow_html=True,
    )


# =========================
# Web fetch
# =========================

def _clean_text(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    return soup.get_text(" ", strip=True)


def _extract_records_from_text(text: str) -> list[dict]:
    # 月別ページ: 回号 第0667回 抽せん日 2026/03/06 本数字 9 13 ...
    pattern = re.compile(
        r"回号\s*第0*(\d+)回\s*抽せん日\s*(\d{4}/\d{2}/\d{2})\s*本数字\s*"
        r"(\d{1,2})\s+(\d{1,2})\s+(\d{1,2})\s+(\d{1,2})\s+(\d{1,2})\s+(\d{1,2})\s+(\d{1,2})\s*"
        r"ボーナス数字\s*\(?\s*(\d{1,2})\s*\)?\s*\(?\s*(\d{1,2})\s*\)?"
    )

    records = []
    for m in pattern.finditer(text):
        draw_no = int(m.group(1))
        draw_date = pd.to_datetime(m.group(2), format="%Y/%m/%d", errors="coerce")
        nums = [int(m.group(i)) for i in range(3, 10)]
        bonus = [int(m.group(10)), int(m.group(11))]
        records.append({
            "draw_no": draw_no,
            "draw_date": draw_date,
            "n1": nums[0], "n2": nums[1], "n3": nums[2], "n4": nums[3],
            "n5": nums[4], "n6": nums[5], "n7": nums[6],
            "b1": bonus[0], "b2": bonus[1],
            "source": "rakuten",
        })
    return records


@st.cache_data(ttl=60 * 60 * 6, show_spinner=False)
def fetch_loto7_history() -> pd.DataFrame:
    headers = {"User-Agent": "Mozilla/5.0"}
    today = date.today()

    # Loto7 starts in 2013. Fetch all monthly pages up to this month.
    months = []
    y, m = 2013, 4
    while (y < today.year) or (y == today.year and m <= today.month):
        months.append(f"{y:04d}{m:02d}")
        m += 1
        if m == 13:
            y += 1
            m = 1

    records = []
    for yyyymm in months:
        url = RAKUTEN_MONTH_URL.format(yyyymm=yyyymm)
        try:
            r = requests.get(url, headers=headers, timeout=10)
            if r.status_code != 200:
                continue
            r.encoding = r.apparent_encoding or "utf-8"
            records.extend(_extract_records_from_text(_clean_text(r.text)))
        except Exception:
            continue

    if not records:
        # fallback: latest page sometimes contains current month
        try:
            r = requests.get(RAKUTEN_LATEST_URL, headers=headers, timeout=10)
            r.encoding = r.apparent_encoding or "utf-8"
            records.extend(_extract_records_from_text(_clean_text(r.text)))
        except Exception:
            pass

    if not records:
        return pd.DataFrame()

    df = pd.DataFrame(records)
    df = df.drop_duplicates(subset=["draw_no"]).sort_values("draw_no").reset_index(drop=True)
    return df


@st.cache_data(ttl=60 * 60 * 3, show_spinner=False)
def fetch_next_official() -> tuple[str, str]:
    """
    Return (round_text, date_text). If not found, return ("-", "不明").
    """
    headers = {"User-Agent": "Mozilla/5.0"}
    try:
        r = requests.get(OFFICIAL_LOTO7_URL, headers=headers, timeout=10)
        r.encoding = r.apparent_encoding or "utf-8"
        text = _clean_text(r.text)

        round_match = re.search(r"第0*(\d+)回", text)
        date_match = re.search(r"(\d{4})[/-](\d{1,2})[/-](\d{1,2})", text)

        round_text = f"第{int(round_match.group(1)):04d}回" if round_match else "-"
        date_text = (
            f"{int(date_match.group(1)):04d}-{int(date_match.group(2)):02d}-{int(date_match.group(3)):02d}"
            if date_match else "不明"
        )
        return round_text, date_text
    except Exception:
        return "-", "不明"


# =========================
# Prediction logic v2.5
# =========================

def nums(row: pd.Series) -> tuple[int, ...]:
    return tuple(sorted(int(row[f"n{i}"]) for i in range(1, 8)))

# UI compatibility alias. Prediction core uses canonical nums().
row_nums = nums



def numbers_text(nums) -> str:
    return "-".join(f"{int(n):02d}" for n in nums)


def split_nums(text: str) -> list[str]:
    if pd.isna(text):
        return []
    return [x.strip().zfill(2) for x in str(text).replace(",", "-").split("-") if x.strip()]


def balls_html(text: str, alt: bool = False, hit_set: set[str] | None = None, mini: bool = False, nowrap: bool = False) -> str:
    vals = split_nums(text)
    hit_set = hit_set or set()
    out = []
    for n in vals:
        cls = "ball alt" if alt else "ball"
        if hit_set:
            cls += " hit" if n in hit_set else " miss"
        out.append(f'<span class="{cls}">{n}</span>')
    wrap_cls = "balls"
    if mini:
        wrap_cls += " mini"
    if nowrap:
        wrap_cls += " nowrap"
    return f'<div class="{wrap_cls}">' + "".join(out) + "</div>"


def count_consecutive(combo: Iterable[int]) -> int:
    c = sorted(combo)
    return sum(1 for a, b in zip(c, c[1:]) if b - a == 1)



def all_sets(df: pd.DataFrame) -> list[set[int]]:
    return [set(nums(r)) for _, r in df.iterrows()]



def calc_number_features(df: pd.DataFrame) -> pd.DataFrame:
    sets = all_sets(df)
    total = len(df)
    expected = total * K / MAX_NUMBER

    recent_10 = sets[-10:]
    recent_20 = sets[-20:]
    recent_50 = sets[-50:]
    recent_100 = sets[-100:]

    rows = []
    for n in range(1, MAX_NUMBER + 1):
        count = sum(n in s for s in sets)
        diff = count - expected

        last_idx = None
        for i in range(len(sets) - 1, -1, -1):
            if n in sets[i]:
                last_idx = i
                break

        cold_gap = total if last_idx is None else total - 1 - last_idx

        c10 = sum(n in s for s in recent_10)
        c20 = sum(n in s for s in recent_20)
        c50 = sum(n in s for s in recent_50)
        c100 = sum(n in s for s in recent_100)

        hot_score = c10 * 4.0 + c20 * 2.0 + c50 + c100 * 0.5
        balance_score = max(0.0, -diff) + cold_gap * 0.20 + c50 * 0.50
        axis_score = hot_score + balance_score * 0.35 + max(0.0, -diff) * 0.20
        support_score = balance_score + hot_score * 0.20 + cold_gap * 0.15

        rows.append({
            "number": n,
            "main_count": count,
            "diff_from_expected": diff,
            "cold_gap": cold_gap,
            "last10": c10,
            "last20": c20,
            "last50": c50,
            "last100": c100,
            "hot_score": hot_score,
            "balance_score": balance_score,
            "axis_score": axis_score,
            "support_score": support_score,
        })

    return pd.DataFrame(rows)



def calc_pair_counts(df: pd.DataFrame) -> dict[tuple[int, int], int]:
    counts = {}
    for _, r in df.iterrows():
        ns = nums(r)
        for a, b in itertools.combinations(ns, 2):
            counts[(a, b)] = counts.get((a, b), 0) + 1
    return counts



def calc_transition_counts(df: pd.DataFrame) -> dict[tuple[int, int], int]:
    sets = all_sets(df)
    counts = {}
    for i in range(len(sets) - 1):
        for a in sets[i]:
            for b in sets[i + 1]:
                counts[(a, b)] = counts.get((a, b), 0) + 1
    return counts



def calc_shape(df: pd.DataFrame) -> dict[str, float]:
    sums, odds, lows, consecs = [], [], [], []
    for _, r in df.iterrows():
        ns = nums(r)
        sums.append(sum(ns))
        odds.append(sum(n % 2 == 1 for n in ns))
        lows.append(sum(n <= MAX_NUMBER // 2 for n in ns))
        consecs.append(count_consecutive(ns))

    s = pd.Series(sums)
    return {
        "sum_low": float(s.quantile(0.25)),
        "sum_high": float(s.quantile(0.75)),
        "sum_mean": float(s.mean()),
    }



def pair_key(a: int, b: int) -> tuple[int, int]:
    return (a, b) if a < b else (b, a)



def pair_strength(combo: tuple[int, ...], pair_counts: dict[tuple[int, int], int]) -> int:
    return sum(pair_counts.get(pair_key(a, b), 0) for a, b in itertools.combinations(combo, 2))



def max_pair_count(combo: tuple[int, ...], pair_counts: dict[tuple[int, int], int]) -> int:
    vals = [pair_counts.get(pair_key(a, b), 0) for a, b in itertools.combinations(combo, 2)]
    return max(vals) if vals else 0



def transition_score(combo: tuple[int, ...], latest_nums: set[int], transition_counts: dict[tuple[int, int], int]) -> int:
    return sum(transition_counts.get((a, b), 0) for a in latest_nums for b in combo)



def build_roles(feat: pd.DataFrame) -> dict[str, list[int]]:
    return {
        "axis": feat.sort_values(["axis_score", "hot_score", "number"], ascending=[False, False, True])["number"].astype(int).tolist(),
        "hot": feat.sort_values(["hot_score", "last10", "number"], ascending=[False, False, True])["number"].astype(int).tolist(),
        "balance": feat.sort_values(["balance_score", "cold_gap", "number"], ascending=[False, False, True])["number"].astype(int).tolist(),
        "support": feat.sort_values(["support_score", "balance_score", "number"], ascending=[False, False, True])["number"].astype(int).tolist(),
    }



def make_candidate_combos(feat: pd.DataFrame, pair_counts: dict[tuple[int, int], int]) -> list[tuple[int, ...]]:
    roles = build_roles(feat)

    axis_top = roles["axis"][:9]
    hot_top = roles["hot"][:9]
    balance_top = roles["balance"][:11]
    support_top = roles["support"][:13]

    important = set(axis_top[:6] + hot_top[:6] + balance_top[:6] + support_top[:6])

    pair_candidates = []
    for (a, b), cnt in pair_counts.items():
        if a in important or b in important:
            pair_candidates.append((cnt, a, b))

    pair_candidates.sort(key=lambda x: (-x[0], x[1], x[2]))
    strong_pairs = [(a, b) for cnt, a, b in pair_candidates[:20]]

    pool = []
    for source in [axis_top, hot_top, balance_top, support_top]:
        for n in source:
            if n not in pool:
                pool.append(n)
    pool = pool[:20]

    combos = set()

    for axis in axis_top[:6]:
        for a, b in strong_pairs:
            base = {axis, a, b}
            if len(base) > K:
                continue
            rest_pool = [n for n in pool if n not in base]
            need = K - len(base)
            for rest in itertools.combinations(rest_pool, need):
                combos.add(tuple(sorted(base | set(rest))))

    for ax1, ax2 in itertools.combinations(axis_top[:6], 2):
        base = {ax1, ax2}
        rest_pool = []
        for source in [balance_top[:9], support_top[:11], hot_top[:7]]:
            for n in source:
                if n not in base and n not in rest_pool:
                    rest_pool.append(n)
        rest_pool = rest_pool[:18]
        need = K - len(base)
        for rest in itertools.combinations(rest_pool, need):
            combos.add(tuple(sorted(base | set(rest))))

    for p1, p2 in itertools.combinations(strong_pairs[:10], 2):
        base = set(p1) | set(p2)
        if len(base) > K:
            continue
        rest_pool = [n for n in pool if n not in base]
        need = K - len(base)
        for rest in itertools.combinations(rest_pool, need):
            combos.add(tuple(sorted(base | set(rest))))

    return sorted(combos)



def shape_ok(combo: tuple[int, ...], shape: dict[str, float]) -> bool:
    total = sum(combo)
    odd = sum(n % 2 == 1 for n in combo)
    low = sum(n <= MAX_NUMBER // 2 for n in combo)
    consec = count_consecutive(combo)

    if total < shape["sum_low"] - 8 or total > shape["sum_high"] + 8:
        return False
    if odd not in {2, 3, 4, 5}:
        return False
    if low not in {2, 3, 4, 5}:
        return False
    if consec >= 5:
        return False
    return True



def score_combo(combo, feat_map, pair_counts, transition_counts, latest_nums, shape) -> dict:
    axis_sum = sum(feat_map[n]["axis_score"] for n in combo)
    support_sum = sum(feat_map[n]["support_score"] for n in combo)
    hot_sum = sum(feat_map[n]["hot_score"] for n in combo)
    balance_sum = sum(feat_map[n]["balance_score"] for n in combo)

    ps = pair_strength(combo, pair_counts)
    mp = max_pair_count(combo, pair_counts)
    ts = transition_score(combo, latest_nums, transition_counts)
    consec = count_consecutive(combo)

    total = sum(combo)
    odd = sum(n % 2 == 1 for n in combo)
    low = sum(n <= MAX_NUMBER // 2 for n in combo)

    score = (
        axis_sum * 0.75
        + support_sum * 0.55
        + hot_sum * 0.16
        + balance_sum * 0.10
        + ps * 0.22
        + mp * 0.30
        + ts * 0.050
        + (5.0 if consec >= 1 else -2.0)
        - (3.0 if consec >= 4 else 0.0)
        - abs(total - shape["sum_mean"]) * 0.38
        - abs(odd - K / 2.0) * 2.2
        - abs(low - K / 2.0) * 1.8
    )

    return {
        "combo": combo,
        "score": float(score),
        "sum_main": total,
        "odd_count": odd,
        "even_count": K - odd,
        "low_count": low,
        "high_count": K - low,
        "consecutive_pairs": consec,
        "pair_strength": int(ps),
        "max_pair_count": int(mp),
        "transition_score": int(ts),
    }



def generate_scored(df):
    feat = calc_number_features(df)
    pair_counts = calc_pair_counts(df)
    transition_counts = calc_transition_counts(df)
    shape = calc_shape(df)
    latest_nums = set(nums(df.iloc[-1]))
    feat_map = {int(r["number"]): r.to_dict() for _, r in feat.iterrows()}

    scored = []
    for combo in make_candidate_combos(feat, pair_counts):
        if shape_ok(combo, shape):
            scored.append(score_combo(combo, feat_map, pair_counts, transition_counts, latest_nums, shape))

    scored.sort(key=lambda x: (-x["score"], -x["pair_strength"], -x["transition_score"], x["combo"]))
    return scored



def decide_ticket_count(scored):
    if len(scored) < 2:
        return 0, "候補不足", {}

    top1 = scored[0]
    top2 = scored[1]
    top3 = scored[2] if len(scored) >= 3 else scored[1]
    top5 = scored[4] if len(scored) >= 5 else scored[-1]

    avg_top2_score = (top1["score"] + top2["score"]) / 2.0
    avg_top3_score = sum(s["score"] for s in scored[:3]) / min(3, len(scored))
    avg_top5_score = sum(s["score"] for s in scored[:5]) / min(5, len(scored))
    avg_pair_top2 = (top1["pair_strength"] + top2["pair_strength"]) / 2.0
    avg_transition_top2 = (top1["transition_score"] + top2["transition_score"]) / 2.0

    count = MIN_TICKETS
    reasons = ["最低2点"]

    if avg_top2_score >= 600 and avg_pair_top2 >= 440 and avg_transition_top2 >= 1100:
        count = 3
        reasons.append("上位2口が強い")

    if avg_top3_score >= 595 and top3["pair_strength"] >= 430 and top3["transition_score"] >= 1080:
        count = 4
        reasons.append("3口目まで強い")

    if avg_top5_score >= 585 and top5["pair_strength"] >= 420 and top5["transition_score"] >= 1060:
        count = 5
        reasons.append("5口目まで厚い")

    metrics = {
        "avg_top2_score": avg_top2_score,
        "avg_top3_score": avg_top3_score,
        "avg_top5_score": avg_top5_score,
        "avg_pair_top2": avg_pair_top2,
        "avg_transition_top2": avg_transition_top2,
        "top1_score": top1["score"],
        "top2_score": top2["score"],
        "top3_score": top3["score"],
        "top5_score": top5["score"],
    }

    return min(count, MAX_TICKETS), " / ".join(reasons), metrics



@st.cache_data(ttl=60 * 30, show_spinner=False)
def build_prediction(history: pd.DataFrame) -> pd.DataFrame:
    if history.empty or len(history) < 200:
        return pd.DataFrame()

    scored = generate_scored(history)
    ticket_count, reason, _metrics = decide_ticket_count(scored)
    selected = scored[:ticket_count]

    latest = history.iloc[-1]
    rows = []
    for i, item in enumerate(selected, start=1):
        item = item.copy()
        combo = item.pop("combo")
        rows.append({
            "game": "loto7",
            "next_draw_no": int(latest["draw_no"]) + 1,
            "ticket_no": i,
            "prediction": numbers_text(combo),
            **item,
            "buy_ticket_count": ticket_count,
            "strength_reason": reason,
            "latest_draw_no": int(latest["draw_no"]),
            "latest_draw_date": latest["draw_date"].date().isoformat(),
            "latest_numbers": numbers_text(row_nums(latest)),
        })

    return pd.DataFrame(rows)


# =========================
# Display helpers
# =========================

def metric_card(label, value, note=""):
    st.markdown(
        f"""
<div class="metric-card">
  <div class="metric-label">{label}</div>
  <div class="metric-value">{value}</div>
  <div class="metric-note">{note}</div>
</div>
        """,
        unsafe_allow_html=True,
    )


def grade_mark(best: int) -> str:
    if best >= 7:
        return "◎"
    if best >= 5:
        return "〇"
    if best >= 4:
        return "▲"
    if best >= 3:
        return "△"
    if best >= 2:
        return "※"
    return "×"


def grade_class(best: int) -> str:
    if best >= 5:
        return "grade hot"
    if best >= 4:
        return "grade good"
    return "grade"


def get_effect_level(match_count: int) -> str:
    if match_count >= 7:
        return "jackpot"
    if match_count >= 6:
        return "super"
    if match_count >= 5:
        return "hot"
    if match_count >= 4:
        return "hit"
    if match_count >= 3:
        return "near"
    return "none"


def render_hit_effect(match_count: int, draw_no: int | None = None) -> None:
    level = get_effect_level(match_count)
    if level == "none":
        return

    title, sub, css_class = {
        "near": ("△ ニアヒット", "3個一致。あと一歩、波は来ている。", "effect-near"),
        "hit": ("🎯 的中！", "4個一致。ロト7の当選ゾーン突入。", "effect-hit"),
        "hot": ("🔥 激アツ！", "5個一致。かなり深く刺さった回。", "effect-hot"),
        "super": ("🌈 超激アツ！", "6個一致。震える領域。", "effect-super"),
        "jackpot": ("👑 JACKPOT！", "7個一致。完全捕獲。", "effect-jackpot"),
    }[level]

    draw_text = f"第{draw_no:04d}回 / " if draw_no else ""

    st.markdown(
        f"""
<div class="effect-banner {css_class}">
  <div class="effect-title">{title}</div>
  <div class="effect-sub">{draw_text}最大一致 {match_count}個 / {sub}</div>
</div>
        """,
        unsafe_allow_html=True,
    )

    if level in {"hot", "super", "jackpot"}:
        st.balloons()


def render_prediction(pred: pd.DataFrame):
    if pred.empty:
        st.warning("予想データがありません。データ取得に失敗した可能性があります。")
        return

    first = pred.iloc[0]
    ticket_count = int(first.get("buy_ticket_count", len(pred)))
    reason = str(first.get("strength_reason", ""))

    if ticket_count >= 5:
        badge = '<span class="status-strong">🔥 強い回</span>'
    elif ticket_count >= 3:
        badge = '<span class="status-strong">⚡ やや強い回</span>'
    else:
        badge = '<span class="status-normal">通常回</span>'

    st.markdown(
        f"""
<div class="card">
  <div style="display:flex;justify-content:space-between;gap:16px;flex-wrap:wrap;align-items:flex-start;">
    <div>
      <div class="section-title">第{int(first['next_draw_no']):04d}回 ロト7</div>
      <div class="small-muted">最新学習回: 第{int(first.get('latest_draw_no', 0)):04d}回 / {first.get('latest_draw_date', '-')} / {first.get('latest_numbers', '-')}</div>
    </div>
    <div>{badge}</div>
  </div>
  <div class="small-muted" style="margin-top:10px;">判定理由: {reason}</div>
</div>
        """,
        unsafe_allow_html=True,
    )

    for _, r in pred.iterrows():
        alt = int(r["ticket_no"]) % 2 == 0
        hot = "hot" if ticket_count >= 5 and int(r["ticket_no"]) <= 2 else ""
        st.markdown(
            f"""
<div class="ticket {hot}">
  <div class="ticket-header">
    <div class="ticket-name">{int(r['ticket_no'])}口目</div>
    <div class="ticket-score">score {float(r.get('score', 0)):.3f}</div>
  </div>
  {balls_html(str(r['prediction']), alt=alt, nowrap=True)}
  <div>
    <span class="pill">合計 {int(r.get('sum_main', 0))}</span>
    <span class="pill">奇偶 {int(r.get('odd_count', 0))}:{int(r.get('even_count', 0))}</span>
    <span class="pill">低高 {int(r.get('low_count', 0))}:{int(r.get('high_count', 0))}</span>
    <span class="pill">連番 {int(r.get('consecutive_pairs', 0))}</span>
    <span class="pill">pair {int(r.get('pair_strength', 0))}</span>
    <span class="pill">transition {int(r.get('transition_score', 0))}</span>
  </div>
</div>
            """,
            unsafe_allow_html=True,
        )


def build_auto_actual(pred: pd.DataFrame, history: pd.DataFrame) -> pd.DataFrame:
    if pred.empty or history.empty:
        return pd.DataFrame()

    draw_no = int(pred.iloc[0]["next_draw_no"])
    hit = history[history["draw_no"].astype(int) == draw_no]
    if hit.empty:
        return pd.DataFrame()

    actual = numbers_text(row_nums(hit.iloc[0]))
    aset = set(split_nums(actual))
    rows = []
    for _, r in pred.iterrows():
        pset = set(split_nums(r["prediction"]))
        match = sorted(pset & aset)
        rows.append({
            "draw_no": draw_no,
            "draw_date": hit.iloc[0]["draw_date"].date().isoformat(),
            "ticket_no": int(r["ticket_no"]),
            "buy_ticket_count": int(r.get("buy_ticket_count", len(pred))),
            "prediction": r["prediction"],
            "actual": actual,
            "match_count": len(match),
            "match_numbers": ",".join(match),
        })
    return pd.DataFrame(rows)


def render_actual(actual: pd.DataFrame):
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.markdown('<div class="section-title">実績履歴</div>', unsafe_allow_html=True)
    st.markdown('<div class="small-muted">実際に運用した予想の結果。次回結果が出ると自動判定できます。</div>', unsafe_allow_html=True)

    if actual.empty:
        st.info("実績履歴はまだありません。次回結果が公開されたら自動判定されます。")
        st.markdown("</div>", unsafe_allow_html=True)
        return

    df = actual.copy()
    best = (
        df.groupby("draw_no", as_index=False)
        .agg(
            draw_date=("draw_date", "first"),
            buy_ticket_count=("buy_ticket_count", "max"),
            best_match=("match_count", "max"),
            actual=("actual", "first"),
        )
        .sort_values("draw_no", ascending=False)
    )

    if not best.empty:
        latest_best = best.iloc[0]
        render_hit_effect(int(latest_best["best_match"]), int(latest_best["draw_no"]))

    for _, b in best.head(20).iterrows():
        draw_no = int(b["draw_no"])
        part = df[df["draw_no"].astype(int) == draw_no].sort_values("ticket_no")
        best_match = int(b["best_match"])
        mark = grade_mark(best_match)
        cls = grade_class(best_match)

        st.markdown(
            f"""
<div class="history-card">
  <div style="display:flex;justify-content:space-between;gap:12px;align-items:center;flex-wrap:wrap;">
    <div>
      <div style="font-weight:900;font-size:18px;">第{draw_no:04d}回</div>
      <div class="small-muted">{b.get('draw_date', '-')} / 購入 {int(b.get('buy_ticket_count', len(part)))}点 / 最大一致 {best_match}</div>
    </div>
    <div class="{cls}">{mark}</div>
  </div>
  <div style="margin-top:12px;">
    <div class="small-muted">当選数字</div>
    {balls_html(str(b.get('actual','')))}
  </div>
</div>
            """,
            unsafe_allow_html=True,
        )

        for _, r in part.iterrows():
            hit = set(split_nums(str(r.get("match_numbers", ""))))
            st.markdown(
                f"""
<div style="margin:-6px 0 14px 12px;">
  <div class="small-muted">{int(r.get('ticket_no', 0))}口目 / 一致 {int(r.get('match_count', 0))}</div>
  {balls_html(str(r.get('prediction','')), alt=False, hit_set=hit, nowrap=True)}
</div>
                """,
                unsafe_allow_html=True,
            )

    st.markdown("</div>", unsafe_allow_html=True)


def render_simulation():
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.markdown('<div class="section-title">シミュレーション</div>', unsafe_allow_html=True)
    st.markdown(
        """
<div class="small-muted">
クラウド版ではDBを置かず、オンライン取得データから予想を生成します。<br>
本格的なウォークフォワード検証はローカルPC側で実行し、結果サマリーだけGitHubに置く運用がおすすめです。
</div>
        """,
        unsafe_allow_html=True,
    )

    local_summary = Path("backtest_loto7_variable_v2_5_summary.csv")
    if local_summary.exists():
        df = pd.read_csv(local_summary, encoding="utf-8-sig")
        st.dataframe(df, use_container_width=True)
    else:
        st.info("シミュレーションCSVは未配置です。ローカル検証結果を backtest_loto7_variable_v2_5_summary.csv として置くと表示されます。")

    st.markdown("</div>", unsafe_allow_html=True)


# =========================
# Main
# =========================

def main():
    st.set_page_config(page_title="LOTO7 AI v2.5 Pro", page_icon="🎯", layout="wide")
    inject_css()

    with st.spinner("楽天×宝くじからロト7履歴を取得中..."):
        history = fetch_loto7_history()

    _official_round_unused, official_date = fetch_next_official()
    pred = build_prediction(history)
    actual = build_auto_actual(pred, history)

    if not history.empty:
        latest = history.iloc[-1]
        latest_round = f"第{int(latest['draw_no']):04d}回"
        latest_date = latest["draw_date"].date().isoformat()
        latest_nums = numbers_text(row_nums(latest))
    else:
        latest_round, latest_date, latest_nums = "-", "-", "-"

    if not pred.empty:
        ticket_count = int(pred.iloc[0].get("buy_ticket_count", len(pred)))
    else:
        ticket_count = 0

    st.markdown(
        """
<div class="hero">
  <div class="kicker">🎯 LOTO7 AI SYSTEM</div>
  <div class="title"><span class="glow">LOTO7 AI</span><br/>v2.5 Cloud</div>
  <div class="subtitle">
    DBなしで動くクラウド対応版。検証済み v2.5 Canonical ロジックで2〜5点を生成します。
  </div>
</div>
        """,
        unsafe_allow_html=True,
    )

    st.write("")

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        metric_card("最新結果", latest_round, latest_date)
    with c2:
        st.markdown(
            f"""
<div class="metric-card">
  <div class="metric-label">最新本数字</div>
  {balls_html(latest_nums, mini=True)}
</div>
            """,
            unsafe_allow_html=True,
        )
    with c3:
        if not history.empty:
            next_round = f"第{int(history.iloc[-1]['draw_no']) + 1:04d}回"
        elif not pred.empty:
            next_round = f"第{int(pred.iloc[0]['next_draw_no']):04d}回"
        else:
            next_round = "-"
        safe_official_date = official_date if official_date and official_date != "-" else "不明"
        metric_card("次回対象", next_round, f"抽選日: {safe_official_date}")
    with c4:
        note = "🔥 強い回" if ticket_count >= 5 else ("⚡ やや強い回" if ticket_count >= 3 else "通常回")
        metric_card("購入点数", f"{ticket_count}点" if ticket_count else "-", note if ticket_count else "予想なし")

    tab_today, tab_actual, tab_sim = st.tabs(["🎯 今日の予想", "🏁 実績", "🧪 シミュレーション"])

    with tab_today:
        render_prediction(pred)

    with tab_actual:
        render_actual(actual)

    with tab_sim:
        render_simulation()


if __name__ == "__main__":
    main()
