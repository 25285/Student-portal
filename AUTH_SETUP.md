# Authentication configuration

Install with `python -m pip install -r requirements.txt`. For HTTPS hosting start
with `gunicorn --bind 0.0.0.0:$PORT app:app`. For local development run
`python app.py` and set `COOKIE_SECURE=0` only for localhost HTTP.

- Set `SESSION_SECRET_KEY` to a fresh random secret of at least 32 characters.
- Keep cookies secure on HTTPS. Keep `AUTH_DB_PATH` on
  writable persistent storage shared by the app's worker processes on one host.
  Multiple instances with independent SQLite files cannot share OTPs or sessions.
- Default OTP provider is SMTP. Set `OTP_MAIL_PROVIDER` to
  `emailjs` or `smtp`. EmailJS requires `EMAILJS_SERVICE_ID`, `EMAILJS_TEMPLATE_ID`,
  `EMAILJS_USER_ID` and `EMAILJS_PRIVATE_KEY`. Its template receives `to_email`,
  `to_name` and `otp`. SMTP requires `SMTP_HOST`, `SMTP_SENDER_EMAIL` and
  `SMTP_PASSWORD`. Optional settings are `SMTP_USERNAME` and `SMTP_PORT` (587).
  Rotate previously committed live credentials in the provider before using this branch.
- Validate the client IP seen through your trusted hosting proxy before rollout.
  Rate limiting uses the actual peer address and ignores forwarded headers.
- Set `STUDENTS_CSV_PATH` to an authorized roster stored outside the checkout.
  Expected columns are `email,roll,name,year,branch`. The tracked CSV has headers
  only. Never commit the roster or upload it as a public asset.

