from pathlib import Path
import pandas as pd

CLEANED_DATA_PATH = Path("data/cleaned_data.csv")
DETAIL_DATA_PATH = Path("data/movies_detail.csv")


def get_period_stats(start_date: str, end_date: str, stat_type: str = "sum") -> dict:
    """
    정제된 일별 데이터(data/cleaned_data.csv)에서 시작일~종료일(YYYY-MM-DD) 구간의
    관객수 합계(sum) 또는 평균(mean)을 계산합니다.
    """
    if not CLEANED_DATA_PATH.exists():
        return {"ok": False, "error": "정제된 데이터 파일(data/cleaned_data.csv)이 없습니다."}

    df = pd.read_csv(CLEANED_DATA_PATH, encoding="utf-8-sig")
    if df.empty:
        return {"ok": False, "error": "정제된 데이터가 비어 있습니다."}

    min_date = str(df["date"].min())
    max_date = str(df["date"].max())

    if start_date > end_date:
        return {
            "ok": False,
            "error": f"시작일({start_date})이 종료일({end_date})보다 늦습니다.",
            "data_range": f"{min_date} ~ {max_date}",
        }

    filtered = df[(df["date"] >= start_date) & (df["date"] <= end_date)]
    if filtered.empty:
        return {
            "ok": False,
            "in_range": False,
            "message": f"조회하신 기간({start_date} ~ {end_date})에는 데이터가 없습니다. (전체 데이터 기간: {min_date} ~ {max_date})",
            "data_range": f"{min_date} ~ {max_date}",
        }

    total_value = int(filtered["value"].sum())
    avg_value = round(float(filtered["value"].mean()), 2)
    matched_days = int(len(filtered))

    return {
        "ok": True,
        "in_range": True,
        "start_date": start_date,
        "end_date": end_date,
        "stat_type": stat_type,
        "matched_days": matched_days,
        "sum": total_value,
        "mean": avg_value,
        "selected_value": avg_value if stat_type == "mean" else total_value,
        "data_range": f"{min_date} ~ {max_date}",
    }


def search_movies(
    query: str = "",
    genre: str = "",
    grad: str = "",
    nation: str = "",
    distributor: str = "",
    sort_by: str = "VIEWNG_N",
    limit: int = 10,
) -> dict:
    """
    상세 영화 데이터(data/movies_detail.csv)에서 영화명, 감독, 제작/수입/배급사,
    개봉일, 국적, 장르, 등급, 세부구분, 스크린수, 매출액, 관객수 정보를 검색하거나 상위 목록을 반환합니다.
    """
    if not DETAIL_DATA_PATH.exists():
        return {"ok": False, "error": "상세 데이터 파일(data/movies_detail.csv)이 없습니다. make_summary.py를 먼저 실행하세요."}

    df = pd.read_csv(DETAIL_DATA_PATH, encoding="utf-8-sig")
    if df.empty:
        return {"ok": False, "error": "상세 데이터가 비어 있습니다."}

    filtered = df.copy()

    if query:
        q = query.strip().lower()
        text_cols = [c for c in ["MOVIE_NM", "DRCTR_NM", "MAKR_NM", "INCME_CN", "DISTB_CM", "GENRE_NM", "GRAD_NM", "NLTY_NM", "MOVIE_SDIV_NM"] if c in filtered.columns]
        if text_cols:
            mask = pd.Series(False, index=filtered.index)
            for col in text_cols:
                mask = mask | filtered[col].astype(str).str.lower().str.contains(q, na=False, regex=False)
            filtered = filtered[mask]

    if genre and "GENRE_NM" in filtered.columns:
        filtered = filtered[filtered["GENRE_NM"].astype(str).str.contains(genre.strip(), case=False, na=False, regex=False)]

    if grad and "GRAD_NM" in filtered.columns:
        filtered = filtered[filtered["GRAD_NM"].astype(str).str.contains(grad.strip(), case=False, na=False, regex=False)]

    if nation and "NLTY_NM" in filtered.columns:
        filtered = filtered[filtered["NLTY_NM"].astype(str).str.contains(nation.strip(), case=False, na=False, regex=False)]

    if distributor:
        dist_cols = [c for c in ["DISTB_CM", "MAKR_NM", "INCME_CN"] if c in filtered.columns]
        if dist_cols:
            d_mask = pd.Series(False, index=filtered.index)
            for col in dist_cols:
                d_mask = d_mask | filtered[col].astype(str).str.contains(distributor.strip(), case=False, na=False, regex=False)
            filtered = filtered[d_mask]

    sort_col = sort_by if sort_by in filtered.columns else ("VIEWNG_N" if "VIEWNG_N" in filtered.columns else filtered.columns[0])
    if pd.api.types.is_numeric_dtype(filtered[sort_col]):
        filtered = filtered.sort_values(sort_col, ascending=False, na_position="last")

    safe_limit = max(1, min(int(limit or 10), 30))
    records = filtered.head(safe_limit).fillna("").to_dict(orient="records")

    return {
        "ok": True,
        "matched_count": int(len(filtered)),
        "returned_count": int(len(records)),
        "movies": records,
    }