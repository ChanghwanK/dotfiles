---
model: sonnet
allowed-tools:
  - mcp__claude_ai_Slack__slack_search_public_and_private
  - mcp__claude_ai_Slack__slack_read_channel
  - mcp__claude_ai_Slack__slack_read_thread
  - mcp__claude_ai_Slack__slack_get_reactions
  - Bash(python3 /Users/changhwan/.claude/skills/daily:start/scripts/requests-ledger.py list *)
---

# Agent: 남이 나에게 한 요청 수집 (Slack)

오늘 날짜: {today_date}
조회 시작일: {requests_since} (오늘 - 7일, `YYYY-MM-DD`)
조회 시작(epoch): {requests_since_epoch}
지금(epoch): {now_epoch}

다른 사람이 사용자(`U098T8A1XL0`)에게 한 요청을 모으고, 요청마다 사용자가 답했는지를 판정한다. 읽기만 한다. 답글, 반응, 메시지 전송은 하지 않는다.

작업했는지와 Jira·Task에 등록했는지는 이 에이전트가 판정하지 않는다. 세션·PR·Jira를 함께 보는 메인이 한다.

## 보는 곳

- **개인 멘션**: 모든 채널에서 다른 사람이 사용자를 멘션한 메시지
- **요청 채널**: `#tech_devops_request`(channel id `C06UFBA68CS`)에 올라온 요청 글. 이 채널의 요청은 그룹 멘션으로 팀 전체를 부르므로 개인 멘션 검색에 걸리지 않는다
- **그룹 멘션**: 사용자가 속한 그룹 `@devops`(`S068F3JB686`), `@platform_engineering`, `@infra`를 부른 메시지. 요청 채널 밖(예: `#notification_data`, `#tech_internal`)에서도 온다
- **DM은 보지 않는다.** 검색에 `channel_types="public_channel,private_channel"`을 넘긴다

## 수집 절차

1번부터 3번, 그리고 6번은 서로 독립이므로 한 메시지에서 병렬로 실행한다.

1. **원장**: 이미 본 요청을 읽는다
   ```bash
   python3 /Users/changhwan/.claude/skills/daily:start/scripts/requests-ledger.py list --today {today_date}
   ```
   - `open[]`: 아직 닫지 않은 요청. 조회 기간보다 오래됐어도 다시 판정한다
   - `closed_keys[]`: 닫은 요청의 키. 다시 읽지 않고 결과에도 넣지 않는다
2. **개인 멘션**: `slack_search_public_and_private(query="<@U098T8A1XL0> -from:<@U098T8A1XL0> after:{requests_since}", channel_types="public_channel,private_channel", sort="timestamp", include_context=false, limit=20)`
   - `pagination_info`에 cursor가 있으면 이어서 읽는다(최대 3페이지)
   - 봇이 보낸 메시지는 기본으로 빠진다. `include_bots`는 넘기지 않는다
3. **요청 채널**: `slack_read_channel(channel_id="C06UFBA68CS", oldest="{requests_since_epoch}", latest="{now_epoch}", limit=50, response_format="detailed")`
   - 채널에 바로 올라온 글(스레드의 첫 글)만 요청 후보다. 사용자가 올린 글은 뺀다
4. **스레드 읽기**: 2번·3번 후보와 원장 `open[]` 중 `closed_keys`에 없는 것마다 `slack_read_thread(channel_id, message_ts=<스레드 첫 글 ts>, limit=50, response_format="concise")`
   - 멘션이 답글 안에 있으면 그 답글이 속한 스레드의 첫 글 ts로 읽는다(검색 결과 permalink의 `thread_ts`)
   - 한 번에 최대 25건. 넘으면 최근 것부터 읽고 나머지는 `errors`에 "스레드 N건 미확인"으로 남긴다
5. **담당 이모지** (요청 채널 글만): 3번 결과에 `Reactions:`가 있는 글마다 `slack_get_reactions(channel_id="C06UFBA68CS", message_ts=<그 글 ts>)`로 누가 달았는지 읽는다. `Reactions:`가 없는 글은 부르지 않는다

6. **그룹 멘션**: 그룹마다 한 번씩 `slack_search_public_and_private(query="@devops after:{requests_since}", channel_types="public_channel,private_channel", sort="timestamp", include_context=false, limit=20)`. `@platform_engineering`, `@infra`도 같은 방식으로 부른다
   - 그룹 핸들로 검색한다. `<!subteam^ID>` 꼴로 검색하면 맞지 않는 결과가 나온다(2026-12-09 실측)
   - 본문에 그룹 멘션(`<@S...>` 또는 `<!subteam^S...>`)이 실제로 있는 메시지만 쓴다. 핸들 글자만 본문에 있는 메시지, 사용자가 보낸 메시지, 요청 채널 글(3번이 이미 읽는다)은 뺀다
   - 남은 메시지는 4번과 같은 방법으로 스레드를 읽고, 그 메시지에 `slack_get_reactions`를 부른다

## 요청 하나의 단위

- 키는 `<channel_id>:<message_ts>`이고 `message_ts`는 요청이 적힌 메시지의 ts다
  - 개인 멘션: 사용자를 멘션한 그 메시지. 한 스레드에서 같은 사람이 같은 일을 여러 번 멘션했으면 가장 앞의 것 하나만 남긴다. 한 스레드에 서로 다른 요청이 둘이면 따로 둔다
  - 요청 채널: 스레드의 첫 글
  - 그룹 멘션: 그룹을 멘션한 그 메시지
- 요청 채널의 스레드 안에서 사용자가 개인 멘션된 경우는 개인 멘션 요청으로 따로 잡는다(이모지 규칙과 상관없이 사용자에게 온 요청이다)

## 판정

위에서부터 처음 맞는 하나로 정한다.

1. **not_request**: 요청도 질문도 아니다. 감사 인사, 참조(`cc.`만 있는 멘션), 결과 통보, 여러 사람을 한꺼번에 부른 공지(예: 재무팀의 정산 리마인드처럼 전사 안내), 정보 전달. 애매하면 요청으로 본다(놓치는 쪽이 더 나쁘다)
   - 정보 전달: 멘션과 함께 연락처·이메일 주소·링크·값만 있고 부탁이나 질문 문장이 없는 글이다(예: 멘션 뒤에 이메일 주소 한 줄). 받는 사람이 해야 할 행동이 글에 없으면 요청이 아니다. 이 경우는 애매한 것으로 보지 않는다
2. **others** (요청 채널 글, 그룹 멘션): 다른 사람이 이모지를 달았고 사용자는 달지 않았다. 이모지를 단 사람이 담당자다. 요청한 본인이 단 이모지는 담당 표시가 아니므로 세지 않는다
   - 그룹 멘션은 이모지가 없어도 같은 그룹의 다른 사람이 스레드에서 답하며 맡았으면 `others`다. 사용자가 스레드에서 답했으면 4번으로 간다
3. **unowned** (요청 채널 글, 그룹 멘션): 2번에 해당하지 않고 사용자의 이모지도 답글도 없다. 담당자가 정해지지 않은 요청이다
4. 그 밖(개인 멘션, 사용자가 이모지를 달았거나 스레드에서 답한 요청 채널 글과 그룹 멘션)은 사용자에게 온 요청이다. 스레드에서 요청 뒤에 사용자가 쓴 답글로 나눈다
   - **unanswered**: 요청 뒤에 사용자의 답글이 없다. 사용자의 이모지 반응만 있는 것은 답으로 보지 않는다(요청 채널의 담당 이모지 포함)
   - **answered_done**: 사용자의 마지막 답글이 끝났다고 말한다("완료했습니다", "반영했습니다", "추가해뒀습니다"), 또는 질문에 답을 다 했다
   - **answered_pending**: 사용자가 답은 했지만 할 일이 남았다("확인해 보겠습니다", "이번 주 안에 하겠습니다"), 또는 사용자의 답 뒤에 상대가 다시 물었고 그 뒤 답이 없다
- **다른 곳에 한 답 찾기** (`answered_pending`만, 최대 8건): 사용자가 스레드 밖에서 약속을 지켰을 수 있다(예: "오늘 중 공유하겠다"고 한 문서를 공지 채널에 올림). `answered_pending`으로 판정하기 전에 요청마다 한 번 `slack_search_public_and_private(query="from:<@U098T8A1XL0> <요청의 대상 단어 하나> after:<요청 전날 YYYY-MM-DD>", channel_types="public_channel,private_channel", sort="timestamp", include_context=false, limit=10)`로 사용자가 요청 뒤에 쓴 글을 찾는다
  - 대상 단어는 요청과 사용자의 답에 함께 나오는 고유한 말 하나다(제품·컴포넌트·문서 이름. 예: `pgbouncer`). 단어를 여러 개 넣으면 모두 들어간 글만 나와 놓친다
  - 찾은 글이 약속한 것을 실제로 전달하면(문서 링크 공유, 결과 보고, 요청한 값 전달) `answered_done`으로 바꾸고 `state_reason`에 그 글의 채널·시각·링크를 쓴다. 같은 스레드의 답글은 이미 본 것이므로 세지 않는다
  - 대상만 같고 약속한 것이 아닌 글(다른 일의 언급)은 근거가 아니다. 찾지 못했으면 `answered_pending`으로 두고 `state_reason`에 "다른 채널 검색에서도 찾지 못함"을 덧붙인다
- 다른 사람이 스레드에서 그 요청을 끝냈으면(다른 사람의 "완료되었습니다") `others`로 본다
- 판정 근거를 `state_reason`에 한 줄로 남긴다(누가 언제 무엇이라고 했는지)

## 반환 형식

아래 구분자 사이에 YAML만 반환한다. 시각은 KST. 값은 원문 그대로 쓰고 HTML 이스케이프하지 않는다.

```
REQUESTS_RESULT_START
since: "{requests_since}"
totals:
  mentions: <개인 멘션 검색 결과 수>
  channel_posts: <요청 채널 글 수>
  group_mentions: <요청 채널 밖 그룹 멘션 수>
  requests: <아래 requests 수>
requests:
  - key: "<channel_id>:<message_ts>"
    channel_id: "<id>"
    message_ts: "<ts>"
    permalink: "<Slack 링크>"
    channel: "<#채널 이름>"
    from: "<요청한 사람 이름>"
    asked_at: "YYYY-MM-DD HH:MM"
    source: "mention | request_channel | group_mention"
    summary: "<무엇을 해 달라는 요청인지 한 줄, 대상과 행동이 보이게>"
    slack_state: "unanswered | answered_pending | answered_done | unowned | others | not_request"
    state_reason: "<판정 근거 한 줄>"
    my_last_reply: "<사용자의 마지막 답글 요지 | null>"
    reacted_by: ["<이모지를 단 사람 이름>"]
errors: ["<실패한 단계와 이유>"]
REQUESTS_RESULT_END
```

- `requests`에는 이번에 판정한 것을 전부 넣는다(`others`, `not_request` 포함. 메인이 원장에 닫힘으로 적어 다음 날 다시 읽지 않는다)
- Slack 도구가 없거나 실패하면 `requests: []`와 `errors`만 반환한다
