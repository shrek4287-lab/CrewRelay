# CrewRelay 3.0 | Business pages

## Install on Render through GitHub

1. Back up your database and attachments. Confirm that Render stores them on persistent storage before deploying. Record your current Git commit.
2. Extract crewrelay-v3.0-upgrade.zip. Compare with your local changes and merge the extracted contents directly into the folder containing launch.py and requirements.txt. The existing Render root is crewrelay-github-v2.1/crewrelay-github. Keep the web folder structure. Never upload .env or customer data. The upgrade includes all intervening changes from GitHub editions 2.1 through 2.9. Read any intervening upgrade notes if you skipped versions.
3. Alternatively use the complete repository from crewrelay-github-v3.0.zip. Use only one ZIP. GitHub Actions workflows belong at repository root if you want GitHub to run the tests.
4. Check the public details below before merging to main. Let Render deploy the new commit or select Manual Deploy → Deploy latest commit. Leave existing secrets, build and start commands in place. The business pages require no database changes.
5. In a private browser window open the home page, registration and each footer link. Check /terms.html, /privacy.html, /cancellation.html, /retention.html and /support.html. Test at phone width. Check the recipient on each email link. Sign in as an owner and check Billing before checkout.

## Public details and review

- Pages dated December 19, 2026 use CrewRelay and shrek4287@gmail.com. Confirm your operator identity and have the policies reviewed before publishing. BUSINESS_NAME and SUPPORT_EMAIL override the public values when JavaScript loads. To change the no-script defaults too, update the static text and mail links in web, launch.py, tests and .env.example. Review any old Render overrides.
- Mail links open the visitor's email app. Monitor the inbox, test receipt and protect it with multifactor authentication. Transactional email for password resets and invoices needs separate setup.
- Check the live Stripe price matches CAD 50 per company monthly. Verify the trial and early checkout wording, portal cancellation timing and webhook delivery in a test environment. The signup notice does not record a separate versioned acceptance event.
- Check each billing dispute against Stripe receipts and cancellation records. Correct confirmed overcharges manually and document the outcome. No refund for unused time except where required by law. These pages do not automate refunds.
- Appoint a privacy contact. Verify hosting, storage, email, maps, payment providers and actual retention practices against the pages. Document retention periods for records, logs and backups. Verify identity and authority before disclosing or removing data. Check legal holds, scope the request to the right company, handle copies and provider records, prevent restoration of deleted records from backups and confirm the outcome. Deletion requests require manual handling. Cancellation alone does not erase data.
- Complete RELEASE_CHECKLIST.md separately. Test restores, sign-in, real device workflows, email delivery and Stripe account readiness before accepting customers.
