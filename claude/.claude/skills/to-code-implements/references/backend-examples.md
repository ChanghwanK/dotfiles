# 백엔드 사례

사례의 구조가 아니라 판단의 자리만 따른다. 레포의 기존 형태와 다르면 레포가 우선이다.

출처: [10분 테코톡] 송송의 이해하면 인생이 달라지는 코드 성숙도 (우아한테크, https://www.youtube.com/watch?v=k24GxDlnMzM). 사례 1은 슬라이드 코드, 사례 2는 발표 설명을 바탕으로 다시 쓴 코드다. 사례 1의 Before/After 전체와 Go `Reconcile` 코드는 정본(`~/.claude/docs/code-quality-convention.md` "판단의 자리" 절의 코드 예시)에 있어 여기서는 그 사이의 단계와 정본에 없는 부분만 둔다.

## 1. 의존을 따라 책임 옮기기: 방탈출 예약 대기 (Java)

규칙: 같은 슬롯에 중복 신청 금지, 이미 예약된 슬롯이면 대기.

### 중간 단계: 한 번 읽고 컬렉션으로 판단

```java
List<Reservation> reservations = reservationRepository.findAllBySlot(slot);

boolean isAlreadyMine = reservations.stream()
        .anyMatch(reservation -> reservation.getName().equals(name));
if (isAlreadyMine) {
    throw new IllegalStateException("내가 이미 예약했거나 대기 중입니다.");
}

boolean isAlreadyBookedByAnother = reservations.stream()
        .anyMatch(reservation -> reservation.getStatus() == RESERVED);
```

의존 방향이 `검증 로직 → Repository`에서 `검증 로직 → Domain ← Repository`로 바뀌었다. 판단이 컬렉션에 의존하므로 판단은 컬렉션의 책임이다.

### 일급 컬렉션

```java
public class Reservations {
    private final List<Reservation> reservations;

    public Reservation reserve(String name, Slot slot) {
        validateNotAlreadyMine(name);
        if (hasReserved()) {
            return Reservation.wait(name, slot);
        }
        return Reservation.reserved(name, slot);
    }

    private void validateNotAlreadyMine(String name) {
        if (reservations.stream().anyMatch(reservation -> reservation.isOwnedBy(name))) {
            throw new IllegalStateException("내가 이미 예약했거나 대기 중입니다.");
        }
    }

    private boolean hasReserved() {
        return reservations.stream().anyMatch(Reservation::isReserved);
    }
}
```

- `hasReserved()`가 "다른 사람의 예약"을 RESERVED 존재로 단순화할 수 있는 것은 `validateNotAlreadyMine`이 먼저 실행되기 때문이다. 순서를 `reserve()` 한 곳에 묶어 둔다.
- 최종 보장: 두 요청이 동시에 빈 목록을 읽으면 둘 다 RESERVED가 된다. 중복 신청은 `(slot_id, name)` 유니크로, 슬롯당 RESERVED 한 건은 `backend.md` "검증"의 조건부 유일성 장치로 막고, 위반이 나면 새 트랜잭션에서 다시 판정해 대기로 저장한다.

## 2. 행위의 주체로 진입점 바꾸기: 게시글 발행 (Java)

구조: 개인 블로그(가입 시 자동 생성, 본인이 BlogMember)와 팀 블로그(초대된 사람이 BlogMember).

### Before: 블로그를 진입점으로 타입별 분기

```java
@Transactional
public Long publish(Long userId, Long blogId, PostRequest request) {
    Blog blog = blogRepository.findById(blogId).orElseThrow(BlogNotFoundException::new);
    if (blog.getType() == BlogType.PERSONAL) {
        if (!blog.getOwnerId().equals(userId)) {
            throw new NotBlogOwnerException();
        }
    } else if (blog.getType() == BlogType.TEAM) {
        if (!blogMemberRepository.existsByBlogIdAndUserId(blogId, userId)) {
            throw new NotTeamMemberException();
        }
    }
    return postRepository.save(new Post(blog, userId, request.title(), request.content())).getId();
}
```

### After: 발행의 주체인 BlogMember가 발행

"블로그에 글을 발행한다"(화면 관점)가 아니라 "블로그 멤버가 글을 발행한다"(행위 관점). 핵심 개념은 "블로그에 속한다"이고, 그것을 표현하는 것은 BlogMember다.

```java
public class BlogMember {
    private Blog blog;
    private User user;

    public Post publish(String title, String content) {
        return new Post(blog, user, title, content);
    }
}
```

```java
@Transactional
public Long publish(Long userId, Long blogId, PostRequest request) {
    BlogMember blogMember = blogMemberRepository.findByBlogIdAndUserId(blogId, userId)
            .orElseThrow(NotBlogMemberException::new);
    return postRepository.save(blogMember.publish(request.title(), request.content())).getId();
}
```

주체를 조회할 수 있다는 사실이 자격 검증이라 타입 분기가 사라진다.

## 3. Go 컨트롤러의 판단 테스트

정본의 `desiredDeploymentSpec`을 envtest·fake client 없이 검증한다. 케이스를 나열하는 table-driven 루프이고, 루프 본문의 `if`는 기대값 비교(단언)뿐이다.

```go
func TestDesiredDeploymentSpec(t *testing.T) {
	tests := []struct {
		tier string
		want int32
	}{
		{tier: "prod", want: 3},
		{tier: "dev", want: 1},
		{tier: "", want: 1},
	}
	for _, tt := range tests {
		got := desiredDeploymentSpec(v1.App{Spec: v1.AppSpec{Tier: tt.tier}})
		if *got.Replicas != tt.want {
			t.Errorf("tier=%q: replicas = %d, want %d", tt.tier, *got.Replicas, tt.want)
		}
	}
}
```

충돌(동시 업데이트)은 `CreateOrUpdate`가 `resourceVersion`으로 감지하고 재시도는 controller-runtime이 맡는다.
