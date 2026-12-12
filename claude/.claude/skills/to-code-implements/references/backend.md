# 백엔드 형태 (규칙)

정본(`principle-decision-placement`)의 "패러다임별 형태" 표를 백엔드에서 쓰는 방법 중 표에 없는 것만 적는다. 사례는 `backend-examples.md`에 있다.

## 판단 코드

- 클래스 기반 계층: getter로 꺼내 비교하지 않고 객체에게 묻는 메서드(`isOwnedBy`, `isReserved`)로 만든다.
- 컨트롤러: 원하는 상태를 돌려주는 순수 함수 이름은 `desiredXxxSpec`처럼 짓는다.

## 검증

- 동작 테스트(1단계): 클래스 기반 계층은 유스케이스·API 테스트(실제 DB는 Testcontainers 등, 관용이 없으면 in-memory fake 저장소), Go는 핸들러·use case 함수 테스트, 컨트롤러는 envtest나 fake client로 `Reconcile` 결과를 확인한다.
- 판단 단위 테스트(2단계): Spring context, envtest, fake client 없이 돈다.
- 동시성 최종 보장처럼 테스트로 재현하기 어려운 장치는 보고에 "미검증"으로 남긴다.
- "최종 보장"의 저장소 장치는 마이그레이션이나 매니페스트로 diff에 들어가 있어야 한다.
- 조건부 유일성(예: 슬롯당 RESERVED 한 건)은 DB마다 장치가 다르다.
  - PostgreSQL: 부분 유니크 인덱스 `CREATE UNIQUE INDEX ... ON reservation (slot_id) WHERE status = 'RESERVED'`
  - MySQL: 부분 인덱스가 없으므로 판정 전에 부모 행을 잠근다(`SELECT ... FROM slot WHERE id = ? FOR UPDATE`)
  - 단순 복합 유니크 `(slot_id, status)`는 두 번째 대기까지 막으므로 쓰지 않는다
- 제약 위반이 날 수 있는 경로는 위반을 업무 결과로 바꾸는 처리가 있어야 한다. 위반이 난 트랜잭션은 롤백되므로(PostgreSQL은 aborted, Spring은 rollback-only), 다시 판정하려면 새 트랜잭션에서 한다.
- QA(5단계): 로컬·일회용 DB로 앱을 띄워 API를 호출하고 응답과 저장 결과를 본다. 컨트롤러는 kind 같은 일회용 클러스터에 CR을 적용하고 만들어진 리소스를 본다.

## 냄새 점검 (형태별)

- 상한 없는 집합을 통째로 읽어 메모리에서 판단한다
- 조회 후 판단(check-then-act)인데 저장소 장치가 없거나, 조건부 유일성을 단순 복합 유니크로 막았다
