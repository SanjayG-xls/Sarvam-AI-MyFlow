# Credit usage
The user reported 1,100 credits before testing and 1,099 credits after the smoke phase on 25 December 2026 IST. The observed account balance declined by one credit. Five attempts reserved 10 credits each locally. Initial Bulbul attempts returned 403 and 400. After correcting the smoke runner's Hindi text encoding, Bulbul, Saaras and 105B each returned 200.

The core phase reserved 30 more units for two successful requests (105B ready graph and Tamil translation) and one failed Document AI job. Total local reservations are 80 units. The latest dashboard reading of 1,099 credits predates those three requests.

The live browser microphone check reserved 20 more units for two successful requests. Saaras returned HTTP 200 in 1,437 ms. 105B returned HTTP 200 in 875 ms with 900 prompt and 206 completion tokens. Cumulative local reservations are 100 units. The last confirmed provider balance is still 1,099 credits.

Live requests require an operator-confirmed balance with timestamp, a conservative per-action cap, and a reviewer token. The default smoke allowance is 50 units. The core phase raises the cumulative reservation ceiling to 250 units when a dashboard reconciliation from the past 24 hours is supplied. Both phases protect 350 units of reserve. Reservations are atomic and count against the local cap even when a provider call fails or times out. Duplicate requests stop before contacting the provider. Automatic retries are disabled.

Use only verified dashboard values for live setup. Public pricing is listed in INR and is not used to infer the dashboard balance. https://docs.sarvam.ai/api/getting-started/pricing

## Pre-deployment verification

The user confirmed 1,099 credits before this round. The prior local ledger had 250 units reserved. The verification phase added 96 one-unit reservations, bringing the cumulative local value to **346** against the **350-unit** ceiling. The separate **350-credit** judge reserve still applies. The latest account debit or remaining balance after this batch has not been verified.

Tests reuse synthetic transcripts for compiler reruns. Published prices quote ₹0.49 per minute for speech recognition, ₹2.00 per 1,000 characters for Bulbul v4 Flash and Translate, ₹0.50 per minute for Dictate, and ₹0.50 per Parse page on pay as you go. The one-unit reservations are testing quotas, independent of those prices. No 402 is retried. A provider 429 stops the verification runner, and supported Retry-After values are bounded for the browser response. [Official pricing](https://docs.sarvam.ai/api/getting-started/pricing)
