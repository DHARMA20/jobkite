# JobKite Autofill (browser extension)

Fills job application forms and auto-applies, **in your own browser** with your existing logins.

## Install (Chrome, Edge or Brave)
1. Start the app: `python main.py` (http://localhost:8000).
2. Open `edge://extensions` or `chrome://extensions`, turn on **Developer mode**.
3. **Load unpacked** -> pick this `extension` folder. (Already installed? Click the reload icon.)
4. Refresh the JobKite page.

## Auto-apply
Off until you turn it on, or press **Apply for me** on one job.
- It opens the job in a tab, fills the form from your profile and submits it. You can watch, pause or stop at any time.
- When a site needs you (sign in, CAPTCHA, a question your profile can't answer), the app shows the job under **Needs you**. Finish it in the
  tab and press **Continue**, or skip it.

## Fill only
Open an application form, click the extension -> **Fill this page** (or Alt+Shift+F). You review and submit.
