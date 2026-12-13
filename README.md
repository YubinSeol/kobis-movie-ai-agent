# KOBIS 개봉일 기준 영화 관객수 AI 도우미

공공 영화 박스오피스 데이터(`KC_KOBIS_BOX_OFFIC_MOVIE_INFO`)를 정제·요약한 뒤, 요약 정보와 기간별 수치 조회 함수(`get_period_stats`)를 활용해 질문에 답하는 웹 채팅 서비스입니다.

- **배포 주소:** (배포 완료 후 URL 기입)
- **실행 방법:**
  1. 의존성 설치: `pip install -r requirements.txt`
  2. 데이터 정제 및 요약/차트 재생성: `python analysis/make_summary.py` (노트북 사용 시 셀을 위에서부터 차례대로 모두 실행)
  3. 로컬 서버 실행: `uvicorn app:app --reload`
- **환경변수 이름:** `GEMINI_API_KEY` (실제 키 값은 코드나 저장소에 적지 않고 `.env` 및 배포 환경변수에 설정)
- **사용한 LLM 모델 이름:** (연결한 Gemini 모델명 기입)
- **데이터 출처:**
  - 기관/데이터명: 문화 빅데이터 플랫폼 / KOBIS 박스오피스 영화정보 (`KC_KOBIS_BOX_OFFIC_MOVIE_INFO_202512` ~ `202609`)
  - 페이지 주소 및 이용 조건: 문화 빅데이터 플랫폼 포털에서 확인한 개방 이용 조건 및 라이선스 기준 준수(개인정보 미포함)
- **산출물 위치:**
  - 분석 노트: `analysis/analysis_note.md` (차트: `analysis/chart.png`)
  - 요약 파일: `data/summary.json` (원본: `data/raw_data.csv`, 정제 데이터: `data/cleaned_data.csv`)