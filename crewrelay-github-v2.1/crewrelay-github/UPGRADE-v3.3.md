# CrewRelay v3.3 | Pilot installation and acceptance tests

## Install one package

- For a stock v3.1 installation use crewrelay-v3.3-upgrade.zip. Extract it into the existing folder containing launch.py and requirements.txt. Preserve the web folder. The upgrade includes the office and technician changes together.
- For older versions or a new installation use crewrelay-github-v3.3.zip. Extract the contents of crewrelay-github into the application folder. Read upgrade notes for intervening releases. Compare local edits before merging.
- The previously configured Render root was crewrelay-github-v2.1/crewrelay-github. Avoid adding a second nested application folder. Keep .github/workflows at the GitHub repository root to enable automated checks. Keep .env and real customer files out of GitHub.

## Protect existing records

1. Ask staff to save work and finish uploads. Take an off-host backup of the database and files together with the app stopped, or use a consistent snapshot. Test a restore in a separate location. Keep the previous commit.
2. Stage first with fictional jobs and separate storage. Keep production Stripe secrets and DATA_DIR unchanged on the live service. Do not connect demo mode to the production database.
3. Commit and deploy. Startup adds SQLite columns, indexes, device keys, sync receipts and review history. Use one instance with persistent storage. Check /health, sign in and verify a previously saved attachment. Refresh all browser tabs.
4. In case of trouble, stop writes and preserve the current disk before rolling back. Reconcile any newer work before restoring a previous snapshot. Never overwrite live records with a test copy.

## Office acceptance test

1. Create a 9 am job without a finish time. A second job for the same technician at 9:30 should be rejected. A 10 am start is allowed. Times use local scheduling. Confirm staff devices use the same time zone. The default booking is one hour. Enter the real end for longer visits.
2. Check Late, Finished today, Corrections, Needs review and Ready to invoice on Team board. Late is an on-screen indicator evaluated when the board renders. Refresh to update it as time passes.
3. Open a completed visit. Check the signature, labour and evidence gaps. Return it with a reason. This retains the prior signed snapshot in the office history and requires a new signature. Resume, correct and resubmit as technician.
4. Approve and prepare invoice. Explain any missing evidence. Approval closes the job. Review invoice totals and recipient before sending. Existing invoices remain available. A return visit opens a new unsaved job.

## Technician field test on each supported phone

1. Sign in online on a screen-locked device. In My jobs, prepare up to 12 open visits. Check the ready count before losing service. Keep the same tab open. Prepared details are held in memory for up to 12 hours. A closed or reloaded tab needs a connection to reopen jobs.
2. In airplane mode, open a prepared visit. Add notes, readings and photo evidence. Use Calculate temperature rise with Fahrenheit readings. Explain sections marked not applicable and still check the associated documentation task. Inspect photo legibility after compression.
3. Wait for the device draft confirmation. Tap Save work to queue the submission. Drafts alone are not submitted. On supported HTTPS browsers, encrypted work drafts and queued technician photos persist in browser storage. Do not clear site data. Device storage can be evicted and is not a backup.
4. Reconnect and keep the tab active. Confirm the queue clears. If needed, use Retry sync. Check the saved readings and photo count in the office. A conflict needs manual review. Copy the local changes, reload the latest job, reconcile and verify before discarding old copies.
5. Check clocks, signatures, existing photos, PDFs, other forms and final completion while online. Review pending device copies before signing out. Office reference uploads require a connection. A shared or lost device should be handled under your company security procedures.

## Before public signup

Complete RELEASE_CHECKLIST.md. Verify actual phone cameras, real email delivery, sandbox subscription and webhook events, live billing settings, payout eligibility and Canadian business policies. The templates document work and require review by qualified staff. This package has not been deployed or independently audited.
