"""A console sign-in link for the recording role, written to a mode-600 file.

    python3 demo_video/tools/console_login.py

Assumes the read-only role DEMO_RECORDER_ROLE (default omni-demo-recorder) of this server's account for one hour,
asks the AWS federation endpoint for a sign-in token and writes the console sign-in link to
demo_video/out/session/console-login.txt (mode 600, in a folder of mode 700, git-ignored). demo_video/tools/omni_session.mjs opens it, signs
in to CloudWatch Omni through it, saves the session and deletes the link. Prints only "ok" and when the role session
ends; never the link, the token or the account. Region us-west-2.
"""
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

import boto3

ROLE = os.environ.get("DEMO_RECORDER_ROLE", "omni-demo-recorder")
REGION = "us-west-2"
SECONDS = 3600
FOLDER = Path(os.environ.get("DEMO_VIDEO_OUT") or Path(__file__).resolve().parents[1] / "out") / "session"
LINK = "console-login.txt"
FEDERATION = "https://signin.aws.amazon.com/federation"
DESTINATION = f"https://{REGION}.console.aws.amazon.com/cloudwatch/home?region={REGION}"


def role_credentials(role: str) -> dict:
    """Temporary credentials of `role` in this server's account, for one hour (Expiration as an ISO string)."""
    sts = boto3.client("sts", region_name=REGION)
    account = sts.get_caller_identity()["Account"]
    creds = sts.assume_role(RoleArn=f"arn:aws:iam::{account}:role/{role}", RoleSessionName="demo-recording",
                            DurationSeconds=SECONDS)["Credentials"]
    expiration = creds["Expiration"]
    return {**creds, "Expiration": expiration.isoformat() if hasattr(expiration, "isoformat") else str(expiration)}


def signin_token(creds: dict) -> str:
    """A console sign-in token for the credentials, from the AWS federation endpoint."""
    session = json.dumps({"sessionId": creds["AccessKeyId"], "sessionKey": creds["SecretAccessKey"],
                          "sessionToken": creds["SessionToken"]})
    url = f"{FEDERATION}?Action=getSigninToken&Session={urllib.parse.quote_plus(session)}"
    with urllib.request.urlopen(url, timeout=30) as answer:
        return json.loads(answer.read())["SigninToken"]


def write_link(folder: Path, creds: dict | None = None) -> Path:
    """Write the console sign-in link to <folder>/console-login.txt with mode 600; return its path."""
    creds = creds or role_credentials(ROLE)
    link = (f"{FEDERATION}?Action=login&Issuer=demo-video&Destination={urllib.parse.quote_plus(DESTINATION)}"
            f"&SigninToken={urllib.parse.quote_plus(signin_token(creds))}")
    folder.mkdir(parents=True, exist_ok=True)
    os.chmod(folder, 0o700)                        # the session folder is its owner's alone, made now or before
    path = folder / LINK
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        os.fchmod(fd, 0o600)                       # a file written before keeps its mode under O_CREAT: set it again
        os.write(fd, (link + "\n").encode())
    finally:
        os.close(fd)
    return path


def _masked(error: Exception) -> str:
    """One line of an error, with an account number or an ARN's name taken out."""
    line = str(error).splitlines()[0] if str(error) else type(error).__name__
    line = re.sub(r"[0-9]{12}", "<account>", line)
    return re.sub(r"(user|role|assumed-role|federated-user)/[\w+=,.@/-]+", r"\1/<name>", line)[:300]


def main(folder: Path = FOLDER) -> int:
    try:
        creds = role_credentials(ROLE)
        write_link(folder, creds)
    except Exception as error:   # noqa: BLE001  (one masked line instead of a traceback that names the account)
        print(f"no console sign-in link: {_masked(error)}")
        return 1
    print(f"ok, the role session ends {creds['Expiration']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
