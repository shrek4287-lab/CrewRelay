# CrewRelay 2.4 • Office jobsite photos

## Install on the existing Render service

1. Verify persistent storage and a private backup of both the database and job files before a restart. Use the offline backup instructions with writes stopped. Keep the existing disk, DATA_DIR and billing settings.
2. Use the cumulative upgrade ZIP for versions 2.1 through 2.3. Extract and upload the contents beside the existing launch.py, preserving the web folder. Check for custom changes before merging. Keep your real .env and customer data out of GitHub. If using the full ZIP instead, open its inner crewrelay-github folder first.
3. Keep the current Render root directory, build with pip install -r requirements.txt and deploy the updated commit. The startup migration adds one optional office_note column. Existing uploads remain ordinary attachments. Refresh open tabs. Earlier releases should also follow the v2.2 and v2.3 guides for email, maps and technician setup.
4. Verify the workflow below with a test address and non-sensitive photos. Check phone and desktop layouts. If reverting to an earlier version after adding references, be aware that older report code can include those photos in customer PDFs. Suspend customer report generation until the privacy filter is restored.

## Dispatch

On New job, choose Add photos under Office jobsite photos. Select several JPEG or PNG files, up to 10 MB and 50 megapixels each. Add a crew note per image, for example “Old furnace in basement. Check return on left before unloading.” Remove any incorrect selections before saving. Create job saves the job first, then uploads each image. Keep the page open until uploads finish. If a file fails, open the created job and add only missing files.

To prepare an existing open job, use Jobsite photos from the office and Save jobsite photos. A job can be unassigned while the office prepares it. Completed, closed and cancelled jobs are read-only for uploads.

## Technician check

Assign a technician. Look for the office count on My jobs, open the job and tap a photo for a full-size preview. Check that a newly saved photo appears while the technician is online. Save any pending edits before reloading a changed job. Confirm a different technician cannot open the private picture.

Office references are visible to company office staff and the assigned technician. They remain in customer file history under their original job. They are excluded from the built-in customer PDF. Ordinary work uploads continue to use the previous sharing and report rules. Downloaded copies remain on the receiving device.
