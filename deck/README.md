# 웹 덱

데모 영상을 가운데에 둔 다섯 장의 한국어 덱입니다. HTML 파일 하나(`web/index.html`)이고, deck-design 플러그인의 `deck-web` 스킬이 주는 템플릿으로 만들었습니다. 스킬의 폴더는 환경 변수 `DECK_WEB`로 받습니다.

| 파일 | 내용 |
|---|---|
| `content.md` | 합의한 덱의 글입니다. 장마다 한 줄씩, 노트와 각주도 함께 적습니다 |
| `web/index.html` | 덱입니다. 4장의 숫자는 `measurements/`의 중앙값이고, `tests/test_deck.py`가 파일과 비교합니다 |
| `web/cover.png` | 1장의 캡처입니다. 링크의 미리보기 그림으로 씁니다 |
| `web/architecture-ko.png`, `web/poster.png` | `demo_video`의 파일과 같은 사본입니다(`poster.png`는 영상이 완성된 뒤에 들어옵니다) |
| `publish.sh` | 덱을 S3 + CloudFront에 게시합니다 |

## 글을 고치는 순서

1. `content.md`의 문장을 먼저 고칩니다.
2. 같은 문장을 `web/index.html`에 옮깁니다.
3. 아래 검사 두 줄을 실행하고, `out/`의 그림을 모두 열어 봅니다. 1장이 바뀌었으면 `cp deck/out/s01.png deck/web/cover.png`로 미리보기 그림도 바꿉니다.

## 검사

```bash
python3 "$DECK_WEB/scripts/content.py" check deck/web/index.html deck/content.md    # 덱과 content.md의 글이 같은지 봅니다
python3 "$DECK_WEB/scripts/capture.py" deck/web/index.html deck/out/                 # 장마다 캡처하고 넘친 글, 작은 글, 휴대폰 화면을 검사합니다
```

## 게시

```bash
DECK_WEB=<deck-web 스킬의 폴더> bash deck/publish.sh
```

처음 실행하면 버킷과 CloudFront 배포를 만들어 공개 주소가 생깁니다. 그다음부터는 파일을 올리고 캐시를 비우기만 합니다. 출력의 계정 번호는 `<ACCOUNT>`로 가려지고, `URL  https://…/`로 시작하는 줄이 덱의 주소입니다.

## 영상 파일

3장의 플레이어는 덱 옆의 `web/video/agent-telemetry-main-ko-voice.mp4`와 `.vtt`를 재생합니다. 이 파일은 `demo_video`의 빌드가 만들고, git에 올리지 않습니다(`deck/web/video/`는 `.gitignore`에 있습니다). `publish.sh`가 같은 버킷의 `video/`에 올립니다.

## 주소 넣기

리포와 YouTube 영상의 주소는 `uv run python scripts/set_links.py --repo URL --video URL`로 README 두 개와 덱에 넣습니다(`links.json`에 함께 적힙니다). `--video`를 주면 3장의 플레이어가 YouTube 플레이어로 바뀝니다. 덱의 주소는 리포의 파일에 적지 않습니다. 공개 리포용 커밋 검사가 CloudFront 주소를 막기 때문이며, 덱의 주소는 `gh repo edit --homepage <덱의 주소>`로 리포의 About에 넣습니다.
