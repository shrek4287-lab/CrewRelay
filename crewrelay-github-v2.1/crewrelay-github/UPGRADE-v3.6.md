# CrewRelay 3.6 | Customer history and payments

## Install
Sync work on all devices, take a backup of the database and attachments and verify that Render storage is persistent. From v3.5, extract the upgrade into the folder containing launch.py. Preserve the web subfolder. For older installations use the full source and read intervening upgrade notes. Do not commit .env or live data. Deploy the server and web files together. Startup adds history_visible to attachments with access turned off by default. Refresh all browser tabs. No new secrets are required. Email still requires a configured provider.

## Customer history
Technicians tap a customer name in My jobs. Call, email, get directions, open pictures or download accessible files by visit. The archive requires connectivity. My jobs returns to the previous filter. Office users open Customers and the customer files for the relevant job.

An active assignment grants access to this customer's completed job summaries and equipment details. Private notes, PDFs and photos from other technicians remain restricted. For a completed or closed job, office staff can select Allow in technician history on an individual photo. Check the photo, filename and caption for sensitive information first. This permits viewing and downloading by current and future technicians during active assignments for that customer. Remove permission from the same card. Revocation does not recall downloaded copies. Own-job and team-shared access remain separate.

## Invoices and Interac e-Transfer
Open any existing job in the office and select Create invoice, or select Invoices and find a job. One invoice per job. Timing is independent of job approval. Correcting or cancelling a job does not change its invoice. Verify the amounts before issuing since issued invoices lock.

After agreement with the customer, select the e-Transfer checkbox and enter the business's verified receiving email. The checkbox records an office statement of agreement. It does not obtain an electronic signature. Verify the payee and address, charges and tax before sending. Never enter bank credentials, security questions or answers.

Save a draft. Email it with the existing provider or select Issue without email and download the final PDF for manual delivery. A draft PDF is labelled Draft. Both final PDF and email include the destination, invoice number and CAD amount.

The customer initiates payment through their bank. Verify the full deposit directly in the receiving account. On the invoice enter the amount, optional reference and confirmation. Record e-Transfer received once. Download the paid PDF if needed. The reference stays off the customer PDF. Partial payments, refunds, automatic bank reconciliation and payment requests through bank APIs are outside this update. Stripe remains for CrewRelay subscriptions.

## Pilot checks
Use fictional jobs, photos and test amounts first. Check a previous technician's photo before permission, after permission and after removal. Verify another company has no access. Confirm a technician cannot issue an invoice, that a partial amount fails and that payment leaves job status unchanged.
