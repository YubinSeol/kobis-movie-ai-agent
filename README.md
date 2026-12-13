# KOBIS 영화 관객수 AI 에이전트

KOBIS(영화진흥위원회) 개봉일 기준 영화 관객수 데이터를 바탕으로 자연어 질의응답 및 기간별 통계 조회를 지원하는 AI 에이전트 웹 서비스입니다.

## 배포 주소
- Live URL: https://kobis-movie-ai-agent.vercel.app

## 프로젝트 구조
- `app.py`: FastAPI 기반 서버 및 API 엔드포인트
- `core/tools.py`: 기간별 통계 조회(`get_period_stats`) 및 영화 검색(`search_movies`) 도구 함수
- `data/summary.json`: 사전 집계 및 정제된 KOBIS 요약 데이터
- `analysis/make_summary.py`: 원본 데이터를 바탕으로 `data/summary.json`을 생성하는 분석 스크립트
- `frontend/`: 사용자 채팅 및 조회 화면 프론트엔드
- `기획서.md`: 서비스 기획 및 기능 정의 문서
- `제작검증기록.md`: 구현, 배포 및 기능 검증 기록

## 주요 기능
- 요약 데이터 기반 영화 및 관객수 질의응답
- 특정 기간(시작일~종료일) 지정 수치 통계 조회(`get_period_stats`)
- 영화명/조건 기반 검색(`search_movies`)
- 브라우저 새로고침 시 대화 이력 유지 지원

## 환경 변수 설정
- `GEMINI_API_KEY`: Gemini API 호출을 위한 환경 변수 (Vercel 프로젝트 Environment Variables에 등록)
