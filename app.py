import json
import os
from pathlib import Path
from typing import Any, Dict, List

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from google import genai
from google.genai import types
from pydantic import BaseModel

from core.tools import get_period_stats, search_movies

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = BASE_DIR / "frontend"
SUMMARY_PATH = BASE_DIR / "data" / "summary.json"
MODEL_NAME = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

app = FastAPI(title="KOBIS 개봉일 기준 영화 관객수 AI 도우미")

if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


class ChatMessageItem(BaseModel):
    role: str
    content: str
    tool_call: Dict[str, Any] | None = None


class ChatRequest(BaseModel):
    message: str
    history: List[ChatMessageItem] = []


def load_summary() -> Dict[str, Any]:
    if not SUMMARY_PATH.exists():
        raise FileNotFoundError(f"요약 파일을 찾을 수 없습니다: {SUMMARY_PATH}")
    return json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))


def build_system_prompt(summary: Dict[str, Any]) -> str:
    summary_text = json.dumps(summary, ensure_ascii=False, indent=2)
    return (
        "당신은 문화 빅데이터 플랫폼의 KOBIS 영화 데이터(개봉일 OPN_DE 기준 일별 관객수 VIEWNG_NMPR_CO 및 상세 메타데이터)를 "
        "근거로 답하는 데이터 분석 AI 카운슬러입니다.\n"
        "규칙:\n"
        "1. 제공된 요약 데이터(summary.json)와 조회 함수(get_period_stats, search_movies) 결과만 근거로 답하세요.\n"
        "2. 요약이나 함수 결과에 없는 정보, 데이터 기간 밖의 날짜나 사실은 절대 추측하거나 만들어 내지 말고 "
        "'제공된 데이터에 해당 정보가 없습니다.'라고 답하세요.\n"
        "3. 시작일~종료일 기간의 관객수 합계나 평균이 필요하면 반드시 get_period_stats(start_date, end_date, stat_type) 함수를 호출하세요.\n"
        "4. 영화 제목, 감독, 제작/수입/배급사, 개봉일, 국적, 장르, 관람등급, 세부구분, 전국/서울 관객수·매출액·스크린수 등 개별 영화나 조건별 조회가 필요하면 반드시 search_movies 함수를 호출하세요.\n"
        "5. '그 전 주', '그 영화 관객수는?'처럼 앞선 대화의 맥락을 이어받는 질문에는 직전 대화 맥락을 반영해 답하세요.\n\n"
        f"[데이터 요약(summary.json)]\n{summary_text}"
    )


def build_contents_from_history(history: List[ChatMessageItem], user_message: str) -> List[types.Content]:
    contents: List[types.Content] = []
    # 직전 질문/답변 흐름을 유지하기 위해 최근 대화 6개 항목을 반영
    for item in history[-6:]:
        role = "model" if item.role in ("assistant", "model") else "user"
        text = item.content or ""
        if item.tool_call and role == "model":
            tc = item.tool_call
            text = (
                f"{text}\n[이전 함수 호출 기록: {tc.get('name')} "
                f"({tc.get('start_date')} ~ {tc.get('end_date')}, {tc.get('stat_type')})]"
            ).strip()
        if text:
            contents.append(types.Content(role=role, parts=[types.Part.from_text(text=text)]))
    contents.append(types.Content(role="user", parts=[types.Part.from_text(text=user_message)]))
    return contents


@app.get("/")
def index():
    index_file = FRONTEND_DIR / "index.html"
    if not index_file.exists():
        return {"message": "frontend/index.html 파일이 필요합니다."}
    return FileResponse(str(index_file))


@app.get("/api/health")
def api_health():
    return {"status": "ok", "model": MODEL_NAME}


@app.get("/api/summary")
def api_summary():
    try:
        return load_summary()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/api/chat")
def api_chat(req: ChatRequest):
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise HTTPException(status_code=500, detail="서버 환경변수 GEMINI_API_KEY가 설정되지 않았습니다.")

    user_msg = (req.message or "").strip()
    if not user_msg:
        raise HTTPException(status_code=400, detail="질문을 입력해 주세요.")

    try:
        summary = load_summary()
        client = genai.Client(api_key=api_key)
        system_instruction = build_system_prompt(summary)
        contents = build_contents_from_history(req.history, user_msg)

        config = types.GenerateContentConfig(
            system_instruction=system_instruction,
            tools=[get_period_stats, search_movies],
            temperature=0.2,
        )

        response = client.models.generate_content(
            model=MODEL_NAME,
            contents=contents,
            config=config,
        )

        tool_info: Dict[str, Any] | None = None
        function_calls = getattr(response, "function_calls", None) or []

        if function_calls:
            fc = function_calls[0]
            func_name = fc.name or "get_period_stats"
            args = dict(fc.args or {})

            if func_name == "search_movies":
                tool_result = search_movies(
                    query=str(args.get("query", "")),
                    genre=str(args.get("genre", "")),
                    grad=str(args.get("grad", "")),
                    nation=str(args.get("nation", "")),
                    distributor=str(args.get("distributor", "")),
                    sort_by=str(args.get("sort_by", "VIEWNG_N")),
                    limit=int(args.get("limit", 10) or 10),
                )
                tool_info = {
                    "called": True,
                    "name": func_name,
                    "args": args,
                    "result": tool_result,
                }
            else:
                start_date = str(args.get("start_date", ""))
                end_date = str(args.get("end_date", ""))
                stat_type = str(args.get("stat_type", "sum"))
                tool_result = get_period_stats(
                    start_date=start_date,
                    end_date=end_date,
                    stat_type=stat_type,
                )
                tool_info = {
                    "called": True,
                    "name": func_name,
                    "start_date": start_date,
                    "end_date": end_date,
                    "stat_type": stat_type,
                    "result": tool_result,
                }

            follow_up_contents = [
                *contents,
                types.Content(
                    role="model",
                    parts=[types.Part.from_function_call(name=func_name, args=args)],
                ),
                types.Content(
                    role="user",
                    parts=[
                        types.Part.from_function_response(
                            name=func_name,
                            response={"result": tool_result},
                        )
                    ],
                ),
            ]
            final_response = client.models.generate_content(
                model=MODEL_NAME,
                contents=follow_up_contents,
                config=config,
            )
            answer_text = (final_response.text or "").strip()
        else:
            answer_text = (response.text or "").strip()

        if not answer_text:
            answer_text = "답변을 생성하지 못했습니다. 잠시 후 다시 시도해 주세요."

        return {
            "answer": answer_text,
            "tool_call": tool_info,
        }

    except HTTPException:
        raise
    except Exception as exc:
        print("CHAT ERROR:", repr(exc))
        raise HTTPException(status_code=500, detail=str(exc)) from exc