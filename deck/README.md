# 웹 덱

데모 영상을 가운데에 둔 다섯 장의 한국어 덱입니다. HTML 파일 하나(`web/index.html`)이고, deck-design 플러그인의 `deck-web` 스킬이 주는 템플릿으로 만들었습니다. 스킬의 폴더는 환경 변수 `DECK_WEB`로 받습니다.

| 파일 | 내용 |
|---|---|
| `content.md` | 합의한 덱의 글입니다. 장마다 한 줄씩, 노트와 각주도 함께 적습니다 |
| `web/index.html` | 덱입니다. 4장의 숫자는 `measurements/`의 중앙값이고, `tests/test_deck.py`가 파일과 비교합니다 |
| `web/cover.png` | 1장의 캡처입니다. 링크의 미리보기 그림으로 씁니다 |
| `web/architecture-ko.png`, `web/poster.png` | `demo_video`의 파일과 같은 사본입니다 |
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

## 영상 파일

YouTube 주소가 생기기 전까지 3장의 플레이어는 덱 옆의 `web/video/agent-telemetry-main-ko-voice.mp4`를 재생합니다. 영상에는 자막이 입혀 있으므로, 내레이션 문장을 담은 자막 트랙(`web/video/agent-telemetry-main-ko-voice.vtt`)은 꺼진 채로 시작하고 보는 사람이 플레이어의 메뉴에서 켭니다. `demo_video`의 빌드는 `.mp4`와 `.srt`를 만들고, `.vtt`는 아래 명령으로 `.srt`에서 만듭니다. 리포 최상위에서 실행합니다.

```bash
mkdir -p deck/web/video
cp demo_video/out/reels/agent-telemetry-main-ko-voice.mp4 deck/web/video/
ffmpeg -i demo_video/out/reels/agent-telemetry-main-ko-voice.srt deck/web/video/agent-telemetry-main-ko-voice.vtt
```

이 파일은 git에 올리지 않습니다(`deck/web/video/`는 `.gitignore`에 있습니다). `publish.sh`가 같은 버킷의 `video/`에 올립니다. 3장에 `<video>` 플레이어가 있는데 `deck/web/video/`에 `.mp4`가 없으면 `publish.sh`가 경고 한 줄을 출력합니다. 그대로 게시하면 플레이어에 재생할 파일이 없습니다.

## 게시

```bash
DECK_WEB=<deck-web 스킬의 폴더> bash deck/publish.sh
```

처음 실행하면 아래 세 가지를 만들어 공개 주소가 생깁니다(버킷은 `us-west-2`에 만들고, 나머지 둘은 리전이 없는 CloudFront 리소스입니다). 그다음부터는 파일을 올리고 캐시를 비우기만 합니다. 출력의 계정 번호는 `<ACCOUNT>`로 가려지고, `URL  https://…/`로 시작하는 줄이 덱의 주소입니다.

| 리소스 | 이름 |
|---|---|
| S3 버킷(공개 접근 차단, CloudFront만 읽게 하는 버킷 정책) | `agenttelemetry-deck-<계정 번호>` |
| CloudFront Origin Access Control | `agenttelemetry-deck` |
| CloudFront 배포 | 설명(Comment)이 `agenttelemetry-deck - web deck` |

## 주소 넣기

`uv run python scripts/set_links.py --repo URL --video URL`로 주소를 넣습니다. `--repo`는 덱 5장의 리포 링크(`#repo-link`)와 `links.json`만 바꾸고, README 두 개는 바꾸지 않습니다. `--video`는 README 두 개의 링크 줄과 영상 그림, 덱 3장의 플레이어, `links.json`을 바꿉니다. 3장의 플레이어는 YouTube 플레이어로 바뀝니다. YouTube의 공유 링크(`https://youtu.be/<ID>?si=…`)를 그대로 넣어도 되고, 파일에는 `https://youtu.be/<ID>` 모양으로 적힙니다. 덱의 주소는 리포의 파일에 적지 않습니다. 공개 리포용 커밋 검사가 CloudFront 주소를 막기 때문이며, 덱의 주소는 `gh repo edit --homepage <덱의 주소>`로 리포의 About에 넣습니다.

## YouTube로 바꾸기

영상을 YouTube에 올린 뒤에는 아래 순서로 덱 옆의 영상 파일을 치웁니다. `deck/web/video/`가 남아 있으면 게시할 때 파일을 다시 올리므로, 폴더를 먼저 지우고 게시합니다. 빌드가 만든 `.srt`는 YouTube에 한국어 자막으로 올릴 수 있습니다.

```bash
uv run python scripts/set_links.py --video <YouTube 주소>    # 3장이 YouTube 플레이어로 바뀝니다
rm -r deck/web/video
DECK_WEB=<deck-web 스킬의 폴더> bash deck/publish.sh
aws s3 rm s3://agenttelemetry-deck-<계정 번호>/video/ --recursive    # 버킷에 남은 영상 파일은 손으로 지웁니다
```

## 지우기

`scripts/destroy.py`는 덱의 버킷, Origin Access Control, 배포를 지우지 않습니다. 덱의 이름은 데모가 만드는 리소스의 이름과 다르기 때문입니다. 덱을 내리려면 AWS CLI로 아래 순서대로 지웁니다. `<배포 ID>`와 `<OAC ID>`는 처음 두 명령으로 찾고, `<ETag>`는 바로 앞 명령의 출력에 있는 값입니다.

```bash
aws cloudfront list-distributions --query "DistributionList.Items[?Comment=='agenttelemetry-deck - web deck'].Id"
aws cloudfront list-origin-access-controls --query "OriginAccessControlList.Items[?Name=='agenttelemetry-deck'].Id"
aws cloudfront get-distribution-config --id <배포 ID> > dist.json    # ETag와 DistributionConfig가 들어 있습니다
# dist.json의 DistributionConfig만 config.json으로 저장하고, 그 안의 "Enabled"를 false로 바꿉니다
aws cloudfront update-distribution --id <배포 ID> --if-match <ETag> --distribution-config file://config.json
aws cloudfront wait distribution-deployed --id <배포 ID>    # 배포가 꺼질 때까지 기다립니다
aws cloudfront get-distribution --id <배포 ID> --query ETag --output text
aws cloudfront delete-distribution --id <배포 ID> --if-match <ETag>
aws cloudfront get-origin-access-control --id <OAC ID> --query ETag --output text
aws cloudfront delete-origin-access-control --id <OAC ID> --if-match <ETag>
aws s3 rb s3://agenttelemetry-deck-<계정 번호> --force    # 버킷을 비우고 지웁니다
```
