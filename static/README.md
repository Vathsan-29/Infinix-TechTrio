# Fund MyFuture Frontend

Native ES-module HTML/CSS/JS single-page app (no build step). It talks to the Flask backend through `/api/...`.

## Structure
- `index.html` — app shell (cache-busted module entry point)
- `style.css` — design system, responsive layout, zero inline styles required
- `favicon.svg` — vector brand favicon
- `js/main.js` — topbar, notification dropdown, avatar menu, sidebar, hash router, delegated events
- `js/api.js` — fetch wrapper
- `js/ui.js` — accessible modals, toast, confirm dialog, password checklist, pagination, IST formatters
- `js/state.js` — shared client state
- `js/i18n.js`, `js/i18n/en.js`, `js/i18n/ta.js` — English & Tamil translations
- `js/pages/auth.js` — Login, Register, Email OTP Verification, Forgot Password
- `js/pages/student/*.js` — Home, Scholarships, What-If, Applications, Documents, Profile, Settings
- `js/pages/admin/*.js` — Dashboard, Scholarships, Verify Documents, Applications, Profile Requests, Profile Requirements, Students, Admins, Logs

## Running
Start the backend with `python app.py` and open `http://127.0.0.1:5000/app`.
