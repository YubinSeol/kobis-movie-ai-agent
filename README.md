# KOBIS 영화 정보 · 관객수 AI 에이전트

KOBIS(영화진흥위원회) 영화 데이터 및 관객수 통계를 바탕으로 자연어 질의응답, 영화 정보 검색, 기간별 관객수 통계 조회를 지원하는 웹 서비스입니다.

## 배포 주소
- Live URL: https://kobis-movie-ai-agent.vercel.app

## 프로젝트 구조
- `app.py`: FastAPI 기반 웹 서버, API 엔드포인트 및 OpenAI 함수 호출 연동
- `core/tools.py`: 기간별 통계 조회(`get_period_stats`) 및 중복 제거가 적용된 영화 검색(`search_movies`) 도구 함수
- `data/summary.json`: 사전 집계 및 정제된 KOBIS 요약 데이터
- `data/cleaned_data.csv`, `data/movies_detail.csv`: 기간별 통계 및 상세 영화 검색용 데이터 파일
- `analysis/make_summary.py`: 원본 데이터를 바탕으로 요약 및 정제 데이터를 생성하는 분석 스크립트
- `frontend/index.html`: 다크·레드·골드 극장 박스오피스 테마의 채팅 및 조회 화면
- `requirements.txt`: FastAPI, OpenAI, Pandas 등 실행 의존성 목록
- `기획서.md`: 서비스 기획 및 기능 정의 문서
- `제작검증기록.md`: 구현, 배포 및 기능 검증 기록

## 주요 기능
- 요약 데이터 및 상세 영화 데이터 기반 질의응답
- 특정 기간(시작일~종료일) 관객수 합계·평균 조회(`get_period_stats`)
- 영화명/조건 기반 영화 검색 및 중복 영화 데이터 통합(대표 1건 기준 안내)(`search_movies`)
- 이전 대화 맥락 반영 및 대화 초기화 지원

## 환경 변수 및 의존성 설정
- `OPENAI_API_KEY`: OpenAI API 호출을 위한 필수 환경 변수 (Vercel 프로젝트 Environment Variables에 등록)
- `OPENAI_MODEL`: 사용할 OpenAI 모델명 (선택, 미설정 시 `gpt-4o-mini` 사용)
- `requirements.txt`: `fastapi`, `uvicorn`, `pydantic`, `python-dotenv`, `pandas`, `openai` 패키지 포함
