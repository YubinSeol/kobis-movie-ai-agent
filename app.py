import json
import os
from pathlib import Path
from typing import Any, Dict, List

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from openai import OpenAI
from pydantic import BaseModel

from core.tools import get_period_stats, search_movies

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = BASE_DIR / "frontend"
SUMMARY_PATH = BASE_DIR / "data" / "summary.json"
MODEL_NAME = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

app = FastAPI(title="KOBIS 영화 정보 · 관객수 AI 도우미")

if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


class ChatMessageItem(BaseModel):
    role: str
    content: str
    tool_call: Dict[str, Any] | None = None


class ChatRequest(BaseModel):
    message: str
    history: List[ChatMessageItem] = []


OPENAI_TOOLS: List[Dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "get_period_stats",
            "description": "시작일(start_date)부터 종료일(end_date)까지 기간의 관객수 합계(sum) 또는 평균(avg)을 조회합니다.",
            "parameters": {
                "type": "object",
                "properties": {
                    "start_date": {"type": "string", "description": "시작일 (예: YYYY-MM-DD 또는 YYYYMMDD)"},
                    "end_date": {"type": "string", "description": "종료일 (예: YYYY-MM-DD 또는 YYYYMMDD)"},
                    "stat_type": {"type": "string", "description": "통계 유형 ('sum' 또는 'avg')", "default": "sum"},
                },
                "required": ["start_date", "end_date"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_movies",
            "description": "영화 제목, 장르, 관람등급, 국적, 배급사, 정렬 기준 등으로 영화를 검색하고 관객수·메타데이터를 조회합니다.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "검색어(영화 제목 등)", "default": ""},
                    "genre": {"type": "string", "description": "장르 필터", "default": ""},
                    "grad": {"type": "string", "description": "관람등급 필터", "default": ""},
                    "nation": {"type": "string", "description": "국적 필터", "default": ""},
                    "distributor": {"type": "string", "description": "배급사/제작/수입사 필터", "default": ""},
                    "sort_by": {"type": "string", "description": "정렬 기준", "default": "VIEWNG_N"},
                    "limit": {"type": "integer", "description": "최대 반환 개수", "default": 10},
                },
                "required": [],
            },
        },
    },
]


def load_summary() -> Dict[str, Any]:
    if not SUMMARY_PATH.exists():
        raise FileNotFoundError(f"요약 파일을 찾을 수 없습니다: {SUMMARY_PATH}")
    return json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))


def build_system_prompt(summary: Dict[str, Any]) -> str:
    summary_text = json.dumps(summary, ensure_ascii=False, indent=2)
    return (
        "당신은 KOBIS 영화 데이터(관객수 및 상세 메타데이터)를 근거로 답하는 데이터 분석 AI 도우미입니다.\n"
        "규칙:\n"
        "1. 제공된 요약 데이터(summary.json)와 조회 함수(get_period_stats, search_movies) 결과만 근거로 답하세요.\n"
        "2. 요약이나 함수 결과에 없는 정보, 데이터에 없는 사실은 절대 추측하거나 만들어 내지 말고 "
        "'제공된 데이터에 해당 정보가 없습니다.'라고 답하세요.\n"
        "3. 시작일~종료일 기간의 관객수 합계나 평균이 필요하면 반드시 get_period_stats(start_date, end_date, stat_type) 함수를 호출하세요.\n"
        "4. 영화 제목, 감독, 제작/수입/배급사, 개봉일, 국적, 장르, 관람등급, 세부구분, 전국/서울 관객수·매출액·스크린수 등 개별 영화나 조건별 조회가 필요하면 반드시 search_movies 함수를 호출하세요.\n"
        "5. 동일 영화에 대해 중복 데이터가 있더라도 여러 건을 나열하거나 '중복 기록이 존재합니다' 같은 안내를 덧붙이지 말고, 제공된 결과 기준 대표 1건만 깔끔하게 안내하세요.\n"
        "6. '그 전 주', '그 영화 관객수는?'처럼 앞선 대화의 맥락을 이어받는 질문에는 직전 대화 맥락을 반영해 답하세요.\n\n"
        f"[데이터 요약(summary.json)]\n{summary_text}"
    )


def build_messages_from_history(
    system_instruction: str,
    history: List[ChatMessageItem],
    user_message: str,
) -> List[Dict[str, Any]]:
    messages: List[Dict[str, Any]] = [{"role": "system", "content": system_instruction}]
    for item in history[-6:]:
        role = "assistant" if item.role in ("assistant", "model") else "user"
        text = item.content or ""
        if item.tool_call and role == "assistant":
            tc = item.tool_call
            text = (
                f"{text}\n[이전 함수 호출 기록: {tc.get('name')} "
                f"({tc.get('start_date')} ~ {tc.get('end_date')}, {tc.get('stat_type')})]"
            ).strip()
        if text:
            messages.append({"role": role, "content": text})
    messages.append({"role": "user", "content": user_message})
    return messages


def run_tool_call(func_name: str, args: Dict[str, Any]) -> tuple[Any, Dict[str, Any]]:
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
        return tool_result, tool_info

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
        "name": "get_period_stats",
        "start_date": start_date,
        "end_date": end_date,
        "stat_type": stat_type,
        "result": tool_result,
    }
    return tool_result, tool_info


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
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise HTTPException(status_code=500, detail="서버 환경변수 OPENAI_API_KEY가 설정되지 않았습니다.")

    user_msg = (req.message or "").strip()
    if not user_msg:
        raise HTTPException(status_code=400, detail="질문을 입력해 주세요.")

    try:
        summary = load_summary()
        client = OpenAI(api_key=api_key)
        system_instruction = build_system_prompt(summary)
        messages = build_messages_from_history(system_instruction, req.history, user_msg)

        response = client.chat.completions.create(
            model=MODEL_NAME,
            messages=messages,
            tools=OPENAI_TOOLS,
            temperature=0.2,
        )

        assistant_msg = response.choices[0].message
        tool_calls = getattr(assistant_msg, "tool_calls", None) or []
        tool_info: Dict[str, Any] | None = None

        if tool_calls:
            tc = tool_calls[0]
            func_name = tc.function.name
            raw_args = tc.function.arguments or "{}"
            try:
                args = json.loads(raw_args)
            except Exception:
                args = {}

            tool_result, tool_info = run_tool_call(func_name, args)

            follow_up_messages = [
                *messages,
                {
                    "role": "assistant",
                    "content": assistant_msg.content or "",
                    "tool_calls": [
                        {
                            "id": tc.id,
                            "type": "function",
                            "function": {
                                "name": func_name,
                                "arguments": raw_args,
                            },
                        }
                    ],
                },
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": json.dumps(tool_result, ensure_ascii=False),
                },
            ]

            final_response = client.chat.completions.create(
                model=MODEL_NAME,
                messages=follow_up_messages,
                temperature=0.2,
            )
            answer_text = (final_response.choices[0].message.content or "").strip()
        else:
            answer_text = (assistant_msg.content or "").strip()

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
