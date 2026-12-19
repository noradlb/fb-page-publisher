<div align="center">

**English** | [العربية](README.ar.md)

# 📢 Facebook Page Publisher

**Publish one post to multiple Facebook Pages in a single click, or schedule it for later.**

An open-source tool that runs on your computer and uses the official Meta Graph API.

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.x-000000?logo=flask&logoColor=white)
![Graph API](https://img.shields.io/badge/Meta%20Graph%20API-v25.0-1877F2?logo=meta&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green)

<img src="preview.jpg" alt="preview" width="800">

</div>

> [!NOTE]
> The interface is currently in **Arabic** (right-to-left). An English interface is on the [roadmap](#roadmap).

---

## Table of Contents

- [Features](#features)
- [Screenshots](#screenshots)
- [How It Works](#how-it-works)
- [Requirements](#requirements)
- [Installation](#installation)
- [Facebook App Setup](#facebook-app-setup)
- [Running the App](#running-the-app)
- [Connecting Your Account](#connecting-your-account)
- [Usage](#usage)
- [Configuration](#configuration)
- [Troubleshooting](#troubleshooting)
- [Security & Privacy](#security--privacy)
- [Limitations](#limitations)
- [Project Structure](#project-structure)
- [Roadmap](#roadmap)
- [Contributing](#contributing)
- [License](#license)

---

## Features

- 📋 **Lists all your Pages automatically**, with profile pictures and categories, including Pages in Business Manager.
- ✅ **Pick any Pages you want:** select one, several, or click "Select all".
- 📝 **Post types:** text, text with a link (with link preview), or a photo with a caption.
- ⏰ **Scheduling:** pick a time between 10 minutes and 30 days from now.
- 📊 **Results report:** per-Page status, with a link to each post or the reason it failed.
- 🔁 **Easy retry:** if some Pages fail, your content is kept and only the failed Pages stay selected.
- 🔐 **Long-lived tokens:** the app exchanges your short-lived token for a long-lived one, so you don't need to paste a new token every hour.
- 🛡️ **Permission-aware:** Pages where you can't create content are greyed out and can't be selected.
- 🌐 **Responsive UI** that works on desktop and mobile.
- 🏠 **Fully local:** no external servers, no database, and the whole app is a single file.

---

## Screenshots

<p align="center">
  <img src="preview.jpg" alt="Preview 1" width="49%">
  <img src="preview2.jpg" alt="Preview 2" width="49%">
</p>

---

## How It Works

```
You ──▶ The app (on your computer) ──▶ Meta Graph API ──▶ Your Facebook Pages
```

1. You give the app a **User Access Token**.
2. The app calls `GET /me/accounts` to list your Pages, which also returns a **Page Access Token for each Page**.
3. When you publish, it sends the post to each selected Page via:
   - `POST /{page-id}/feed` for text and links.
   - `POST /{page-id}/photos` for photos.
4. To schedule, it sends `published=false` with `scheduled_publish_time`.

---

## Requirements

| Requirement | Details |
|---|---|
| Python | 3.10 or newer |
| Facebook account | One that manages at least one Page |
| Meta for Developers app | Free; setup steps below |

---

## Installation

```bash
# 1. Clone the repository
git clone https://github.com/USERNAME/fb-page-publisher.git
cd fb-page-publisher

# 2. (Optional, recommended) Create a virtual environment
python -m venv venv
# Windows:
venv\Scripts\activate
# Mac / Linux:
source venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt
```

---

## Facebook App Setup

You only need to do this **once**.

1. Go to [developers.facebook.com/apps](https://developers.facebook.com/apps) and click **Create App**.
2. Choose the Pages use case (**Manage everything on your Page**), or the **Business** app type.
3. Finish creating the app, then open **App settings → Basic**.
4. Copy the **App ID** and **App Secret**. You'll use them when you run the app.

> [!NOTE]
> As long as you are an **admin of the app**, you can use it on your own Pages right away, without review from Meta.
> You only need **App Review** if other people will use it on their own Pages.

---

## Running the App

**Windows (CMD):**

```bat
set FB_APP_ID=your_app_id
set FB_APP_SECRET=your_app_secret
python app.py
```

**Windows (PowerShell):**

```powershell
$env:FB_APP_ID="your_app_id"
$env:FB_APP_SECRET="your_app_secret"
python app.py
```

**Mac / Linux:**

```bash
export FB_APP_ID=your_app_id
export FB_APP_SECRET=your_app_secret
python app.py
```

Then open **http://127.0.0.1:5000** in your browser.

> [!TIP]
> The app also runs without `FB_APP_ID` and `FB_APP_SECRET`, but then your token expires within an hour or two.
> With them, the app exchanges it for a long-lived token (about 60 days). The Page tokens derived from that token usually don't expire.

---

## Connecting Your Account

1. Open the [Graph API Explorer](https://developers.facebook.com/tools/explorer/).
2. Select **your app** from the **Meta App** dropdown.
3. Under **User or Page**, choose **Get User Access Token**.
4. Add these **Permissions**:

   | Permission | Purpose |
   |---|---|
   | `pages_show_list` | List your Pages |
   | `pages_manage_posts` | Publish to your Pages |
   | `pages_read_engagement` | Read Page data |
   | `business_management` | *(Optional)* needed if your Pages are in Business Manager |

5. Click **Generate Access Token** and grant access to **all** the Pages you want to manage.
6. Copy the token, paste it into the app, and click the connect button.

---

## Usage

1. **Select Pages** from the list, or click "Select all".
2. **Write your post** in the text box.
3. *(Optional)* add a **link** or a **photo**.
4. *(Optional)* enable **scheduling** and pick a date and time.
5. Click **"Publish to N Pages"** and confirm.
6. A **results report** appears, with a link to each post.

> [!NOTE]
> - If you attach a photo, the link is added to the caption, because photo posts don't show link previews.
> - Scheduled posts appear in **Meta Business Suite**, where you can edit or delete them.
> - Scheduling uses your computer's local time zone.

---

## Configuration

### Environment variables

| Variable | Default | Description |
|---|---|---|
| `FB_APP_ID` | — | App ID, used to get a long-lived token |
| `FB_APP_SECRET` | — | App Secret, used to get a long-lived token |
| `FB_GRAPH_VERSION` | `v25.0` | Graph API version to use |

### Constants in `app.py`

| Constant | Default | Description |
|---|---|---|
| `DELAY_BETWEEN_PAGES` | `2` | Seconds to wait between Pages when publishing |
| `MAX_IMAGE_MB` | `10` | Maximum photo size in MB |
| `SCHEDULE_MIN` | 10 minutes | Earliest allowed scheduled time |
| `SCHEDULE_MAX` | 30 days | Latest allowed scheduled time |

---

## Troubleshooting

<details>
<summary><b>My Pages don't show up, or only some of them do</b></summary>

- Make sure you granted access to **all your Pages** in the Facebook dialog when generating the token.
- If your Pages are in **Business Manager**, add the `business_management` permission.
- Generate a new token, then click the **refresh list** button.

</details>

<details>
<summary><b>"Invalid or expired access token" error</b></summary>

- Log out in the app and enter a new token from the Graph API Explorer.
- Run the app with `FB_APP_ID` and `FB_APP_SECRET` to get a long-lived token.
- Changing your Facebook password invalidates all existing tokens.

</details>

<details>
<summary><b>"Missing permission" error</b></summary>

- Make sure you added `pages_manage_posts` when generating the token.
- Make sure your role on the Page allows creating content (Content or Admin).

</details>

<details>
<summary><b>Scheduling fails</b></summary>

- The scheduled time must be at least **10 minutes** from now and within **30 days**.
- Check your computer's clock and time zone.

</details>

<details>
<summary><b>Errors after a Facebook update</b></summary>

Meta releases a new Graph API version several times a year. Try the latest one:

```bash
export FB_GRAPH_VERSION=v26.0   # or the latest version in Meta's docs
```

See the [changelog](https://developers.facebook.com/docs/graph-api/changelog).

</details>

<details>
<summary><b>Port 5000 is already in use</b></summary>

Change the port on the last line of `app.py`:

```python
app.run(host="127.0.0.1", port=5050, debug=False)
```

</details>

---

## Security & Privacy

- **Fully local:** the app listens on `127.0.0.1` only, so no one else on your network can open it.
- **Token storage:** your user token is saved in `config.json` on your computer, with file permissions set so only your user can read it.
- **Page tokens:** kept in the app's memory and never sent to the browser.
- **No third parties:** the app only talks to `graph.facebook.com`.
- **Delete your data:** the **log out** button permanently deletes `config.json`.

> [!WARNING]
> **Never commit `config.json` to GitHub**, and never put your App Secret in the code.
> The file is already listed in this repository's `.gitignore`.
> If your token leaks, change your Facebook password right away or remove the app's access in your account settings.

---

## Limitations

| Feature | Supported? | Reason |
|---|:---:|---|
| Posting to **your Pages** | ✅ | Officially supported by Meta |
| Posting to **Groups** | ❌ | Meta removed the Groups API in v19 (2024) |
| Posting to a **personal profile** | ❌ | Not available through the API since 2018 |
| Video | ⏳ | Planned |
| Multiple photos in one post | ⏳ | Planned |

> [!IMPORTANT]
> This app follows the [Meta Platform Terms](https://developers.facebook.com/terms/). Don't use it to post spam or heavily repeated content, as that can get your Pages restricted.

---

## Project Structure

```
fb-page-publisher/
├── app.py              # The entire app: server, UI, and publishing logic
├── requirements.txt    # Dependencies
├── README.md           # English documentation (this file)
├── README.ar.md        # Arabic documentation
├── .gitignore          # Keeps config.json and temp files out of Git
├── preview.jpg         # Screenshot
├── preview2.jpg        # Screenshot
└── config.json         # Created automatically when you connect (never committed)
```

---

## Roadmap

- [ ] Video posts
- [ ] Multiple photos in one post
- [ ] View, edit, and delete scheduled posts
- [ ] Different text per Page
- [ ] Saved post templates
- [ ] Saved Page groups (e.g. "My shops", "Restaurant Pages")
- [ ] Publish to linked Instagram business accounts
- [ ] "Log in with Facebook" button instead of pasting a token
- [ ] English interface

---

## Contributing

Contributions are welcome!

1. **Fork** the repository.
2. Create a branch: `git checkout -b feature/my-feature`
3. Commit your changes: `git commit -m "Add my feature"`
4. Push the branch: `git push origin feature/my-feature`
5. Open a **Pull Request**.

Have an idea or found a bug? Open an [issue](https://github.com/USERNAME/fb-page-publisher/issues).

---

## License

This project is licensed under the **MIT License**. See the [LICENSE](LICENSE) file for details.

---

<div align="center">

**If you find this project useful, please give it a ⭐ on GitHub!**

<sub>This project is not affiliated with or endorsed by Meta. "Facebook" and "Meta" are trademarks of Meta Platforms, Inc.</sub>

</div>
