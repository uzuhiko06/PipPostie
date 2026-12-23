PipPostie | Independent edition
===============================

WINDOWS
1. Extract the entire ZIP to a normal folder. Do not run from the ZIP viewer.
2. Open Start-PipPostie.cmd. Review any install prompts. The launcher checks
   Python, installs missing packages with Windows Package Manager when
   available, starts Ollama if needed and pulls qwen2.5:1.5b. Use an internet
   connection for setup. Allow about 7 GB of free space.
3. Keep the command window open. Visit http://127.0.0.1:17844 if your browser
   does not open. Use Create an account. Save your username and unique
   password. There is no email reset. Accounts are local to this installation.
4. Open Settings and press Check model connection. Generate a sample reply.
   Qwen + template means a local AI apology passed the checks. Template means
   deterministic drafting. PipPostie never sends a reply.
5. To return, launch the same file. Close the app with Ctrl+C in the server
   window. To run without installation or downloads, use python server.py.

If Windows Package Manager is missing, install Python 3.12 from
https://www.python.org/downloads/windows/ and Ollama from
https://ollama.com/download/windows and relaunch. On macOS/Linux with
Python 3.10+ and Ollama installed, run python3 setup_local.py.

PRIVACY
The app uses the machine's own Ollama on loopback. Only predefined labels
and yes/no flags enter the model request. Full complaints and reviewed
replies stay in the browser. Clear local records and the clipboard on a
shared computer. Account credentials use salted scrypt verifiers. SQLite
stores preferences and plan status in the current user's .pippostie folder.
Protect the OS account. Sign out between operators. Close other open tabs
before switching users. The hosted demo and standalone accounts are separate.

PRO
Start the no-card 14-day trial under Explore Pro. This unlocks per-topic
wording rules, batch templates, response targets and a CSV quality report.
There is no checkout or recurring billing. For an independently verified
subscription an operator with server access can extend an existing account
by 30 days using python server.py grant-pro USERNAME 30. Local operators
control this installation. This is not a central license enforcement system.

MOBILE AND WEB
For a phone, the hosted version is the simplest option. A phone's localhost
does not point to your laptop. A standalone installation is loopback-only
by default. For multi-device use deploy behind a trusted HTTPS reverse proxy
on the same host, preserve the original Host header, and set PIPPOSTIE_ORIGIN
to the exact HTTPS origin before starting python server.py --no-browser.
The backend stays on 127.0.0.1:17844. Keep model port 11434 private. Restrict
access to trusted users. The app supports Add to Home Screen on compatible
browsers. Access to the server is required. Accounts and settings follow the
same installation. Queue and history remain browser-specific. The server is
intended for a small private pilot, not a public high-traffic service.
