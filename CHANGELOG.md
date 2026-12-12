# Changelog

All notable changes to this project are listed here, newest first.
Format based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versions follow [SemVer](https://semver.org/).

## [Unreleased]

## [0.33.0] - 2026-12-12

### Added
- Activities can count for more than one area (Settings > Activities, "Also counts for"). The activity keeps one main area, where it is listed, and its weight is split equally between all the areas it counts for: a weight 3 activity on two areas gives 1.5 points to each. Done or not, it counts the same in every area. Each report keeps the areas the activity had that day, so changing them later does not rewrite history. The export lists the other areas in an `also_areas` column, and the API accepts `areas` (a list, main area first) next to `area`.

## [0.32.2] - 2026-12-12

### Fixed
- Notifications: pushes are now sent with high urgency. With the normal level, iPhones could hold a notification back until the app was opened again.

### Added
- "Send a test in 10 seconds" next to the test button (evening reminder and daily quote): close the app after pressing it to check that notifications arrive while the app is closed.

## [0.32.1] - 2026-12-12

### Added
- Notifications: the "Send a test notification" button now tells you when the push service refuses the message (with its error code) instead of always saying it was sent, and the same button is available under Settings > Plugins > Daily quote to test the quote notification. A refusal is also written to the app log.
- Daily quote: switching the notification on now sends one straight away, so you can see it works or why it does not. A device shows the switch on only if it is itself registered for notifications.

## [0.32.0] - 2026-12-11

### Added
- Offline: once opened online, the app opens without a connection. Pages show the last data they had, and the questionnaire (ticks, reflection and the mood block) can be filled in offline: the changes are kept on the device and sent in order when the connection is back, with a banner that says so. Today's report is opened in the background while you are online so it is ready. The copy of your data stays in the browser, is never stored for sensitive pages (login status, backups, export, tokens, photo) and is erased on sign out. The service worker now also precaches the app files and fonts on install. Plugins can opt in with `pluginRequest(..., { queue: true })`.
- Daily quote: an optional morning notification with the quote of the day (Settings > Plugins > Daily quote). It follows the same rules as the evening reminder (once a day, up to three hours late, never tied to your score). The quote is picked on the device, so the language follows the app. The push message now carries a small encrypted payload (RFC 8291), only for this notification: devices keep sending their keys, and one that subscribed earlier registers its keys the next time the app is opened.

### Changed
- The evening reminder switch in Settings reflects the device and the reminder together, so a device that only receives the quote shows the reminder as off.

## [0.31.7] - 2026-11-04

### Fixed
- Journal: pressing Esc no longer throws away an entry you were writing. Esc does not close the dialog while there is unsaved text, and what you type is also kept as a draft on this device, so it comes back if the dialog is closed anyway. Cancel still discards it.

## [0.31.6] - 2026-11-04

### Changed
- Home: the top of the page is now a row that can hold two cards side by side (stacked on a phone). The sleep battery moved there, next to the daily quote, instead of sitting at the bottom.
- Sleep: the battery card on Home has the "Lights off now" and "I'm up now" buttons, so you can log your evening and your morning without opening the Sleep page. The percentage is smaller, with "estimate" in the title, so it reads as information and not as a score.

## [0.31.5] - 2026-11-03

### Changed
- Review: the bars of the six areas now grow smoothly from empty, one after another, when you open the review, change week or month, or tap a day. With "reduce motion" turned on in your device they simply appear.

## [0.31.4] - 2026-11-03

### Fixed
- Umbrel: the five icon images (`apple-touch-icon.png`, `icon-192.png`, `icon-512.png`, `icon-maskable-512.png` and `favicon.svg`) are now served without the Umbrel login. An iPhone asks for the icon without being signed in, so before this it received the login page and added a plain placeholder to the Home Screen. Nothing else is opened: every other path still needs the Umbrel login.

## [0.31.3] - 2026-11-03

### Changed
- The interface files (scripts and styles) are now sent compressed when the browser accepts it, about three times smaller. This helps most on a slow connection, such as a phone on 5G, each time a new version is downloaded. The API, fonts and images are left as they are.

## [0.31.2] - 2026-11-03

### Changed
- Home: the card that invites you to read last month's recap can be hidden with a cross, and it goes away by itself once you have opened that recap. It still only shows in the first week of a month (two weeks in January for the year).
- Sleep: the battery no longer shows a number when your last logged wake-up is more than 24 hours old. A night you forgot to log made it look as if you had been awake for a day and a half. It now asks you to log last night, and says "Last night logged" with its date when the newest night is not today's.

## [0.31.1] - 2026-11-03

### Fixed
- Sleep: the battery now charges while you sleep. When you have logged "Lights off" but not the wake-up yet, it shows "Asleep since ..." and goes up, instead of ignoring the night and keeping on falling.
- Sleep: the Log a night window proposes tomorrow when you open it in the evening, and shows the whole night in words ("From Mon 2 November at 23:30 to Tue 3 November at 07:00"), so a night saved under the wrong day is easy to spot. The battery reads a night saved a day too early as a very long time awake.

## [0.31.0] - 2026-11-01

### Added
- Sleep plugin (off until you turn it on in Settings > Plugins): log when you turned the lights off and when you got up, by hand at any time (the app does not need to be on when you wake) or with a tap on "Lights off now" and "I'm up now". A night belongs to the day you woke up. Routes under `/api/v1/plugins/sleep`.
- Sleep: a battery on Home and on the Sleep page. It is an estimate from a simplified two-process model of sleep pressure (it rises while you are awake and falls while you sleep), shown with the word "estimate", never as a measurement. Next to it: last night against a target you choose (7 hours to start), the average of the last 7 nights and the range of your bedtimes. No points, no colours, no streaks, no reminders.
- Sleep: the report of a day shows the night before it.

## [0.30.0] - 2026-10-30

### Added
- People plugin (off until you turn it on in Settings > Plugins): a private list of people with their name and birthday, sorted by the next birthday, with "turns N" when you know the year. It never creates points and never sends a notification. Routes under `/api/v1/plugins/people`.

### Changed
- Review: the view buttons and the arrows now sit below the title and no longer move when the title gets longer or shorter; the "This week / month / year" button keeps its width.
- Review: the report of a day is a folded card placed under the six areas. It opens when you tap a day (and scrolls into view), and the app remembers whether you left it open. In the month view it no longer leaves an empty space next to the calendar.

## [0.29.0] - 2026-10-30

### Added
- New activity: a "Need ideas?" link under the name opens a few suggestions for the chosen area (about five per area: for example "Write to someone I care about", "Call a friend or a family member" twice a week, "See someone in person" once a week). Tapping one fills the name, the weight and the weekly goal; you can change everything before saving. Suggestions are in English and Italian.

## [0.28.0] - 2026-10-29

### Changed
- The weekly review, the monthly and yearly recap and the past reports are now one page, **Review**. Switch between Week, Month and Year, and move with the arrows or the "This week / month / year" button. In a week or a month, tap a day to read that evening's report (with your journal and other plugin sections) right under it; in a year, tap a month to open it. The free note for the week stays in the week view.
- The "Past reports" entry in More and the separate "Recap" dock item are gone. The old addresses `/archive` and `/recap` still open the review, on the right day or period.
- Past reports reach back to your first day, one week at a time.

## [0.27.0] - 2026-10-29

### Changed
- Past reports show one week at a time instead of a long list of 60 days: a week range, previous and next buttons, and "This week". It now reaches back to your first day, and the link from a journal entry opens the right week.
- Recap, year view: the month bars are centered.

## [0.26.0] - 2026-10-29

### Changed
- Settings now has five entries instead of nine: Activities, Account, Appearance, Plugins and Help. Inside a few of them, a small row of sections tells you where you are: Account holds Login, Mascot and Backups; Appearance holds Theme and language, and the Dock; Help holds the Guide and the Community page.
- The old addresses (`/settings/mascot`, `/settings/backups`, `/settings/dock`, `/settings/guide`, `/settings/community`) still work and lead to the new place. The guide and the docs name the new paths.

## [0.25.0] - 2026-10-29

### Added
- Journal and report are linked by the date, with nothing to set up. A past report (More > Past reports) now shows the journal entries written that day, one or more, with their mood. In the journal, each entry has a "Report of this day" link when that day has a report, and the edit window has it too.
- Past reports can be opened on a given day with `/archive?day=YYYY-MM-DD`, including days older than the 60 shown in the list.

## [0.24.2] - 2026-10-28

### Changed
- Recap: the cards now sit in two columns on a wide screen (the days next to the six areas), so the page no longer leaves half of it empty. The big count of days moved above the calendar.

## [0.24.1] - 2026-10-28

### Changed
- Weekly review: the habits, the lines you wrote and the note for the week are folded by default and open with a tap. The app remembers on this device which ones you opened.
- Recap: the month calendar now sits next to a large count of the days you showed up, instead of leaving the right half empty.

### Fixed
- Italian: "1 giorno su N" instead of "1 giorni su N" in the weekly review and the recap.

## [0.24.0] - 2026-10-28

### Added
- Monthly and yearly recap (More > Recap, or in the dock if you add it): the days you showed up (a calendar for a month, month-by-month bars for a year), the six areas compared with the period before, the habits kept most often, your fullest week and the lines you wrote. It only describes: a blank day is empty, not zero, and there are no grades. In the first week of a month (and the first two weeks of January) Home shows a card that opens the recap of the period that just ended; it never sends a notification. New route `GET /api/v1/recaps/{period}` with `YYYY-MM` or `YYYY`.

## [0.23.0] - 2026-10-27

### Changed
- Home trends and the star now draw themselves point by point: the line grows from one point to the next with the hatched area following it, and each dot pops in as the line reaches it (the star closes its outline corner by corner). The old sweep from the left is gone. With reduced motion the charts appear at once.

### Removed
- Mood: the free-text note field under the mood scale in the evening report. Notes already saved stay and are still shown; changing the mood keeps them.

## [0.22.0] - 2026-10-27

### Added
- Health plugin: one step count per day, sent from your phone and shown as a mirror (More > Health). It never enters your scores and never ticks an activity. A day keeps the highest count received. It accepts `{"steps": N}`, a list of days, or the export format of the Health Auto Export app. See `docs/health.md`.
- Tokens for devices: `GET/POST /api/v1/tokens` and `DELETE /api/v1/tokens/{id}`. A token belongs to one plugin, can only write, is shown once (only its hash is stored) and can be revoked. Devices post to `POST /api/v1/ingest/{plugin}` with `Authorization: Bearer <token>` or `X-Api-Key`; the body is limited to 1 MB.
- Plugins: the `ingest` permission and the `api.ingest` handler, for plugins that receive data from outside. See `docs/plugins.md`.

## [0.21.0] - 2026-10-27

### Added
- Journal: an "On this day" card above the entries, showing what you wrote on the same day in earlier years (up to ten, newest first, with "a year ago" or "N years ago"). It appears only when there is something to show, never sends a notification, and hides while you search. New route `GET /api/v1/plugins/journal/memories`.

## [0.20.0] - 2026-10-27

### Added
- Journal: a "Board" view next to the list, where entries are paper sheets pinned loosely on a board (slightly tilted, ruled, each with a coloured pin). The choice is remembered on the device.
- Journal: an optional mood (1 to 5) on every entry. It counts in the mood tracker together with the mood of the day, with half its weight: a day with a mood of 4 and a journal mood of 1 shows 3, several journal moods of one day count as one average, and a day with only journal moods shows that average. The mood trend page says so. Nothing changes in the scores.

### Changed
- The journal and the mood tracker now listen to events (the `listen_events` permission) so the mood tracker can learn the moods of journal entries without reading the journal's tables. The journal announces them with `journal.mood_set` and `journal.mood_snapshot`; turning either plugin on re-sends the full list, so they never drift apart. Mood summary entries now carry a decimal `value` and `journal_entries`.

## [0.19.0] - 2026-10-27

### Added
- Star: an "All time" view next to the last 7 and 30 days, covering every day since the first completed report (there is no earlier period to compare it with). `GET /api/v1/today` now carries `first_day`, and the statistics endpoints accept ranges of up to ten years. Closes #11.

### Changed
- The evening reminder card now says why notifications are unavailable: page opened over plain http, iPhone app not added to the Home Screen, or browser without push. The Tailscale Serve steps are in the running guide. Refs #12.

## [0.18.0] - 2026-10-23

### Added
- Evening reminder: Settings > Activities has an optional notification, one a day at a time you choose, sent only when the day's report is not finished. It is a web push with fixed text (never scores), so it works on an iPhone with the app added to the Home Screen (iOS 16.4+) over https. Each device is switched on separately, with a button to send a test. Settings `reminder_enabled` and `reminder_time`; `GET /api/v1/push`, `POST /api/v1/push/subscriptions`, `POST /api/v1/push/subscriptions/remove` and `POST /api/v1/push/test`. Adds the `cryptography` dependency to sign the push requests. Closes #10.

## [0.17.0] - 2026-10-22

### Added
- Weekly goals: an activity can aim for a number of times per week (1 to 7) instead of every selected day. Skipping early in the week is free: the habit counts against a day only once the goal can no longer be reached, and a day where you did it always counts. The questionnaire shows the progress ("2 of 3 this week"); the scores of later days of the week follow edits to earlier days. Activities carry `times_per_week` (0 clears it) and a report's completions carry `weekly`.
- Weekly review: a page (in More, or in the dock if you add it) with the days of a week, the six areas compared with the week before, how many days each habit was kept, the lines you wrote, and a free note per week. `GET /api/v1/reviews/{monday}` and `PUT /api/v1/reviews/{monday}/note`.
- Export: Settings > Backups downloads a zip with activities, reports, completions, scores and weekly notes as CSV, one `data.json`, the data of every plugin, and the journal as Markdown (`GET /api/v1/export`). No password, setup code or session is included, and text that looks like a spreadsheet formula is defused.
- Installable app: a web manifest, icons and a small service worker (it caches only the app files, never your data), so the app can be added to the home screen of a phone. A new section of the guide explains how.

## [0.16.1] - 2026-10-22

### Changed
- The locked questionnaire screen no longer offers a button to change the report time, and its text just says when the report opens. The time can still be changed in Settings > Activities. Closes #9.

## [0.16.0] - 2026-10-22

### Added
- Settings > Dock: choose which pages sit in the dock and in what order, up to seven items in all. The questionnaire and the More button always stay, the rest (Home, Star and the pages of plugins) can be added, removed and moved. What is left out of the dock shows in More. The choice is kept on the server (setting `dock`, validated by the API: at most seven different items, with `questionnaire` in it and `more` last), and a button restores the default dock. Closes #8.
- An archived activity can be deleted (`DELETE /api/v1/activities/{id}`). It leaves every list in the settings for good, while past reports and statistics keep it as it was. An activity that never appeared in a report is erased from the database; one that did is only hidden (`deleted_at`), and the database still refuses to erase it. An activity that is not archived cannot be deleted (`activity_not_archived`). Closes #7.

## [0.15.0] - 2026-10-22

### Added
- Journal plugin (`plugins/journal`): a private place for longer writing, apart from the evening questionnaire. Entries have an optional title, a day (today by default, never in the future) and a text of up to 20,000 characters; several entries can share a day. The page lists them newest first, grouped by month, with search and "read more" for long ones, and a different writing prompt as a placeholder each time. It never enters any average and never creates points. Off by default: turn it on in Settings > Plugins. It asks for the dock entry first, so it takes the dock slot when the calendar is off and otherwise lives in More. Closes #6.

## [0.14.0] - 2026-10-21

### Added
- Activities can have a short description (up to 300 characters, optional). It shows under the name in the evening questionnaire, as a reminder of what counts. Activities and the completions of a report now carry `description` in the API. Closes #3.

### Changed
- Reports that can still be edited now follow your changes to the activities, also after they are completed: when you open today's or yesterday's report, new activities appear, archived ones disappear, renames and weight changes apply, ticks are kept and the scores are recalculated. Older reports stay as they were. `POST /api/v1/reports/{day}/sync` no longer refuses a completed report. Closes #4.

## [0.13.1] - 2026-10-21

### Added
- A live demo on GitHub Pages: the real interface running in the browser against a built-in fake server with made-up data, nothing stored anywhere. Built with `DEMO=1 npm run build` (`web/src/demo/`) and deployed by the new Demo workflow.

### Changed
- The README now starts with the screenshots and is much shorter; running details moved to `docs/running.md`, and umbrelOS is presented as one supported option rather than the target.
- Home no longer shows a "Home" label next to the avatar.

## [0.13.0] - 2026-10-22

### Added
- Each activity can be set for specific days of the week (seven toggles, Monday to Sunday, all on by default). The evening questionnaire of a day lists only the activities scheduled for that weekday; the relative score ignores the others, and an area with nothing scheduled that day is empty, not 0%. Changes apply from today on and past reports are unchanged. Activities now carry `days` (a list of weekdays, 0 for Monday to 6 for Sunday) in the API. Closes #1.
- Optional report time (Settings > Activities): before the chosen time, the report of the current day is locked, with a message saying when it opens. Yesterday stays editable, and the lock is enforced by the server (`report_not_open`). Settings `report_lock` and `report_time`; `GET /api/v1/today` returns `report_opens_at` while the report is locked. Closes #2.

## [0.12.1] - 2026-10-22

### Added
- Settings > Community: links to GitHub to suggest an idea, report a problem, contribute code, read the source, the releases, the security policy and the license, with the installed version.

### Changed
- New positioning in the README, the repository description and the Umbrel listing: "Discipline, without the dopamine tricks".

## [0.12.0] - 2026-10-22

### Added
- Welcome screens: before creating the account, the first run walks through what the app does (the six areas, the evening questionnaire, the score, Home and the Star, plugins, your data), with smooth transitions. They can be skipped.
- Settings > Guide: a user guide with the basics (questionnaire, score, activities, Home, calendar, plugins, mascot, backups, account, data), in English and Italian.

### Changed
- "Erase all data" now needs only the setup code and a confirmation. It wipes everything, including the account, and the app starts again from the welcome screens (`POST /api/v1/auth/reset` takes only `code` and returns `setup_required`). The name and password are chosen in the last welcome step.
- The theme and language kept in the browser are forgotten too after erasing.

## [0.11.0] - 2026-10-22

### Changed
- **License:** from this version the project is released under the GNU Affero General Public License v3.0. Versions up to 0.10.2 were published under PolyForm Noncommercial 1.0.0.
- New setting `SETUP_CODE_REQUIRED` (on by default): when off, the first account is created without the setup code. The code still protects "Erase all data". The setup page and `GET /api/v1/auth/status` follow it (`setup_code_required`).
- The Umbrel packaging keeps the umbrelOS login in front of the app and turns the setup code off, so the first run needs no file or log.

### Added
- A link to the source code on the More page, as the AGPL asks for network services.
- `umbrel-official/`: the packaging and the pull request text for the official umbrelOS App Store.

## [0.10.2] - 2026-10-22

### Added
- Settings > Account > Erase all data: the same reset as the login page, available while logged in (setup code, a name, the password typed twice and a confirmation).
- `CONTRIBUTING.md`, `SECURITY.md`, issue templates and a pull request template.

## [0.10.1] - 2026-10-22

### Changed
- Home remembers the period (week or month) and the area filter (all six, or the first or second three), saved with the rest of your settings (`home_period`, `home_areas`).
- Every release tag now also creates a GitHub release, with its notes taken from this changelog.

### Removed
- The example plugin. `plugins/mood` and `plugins/calendar` are the references for writing a plugin.

## [0.10.0] - 2026-10-22

### Added
- Mascot profile (Settings > Mascot): a photo, a name shown in the app, a short note about you and an optional birth year. The photo is resized in the browser and stored in the database, so it is part of the data folder and of the backups. It shows in the Home header and on the More page.
- Daily quote plugin (`plugins/quotes`): a famous quote, one a day, in English or Italian, in a card under the date on Home. Off until you turn it on in Settings > Plugins. It never creates points.
- Home widgets can ask for the top position (`widgetPlacement` in the plugin UI module).
- API: `GET/PUT /api/v1/profile`, `PUT/DELETE/GET /api/v1/profile/photo`.

## [0.9.1] - 2026-10-22

### Changed
- Automatic backups can be turned off and their time chosen in Settings > Backups. If the device was off at that time, the backup is made as soon as it is on again.
- New settings `backup_auto` and `backup_time`.

## [0.9.0] - 2026-10-22

### Added
- Backups: a consistent copy of the database in a `.zip` (with a small manifest) made every night at 03:00 in `data/backups` (the last 7 kept), on demand (the last 20 kept), and automatically before every restore (the last 5 kept).
- Settings > Backups: back up now and download, list, download and restore saved backups, and restore from an uploaded file. A restore needs a typed confirmation, refuses damaged files and backups from a newer version, and upgrades the schema of older ones.
- API: `GET/POST /api/v1/backups`, `GET /api/v1/backups/{name}`, `POST /api/v1/backups/restore` and `POST /api/v1/backups/{name}/restore` (both need `?confirm=restore`).
- Theme and language are now kept in the server settings (`theme`, `language`), so they are part of the data folder and the backups. The first time, the choice already made in the browser is copied to the server.

## [0.8.0] - 2026-10-22

### Added
- Calendar plugin (`plugins/calendar`), on from the start and shown in the dock: a month grid and the agenda of the chosen day, events with a title, a day, an optional time, a category and notes, repeats (daily, weekly, monthly, yearly, with an optional end day), editing and deleting. It never creates points.
- Manifest field `default_active`: the plugin is turned on once the first time the app sees it, and stays off if the user turns it off.
- "Start over" on the login page: the setup code plus a new name and a password typed twice erase all data (reports, activities, settings and plugin data) and create a new account (`POST /api/v1/auth/reset`).
- App icon and gallery screenshots for the Umbrel store entry.

### Changed
- The setup code file now always exists: a new code is written at every start and each time a code is used, so it can also unlock the reset.

### Fixed
- Plugin migrations can create indexes.

## [0.7.2] - 2026-10-22

### Fixed
- The login and first-run setup pages are now centered vertically on phones too (they were pushed up by the space reserved for the dock).

## [0.7.1] - 2026-10-21

### Added
- GitHub workflows: **CI** runs all tests on every push, **Image** builds and publishes the Docker image (amd64 and arm64) to `ghcr.io/tombino104/personalos` on every release tag.
- `umbrel-store/`: a community app store for umbrelOS with the Personal OS app, and `docs/umbrel.md` explaining how to install it.

### Changed
- The container now starts as root, fixes the ownership of the data folder and then drops to a normal user, so it works with any mounted folder (like the one umbrelOS provides).
- Write requests are now accepted when the browser says they are same-origin (`Sec-Fetch-Site`), which keeps the app working behind proxies that rewrite the host. The previous Origin check remains as a fallback.
- The Docker build no longer runs the web tests; CI does.

## [0.7.0] - 2026-10-21

### Added
- Mood tracker plugin (`plugins/mood`): a 1 to 5 scale and an optional note in the evening questionnaire, a page with the trend (the line breaks on days without an entry), how many times each level was chosen and recent notes, and the mood shown in past reports. It never enters scores and cannot read them.
- Plugin extension point `report_sections`: plugins can add a section to the detail of a past report.
- Plugin data removal: Settings > Plugins can remove a switched-off plugin's data after typing its id (`POST /api/v1/plugins/{id}/remove-data`); core data is never touched.
- `ctx.report_id(day)` for plugins, so they no longer need permission to read reports just to find a day's report.

### Changed
- The example plugin no longer asks to read reports.

### Fixed
- Plugin tables with a `UNIQUE` constraint can now be created by migrations.

## [0.6.0] - 2026-10-21

### Added
- Plugin system: manifests, discovery, install on first activation, numbered migrations, per-plugin API routes, events delivered after saving, a sandboxed database connection per plugin and fault isolation (errors are recorded, repeated errors switch the plugin off).
- Plugin extension points in the interface: questionnaire blocks, Home widgets, pages, dock and More entries, and a settings panel. Plugin texts are merged into the translations.
- Settings > Plugins: turn plugins on and off after confirming the permissions they ask for, with their state and last error.
- `plugins/example`: a small example plugin, off by default, with a developer guide in `docs/plugins.md`.
- Audit log table; the app now closes reports whose edit window ended and announces it to plugins (`report.closed`).
- Events: `report.completed`, `report.modified`, `report.closed`, `activity.created`, `activity.modified`, `activity.archived`, `plugin.activated`, `plugin.deactivated`.
- `GET /api/v1/plugins` and `POST /api/v1/plugins/{id}/activate` and `.../deactivate`.

### Changed
- Settings are split into separate tabs: Activities, Account, Appearance, Plugins.
- English is now the default interface language; Italian and automatic detection are options in Settings > Appearance.

## [0.5.1] - 2026-10-21

### Added
- First-run setup page: until an account exists, the interface asks for a one-time setup code (saved in `data/setup-code.txt` and printed in the logs), then creates the account and signs in. Five wrong codes lock the page for 15 minutes.
- `GET /api/v1/auth/status` and `POST /api/v1/auth/setup`.

### Changed
- Creating the first user from the command line is now optional.

## [0.5.0] - 2026-10-21

### Added
- Web interface (Svelte 5 + Vite), built inside the Docker image and served by the same container: login, home (trends per area and a six-month heatmap), evening questionnaire with a completion stamp, star (radar of the six areas), past reports, more menu and settings (activities, account, appearance).
- Light and dark themes from a single set of tokens, plus a six-area color palette; fonts are bundled, nothing is loaded from other sites.
- English and Italian texts (English is the source); the language follows the device unless changed in the settings.
- API: `GET /api/v1/today`, `GET /api/v1/stats/areas`, `GET /api/v1/stats/activities`, and an `overall` score per day (mean of the area scores, empty areas ignored).
- Security headers and a content security policy on every response.

### Changed
- The Docker image is now multi-stage and runs the web unit tests while building.
- The dock has four entries until plugins add their own (calendar, mood, skills).

## [0.4.0] - 2026-10-20

### Added
- Password login: `POST /api/v1/auth/login`, `logout`, `me` and `password` (change). Everything except login and `/health` now requires a session.
- Passwords hashed with scrypt (standard library); minimum length of 10 characters.
- Server-side sessions in an HttpOnly, SameSite=Strict cookie; only a hash of the token is stored. Sessions last 30 days and renew on use.
- Account lock for 15 minutes after 5 failed attempts.
- Command line: `python -m app.cli create-user` and `reset-password` (also unlocks the account and closes all sessions).
- Write requests from a foreign `Origin` are refused (`ALLOWED_ORIGINS` adds trusted hosts).

### Changed
- Interactive API docs are off unless `ENABLE_DOCS=1`.
- The placeholder user from 0.3.0 is adopted by `create-user`, so existing reports are kept.

## [0.3.0] - 2026-10-20

### Added
- Versioned core API under `/api/v1`: areas, activities (create, edit, archive, restore), reports (open, tick, reflection, sync, complete, list), scores by period and settings.
- Uniform error format: `{"error": {"code", "message"}}`.
- Free-text `reflection` on reports, frozen with the rest of the report.
- Soft warning when an area has more than 5 active activities.
- A draft report can be re-synced with the current activities until it is completed.

### Changed
- The container port is bound to `127.0.0.1` only until login exists.

## [0.2.0] - 2026-10-20

### Changed
- Server rewritten in Python + FastAPI (was Node.js).

### Added
- SQLite schema with numbered SQL migrations: users, settings, areas, activities, reports, completions, daily scores.
- Scoring engine as an isolated pure function; a maximum of 0 gives a null score, not 0%.
- Logical day with a 04:00 cutoff and a "yesterday only" edit window.
- Immutable report snapshots: completions keep the activity name and weight at the time.
- Activities and reports can never be deleted, only archived.
- Generic sample activities, seeded once on an empty database.
- Test suite (pytest).

## [0.1.0] - 2026-10-20

### Added
- Minimal Node.js server with a `/health` endpoint (no dependencies).
- `Dockerfile` and `docker-compose.yml`: data folder mounted as a volume, non-root user, healthcheck, automatic restart.

## [0.0.0] - 2026-10-19

### Added
- Initial project skeleton: README, PolyForm Noncommercial license, `.gitignore`, `.env.example`.

[Unreleased]: https://github.com/tombino104/PersonalOS/compare/v0.17.0...HEAD
[0.17.0]: https://github.com/tombino104/PersonalOS/compare/v0.16.1...v0.17.0
[0.16.1]: https://github.com/tombino104/PersonalOS/compare/v0.16.0...v0.16.1
[0.16.0]: https://github.com/tombino104/PersonalOS/compare/v0.15.0...v0.16.0
[0.15.0]: https://github.com/tombino104/PersonalOS/compare/v0.14.0...v0.15.0
[0.14.0]: https://github.com/tombino104/PersonalOS/compare/v0.13.1...v0.14.0
[0.13.1]: https://github.com/tombino104/PersonalOS/compare/v0.13.0...v0.13.1
[0.13.0]: https://github.com/tombino104/PersonalOS/compare/v0.12.1...v0.13.0
[0.12.1]: https://github.com/tombino104/PersonalOS/compare/v0.12.0...v0.12.1
[0.12.0]: https://github.com/tombino104/PersonalOS/compare/v0.11.0...v0.12.0
[0.11.0]: https://github.com/tombino104/PersonalOS/compare/v0.10.2...v0.11.0
[0.10.2]: https://github.com/tombino104/PersonalOS/compare/v0.10.1...v0.10.2
[0.10.1]: https://github.com/tombino104/PersonalOS/compare/v0.10.0...v0.10.1
[0.10.0]: https://github.com/tombino104/PersonalOS/compare/v0.9.1...v0.10.0
[0.9.1]: https://github.com/tombino104/PersonalOS/compare/v0.9.0...v0.9.1
[0.9.0]: https://github.com/tombino104/PersonalOS/compare/v0.8.0...v0.9.0
[0.8.0]: https://github.com/tombino104/PersonalOS/compare/v0.7.2...v0.8.0
[0.7.2]: https://github.com/tombino104/PersonalOS/compare/v0.7.1...v0.7.2
[0.7.1]: https://github.com/tombino104/PersonalOS/compare/v0.7.0...v0.7.1
[0.7.0]: https://github.com/tombino104/PersonalOS/compare/v0.6.0...v0.7.0
[0.6.0]: https://github.com/tombino104/PersonalOS/compare/v0.5.1...v0.6.0
[0.5.1]: https://github.com/tombino104/PersonalOS/compare/v0.5.0...v0.5.1
[0.5.0]: https://github.com/tombino104/PersonalOS/compare/v0.4.0...v0.5.0
[0.4.0]: https://github.com/tombino104/PersonalOS/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/tombino104/PersonalOS/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/tombino104/PersonalOS/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/tombino104/PersonalOS/compare/v0.0.0...v0.1.0
[0.0.0]: https://github.com/tombino104/PersonalOS/releases/tag/v0.0.0
