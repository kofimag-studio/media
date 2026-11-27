# kofi MAG — media

Instagram [@kofi_mag](https://www.instagram.com/kofi_mag/) 발행용 공개 이미지 저장소입니다.
**발행할 게시물만** 올립니다 (초안·미공개 자료 금지 — 공개 저장소).

## 구조
```
posts/<YYYY-MM-DD>_<주제>/
  01.jpg … NN.jpg     # 캐러셀 순서대로, JPEG, 1080×1350 권장, 최대 20장
  post.json           # 제목·캡션·이미지 목록·상태(draft | ready)
  published.json      # 발행 후 봇이 자동 생성 (media_id, permalink)
scripts/publish.py    # 발행 프로그램 (Meta Graph API)
.github/workflows/publish.yml  # 발행 봇
```

## 발행 흐름
1. 게시물 폴더와 `post.json`(status `draft`)을 올린다.
2. 발행할 때 `status`를 `ready`로 바꿔 main에 올린다 → 봇이 사전 점검.
3. **Actions → 해당 실행 → Review deployments → `instagram` 승인**을 눌러야 실제 발행된다.
4. 발행되면 `published.json`이 자동으로 커밋된다.

비밀 열쇠(Meta 토큰)는 `instagram` 환경의 Secrets에만 있고, 승인된 발행 단계에서만 쓰인다.
