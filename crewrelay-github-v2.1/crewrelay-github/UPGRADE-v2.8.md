# CrewRelay 2.8 • Customer invoices by email

## Install

Verify persistent storage and back up both the database and attachments first. Extract the cumulative upgrade and merge the contents into the existing GitHub directory containing launch.py. Review any custom changes and include invoices.py, email_delivery.py and web/invoices.js. Keep private credentials out of GitHub. Keep Render's existing root, DATA_DIR, persistent disk, Stripe settings, build and start commands. Startup creates an invoices table in the same SQLite database. Refresh the browser after deploying the merged commit. Read earlier upgrade guides if upgrading from before v2.7.

## Email and testing

Invoices use the existing password reset email configuration. For Resend set EMAIL_PROVIDER=resend, RESEND_API_KEY and EMAIL_FROM with a verified sender in Render. For SMTP set EMAIL_PROVIDER=smtp, SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD and SMTP_FROM. Keep keys in Render. The email delivery check on the invoice page checks for configuration only. Actual acceptance and delivery depend on provider settings and recipient restrictions.

Use a separate test company with fictional details and your own inbox. Sending is real even when Stripe is in test mode. Confirm that the PDF arrives, the customer details and amounts are correct and internal job notes are absent. Check sender identity and any applicable business and tax requirements before sending actual invoices.

## Office workflow

1. Complete the job. Invoices lists completed and closed jobs. Use Customer invoice on the job or Invoices beside the customer.
2. Enter business address, contact information, applicable registration details, dates, itemized charges, tax label and percentage, payment instructions and customer-facing notes. The suggested due date is 30 days later. Confirm terms before sending. The customer address and name are copied from the customer record. Job hours, materials and prices are not automatically billed.
3. Save the draft. The office can edit it and review a PDF. One invoice number is reserved per job, sequential within the company. Each line rounds to cents and a single tax rate applies to the subtotal. Currency is CAD. Enter 0 explicitly if there is no tax.
4. Confirm the email address and select Email invoice. The emailed PDF omits the draft label. The office may resend the locked invoice to a corrected address. Sent means the provider accepted submission. Check provider logs for bounces. Verify uncertain submissions before retrying. After an interrupted server process, wait three minutes before clearing an attempt, and only do so if provider logs confirm it was not sent.
5. After receiving the full amount externally, select Mark paid in full. This records a timestamp and does not charge a card. The PDF then shows paid status. Check the payment before confirming.

Only office users can access invoice features. The office export includes invoices. Sent amounts are locked. There are no quotes, partial payments, payment links, automatic reminders, credit notes or automated corrections. Do not use the invoice feature to collect payment credentials. The CrewRelay subscription is separate.
