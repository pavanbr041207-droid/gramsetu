# Telephone (IVR) channel

Status: **simulator + transcript webhook only.**

* `POST /telephony/inbound`, `/transcript`, `/events` drive the same conversation engine as the web flow (including read-back and spoken yes/no). The caller's number is used as the complaint's mobile; the village is asked or spoken.
* `POST /telephony/recording` returns **501**: downloading and transcribing a provider's recording (Twilio/Exotel) is not integrated. No fake transcript is ever substituted.
* Webhooks require `X-Webhook-Secret` (`TELEPHONY_WEBHOOK_SECRET`). Without a secret they run only in development (for the browser simulator at `/ivr`) and return 503 in production.
* Telephone calls are not stored as audio evidence yet.
