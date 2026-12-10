# 프론트엔드 사례

사례의 구조가 아니라 판단의 자리만 따른다. 레포의 기존 형태와 다르면 레포가 우선이다.

## 예약 버튼 (React, TypeScript)

규칙: 같은 슬롯에 이미 신청했으면 신청 불가, 다른 사람이 예약했으면 대기 신청, 아니면 예약. 이 판정은 서버가 한다.

### Before

```tsx
function ReserveButton({ slotId, me }: Props) {
  const { data: reservations } = useQuery({
    queryKey: ['reservations', slotId],
    queryFn: () => api.getReservations(slotId),
  })
  const [label, setLabel] = useState('예약하기')

  useEffect(() => {
    if (!reservations) return
    if (reservations.some((r) => r.name === me)) setLabel('이미 신청함')
    else if (reservations.some((r) => r.status === 'RESERVED')) setLabel('대기 신청')
    else setLabel('예약하기')
  }, [reservations, me])

  return (
    <button disabled={label === '이미 신청함'} onClick={() => api.reserve(slotId)}>
      {label}
    </button>
  )
}
```

문제 (`frontend.md` 냄새 점검 기준):
- 업무 규칙을 FE에서 다시 계산한다. 서버 규칙이 바뀌면 화면이 틀린 문구를 보여 준다.
- 파생 값을 state와 effect로 동기화하고, 문구 문자열로 `disabled`를 판단한다.
- 예약 목록 전체를 내려받아 다른 사람의 이름이 클라이언트에 노출된다.

### After

서버가 같은 판정 코드로 다음 행동을 내려준다(서버에서는 예약 처리와 이 조회가 같은 판정 함수를 쓰므로 규칙이 한 곳에 남는다).

```
GET /slots/{slotId}/reservation-status  →  { "nextAction": "RESERVE" | "WAIT" | "ALREADY_APPLIED" }
```

```ts
// reserveButtonState.ts: 화면 판단만 갖는 순수 함수
export type NextAction = 'RESERVE' | 'WAIT' | 'ALREADY_APPLIED'

export function reserveButtonState(nextAction: NextAction): { label: string; disabled: boolean } {
  switch (nextAction) {
    case 'RESERVE':
      return { label: '예약하기', disabled: false }
    case 'WAIT':
      return { label: '대기 신청', disabled: false }
    case 'ALREADY_APPLIED':
      return { label: '이미 신청함', disabled: true }
  }
}
```

```tsx
// ReserveButton.tsx: 읽기 → 파생 → 렌더, 이벤트 → 요청
function ReserveButton({ slotId }: Props) {
  const queryClient = useQueryClient()
  const { data } = useQuery({
    queryKey: ['reservation-status', slotId],
    queryFn: () => api.getReservationStatus(slotId),
  })
  const reserve = useMutation({
    mutationFn: () => api.reserve(slotId),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['reservation-status', slotId] }),
  })

  if (!data) return null
  const { label, disabled } = reserveButtonState(data.nextAction)

  return (
    <button disabled={disabled || reserve.isPending} onClick={() => reserve.mutate()}>
      {label}
    </button>
  )
}
```

```ts
// reserveButtonState.test.ts: 케이스 나열용 table-driven, 본문에 분기 없음
it.each([
  ['RESERVE', '예약하기', false],
  ['WAIT', '대기 신청', false],
  ['ALREADY_APPLIED', '이미 신청함', true],
] as const)('nextAction이 %s이면 버튼은 "%s", disabled=%s', (action, label, disabled) => {
  expect(reserveButtonState(action)).toEqual({ label, disabled })
})
```

버튼이 "예약하기"를 보여 준 사이에 다른 사람이 먼저 예약해도, 서버가 예약 요청을 받을 때 다시 판정해 대기로 저장한다. 화면 판정은 안내이고 최종 보장은 서버다.
