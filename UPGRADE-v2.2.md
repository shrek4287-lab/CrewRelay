# CrewRelay v2.2 — password recovery, jobsite maps, and customer files

## Safe update of the existing Render service

This build is based on the existing CrewRelay v2.1 release. It does not need a
new Render service or new Stripe credentials. Do not change billing mode,
DATA_DIR, Stripe variables, or your existing persistent disk. Never add a
.env file, real records or credentials to GitHub.

1. Confirm the existing DATA_DIR is on the persistent disk and make a verified
   complete, private backup of the database and attachments before upgrading.
   The built-in offline backup requires the app to be stopped; do not run it
   on an actively changing data directory. Do not delete the existing disk.
2. Extract the ZIP. Replace files inside the **existing application directory
   in GitHub**. For the path used by your current Render logs, that is
   `crewrelay-github-v2.1/crewrelay-github/`. Do not upload a nested replacement
   folder or change Render's Root Directory. The full ZIP contains an inner
   crewrelay-github folder; copy its contents, not the outer folder itself.
   The small upgrade ZIP contains only changed/new repository files; copy
   those contents into the existing application folder as well.
3. Commit and let GitHub checks run (if .github is at the actual repository
   root). Keep the current Render build/start commands. New files
   `email_delivery.py` and `web/customer.js` are required.
4. Redeploy. Existing databases are migrated additively: a timestamp column
   is added to attachments and an index added to jobs. Existing attachment
   paths and job/customer connections are untouched. The customer gallery
   discovers old uploads from those existing records; no duplication or
   manual file migration is required. Old upload dates cannot be recovered
   from records that never had a timestamp, so those show "Upload date not
   recorded".
5. Check /health, sign-in, company billing, customer files, and a sample job.
   Run the tests in a separate demo instance before changing your live service
   if customer records/payments are already in use.

## Enable email password reset

The UI includes Forgot password, email request, single-use 30-minute reset
links (with the token in the URL fragment), password confirmation and
invalidation of existing sessions. Reset links are stored as hashes and
requests are rate limited. Unknown, disabled and throttled accounts get the
same response. Email failures remain private; inspect Render logs for
"Account email delivery failed". No reset link/token or recipient is logged.

Recommended provider: **Resend** via HTTPS. It requires a verified sending
domain for sending to arbitrary recipient addresses. You can configure a
sending subdomain before moving your web domain to Render, or wait until you
own your domain. A test sender may only deliver to your own verified account.
Do not use test-only senders for customers. Disable provider link/click
tracking on these security-sensitive transactional emails.

1. Create an account at https://resend.com/ and add a verified sending domain
   (e.g. mail.yourdomain.ca). Add the required DNS records shown by Resend.
2. Create a sending-only API key restricted to the sending domain when possible.
3. Set these server-only Render environment variables:
   - EMAIL_PROVIDER=resend
   - RESEND_API_KEY=your sending-only API key
   - EMAIL_FROM=CrewRelay <accounts@mail.yourdomain.ca>
   - SUPPORT_EMAIL=your actual support email (optional)
   - PUBLIC_URL=your current canonical public HTTPS origin (no trailing slash)
4. Redeploy, request a reset for a test owner/worker, check the inbox, open the
   link and set a new password. Confirm the old password and old sessions
   no longer work. Try using the link again; it must be rejected. Test an
   unknown email and a disabled account, and confirm the response is generic.
   Verify log/provider delivery status and spam folder if nothing arrives.

Alternative: use a working SMTP provider with EMAIL_PROVIDER=smtp and
SMTP_HOST, SMTP_PORT (587 STARTTLS or 465 SSL), SMTP_USER, SMTP_PASSWORD and
SMTP_FROM. Render free services block common SMTP ports; HTTPS email avoids
that restriction. Existing SMTP configuration continues to work. Until
email is configured, the recovery screen explicitly says delivery isn't
configured. Sending email to a live customer is not verified by local tests.

Official provider docs:
- https://resend.com/docs/dashboard/domains/introduction
- https://resend.com/docs/api-reference/emails/send-email

## Jobsite map and directions

Every authorized job and customer record shows the address, an Open Google
Maps link, and Get driving directions. These links use the official Maps URLs
and require no API key; they can open the native maps app or web browser.
Directions use Google Maps location settings, not CrewRelay tracking.

For an **embedded map and satellite view within CrewRelay**:
1. Open https://console.cloud.google.com/ and create/select a project.
2. Enable Maps Embed API and associate a billing account as required.
3. Create a browser API key. Add website (HTTP referrer) restrictions for your
   exact deployed domain, such as https://crewrelay-1.onrender.com/*, and any
   future verified custom domain you actually use. Restrict the API to Maps
   Embed API only. Do not use a server credential or unrestricted key.
4. Add MAPS_EMBED_API_KEY in Render and redeploy. This is intentionally a
   browser-visible, restricted key, unlike the private Stripe/Resend keys.
5. Click a customer address. It opens an interactive map in the app with
   Map and Satellite buttons. The external driving and map links always
   work independently of the embed key. If Google refuses the embed, use
   the external link and check the key restrictions and billing in Cloud.
   No addresses are sent to Google until a user opens a map or directions;
   a notice beside the address informs the user. Review your privacy policy
   before exposing real customer data to any external mapping provider.

Official docs:
- https://developers.google.com/maps/documentation/embed/embedding-map
- https://developers.google.com/maps/documentation/urls/get-started
- https://developers.google.com/maps/api-security-best-practices

## Customer files
- Office: Customers -> Customer files & history. All jobs appear in creation
  order, newest first, with status, scheduled date, images and PDFs.
- Assigned lead/helper: open assigned job -> Customer files & job history.
  They see their own assigned job files and explicitly team-shared photos
  on other jobs for that customer. Private photos/PDFs from another
  technician's job remain private. Unassigned workers cannot open the
  customer's archive; company isolation applies to metadata and downloads.
- Photos are stored once under the existing DATA_DIR/files and linked through
  attachment -> job -> customer. No separate copy is required. Newly uploaded
  photos have a timestamp; file downloads are authenticated.
- Upload multiple images or PDFs in a job (10 MB maximum per file, one upload
  per request). Sharing remains opt-in. Earlier successfully uploaded files
  remain saved if a subsequent upload fails.
- All historical jobs with file records remain accessible without migrating
  their files. Persistent disk and off-host backups are mandatory for live use.

## Tests
Run `python -m unittest -v test_app test_ops test_billing test_security test_v22`.
The suite tests reset expiry/reuse/revocation, generic responses, provider
failure, mocked email delivery, access checks, archive pagination, legacy
timestamps, and inline image downloads. No real Stripe transaction or actual
email delivery is performed by these tests. An optional Playwright smoke script
(test_v22_browser.cjs) requires a fresh demo database, an available Chromium,
MAPS_EMBED_API_KEY=fixture-browser-key, EMAIL_PROVIDER=disabled,
PUBLIC_URL=http://127.0.0.1:8765 and a running local server. It mocks the map
iframe; the authoring environment did not have a working browser binary. Test the provider credentials and
Google map rendering on your own deployed test service before launch.
