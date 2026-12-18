# CrewRelay: GitHub → Render → Stripe

## 1. Upload the project to GitHub

1. Extract the ZIP in a fresh folder. Confirm launch.py, requirements.txt,
   render.yaml, web/ and .github/ are at the inner crewrelay-github folder root.
2. Sign in at https://github.com/new. Create a repository called crewrelay,
   choose Private. Initialize with a README if uploading by website, then
   replace it with the project's README.
3. In the repository, choose Add file → Upload files. Drag all files and
   folders INSIDE the extracted project into the upload area (not the ZIP
   itself; retain the web and .github directories). Ensure launch.py and
   requirements.txt appear in the root of the GitHub repository. Commit with
   the message "CrewRelay v2.1 initial release". If GitHub creates a branch,
   merge the pull request.
4. Check the Actions tab for the automated test workflow.

Never upload .env, databases, photos, real customer files, .venv or backups.
The clean ZIP has no actual credentials or runtime data. For subsequent edits
you can use GitHub Desktop at https://desktop.github.com/ or Git.
GitHub stores the code; GitHub Pages cannot run this FastAPI application.

## 2. Deploy a free demonstration on Render

1. Go to https://dashboard.render.com/. Sign in with GitHub.
2. Select New → Web Service, connect only your private crewrelay repository,
   and select main.
3. Configure the service with:
   - Runtime: Python
   - Root directory: blank (if launch.py is in repo root)
   - Build command: pip install -r requirements.txt
   - Start command: uvicorn launch:app --host 0.0.0.0 --port $PORT --limit-concurrency 32 --timeout-keep-alive 10
   - Instance: Free (demo)
   - Health check path: /health
   - Environment: BILLING_MODE=demo, ALLOW_REGISTRATION=1,
     DATA_DIR=/tmp/crewrelay-demo, PYTHON_VERSION=3.12.9,
     ENABLE_LIVE_PAYMENTS=0, PERSISTENT_STORAGE_CONFIRMED=0.
   Alternatively use a Render Blueprint from the included render.yaml.
4. Deploy and open the exact HTTPS URL provided by Render. It is imported
   automatically from RENDER_EXTERNAL_URL unless PUBLIC_URL is explicitly set.
   Set PUBLIC_URL to that exact origin (no trailing slash) if needed. Open
   /health, then /app.html to register a fictional company. Homepage is at /.
5. Free Render service storage is ephemeral; a restart, sleep or redeploy can
   erase SQLite, photos and Stripe customer mappings. Never use real customer
   records or real payments on this plan.

## 3. Stripe sandbox — no Windows Stripe CLI needed

1. Open https://dashboard.stripe.com/ and switch to a sandbox.
2. Create a product named CrewRelay Complete, recurring CAD $50.00 monthly.
   Copy the sandbox Price ID (price_...). Enable the Stripe customer portal,
   including payment-method updates and cancellation. Do not let customers
   switch to unrelated products.
3. In Workbench → Webhooks, create an event destination at the deployed URL:

    https://YOUR-RENDER-HOST/api/billing/webhook

   Select these snapshot event types:
   - checkout.session.completed
   - checkout.session.async_payment_succeeded
   - customer.subscription.created
   - customer.subscription.updated
   - customer.subscription.deleted
   - customer.subscription.paused
   - customer.subscription.resumed
   - invoice.paid
   - invoice.payment_failed

   Reveal this endpoint's signing secret (whsec_...). This differs from
   a CLI listener secret. The demo endpoint rejects events until sandbox
   configuration is active.
4. In Render → Web Service → Environment, enter:

   | Key | Value |
   |---|---|
   | BILLING_MODE | sandbox |
   | STRIPE_SECRET_KEY | sandbox sk_test_... or suitably scoped rk_test_... |
   | STRIPE_PRICE_ID | sandbox price_... |
   | STRIPE_WEBHOOK_SECRET | this endpoint's whsec_... |
   | PUBLIC_URL | exact deployed HTTPS origin |
   | ENABLE_LIVE_PAYMENTS | 0 |
   | PERSISTENT_STORAGE_CONFIRMED | 0 on free demo |
   | ALLOW_REGISTRATION | 1 for testing |

   Use server environment settings, not GitHub files or chat. The publishable
   key is not required because card details are entered on Stripe Checkout.
   An appropriately scoped restricted key is optional; it needs the required
   permissions for prices, customers, subscriptions, Checkout and portal.
5. Save and redeploy. Create a fictional company. In Billing choose Subscribe.
   Use Stripe's sandbox card number 4242 4242 4242 4242 (future expiry, arbitrary
   valid-format CVC/postal code). Verify event delivery in Workbench, then
   Refresh status in Billing. Test duplicate Checkout prevention, cancellation
   in the portal, payment grace and read-only after cancellation.
   Stripe retains subscriptions even if free hosting loses its database.
   Remove unwanted test subscriptions in Stripe when testing is complete.

## 4. Persistent paid pilot before accepting customers

Upgrade to a paid, single-instance Web Service with a persistent disk mounted
at /var/data. Check provider pricing before selecting a plan. The alternate
render.persistent.yaml shows a paid configuration. It starts in demo, with
registration and live payments off. You may instead configure the paid service
manually.

Set DATA_DIR=/var/data/crewrelay-sandbox and test restart and redeploy
persistence using fiction only. Securely back up and restore the complete
database and files. Use only one app process and instance in this SQLite
edition. Before live mode use a FRESH DATA_DIR=/var/data/crewrelay-live, live
Stripe product and price, live secret key, and new live webhook secret.

Complete RELEASE_CHECKLIST.md. Configure canonical HTTPS PUBLIC_URL, then
as an explicit launch action set:
- BILLING_MODE=live
- ENABLE_LIVE_PAYMENTS=1
- PERSISTENT_STORAGE_CONFIRMED=1
- ALLOW_REGISTRATION=1 (or 0 for controlled onboarding)

Set STRIPE_AUTOMATIC_TAX=1 only once applicable tax settings are properly
configured. Configure SUPPORT_EMAIL and optional SMTP recovery. Do not
reuse a sandbox billing database with live credentials.

Stripe Checkout, customer portal, signed webhooks and server-side entitlement
are implemented. Tax, privacy, legal terms, refunds, cancellation policies,
hosting reliability and real payment testing require owner review.

## Official references
- https://docs.github.com/en/repositories/working-with-files/managing-files/adding-a-file-to-a-repository
- https://render.com/docs/deploy-fastapi
- https://render.com/docs/free
- https://render.com/docs/disks
- https://render.com/pricing
- https://docs.stripe.com/webhooks
- https://docs.stripe.com/billing/subscriptions/webhooks
- https://docs.stripe.com/testing
