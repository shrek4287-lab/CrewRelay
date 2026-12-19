# CrewRelay 3.7 | Book jobs from Schedule

## Install

Back up your database and attachments. For version 3.6, merge the extracted upgrade ZIP into the folder containing launch.py. Preserve the web subfolder and replace web/app.js and web/style.css together. For earlier versions use the complete repository and review intervening upgrade notes. Keep private data and environment settings out of GitHub. Deploy and refresh the browser. This calendar update needs no new database fields or environment variables.

## Office workflow

1. Open Schedule and move to the month you want.
2. Select + New job, the day number or empty space in the day. Selecting a booking opens that job.
3. Check the date and change the suggested 8 am local time. Enter a finish for longer visits. A blank finish reserves one hour. The form shows the active bookings loaded for the selected date. The server rechecks conflicts on save.
4. Choose an existing customer or expand Add a customer. Saving a customer immediately adds them to the directory and selects them. Cancelling the booking retains that customer.
5. Choose a technician or leave unassigned. Enter the title, job type, checklist, instructions, optional photos and other details.
6. Create job to return to the scheduled month with the booking highlighted. If a photo upload fails the saved job opens for retry. A conflict keeps the form open. Cancel and return to calendar goes back to the original month.

## Quick checks

Try a future month, cancel once, then create a test appointment. Check that a second overlapping appointment for that technician is rejected. Select the saved appointment to open it. Drag an active appointment to another day on desktop and confirm the time is preserved. Sign in as a technician and confirm the schedule shows no booking controls.
