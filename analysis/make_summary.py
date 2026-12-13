from pathlib import Path
import json
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
SUMMARY_PATH = DATA_DIR / "summary.json"
CLEANED_PATH = DATA_DIR / "cleaned_data.csv"
DETAIL_PATH = DATA_DIR / "movies_detail.csv"

csv_files = sorted(DATA_DIR.glob("KC_KOBIS_BOX_OFFIC_MOVIE_INFO_*.csv"))
if not csv_files:
    raise FileNotFoundError(f"CSV 파일을 찾을 수 없습니다: {DATA_DIR}")

dfs = []
for f in csv_files:
    try:
        df_part = pd.read_csv(f, encoding="utf-8-sig")
    except UnicodeDecodeError:
        df_part = pd.read_csv(f, encoding="cp949")
    dfs.append(df_part)

raw_df = pd.concat(dfs, ignore_index=True)

# 숫자형 컬럼 정리
num_cols = ["TOT_SCRN", "SALES_PRI", "VIEWNG_N", "VIEWNG_NMPR_CO", "SEOUL_SA", "SEOUL_VIE"]
for col in num_cols:
    if col in raw_df.columns:
        raw_df[col] = pd.to_numeric(
            raw_df[col].astype(str).str.replace(",", "", regex=False).str.strip(),
            errors="coerce",
        )

# 관객수 컬럼 통일 (VIEWNG_N 우선, 없으면 VIEWNG_NMPR_CO)
if "VIEWNG_N" in raw_df.columns and "VIEWNG_NMPR_CO" in raw_df.columns:
    raw_df["VIEWNG_N"] = raw_df["VIEWNG_N"].fillna(raw_df["VIEWNG_NMPR_CO"])
    viewer_col = "VIEWNG_N"
elif "VIEWNG_N" in raw_df.columns:
    viewer_col = "VIEWNG_N"
elif "VIEWNG_NMPR_CO" in raw_df.columns:
    viewer_col = "VIEWNG_NMPR_CO"
else:
    viewer_col = raw_df.columns[-1]

# 날짜 컬럼 정리
date_col = "OPN_DE" if "OPN_DE" in raw_df.columns else raw_df.columns[0]
parsed_dates = pd.to_datetime(raw_df[date_col].astype(str).str.strip(), errors="coerce")
raw_df["open_date"] = parsed_dates.dt.strftime("%Y-%m-%d")

# 상세 데이터 저장 (대표 1건만 남기도록 중복 제거 후 정렬)
detail_df = raw_df.copy()
if "MOVIE_NM" in detail_df.columns:
    detail_df["MOVIE_NM"] = detail_df["MOVIE_NM"].astype(str).str.strip()

sort_target = viewer_col if viewer_col in detail_df.columns else ("SALES_PRI" if "SALES_PRI" in detail_df.columns else None)
if sort_target:
    detail_df = detail_df.sort_values(sort_target, ascending=False, na_position="last")

if "MOVIE_NM" in detail_df.columns:
    detail_df["_dedup_title"] = detail_df["MOVIE_NM"].astype(str).str.strip().str.lower()
    if "open_date" in detail_df.columns:
        detail_df = detail_df.drop_duplicates(subset=["_dedup_title", "open_date"], keep="first")
    else:
        detail_df = detail_df.drop_duplicates(subset=["_dedup_title"], keep="first")
    detail_df = detail_df.drop(columns=["_dedup_title"])

detail_df = detail_df.reset_index(drop=True)
detail_df.to_csv(DETAIL_PATH, index=False, encoding="utf-8-sig")

# 일별 시계열 데이터 생성 (cleaned_data.csv)
cleaned = (
    raw_df.dropna(subset=["open_date", viewer_col])
    .groupby("open_date", as_index=False)[viewer_col]
    .sum()
    .rename(columns={"open_date": "date", viewer_col: "value"})
    .sort_values("date")
    .reset_index(drop=True)
)
cleaned["value"] = pd.to_numeric(cleaned["value"], errors="coerce").fillna(0).round(0).astype(int)
cleaned["rolling_7d_mean"] = cleaned["value"].rolling(7, min_periods=1).mean().round(2)
cleaned["pct_change"] = (cleaned["value"].pct_change() * 100).round(2)
cleaned.to_csv(CLEANED_PATH, index=False, encoding="utf-8-sig")

# 요약 정보(summary.json) 갱신
existing_summary = {}
if SUMMARY_PATH.exists():
    try:
        existing_summary = json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))
    except Exception:
        existing_summary = {}

max_idx = cleaned["value"].idxmax()
min_idx = cleaned["value"].idxmin()

summary = {
    "title": "KOBIS 영화 관객수 분석",
    "period": f"{cleaned['date'].iloc[0]} ~ {cleaned['date'].iloc[-1]}",
    "count": int(len(cleaned)),
    "total_records": int(len(detail_df)),
    "available_columns": list(detail_df.columns),
    "metrics": {
        "total": int(cleaned["value"].sum()),
        "daily_mean": round(float(cleaned["value"].mean()), 2),
        "daily_max": {
            "date": str(cleaned["date"].iloc[max_idx]),
            "value": int(cleaned["value"].iloc[max_idx]),
        },
        "daily_min": {
            "date": str(cleaned["date"].iloc[min_idx]),
            "value": int(cleaned["value"].iloc[min_idx]),
        },
    },
    "trend": existing_summary.get("trend", []),
    "observations": existing_summary.get("observations", []),
}

SUMMARY_PATH.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
print(
    f"완료: {len(csv_files)}개 CSV 병합 -> movies_detail.csv ({len(detail_df)}건), "
    f"cleaned_data.csv ({len(cleaned)}일), summary.json 생성"
)
