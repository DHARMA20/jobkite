# Contributing

Thank you for helping. JobKite is for people looking for work, so a small fix that saves them time is a good change.

1. Run `start.bat --demo` (Windows) or `./start.sh --demo` to see the app with sample data.
2. Read the rules in [`AGENTS.md`](AGENTS.md). They are for people too. The two that matter most: nothing about one person or profession in
   the code, and never press Apply on a real job site to test.
3. Add a test with invented people and companies, and run `python -m pytest tests`.
4. In the pull request, say what was wrong, what you changed and how you checked it.

**Reporting a wrong decision:** open an issue with the job's text (without anyone's contact details), what you asked for, and what JobKite
decided. These reports improve the filter the most.

**Never include** API keys, resumes, e-mail addresses, cookies or anything from your `users/` folder.
