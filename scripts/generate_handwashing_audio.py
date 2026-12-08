"""Generate the voice edition's missing MP3 files with Tencent Cloud TTS."""

import argparse
import base64
import json
import os
from pathlib import Path
from uuid import uuid4


GAME = Path(__file__).resolve().parents[1] / "static/library/handwashing-voice"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--voice", type=int, default=403000, help="Tencent Cloud voice ID")
    args = parser.parse_args()
    manifest = (GAME / "voice-prompts.js").read_text(encoding="utf-8")
    prompts = json.loads(manifest.removeprefix("export default "))
    output = GAME / "audio"
    pending = {
        output / f"{cue}.mp3": text
        for cue, text in prompts.items()
        if not (output / f"{cue}.mp3").is_file()
    }
    if not pending:
        print("All prompt MP3 files already exist.")
        return

    secret_id = os.getenv("TENCENTCLOUD_SECRET_ID")
    secret_key = os.getenv("TENCENTCLOUD_SECRET_KEY")
    if not secret_id or not secret_key:
        raise SystemExit("Set TENCENTCLOUD_SECRET_ID and TENCENTCLOUD_SECRET_KEY first.")

    from tencentcloud.common.credential import Credential
    from tencentcloud.common.exception.tencent_cloud_sdk_exception import TencentCloudSDKException
    from tencentcloud.tts.v20190823 import models, tts_client

    client = tts_client.TtsClient(Credential(secret_id, secret_key), "")
    output.mkdir(exist_ok=True)
    for path, text in pending.items():
        request = models.TextToVoiceRequest()
        request.Text = text
        request.SessionId = uuid4().hex
        request.ModelType = 1
        request.VoiceType = args.voice
        request.Codec = "mp3"
        request.SampleRate = 16000
        try:
            response = client.TextToVoice(request)
        except TencentCloudSDKException as error:
            raise SystemExit(f"{path.name}: {error}") from None
        audio = base64.b64decode(response.Audio, validate=True)
        if not audio:
            raise SystemExit(f"{path.name}: TTS returned empty audio.")
        temporary = path.with_suffix(".tmp")
        temporary.write_bytes(audio)
        temporary.replace(path)
        print(f"Generated {path.name}")


if __name__ == "__main__":
    main()
