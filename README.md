# SmartBudget

SmartBudget is a budget website for young people. You register, write down the money you get and the money you spend, set a monthly budget, and see where your money goes. It also has a news page with headlines about stocks and trading.

The website runs on a Raspberry Pi. Everyone on the same network can open it in a browser, on a phone or a computer.

This is my school project for Informasjonsteknologi Vg2 at Kuben vgs, autumn 2026.

- Planning (Trello): `https://trello.com/invite/b/698da445b791aa424339a231/ATTId2b282eeb1b036b8bd2c22fe7891ca927DD3727D/smartbudget`
- User guide: [docs/user-guide.md](docs/user-guide.md)
- Builder guide (how to make the same project): [docs/builder-guide.md](docs/builder-guide.md)

## Screenshots

| Overview | Add transaction |
|---|---|
| ![Overview](docs/overview.png) | ![Add](docs/add.png) |

| News, Dark theme | Transactions, Dark theme |
|---|---|
| ![News, Dark theme](docs/news.png) | ![Transactions, Dark theme](docs/transactions.png) |

## Features

- Sign up and log in. Passwords are saved as hashes, never as plain text.
- Add, edit and delete income and expenses, with a category, a date and a note.
- Overview page with a budget ring, income, expenses, balance, spending per category and the latest transactions.
- Monthly budget with a warning when 80% is used, and again when you are over.
- Transactions page with a live search and filter.
- News page with stock and trading headlines from the Massive API. You can search for a ticker like `AAPL`.
- Four themes (Light, Dark, Green, Pink). Your choice is remembered in the browser.
- Works on phones.
- Every user only sees their own data.

## Technology and why

| Part | Choice | Why |
|---|---|---|
| Website code | Python with Flask | Small and easy to explain. I already knew Python. |
| Database | MariaDB | The data is related (users, transactions, categories), and it is kept when the Pi restarts. A text file or the browser's storage can not do that safely for many users. |
| Pages | HTML, CSS and JavaScript | HTML for the structure, CSS for the design and themes, JavaScript for live checks, the animated ring and the filters. |
| App server | gunicorn | Flask's own server is only for testing. |
| Autostart | systemd | The site starts when the Pi starts, and starts again if it crashes. |
| Passwords | Flask's `generate_password_hash` (scrypt, with salt) | A slow, salted hash. Even if the database leaks, the real passwords are not in it. |
| News | Massive API, called with `requests` | The call is made on the server, so the API key never reaches the browser. |

## How it works

```
Browser (phone or computer on the network)
        |
   gunicorn + Flask (app.py)  --->  Massive API (news)
        |
     MariaDB (only on the Pi itself)
```

The browser asks for a page, Flask runs the Python code, reads or writes the database, and sends back an HTML page. The database only listens on `localhost`, so it can not be reached from the network.

## Project structure

```
app.py            the pages (routes) and the logic
db.py             the database connection (3 small functions)
requirements.txt  the Python packages
.env.example      example settings (copy to .env)
sql/schema.sql    the database tables
templates/        the HTML pages
static/           style.css and the JavaScript files
docs/             user guide, builder guide, screenshots
```

## Install on a Raspberry Pi

This is a short version. The full steps with screenshots are in the [builder guide](docs/builder-guide.md).

**1. Install the programs**
```bash
sudo apt update
sudo apt install -y mariadb-server python3-venv python3-pip git
```

**2. Get the code**
```bash
git clone https://github.com/YOUR-NAME/smartbudget.git
cd smartbudget
```

**3. Create the database and a limited database user**
```bash
sudo mariadb < sql/schema.sql
sudo mariadb
```
```sql
CREATE USER 'budget_app'@'localhost' IDENTIFIED BY 'a-strong-password';
GRANT SELECT, INSERT, UPDATE, DELETE ON smartbudget.* TO 'budget_app'@'localhost';
FLUSH PRIVILEGES;
EXIT;
```
`schema.sql` deletes old tables, so run it only the first time.

**4. Python packages and settings**
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
nano .env
```
Fill in `DB_PASSWORD`, a long random `SECRET_KEY` and (for the news page) `MASSIVE_API_KEY`. You can make a secret key with:
```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```
The `.env` file is in `.gitignore` and must never be put on GitHub.

**5. Test it**
```bash
python app.py
```
Open `http://<pi-ip>:5000` from another device. Find the Pi's address with `hostname -I`.

**6. Keep it running (systemd)**

Create `/etc/systemd/system/smartbudget.service`:
```ini
[Unit]
Description=SmartBudget website
After=network.target mariadb.service

[Service]
User=YOUR-USER
WorkingDirectory=/home/YOUR-USER/smartbudget
ExecStart=/home/YOUR-USER/smartbudget/venv/bin/gunicorn --workers 2 --bind 0.0.0.0:5000 app:app
Restart=always

[Install]
WantedBy=multi-user.target
```
Then:
```bash
sudo systemctl daemon-reload
sudo systemctl enable --now smartbudget
systemctl status smartbudget
```
After changing the code, run `git pull` and `sudo systemctl restart smartbudget`. Error messages are shown with `journalctl -u smartbudget -e`.

## Using the site

1. Open the address and choose **Create one** to make an account.
2. Go to **Budget** and write how much you want to spend each month.
3. Go to **Add** and write down what you get and what you spend.
4. Look at **Overview** to see how much is left and where the money goes.
5. Open **News** to read stock and trading headlines. Type a ticker, like `AAPL`, to see news about one company.
6. Use the theme list in the menu to change the colours.

## Security

What is done:
- Passwords are hashed and salted.
- All database queries use `%s` placeholders, so SQL injection does not work.
- Every query that reads or changes a transaction also checks the user id, so users can not see or change each other's data.
- The database user can only select, insert, update and delete. It can not drop tables.
- MariaDB only listens on `localhost`.
- The database password, the secret key and the news API key are in `.env`, not in the code.
- The API key is only used on the server and is never sent to the browser.
- The site stops with a clear message if `SECRET_KEY` is missing.
- Amounts are checked on the server so too big numbers can not crash the database.

Known limits (ideas for later):
- There is no CSRF protection. Flask-WTF could add it.
- There is no limit on login attempts.
- The site uses plain HTTP. HTTPS (nginx with a certificate) would encrypt the traffic.
- Use test data only. This is a school project.

## Backup

A nightly backup with `mysqldump` and cron:
```bash
mysqldump smartbudget | gzip > ~/backups/smartbudget-$(date +%F).sql.gz
```
Restore into a test database to check that it works:
```bash
sudo mariadb -e "CREATE DATABASE smartbudget_test"
gunzip < ~/backups/smartbudget-YYYY-MM-DD.sql.gz | sudo mariadb smartbudget_test
```

## Testing

I tested the site by hand and with a short script:
- Register and log in, with wrong inputs (short or taken usernames, different passwords).
- Add, edit and delete transactions, with empty fields, negative amounts and too big amounts.
- A user can not open or delete another user's transaction.
- The budget warning at 80% and over 100%.
- The news page with a fake API answer: success, wrong key, too many requests, no internet and unreadable answers.
- Restart the Pi and check that the site comes back by itself.

Feedback from classmates and what I changed because of it:

| Feedback | Change |
|---|---|
| (write what a classmate said) | (write what you changed) |

## Problems I solved

| Problem | Cause | Fix |
|---|---|---|
| `No module named 'db'` on the Pi | `db.py` was in `.gitignore`, so it never reached GitHub | Removed it from `.gitignore` and pushed it |
| Site crashed on a big amount | The `amount` column holds at most 99 999 999.99 | Check the amount on the server and in the form |
| Could not reach the online database | The network blocked outgoing port 4000 | Used the local MariaDB on the Pi |
| Site stopped when SSH closed | It ran in the terminal | Made it a systemd service |

## Alternatives I considered

- **Online database (TiDB Cloud):** works from anywhere, but the school network blocked its port, and the assignment is about running the database on the Pi.
- **Browser storage instead of a database:** simple, but the data stays in one browser and is not shared.
- **Django instead of Flask:** more features, but more to learn and to explain.
- **Argon2 instead of scrypt for passwords:** also a good choice, but it needs an extra package.

## License

MIT. See the `LICENSE` file.

## Author

Vivek, Informasjonsteknologi Vg2, Kuben vgs, autumn 2026.