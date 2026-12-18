# CrewRelay 2.5 • Technician workflow

## Rollout

Start from the existing GitHub application folder containing launch.py. Confirm persistent storage and a complete, private backup before redeploying. Extract the cumulative upgrade ZIP and merge its contents into this directory, preserving web/. Review any local changes. Do not commit your .env or data. Keep the existing Render disk, root directory, billing configuration and build and start commands. Deploy the merged commit, then refresh open browser tabs.

For v2.4 users the workflow update changes the web interface only. Earlier installations should follow the included v2.2, v2.3 and v2.4 upgrade notes for email, maps, live updates, private office photos and database changes.

## Five-minute field test

1. Sign in as the owner in one window. Assign an installation to a technician, add a helper and upload a private office photo with a note. In another browser session sign in through /app.html?tech=1.
2. Open My jobs. Check work already underway first, then today's scheduled calls. Look for overdue, held, upcoming or unscheduled work in Open. Today uses the device date. Use Team board to view company progress.
3. Open Brief. Review the office pictures, scope, required materials and access instructions. Confirm the address before opening directions. Mark En route while parked. On arrival mark Arrived. Each crew member clocks in individually. Mark Start work once for the job.
4. Open Work. Save checklist changes and notes before submitting a separate form. Expand equipment, materials or commissioning as needed. Use the status menu for On hold and Save work. Resume when ready. Save a partial checklist, then confirm the office sees it.
5. Use Photos for progress and completion uploads. Share to the broader team only with permission. Use Crew for comments and job history. Switch tabs with a draft to check the text remains. The orange underline marks a tab with edits. Save before leaving. Changes require connectivity.
6. Under Finish check outstanding items, obtain and save customer acknowledgment, then have each crew member clock out. Confirm completion is unavailable while another clock is active. Once the status is In progress, the saved checklist is complete, a signature is saved and no clock remains active, select Complete job and confirm. Verify History, customer files, the PDF and office closure.

A recorded shift, photo and readings are not mandatory completion gates in this release. Use the company's normal safety and documentation procedures. Office reference photos remain excluded from the customer PDF. Test with fictional records on actual field devices before rollout.
