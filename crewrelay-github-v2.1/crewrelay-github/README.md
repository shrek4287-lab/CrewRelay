# CrewRelay HVAC — GitHub hosting edition v3.7

## v3.7 dispatch calendar

Office staff can select a calendar day to book work. See [UPGRADE-v3.7.md](UPGRADE-v3.7.md).

## v3.6 customer history and payments

See [UPGRADE-v3.6.md](UPGRADE-v3.6.md) for the current workflow. It supersedes earlier invoice timing and photo access instructions.

## v3.5 quick checklists

See [UPGRADE-v3.5.md](UPGRADE-v3.5.md) for one-tap skips and furnace maintenance changes.

## v3.4 appliance checklists

Read [UPGRADE-v3.4.md](UPGRADE-v3.4.md) for template selection, photo review and rollout.


## v3.3 pilot release

Read [UPGRADE-v3.3.md](UPGRADE-v3.3.md) before installing. This release combines dispatch, office approval and offline work updates.

CrewRelay is a mobile-friendly field service management website for HVAC
companies. This standalone release uses Python 3.12, FastAPI, SQLite, private
attachment storage, ReportLab PDF reports and Stripe-hosted billing. It is
independent of the ChatGPT-hosted CrewRelay Site, and has its own database
and email/password company accounts. Data is not synchronized between them.

- Public marketing site at /, company signup/sign-in and workspace at /app.html.
- Office dispatch, shared technician board, calendar, installation and service
  jobs, single-technician assignments, customers, equipment history, photographs,
  attachments, checklists, signatures, commissioning readings, materials,
  labour tracking, job comments, announcements, search and PDF reports.
- Owner-only billing and team access administration; office and technician
  roles. Progress photos can be explicitly shared with the team.
- Hashed server-side sessions, HttpOnly browser cookies, HTTPS deployment,
  request-size limits, company-isolated records and read-only expired billing.
- One CAD $50/month per company subscription, a 30-day no-card trial,
  Stripe Checkout, customer portal and verified webhooks. Subscribing starts
  paid billing immediately, even if some local trial time remains.

## v3.1 photo checklists

Read [UPGRADE-v3.1.md](UPGRADE-v3.1.md) before deploying the new maintenance templates.

## v3.0 business pages

Read [UPGRADE-v3.0.md](UPGRADE-v3.0.md) for public contact settings, installation and pre-launch checks.

## v2.9 office dispatch

See [UPGRADE-v2.9.md](UPGRADE-v2.9.md) for the office board, signed-in job summary and public checklist browser.

## v2.8 email invoices

Read [UPGRADE-v2.8.md](UPGRADE-v2.8.md) to set up office invoicing for completed jobs.

## v2.7 job-specific checklists

See [UPGRADE-v2.7.md](UPGRADE-v2.7.md) for checklist setup and verification.

## v2.6 single-technician dispatch

Read [UPGRADE-v2.6.md](UPGRADE-v2.6.md) before updating existing assignments.

## v2.5 guided technician screens

See [UPGRADE-v2.5.md](UPGRADE-v2.5.md) for deployment and a two-session field test.

## v2.4 office jobsite photos

See [UPGRADE-v2.4.md](UPGRADE-v2.4.md) to install and test private, captioned office reference photos.

## v2.3 technician workflow

Read [UPGRADE-v2.3.md](UPGRADE-v2.3.md) for deployment, technician access and live dispatch checks.

## v2.2 update

See [UPGRADE-v2.2.md](UPGRADE-v2.2.md) for the safe upgrade of an existing Render service, email recovery, Google Maps and grouped customer files. Existing data paths and Stripe settings must remain unchanged.

## Hosting

Start with [HOSTING.md](HOSTING.md). It covers GitHub upload, a free Render demo,
Stripe sandbox without the Windows Stripe CLI, and a persistent paid pilot.
The default render.yaml disables billing and uses an ephemeral disk. Use
fictional data only. A static website host cannot serve the Python backend.

## Local Windows quick start

In PowerShell, open the extracted project directory and run:

    py -m venv .venv
    .venv\Scripts\python -m pip install -r requirements.txt
    if (!(Test-Path .env)) { Copy-Item .env.example .env }
    .venv\Scripts\python -m uvicorn launch:app --env-file .env --host 127.0.0.1 --port 8000

Visit http://127.0.0.1:8000. Demo mode never charges cards. Start launch:app, not
app:app, so the billing and account routes are registered.

## Automated checks

GitHub Actions runs API integration tests and JS syntax checks on pushes and
pull requests. It needs no Stripe secrets. To run locally:

    .venv\Scripts\python -m unittest -v test_app test_ops test_billing test_security test_v22 test_v23 test_v27 test_invoices test_business test_readings test_launch33
    node test_field.cjs

Tests use temporary SQLite and simulated Stripe objects. The actual SDK
signature test runs when Stripe is installed, using a synthetic signed payload;
no API calls are made to Stripe. Local authoring did not exercise real Stripe
transactions. Optional browser_smoke.cjs needs a Playwright installation, a new
demo DATA_DIR and a server on port 8765 with PUBLIC_URL=http://127.0.0.1:8765.

## Data, backups and release decisions

SQLite and uploads live under DATA_DIR. Use one application process and one
instance. Stop both apps before migrating or creating an offline backup:

    python backup.py --stopped --output backups
    python restore.py BACKUP.zip --destination RESTORE_DIRECTORY

Keep backups private, encrypted, and stored off-host. Changing sandbox to live
requires a fresh DATA_DIR. Legacy unclassified billing data cannot enter live
mode. A v2.0 data directory may be copied into a demo or sandbox directory while
stopped and backed up. Existing attachments default to private rather than
team-shared. No real users' data is included in this repository.

This is a commercial-release candidate rather than a security certification.
Before inviting customers, review [RELEASE_CHECKLIST.md](RELEASE_CHECKLIST.md).
Email verification and password recovery via Resend HTTPS or SMTP need setup;
initial team passwords must be provided privately. Automatic email invitations,
offline data sync, push notifications, accounting, and regulatory certification
are not included. Do not use free ephemeral hosting for paying customers.
