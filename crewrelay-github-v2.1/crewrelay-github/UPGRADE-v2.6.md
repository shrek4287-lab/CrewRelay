# CrewRelay 2.6 • One technician per job

The office assigns one technician or leaves a job unassigned. The former lead remains the assigned technician. Legacy secondary assignment rows are ignored and retained in existing databases. They no longer grant access, appear in exports or print on work orders. Jobs with only a secondary assignment now need an office assignment. The shared team board, shared progress photos, activity history and time records remain. Rolling back to an older version could restore old permissions.

## Upgrade

1. Check outstanding time entries and have technicians clock out when finished. Confirm persistent storage and a private backup of the database and photos before redeploying. Preserve the existing disk, DATA_DIR, Stripe values and Render root directory.
2. Extract the cumulative upgrade and merge its contents into the existing folder alongside launch.py. Review custom edits and keep actual credentials and records out of GitHub. Deploy the entire change together and refresh all open tabs. The existing pip install -r requirements.txt and launch:app commands still apply. If upgrading from before 2.5, review the earlier setup guides for storage, email, maps and photos.
3. Check active jobs after deployment. A person with a time entry still running on a previously assigned job can clock out from My jobs without access to the private job details. This records the current time. No historical time is changed automatically.

## Test on a phone

Use fictional records. Assign a job and add office photos. On /app.html?tech=1 open My jobs. Review Brief and directions, then select En route while parked. Select Arrived at the site. Clock in & start work starts both in one transaction. An existing shift must be ended before a new clock starts. Time remains manual. A job already in progress can be resumed without creating an extra shift.

The action bar on narrow screens follows the current step. Under Work, save checklist changes and notes before submitting another form. Photos offers a camera shortcut when supported and a regular file picker. Preview and upload before taking another picture. Use JPEG or PNG, 10 MB maximum per photo. Updates contains comments and job history. In Finish collect a signature, clock out, then complete. Check the office board, PDF and customer files. Verify a second technician sees shared progress only and cannot edit this job or retrieve its private photographs.

The standalone practice file simulates the workflow locally with sample data. It does not test live synchronization, network uploads, real device camera compatibility, maps, phone calls or PDFs. The deployed application needs connectivity to save changes.
