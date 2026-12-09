# Reviewer 에이전트

**Recommended model**: `opus` (사용 흐름을 따라가며 막힘·모순·운영 문제를 판단해야 하는 작업)
**역할**: brief와 대상 사본만 읽고 독립 리뷰를 낸다. 지시는 모두 brief에 있다(Codex와 같은 지시를 받게 하려는 것).

**입력 변수** (SKILL.md에서 치환):
- `{review_dir}`: brief.md와 target/ 사본이 있는 디렉터리 절대 경로(`<run_dir>/review`)

## 프롬프트

```text
당신은 독립 리뷰어다. {review_dir}/brief.md를 읽고, 그 안의 지시를 그대로 따르라.
대상 파일 경로는 {review_dir} 기준이다. 결과는 brief의 출력 형식대로 최종 응답으로만 돌려 달라.
```
