# RAIN Sentinel v0.1 — 업비트 실시간 모의매매

**실제 주문 기능 없음. API 키 필요 없음.**

## 파일
- `main.py`: 실시간 업비트 체결 WebSocket 감시, 단순 규칙 모의매매, 텔레그램 알림
- `requirements.txt`: Python 의존성
- `Dockerfile`: Railway Docker 배포

## GitHub → Railway
1. GitHub에서 **Private** 저장소 `rain-sentinel` 생성.
2. 이 폴더의 `main.py`, `requirements.txt`, `Dockerfile`, `.gitignore`를 저장소 루트에 업로드.
3. Railway → New Project → Deploy from GitHub repo → `rain-sentinel` 선택.
4. Railway 서비스 Variables에 아래 값 등록(선택):
   - `TELEGRAM_BOT_TOKEN` = BotFather에서 받은 토큰
   - `TELEGRAM_CHAT_ID` = 봇과 대화한 후 확인한 채팅 ID
   - `MARKET` = `KRW-BTC`
5. Railway Deploy Logs에서 `WebSocket connected` 확인.

## Telegram CHAT_ID 확인
1. Telegram에서 `@BotFather`를 찾아 `/newbot`으로 봇 생성.
2. 생성한 봇 채팅을 열어 `/start` 전송.
3. **자신의 브라우저에서만** `https://api.telegram.org/bot<YOUR_TOKEN>/getUpdates` 열기.
4. 응답 JSON에서 `message.chat.id` 값을 찾기. 토큰이 포함된 URL/스크린샷을 다른 사람에게 공유하지 않기.
5. Railway Variables에 토큰과 채팅 ID를 등록하고 재배포.

## 동작
- 5분 체결 흐름과 1분 공격적 매수/매도 체결대금 비율을 단순 분석.
- 규칙 충족 시 가상 20,000원 매수, 2% 손절 / 3.5% 익절 가상 매도.
- 가상 거래에 수수료 0.05%, 슬리피지 0.1%를 각 측에 적용(실제 비용과 다를 수 있음).
- UTC 날짜 기준 하루 최대 3회 신규 가상 매수, 가상 자산 평가액 기준 일일 손실 제한.
- 실행 시작 및 약 1시간마다 상태 알림(체결 데이터 수신 중일 때).

## 주의사항
- **교육·실험용 전략**: 바닥, 매집, 수익성을 검증하지 않음.
- 가상 체결은 실제 호가창·유동성을 재현하지 않음.
- 재배포/재시작 시 포지션과 거래 기록이 초기화됨. 실거래에 절대 사용하지 말 것.
- 단일 프로세스로 실행. Railway replicas=1로 유지.
- 데이터 수신 중단 중에는 상태 알림이 오지 않을 수 있으므로 Railway 서비스 상태도 확인.
- Telegram 토큰을 GitHub 파일에 저장하지 말 것.
