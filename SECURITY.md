# Security

JobKite runs on your own computer and holds your resume, your keys (encrypted) and your job sites' answers, so security reports matter.

**Found a hole?** Please don't open a public issue. Use **Security → Report a vulnerability** on GitHub, and say how to reproduce it. Leave out real keys and
personal data.

What JobKite promises, and what counts as a bug if it isn't so:

- The app listens only on this computer (`127.0.0.1` and `::1`), unless you deploy it yourself.
- Keys are stored encrypted in `users/<id>/`, are never shown again, never printed and never sent anywhere but to their own service.
- Other web sites can't use its API: only the app's own pages and the JobKite extension can.
- It never asks for a job site's password, never solves a CAPTCHA, and never applies on its own unless you switched that on.
