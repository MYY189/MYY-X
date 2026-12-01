# MYY-X

A social app in the style of X: **React** (Vite) + **Django REST Framework** + **MongoDB**, with WebSockets for live updates.

The backend is complete and self-contained: no project template or extra setup scripts. The frontend has a screen for every backend feature.

## Run the backend

You need Python 3.10+ and a MongoDB database (a free Atlas cluster, a local MongoDB, or the Docker setup below).

```bash
cd backend
python -m venv venv && source venv/bin/activate     # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env           # set MONGODB_URI (and anything else you want)

python manage.py makemigrations accounts posts notifications events content chat safety admin auth contenttypes
python manage.py migrate
python manage.py seed_demo     # optional: alice, bob, carol with sample content
python manage.py createsuperuser   # optional: for /admin/ and the moderation API
python manage.py runserver     # REST API and WebSockets on http://127.0.0.1:8000
# The database is named "pulse" by default (MONGODB_NAME in .env). Rename it if you like.
```

Emailed sign-in codes are **printed in the terminal running the server** until you configure real email.

### Or with Docker

```bash
docker compose up --build
docker compose exec api python manage.py makemigrations accounts posts notifications events content chat safety admin auth contenttypes
docker compose restart api
```

### Run the tests

```bash
python manage.py test        # uses a temporary test database on your MongoDB
```

There are 58 tests covering sign-in, tokens, follows, posts, polls, visibility, bookmarks, chat, blocking, reports, events, and scheduled posts. They were written without a database available here, so run them once and send me any failure.

## Run the frontend

```bash
cd frontend
cp .env.example .env        # optional: Google sign-in or your own CAPTCHA key
npm install
npm run dev                 # http://localhost:5173
```

The dev server forwards `/api`, `/media`, and `/ws` to Django.

## Brand

MYY. *Share More. Be More.* The logo files are in `frontend/public/brand/` (lockup, emblem, app icons) and are used for the sidebar, the sign-in page, the browser tab icon, and the installable-app icon. The app is a PWA-ready web app with a manifest, so it can be added to a phone's home screen.

## Design and screen sizes

The look is deliberately minimal: flat colour (no gradients), 1px lines, rounded-square avatars that echo the app icon, one electric-blue accent, and Space Grotesk and Inter type. Light and dark themes follow your device unless you pick one.

It adapts to every screen: phones (bottom navigation, bottom-sheet dialogs, 16px inputs so iOS doesn't zoom, notch-safe spacing), tablets (icon rail), laptops (three columns), and wide desktops. Trending and "Who to follow" move into Search on screens too narrow for the right column. The app was checked in a real browser at 15 widths from 320 to 1920 pixels in both themes, with no sideways scrolling and no errors.

## Where things are

- **Navigation:** the top bar has the logo, search, the **+** button (create post), messages, and notifications, each with an unread badge. The side bar (bottom bar on phones) has Home, Events, Profile, and More.
- **Creating posts:** posts, photos, clips, and polls are created from **your profile** ("Upload a post"), not from the Home page. The sidebar **Post** button and the Home "Create post" bar both take you there.
- **Polls:** create one with the **Poll** button when uploading a post. Polls from everyone are on the Home **Polls** tab, and each profile has a **Polls** tab.
- **Edit profile:** one dialog with a live preview of your profile header. Change the banner (upload an image or pick a colour), profile photo, first and last name, bio, and private or public. Save stays off until something changes.
- **Polls:** options are saved exactly as typed in order. Blank options are dropped, duplicates are refused, and a quiz's correct answer always points at the option you selected.
- **Banner and badges:** on your own profile, "Change banner" (or Edit profile) lets you upload a wide image or pick a colour. The Badges section is a dropdown: closed, it shows how many you've earned; open, it shows every badge and your progress.
- **Names:** sign-up asks for first and last name. Posts, profiles, search, and messages show the full name with the @username underneath. Names can be edited from **Edit profile**.

## What the backend does

**Accounts and security**
- Sign up and sign in: password (or Google), then a 6-digit email code or an authenticator-app code, then a CAPTCHA. Tokens are issued only after all steps, and the server enforces the order.
- Sign out everywhere, password reset (also signs out old sessions), new-device alerts, devices list.
- Private accounts with follow requests, discoverability, data export, account deletion.
- Throttling on every sensitive endpoint, short-lived access tokens, refresh tokens that can be revoked.

**Content**
- Posts with hashtags, mentions, replies, likes, reposts, quote posts, and edits within 30 minutes (with history).
- Followers-only posts, content warnings, polls and quizzes, images, audio, and video clips.
- Stories (24 hours), long-form articles, scheduled posts and repeating series.
- Bookmarks with folders, local feed by city, hashtag pages, trending hashtags, suggested accounts, search.
- Streaks, badges, and milestones.

**Social and safety**
- Direct messages with unread counts, read receipts, typing indicators, and live delivery over WebSockets.
- Notifications (likes, replies, mentions, follows, reposts, milestones, new devices, event reminders) with live pushes.
- Events with RSVPs and reminders.
- Block, mute, muted words, and reports. Staff can review reports, remove posts, suspend accounts, and see stats.

**Operations**
- `/api/health/`, Django admin at `/admin/`, JSON errors for unknown API paths, logging, production security settings, Redis support for multiple workers, Docker setup.

## WebSocket

Connect to `ws://127.0.0.1:8000/ws/` and send `{"type": "auth", "token": "<access token>"}` as the first message (within 5 seconds). You then receive events:

| Event | Meaning |
|---|---|
| `{"type": "ready"}` | Authenticated |
| `{"type": "message", "conversation", "message"}` | New chat message |
| `{"type": "read", "conversation", "by"}` | The other person read your messages |
| `{"type": "typing", "conversation", "from"}` | Typing indicator |
| `{"type": "deleted", "conversation", "message_id"}` | A message was deleted |
| `{"type": "notification", "kind", "from"}` | A new notification |

Send `{"type": "typing", "conversation": "<id>"}` to show your typing indicator, and `{"type": "ping"}` to keep the connection alive.

## API

All paths start with `/api/`. Everything except the sign-in steps needs `Authorization: Bearer <access token>`.

| Area | Endpoints |
|---|---|
| Sign-in | `POST auth/register/`, `auth/login/`, `auth/google/`, `auth/otp/verify/`, `auth/otp/resend/`, `auth/captcha/`, `auth/refresh/`, `auth/logout-all/`, `auth/password/forgot/`, `auth/password/reset/`; `GET auth/me/` |
| Profiles | `GET, PATCH users/:name/`; `POST users/:name/follow/`; `GET users/:name/progress/`; `GET follow-requests/`; `POST follow-requests/:name/accept` or `decline/` |
| Posts | `GET, POST posts/` (`?author=`; body may include `media_urls`, `poll`, `quote_of`, `visibility`, `content_warning`, `parent_id`); `GET, PATCH, DELETE posts/:id/`; `GET posts/:id/history/`, `posts/:id/replies/`; `POST posts/:id/like/`, `repost/`, `vote/`, `bookmark/` |
| Feeds | `GET feed/`, `feed/local/`, `hashtags/:tag/`, `trending/`, `suggestions/`, `search/?q=` |
| Saved | `GET bookmarks/` (`?folder=`); `GET, POST bookmark-folders/`; `DELETE bookmark-folders/:id/` |
| Media | `POST uploads/` (multipart `file`, optional `kind=audio`) |
| Chat | `GET, POST conversations/`; `GET, POST conversations/:id/messages/`; `DELETE conversations/:id/messages/:mid/`; `POST conversations/:id/read/`; `GET chat/unread-count/` |
| Notifications | `GET notifications/`, `notifications/unread-count/`; `POST notifications/read/` |
| Events | `GET, POST events/`; `GET, DELETE events/:id/`; `POST events/:id/rsvp/` |
| Stories, articles, scheduled | `GET, POST stories/`, `articles/`, `scheduled/` and `DELETE` on each `:id/` |
| Safety | `POST safety/block/:name/`, `safety/mute/:name/`; `GET safety/blocked/`; `GET, POST safety/muted-words/`; `DELETE safety/muted-words/:id/`; `POST reports/` |
| Staff | `GET admin-api/reports/` (`?status=`); `POST admin-api/reports/:id/resolve/`; `GET admin-api/stats/` |
| Privacy | `GET, PATCH privacy/`; `GET privacy/export/`; `POST privacy/delete/`; `GET security/devices/`; `DELETE security/devices/:id/`; `POST security/totp/setup`, `enable`, `disable` |
| Health | `GET health/` |

## Turn on Google sign-in (optional)

Create a "Web application" OAuth client in the Google Cloud Console, add `http://localhost:5173` as an authorized JavaScript origin, and put the client ID in `backend/.env` as `GOOGLE_CLIENT_ID` and in `frontend/.env` as `VITE_GOOGLE_CLIENT_ID`. Without it, the Google button is hidden.

## Production checklist

- Set `DJANGO_DEBUG=0`, a long random `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, and the CORS and CSRF origins.
- Set `REDIS_URL` (needed for more than one server process).
- Use real SMTP email, your own Turnstile keys, and HTTPS.
- Store uploads on S3 or Cloudinary instead of local disk, and serve them from a CDN.
- Run `python manage.py publish_scheduled` every minute so scheduled posts publish on time.
- Put the frontend tokens in httpOnly cookies if you can.

## Notes

- Built and syntax-checked without network access. The first real run may show small errors; send them to me and I'll fix them.
- Search is a text match, and "trending" counts the last 24 hours. Move to MongoDB text or vector search as data grows.
- WebSocket sessions are checked when they connect. Long-lived sockets are not re-checked until they reconnect.
- Still not built: end-to-end encrypted messages, passkeys, live audio rooms and video streams.

## Screens in the app

Home (following and local feeds, stories, composer with @mention and #hashtag suggestions, visibility and content warnings), profile (photo, bio, private or public, streak and badges card, message, mute, block, report), post cards (repost, quote, edit within 30 minutes with history, bookmark folders, report), hashtag pages, search, messages with live chat, notifications, events, articles, scheduled posts, follow requests, privacy and security (private account, muted words, blocked accounts, authenticator app, devices, sign out everywhere, data download, delete account), staff moderation, light and dark themes.

## About "Continue with Google"

The button is built into the sign-in and sign-up pages. It stays hidden in production, and shows greyed out in development, until you set a Google client ID (see "Turn on Google sign-in" above). Google does not allow a sign-in button without your own client ID, which is free to create.
