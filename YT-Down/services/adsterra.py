from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import time
from datetime import datetime, timezone
from typing import Any
from urllib.parse import parse_qsl, quote, urlparse

import httpx


def verify_telegram_init_data(init_data: str, bot_token: str, max_age_seconds: int = 3600) -> dict[str, Any]:
    fields = dict(parse_qsl(init_data, keep_blank_values=True))
    received_hash = fields.pop("hash", "")
    if not received_hash:
        raise ValueError("Missing Telegram WebApp hash")
    check_string = "\n".join(f"{key}={value}" for key, value in sorted(fields.items()))
    secret_key = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    expected_hash = hmac.new(secret_key, check_string.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected_hash, received_hash):
        raise ValueError("Invalid Telegram WebApp signature")
    auth_date = int(fields.get("auth_date", "0"))
    if auth_date > int(time.time()) or time.time() - auth_date > max_age_seconds:
        raise ValueError("Expired Telegram WebApp data")
    try:
        return json.loads(fields["user"])
    except (KeyError, json.JSONDecodeError) as exc:
        raise ValueError("Invalid Telegram WebApp user data") from exc


class AdsterraService:
    def __init__(self, api_token: str, direct_link: str) -> None:
        self.api_token = api_token
        self.direct_link = direct_link
        self._sessions: dict[str, tuple[int, float]] = {}

    def new_session(self, user_id: int) -> str:
        now = time.monotonic()
        self._sessions = {
            key: value for key, value in self._sessions.items()
            if now - value[1] <= 300
        }
        token = secrets.token_urlsafe(24)
        self._sessions[token] = (user_id, now)
        return token

    def complete_session(self, token: str, user_id: int) -> bool:
        session = self._sessions.pop(token, None)
        return bool(
            session and session[0] == user_id
            and time.monotonic() - session[1] >= 5
        )

    async def get_stats(self) -> dict[str, Any]:
        if not self.api_token:
            raise RuntimeError("ADSTERRA_API_TOKEN is not configured")
        url = f"https://api3.adsterratools.com/publisher/{quote(self.api_token, safe='')}/stats.json"
        report_date = datetime.now(timezone.utc).date().isoformat()
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.get(
                url,
                params={"start_date": report_date, "finish_date": report_date, "group_by": "domain"},
            )
            response.raise_for_status()
            return response.json()

    def html(self) -> str:
        if not self.direct_link:
            return "<!doctype html><meta charset=utf-8><p>Ad viewer is not configured.</p>"
        if urlparse(self.direct_link).scheme != "https":
            raise ValueError("ADSTERRA_DIRECT_LINK must use HTTPS")
        direct_link = json.dumps(self.direct_link).replace("</", "<\\/")
        return f"""<!doctype html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<script src="https://telegram.org/js/telegram-web-app.js"></script>
<style>body{{font:16px system-ui;text-align:center;padding:24px;background:#101827;color:white}}button{{padding:12px 20px;border:0;border-radius:10px}}</style></head>
<body><h2>One short ad</h2><p>Open the ad, then wait five seconds to continue.</p>
<button id="open">Open Ad</button><p id="timer">Ready</p><button id="done" disabled>Continue</button>
<script>
const tg=window.Telegram.WebApp; tg.ready();
let session=null, timer=null;
document.getElementById('open').onclick=async()=>{{
  const adWindow=window.open({direct_link},'_blank');
  const r=await fetch('/ad/start',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{init_data:tg.initData}})}});
  if(!r.ok){{document.getElementById('timer').textContent='Please open this from Telegram.';return}}
  session=(await r.json()).session;
  if(!adWindow) document.getElementById('timer').textContent='Ad pop-up blocked; please open the ad link and wait.';
  let left=5;document.getElementById('timer').textContent='Please wait '+left+'s';
  timer=setInterval(()=>{{left--;document.getElementById('timer').textContent='Please wait '+Math.max(left,0)+'s';
    if(left<=0){{clearInterval(timer);document.getElementById('done').disabled=false}}}},1000);
}};
document.getElementById('done').onclick=async()=>{{
  const r=await fetch('/ad/complete',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{init_data:tg.initData,session}})}});
  if(!r.ok){{document.getElementById('timer').textContent='Session expired. Return to the bot and try again.';return}}
  const data=await r.json();
  tg.sendData(JSON.stringify({{type:'ad_complete',token:data.token}}));
  tg.close();
}};
</script></body></html>"""


def sign_unlock(secret: str, user_id: int, issued_at: int, nonce: str) -> str:
    message = f"{user_id}:{issued_at}:{nonce}"
    signature = hmac.new(secret.encode(), message.encode(), hashlib.sha256).hexdigest()
    return f"{issued_at}.{nonce}.{signature}"


def verify_unlock(secret: str, user_id: int, token: str, max_age: int = 180) -> bool:
    try:
        issued_text, nonce, signature = token.split(".", 2)
        issued_at = int(issued_text)
    except (ValueError, TypeError):
        return False
    if issued_at > int(time.time()) or time.time() - issued_at > max_age:
        return False
    expected = sign_unlock(secret, user_id, issued_at, nonce).rsplit(".", 1)[1]
    return hmac.compare_digest(expected, signature)
