# CrewRelay 2.9 • Office dispatch

## Deploy over your existing service

1. Confirm persistent storage is mounted. Verify a backup of the database and attachments. Keep real records, .env and payment credentials out of the repository.
2. Extract the cumulative upgrade ZIP. Merge its contents into the existing application directory containing launch.py. If the Render root is still crewrelay-github-v2.1/crewrelay-github/, use that folder. Keep web/office.js and the other web files together. Review the changes against any custom work before merging. The full ZIP has an additional crewrelay-github directory.
3. Deploy the complete change together. Keep the existing build command, start command, DATA_DIR, disk and Stripe settings. No new credentials are needed for v2.9. The database adds an index for time entries. For older versions review the previous upgrade guides, particularly the single technician assignment change in v2.6 and invoice email settings in v2.8.
4. Refresh browsers after deploy. Check the support contact configured in SUPPORT_EMAIL, live account settings and company details before public launch. The information page does not replace production terms or a privacy policy.

## Office checks

- Sign in as office staff. Search Team board by customer, phone, address, technician, title or job number. Today shows unfinished jobs scheduled for the device date. Underway includes En route, On site and In progress. Select Assigned to see jobs that have not started. Open work sorts ahead of finished jobs with emergency calls first.
- Open View job. Verify customer links, appointment, assignment, clock state, checklist, signature, latest action, comment, instructions, photos and time entries against the record. Job appointments use the saved local schedule. Activity timestamps are converted from UTC to the browser time zone.
- Select Dispatch to change the assignment and schedule or open map directions. Work contains checklist, status and equipment. Photos includes private office references and progress uploads. Updates contains comments, timeline, readings, time records and parts. Signature contains the customer acknowledgment. If staff clock time under Work it records their own account.
- Use separate office and technician sessions. Save a technician update and check the office overview. If an office form has unsaved edits, review the update warning before reloading. Back to Team board restores the search and filter. Completed and closed jobs offer a PDF and invoice shortcut.
- Sign out and inspect the public checklist picker. It reads predefined checklist names, sections and tasks only. No customer, technician or dispatch records are used for the homepage. No demo data is removed from existing databases by this upgrade.
