# 티밀리 · T1 경기 일정 (비공식 팬 제작)

T1 리그 오브 레전드 경기 일정을 구글 캘린더처럼 보여주는 설치형 웹 앱(PWA)입니다. T1 및 라이엇 게임즈와 관련이 없습니다.

## 파일
- `index.html` 앱 화면 (일정 목록 / 월 달력, 경기 상세, 중계·티켓 링크)
- `schedule.json` 일정 데이터. 매일 아침 이 파일만 업데이트됩니다.
- `manifest.webmanifest`, `sw.js`, `icons/` 설치, 오프라인 지원, 알림
- `cal/*.ics` 구글 캘린더 구독용 피드 (`python3 tools/build_ics.py`로 생성)

## 공개 방법 (GitHub Pages, 무료)
1. 이 폴더를 GitHub 공개 저장소에 올립니다.
2. 저장소 Settings → Pages → Branch `main` / `/ (root)` 선택 후 저장.
3. `https://<아이디>.github.io/<저장소>/` 주소가 앱 설치 링크가 됩니다.
   안드로이드 크롬: 메뉴 → 앱 설치 · 아이폰 사파리: 공유 → 홈 화면에 추가

## 매일 업데이트
매일 06:47(한국 시간)에 공식 발표를 확인해 `schedule.json`을 고치고 `tools/build_ics.py`로 캘린더 피드를 다시 만든 뒤 커밋합니다. 앱은 열 때마다 최신 파일을 받아옵니다.

### schedule.json 경기 항목 예시
```json
{"id":"lckcup27-w1-geng","kind":"match","cat":"league","status":"confirmed",
 "tour":"2027 LCK컵 1주차","start":"2027-01-14T17:00:00+09:00","opp":"Gen.G","bo":"BO3",
 "venue":"CHZZK 롤파크 (서울 종로구 그랑서울)","streams":"lck_streams","tickets":"lck_tickets",
 "ticketNote":"예매 오픈 일시","source":"https://..."}
```
항목 종류(`kind`): `match` 경기, `event` 대회, `ticket` 티켓 오픈(`phase`, `price`), `goods` 굿즈 판매, `fan` 팬 이벤트(`place`).
끝난 경기는 `"result":{"win":true,"score":"2:1"}`와 `"vod"` 링크를 추가합니다. 순위표는 `standings.rows`에 `{rank, team, w, l, diff}`로 넣습니다.

대회 단위 항목은 `"kind":"event"`이며, 날짜가 미정이면 `"month":"YYYY-MM"`과 `"status":"tba"`를 씁니다.

## 나중에 플레이스토어로
같은 주소를 [PWABuilder](https://www.pwabuilder.com) 또는 Bubblewrap으로 포장(TWA)해 Google Play에 올릴 수 있습니다. 구글 개발자 계정(25달러)과 신분 확인이 필요하고, 개인 계정은 테스터 12명이 14일간 비공개 테스트를 해야 출시할 수 있습니다.

## 알림 (Firebase)
- `src/push.src.js`가 원본이고, `push.js`는 esbuild로 묶은 파일입니다:
  `npx esbuild src/push.src.js --bundle --minify --format=esm --target=es2020 --outfile=push.js` (firebase@13.4.0)
- 기기 설정은 Firestore `subs` 컬렉션에 저장되고, `.github/workflows/notify.yml`이 10분마다 `tools/notify.mjs`로 알림을 보냅니다.
- 보안 규칙은 `firestore.rules`, 서비스 계정은 저장소 Secret `FIREBASE_SERVICE_ACCOUNT`.
