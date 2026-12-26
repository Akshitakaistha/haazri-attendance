# Haazri: multi-tenant photo attendance

> Tap your photo, tap the green tick, done.

## The problem
Paper registers and text-heavy apps are hard for workers who may not read or write.

## The solution
A shared phone with photo tiles, colours, icons and Hindi voice prompts.
Supervisors get a monthly attendance sheet and CSV export.

Attendance for teams where not everyone reads or writes.

## Screenshots
*Captured from the app running locally with demo data.*

| Login | Photo kiosk | Supervisor |
|---|---|---|
| ![Login](screenshots/login.png) | ![Kiosk](screenshots/kiosk.png) | ![Dashboard](screenshots/dashboard.png) |

### Confirm before marking
<img src="screenshots/confirm.png" width="300" alt="Confirmation pop-up with tick and cross">

### Monthly sheet
![Monthly sheet](screenshots/month.png)

## Install on a phone
On HTTPS, open `/kiosk` or `/` and use **Install app** or the browser's **Add to Home screen**. Kiosk and Supervisor have separate icons.

## Hindi voice help
- **🔊 मदद** reads the instructions aloud.
- **🎤 नाम बोलिए**: the worker says their name, then confirms with ✔️. Save names in Hindi (for example, आशा) for matching.
- Voice recognition depends on the browser, needs HTTPS or localhost, and may send audio to the browser's speech service. Tell workers and get consent. Tapping a photo always works.

## Privacy
Use demo data when testing. Collect names and photos only with permission.

## Features
- Picture-first kiosk: tap your photo, then the green tick; Hindi voice prompts and say-your-name search (type worker names in Hindi; needs browser speech support)
- Separate data for each company; owner and supervisor roles; invite codes
- Photo kiosk with large IN/OUT buttons, usable on a phone
- Monthly muster sheet with days present and hours
- CSV export, password hashing, CSRF protection, login limit
- Automated tests

## Run
    pip install -r requirements.txt
    python app.py
Open http://127.0.0.1:5000. Test with `python -m pytest`.

## Deploy
Set `SECRET_KEY` and `HTTPS=1`, run `gunicorn app:app`, and keep `DB_PATH` on persistent storage.

## Roadmap
Offline mode, per-worker verification, attendance corrections, leave requests, overnight shifts, PostgreSQL.

## License
MIT
