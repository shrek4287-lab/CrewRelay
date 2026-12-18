# CrewRelay v2.3 technician workflow

## Upgrade the existing Render service

1. Confirm that DATA_DIR is on a mounted persistent disk. Verify a private backup of the database and all attachments before redeploying. Stop writes and follow the offline backup instructions if using backup.py. If the service uses temporary storage, preserve the data before any restart.
2. Extract crewrelay-v2.3-upgrade.zip on Windows. Open the folder that contains app.py. Upload its contents, including web, to the existing GitHub application directory alongside launch.py. The previously deployed path was crewrelay-github-v2.1/crewrelay-github/. Keep web/field.js and web/customer.js directly under web. Leave all private data, .env and credentials out of GitHub.
3. Review the changes together on a branch before merging into the deployed branch. This cumulative update includes v2.2. If upgrading from v2.1, follow UPGRADE-v2.2.md for recovery email configuration, migration and testing. Preserve your existing Stripe settings, disk, DATA_DIR and Render root directory. Check PUBLIC_URL matches the HTTPS origin users visit.
4. Keep the existing pip install -r requirements.txt build command and Uvicorn launch:app start command. The build installs websockets for live updates. Deploy the merged commit and check Render logs. Reload open browser tabs. If needed, revert the commit and deploy the previous release. Preserve the disk and backup. A code rollback does not reverse database migrations.
5. Each connected screen uses a long-lived connection. Allow headroom for ordinary requests under the existing Uvicorn concurrency limit. Test your expected simultaneous users and check for HTTP 503 responses before expanding.

## Set up a crew

The owner opens Team, enters a name, individual email and unique initial password (12+ characters), chooses Technician and clicks Add employee. Send the initial password privately. Existing technicians use their current credentials. Each technician should change the password under Account.

Office staff assign a lead on New job and add helpers in the job. The office controls assignments. Share /app.html?tech=1 on the same site. Technicians can bookmark this link. My jobs shows lead and helper assignments. Open includes unfinished work. Today uses the device date. History includes completed, closed and cancelled work. Team board still shows crew progress and available photos.

## Check before inviting customers

- Use an office browser window and a separate private technician window or phone. Use a test customer without personal data. Assign a job and check that it appears in My jobs without reloading.
- Open the job. Verify directions and use En route, Arrived and Start work. Clock in separately. Check each saved change on the office board or job. Save notes, checklist items and pictures. Collect any required signature, clock out and complete the job. Verify History and the customer photo archive.
- Try changing the job from the office while the technician types a note. A warning should preserve the draft. Copy the draft before reloading. Reassign the technician away from the job and verify editing is blocked. Losing permission can clear edits.
- Check Live updates while online. The server checks for company changes every second. If the socket is unavailable, active screens check every five seconds. Return to the app after switching networks and verify the latest saved status. This release has no offline upload queue or background push notifications.
- Run python -m unittest -v test_app test_ops test_billing test_security test_v22 test_v23 and node test_field.cjs with the project dependencies installed. Use a separate test environment for payment tests.
