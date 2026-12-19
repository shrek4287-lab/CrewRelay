# CrewRelay external release gates

## Ready for repository upload and demo
- [x] Standalone marketing website, application, APIs and database migrations
- [x] Default free demo plus optional paid persistent hosting blueprint
- [x] Blank secrets template and ignore rules
- [x] API tests, CI workflow configured (not executed on GitHub yet)
- [x] Stripe simulation: checkout, reconciliation, grace and read-only
- [x] Separate company records, owner access, account revocation, cookie
      sessions, CSRF, request size limit, opt-in photo sharing tested
- [x] Sandbox/live database separation

## Before commercial launch
- [ ] Push private repository, verify GitHub Actions, scan dependencies
- [ ] Test desktop and mobile workflows on actual HTTPS hosting
- [ ] Test Stripe sandbox Checkout, signed webhooks, portal and failed payments
- [ ] Verify persistent storage, restart/deploy continuity, off-host backup/restore
- [ ] Set monitoring and incident response for site, storage and billing errors
- [ ] Load test expected company/crew volume; SQLite is single-instance
- [ ] Independent security/privacy review and retention/deletion procedures
- [ ] Review and approve the five business pages in UPGRADE-v3.0.md and test support, cancellations, corrections and deletion procedures
- [ ] Confirm tax treatment and business information with qualified advisers
- [ ] Set fresh live database, live product/price/key and new live webhook
- [ ] Review all settings and enable public production registration

No independent audit, SLA or compliance certification has been performed.
No real Stripe calls were made during package preparation. This ZIP does not
create a GitHub repository or deploy itself. The prior ChatGPT Site is separate.
