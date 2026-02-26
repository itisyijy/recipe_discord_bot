# 가성비 냉장고 파먹기 Discord Bot

개인용 냉장고 재고/사용량 관리 + Gemini 레시피 추천 봇입니다.

## 주요 기능
- Prefix(`!`) + Slash(`/`) 명령 동시 지원
- `!도움` / `/도움`
  - 명령어 목록 + 입력 예시 포맷 출력
- `!등록 [재료명] [가격] [수량] [유통기한(선택)]`
  - 예: `!등록 대패삼겹살 9000원 1kg 2026-03-05`
- `/등록`
  - 예: `/등록 재료명:대패삼겹살 가격:9000원 수량:1kg 유통기한:2026-03-05`
- `!냉장고`
  - 재고 목록 + 유통기한 + 추정 잔량 표시
  - 봇 시작 시 유통기한 지난 항목(`expiry_date < 오늘`)은 자동 삭제
- `/냉장고`
- `!삭제 [ID]`
  - 예: `!삭제 3`
- `/삭제`
  - 예: `/삭제 item_id:3`
- `!사용 [재료명] [사용량] [메모(선택)]`
  - 예: `!사용 대패삼겹살 0.2kg 저녁요리`
- `/사용`
  - 예: `/사용 재료명:대패삼겹살 사용량:0.2kg 메모:저녁요리`
- `!사용업로드`
  - CSV 첨부로 사용량 일괄 반영
- `/사용업로드`
  - CSV 첨부로 사용량 일괄 반영
- `!식사기록 [메뉴명] [날짜(선택)]`
  - 예: `!식사기록 김치찌개 2026-02-26`
- `/식사기록`
  - 예: `/식사기록 menu_name:김치찌개 eaten_date:2026-02-26`
- `!식사내역 [개수(선택)]`
  - 예: `!식사내역 10`
- `/식사내역`
  - 예: `/식사내역 limit:10`
- `!추천`
  - 냉장고 재료 + 최근 식사 기록 기반 가성비 레시피 1개 + 1인분 비용 추천
  - 예: `!추천 내일 점심을 뭐먹을까?`
- `/추천`
  - 예: `/추천 request:내일 점심을 뭐먹을까?`
- `!질문 [내용]`
  - Gemini에 자유 질의(냉장고/최근 식사 컨텍스트 자동 포함)
- `/질문`
  - Gemini에 자유 질의(냉장고/최근 식사 컨텍스트 자동 포함)

## 단위/잔량 처리 규칙
- 수량은 `amount` 원문을 저장하고, 가능하면 `qty_value + qty_unit`로 분리 저장합니다.
  - 예: `1kg`, `200g`, `3개`, `1.5L`
- 같은 재료는 **같은 단위**일 때만 자동 차감합니다.
  - 등록 단위가 `kg`인데 `!사용 ... 200g` 입력 시 거부
- 재료가 여러 단위로 섞여 있으면(`kg` + `개`) 자동 잔량 계산에서 제외됩니다.
- `적당량` 같은 비정형 수량은 저장은 되지만 자동 차감/잔량 계산에서 제외됩니다.

## CSV 업로드 형식 (`!사용업로드`)
- 필수 컬럼: `item_name`, `used_amount`
- 선택 컬럼: `used_date`(YYYY-MM-DD), `memo`

예시:
```csv
item_name,used_amount,used_date,memo
양파,1개,2026-03-01,볶음
대패삼겹살,0.1kg,,저녁
```

## DB 스키마
### inventory
- `id INTEGER PRIMARY KEY AUTOINCREMENT`
- `item_name TEXT NOT NULL`
- `price INTEGER NOT NULL`
- `amount TEXT NOT NULL`
- `date TEXT NOT NULL`
- `expiry_date TEXT NULL`
- `qty_value REAL NULL`
- `qty_unit TEXT NULL`

### usage_log
- `id INTEGER PRIMARY KEY AUTOINCREMENT`
- `item_name TEXT NOT NULL`
- `used_raw TEXT NOT NULL`
- `used_value REAL NULL`
- `used_unit TEXT NULL`
- `used_date TEXT NOT NULL`
- `memo TEXT NULL`

### meal_log
- `id INTEGER PRIMARY KEY AUTOINCREMENT`
- `menu_name TEXT NOT NULL`
- `eaten_date TEXT NOT NULL`
- `memo TEXT NULL`

## 환경 변수
`.env` 또는 시스템 환경변수 사용:

```env
DISCORD_TOKEN=
GEMINI_API_KEY=
DB_PATH=inventory.db
GEMINI_MODEL=gemini-1.5-flash
ALLOWED_CHANNEL_ID=
```

샘플 파일: `.env.example`

- `ALLOWED_CHANNEL_ID`를 설정하면 해당 채널에서만 `!`/`/` 명령이 작동합니다.

## 실행
```bash
source .venv/bin/activate
pip install -r requirements.txt
python -m app.main
```

## 테스트
```bash
pytest -q
```

## 구현 구조
```text
app/
├─ main.py
├─ core/               # config, logging
├─ db/                 # sqlite connection, schema + migration
├─ models/             # inventory, usage dataclass
├─ repositories/       # DB CRUD/aggregation
├─ services/           # business logic (등록/사용/업로드/추천)
├─ prompts/            # Gemini prompt template
├─ utils/              # parser, embed builders
└─ cogs/               # Discord commands
   ├─ inventory_cog.py
   ├─ recommend_cog.py
   └─ help_cog.py
```

## 진행 내역
1. 모듈형 아키텍처(`cogs + services + repositories + core`) 구축
2. `!등록`, `!냉장고`, `!추천` 구현
3. Gemini 추천 프롬프트/응답 처리 구현
4. `유통기한(선택)` + `수량 구조화(qty_value, qty_unit)` 추가
5. `usage_log` 테이블 및 `!사용`, `!사용업로드` 구현
6. `!질문` 명령으로 Gemini 일반 질의 추가
7. 기존 DB 호환 마이그레이션(ALTER TABLE) 적용
8. 봇 시작 시 유통기한 지난 재고 자동 삭제 로직 추가
9. 컴파일/스모크 검증 완료
