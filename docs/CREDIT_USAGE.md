# Credit usage
The user reported 1,100 credits before testing and 1,099 credits after the smoke phase on 25 December 2026 IST. The observed account balance declined by one credit. Five attempts reserved 10 credits each locally. Initial Bulbul attempts returned 403 and 400. After correcting the smoke runner's Hindi text encoding, Bulbul, Saaras and 105B each returned 200.

The core phase reserved 30 more units for two successful requests (105B ready graph and Tamil translation) and one failed Document AI job. Total local reservations are 80 units. The latest dashboard reading of 1,099 credits predates those three requests.

The live browser microphone check reserved 20 more units for two successful requests. Saaras returned HTTP 200 in 1,437 ms. 105B returned HTTP 200 in 875 ms with 900 prompt and 206 completion tokens. Cumulative local reservations are 100 units. The last confirmed provider balance is still 1,099 credits.

Live requests require an operator-confirmed balance with timestamp, a conservative per-action cap, and a reviewer token. The default smoke allowance is 50 units. The core phase raises the cumulative reservation ceiling to 250 units when a dashboard reconciliation from the past 24 hours is supplied. Both phases protect 350 units of reserve. Reservations are atomic and count against the local cap even when a provider call fails or times out. Duplicate requests stop before contacting the provider. Automatic retries are disabled.

Use only verified dashboard values for live setup. Public pricing is listed in INR and is not used to infer the dashboard balance. https://docs.sarvam.ai/api/getting-started/pricing

## Pre-deployment verification

The user confirmed 1,099 credits before this round. The prior local ledger had 250 units reserved. The verification phase added 96 one-unit reservations, bringing the cumulative local value to **346** against the **350-unit** ceiling. The separate **350-credit** judge reserve still applies. The latest account debit or remaining balance after this batch has not been verified.

Tests reuse synthetic transcripts for compiler reruns. Published prices quote ₹0.49 per minute for speech recognition, ₹2.00 per 1,000 characters for Bulbul v4 Flash and Translate, ₹0.50 per minute for Dictate, and ₹0.50 per Parse page on pay as you go. The one-unit reservations are testing quotas, independent of those prices. No 402 is retried. A provider 429 stops the verification runner, and supported Retry-After values are bounded for the browser response. [Official pricing](https://docs.sarvam.ai/api/getting-started/pricing)

## Production budget checkpoints

Production uses a separate database-backed policy when MYFLOW_CREDIT_PHASE is set to production. An approved checkpoint has no calendar expiry. Only the initial observation used to register a new checkpoint must be recent. The key-holder must account for spending by other clients because the local ledger cannot see it. The latest independently observed Indus balance, protected reserve of 350, approved allowance and verified per-action reservation bound new dispatches. Historical and unresolved amounts remain charged against the allowance until explicitly reconciled. HTTP 402 from Sarvam blocks subsequent dispatch until an operator reconciles the denial after a genuine new balance check.

With live dispatch paused, obtain a new balance and match confirmed provider activity to local ledger IDs. Use an ignored file with one explicitly confirmed ID per line. Leave ambiguous or unreviewed entries out. Run the following using the authorized PostgreSQL connection loaded privately:

    python -m myflow.provider_budget --balance BALANCE --allowance ALLOWANCE --action-cap CAP --observed-at ISO_TIMESTAMP --acknowledged PRIVATE_FILE

Omit the acknowledged list to carry forward every historical reservation. The command preserves ledger rows and records the checkpoint in PostgreSQL. Checkpoints can be updated without rebuilding the app. Verify the reservation cap against actual dashboard units and request limits before enabling live dispatch. INR pricing alone is insufficient when the dashboard uses a different unit.

For an emergency stop, set MYFLOW_LIVE_ENABLED to 0 on the existing Render service and deploy that environment update. Account access and sandbox workflows remain available.
