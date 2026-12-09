# YouTube Downloader Telegram Bot

An async Telegram bot built with aiogram 3 and FastAPI. It provides button-based English/Khmer menus, YouTube video/audio format selection, a free-user ad gate, paid Premium subscriptions through KHQRPay, signed payment webhooks, and status polling as a fallback.

Use the downloader only for videos you own or are authorized to download, and comply with applicable platform terms and copyright law.

## Requirements

- Python 3.11+
- FFmpeg and ffprobe installed and available on `PATH` (required for MP3 extraction and format merging)
- A Telegram bot token from BotFather
- A public HTTPS URL for the FastAPI endpoints if using the ad Mini App or payment webhooks
- KHQRPay API keys configured for the payment gateways you intend to offer

## Setup

1. Create and activate a virtual environment.
2. Install dependencies:

   ```powershell
   pip install -r requirements.txt
   ```

3. Copy `.env.example` to `.env` and set `BOT_TOKEN`. Configure database and web server settings as needed.
4. Configure Adsterra:
   - Add your Smartlink or ad destination URL as `ADSTERRA_DIRECT_LINK`.
   - Set `ADSTERRA_API_TOKEN` only if you use the optional admin stats action.
   - The Adsterra token pasted into the original request is treated as exposed; revoke/rotate it in the Adsterra dashboard before using a replacement in `.env`.
5. Configure KHQRPay:
   - Sign in at [khqrpay.site](https://khqrpay.site/) and create the appropriate Bakong and/or ABA API keys.
   - Store them in `KHQR_BAKONG_API_KEY` and `KHQR_ABA_API_KEY`. Each API key must be configured for its gateway in the KHQRPay dashboard.
   - Set `PUBLIC_BASE_URL` to this service's public HTTPS origin.
   - Set `KHQR_WEBHOOK_SECRET` to the same webhook secret configured with KHQRPay. If no shared secret is configured, webhooks are not sent and the bot relies on the user's “Check Payment Status” button.
   - The app uses KHQRPay's documented routes `/api/v1/bakong/create`, `/api/v1/aba/create`, and `/api/v1/payment?id=...`. KHQRPay generates the payment ID; its documented create body accepts `amount` and optional `webhook`, not a caller-supplied order ID or `callback_url`.
   - KHQRPay charges the selected USD amount. KHR amounts shown in the plan labels are display estimates, not a separate KHR charge.
6. Run the bot:

   ```powershell
   python main.py
   ```

`/start` is the only supported slash-command entry point. The bot clears its Telegram command menu; all other interactions use reply and inline buttons.

## FFmpeg

Install FFmpeg using a trusted distribution for your OS and confirm `ffmpeg -version` works in the same shell that runs the bot. The bot relies on yt-dlp's FFmpeg post-processors for MP3 and merged video downloads.

## Webhooks, Mini App, and hosting

- Make the service reachable at `https://<your-domain>/webhooks` and `https://<your-domain>/miniapp`.
- Configure a reverse proxy/TLS certificate and forward requests to `WEB_HOST:WEB_PORT` (default `0.0.0.0:8000`). On Render, the app binds to Render's `PORT` automatically.
- Set `PUBLIC_BASE_URL=https://<your-domain>`. Telegram Mini Apps require HTTPS.
- On KHQRPay, configure the same webhook secret as `KHQR_WEBHOOK_SECRET`. Webhook signatures are HMAC-SHA256 over the exact request body with the `sha256=` prefix. The handler rejects unsigned webhook calls.
- The provider's payment QR expires after 10 minutes. The bot also exposes authenticated status polling to recover if a webhook is delayed or unavailable.

The Mini App verifies Telegram's signed `initData` server-side and enforces a five-second server-measured session before granting the pending download. The timer proves only that the Mini App remained open for five seconds; it cannot technically prove that an ad was viewed or clicked. Adsterra placement policies may restrict ads inside third-party app webviews—confirm compliance with Adsterra before enabling the gate.

## Deploy to Render and monitor with UptimeRobot

This project includes a Render Blueprint (`render.yaml`) and a Dockerfile that installs FFmpeg. The Blueprint uses one web service for both Telegram polling and FastAPI, configures Render's `/health` check, and mounts persistent storage for SQLite.

1. Push the project to a GitHub repository and create a Render Blueprint from that repository.
2. Select the paid `0.5c-512mb` service plan. The SQLite disk is persistent storage; Render Free services do not support persistent disks and lose local files when they restart or spin down.
3. Enter `BOT_TOKEN` and the other required secrets in Render's environment-variable prompt. Do not copy `.env` into the repository or Docker image.
4. After the first deploy, copy the service's HTTPS URL into `PUBLIC_BASE_URL` in Render's Environment settings, then redeploy. It is used by Telegram's Mini App and KHQRPay webhooks.
5. In UptimeRobot, create an **HTTP(s)** monitor for `https://<your-render-service>.onrender.com/health`, use a 5-minute interval, and expect HTTP `200`. The endpoint only confirms the web process is responding; the monitor does not confirm Telegram polling or payment delivery.

Render Free web services can spin down after inactivity, have ephemeral local filesystems, and may take about a minute to wake. UptimeRobot is for availability alerts, not a production keep-alive or a substitute for persistent storage. The included paid-plan Blueprint avoids those Free-tier limitations for the SQLite-backed bot. Render assigns `PORT` at runtime; local runs can continue to use `WEB_PORT`.

## Upload limits

The hosted Telegram Bot API is configured to a conservative 49 MiB download cap. For larger transfers, run the official self-hosted Telegram Local Bot API server and set `TELEGRAM_API_BASE_URL` to its HTTP base URL. With that variable set, the default cap becomes 2048 MiB; override it with `TELEGRAM_UPLOAD_LIMIT_MB` if needed. The bot cannot send files larger than the limit enforced by the Bot API server it connects to.

## Plans and database

SQLite is initialized automatically at `DATABASE_PATH`. It stores user language and Premium expiration, the 24-hour skip timestamp, short-lived one-use download grants, and payment transactions. Paid Premium time extends any still-active subscription.

The four plans charge `$0.99`, `$2.49`, `$5.99`, or `$14.99` for 7, 30, 90, or 365 days. KHR equivalents in the menu are informational.

## Operations and security

- Keep `.env` private; never commit production tokens, webhook secrets, or bot credentials.
- Give each KHQRPay gateway only the access it needs and rotate keys if exposed.
- Set `ADMIN_USER_ID` to your numeric Telegram user ID to expose the optional Adsterra stats button.
- The default SQLite setup is suitable for a small deployment. Back up the DB and place it on persistent storage.
- Do not expose the FastAPI service without HTTPS when enabling Telegram Mini Apps or webhooks.
