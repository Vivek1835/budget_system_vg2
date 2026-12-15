# app.py - the website.
# Each "@app.route" is one page. The function under it runs when someone opens that page.

import os
import time
import requests
import datetime
# Load environment variables before creating the Flask application.
from dotenv import load_dotenv
# Flask supplies routing, templates, request data, sessions and flash messages.
from flask import Flask, render_template, request, redirect, session, flash
# Werkzeug provides password hashing and verification helpers.
from werkzeug.security import generate_password_hash, check_password_hash
# Database helpers keep SQL and connection handling out of the route functions.
from db import get_rows, get_one, run_command

load_dotenv()

app = Flask(__name__)

# The secret key signs the login cookies. If it is missing, stop with a clear message.
# (A default key that everyone knows would let anyone fake a login.)
secret_key = os.getenv("SECRET_KEY")
if secret_key is None or secret_key == "":
    raise SystemExit("SECRET_KEY is missing. Add it to the .env file.")
app.secret_key = secret_key

# The login cookie is not sent along when another website sends the browser here
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"


# =====================================================
# HELPER FUNCTIONS
# =====================================================

def format_money(number):
    # Turns 12000 into "12 000 kr"
    number = round(float(number))
    text = "{:,}".format(number)
    text = text.replace(",", " ")
    return text + " kr"


def add_money_text(rows):
    # Gives every row a text version of its amount, for example "89 kr"
    for row in rows:
        row["amount_text"] = format_money(row["amount"])
    return rows


def get_categories():
    return get_rows("SELECT id, name FROM categories ORDER BY name")


def get_transactions(user_id, how_many):
    # The newest transactions of this user
    rows = get_rows(
        """SELECT transactions.id, transactions.date, transactions.type,
                  transactions.amount, transactions.description,
                  categories.name AS category
           FROM transactions
           JOIN categories ON categories.id = transactions.category_id
           WHERE transactions.user_id = %s
           ORDER BY transactions.date DESC, transactions.id DESC
           LIMIT %s""",
        (user_id, how_many),
    )
    return add_money_text(rows)


def get_month_totals(user_id):
    # Adds up the income and the expenses for this month
    rows = get_rows(
        """SELECT type, SUM(amount) AS total
           FROM transactions
           WHERE user_id = %s
             AND YEAR(date) = YEAR(CURDATE())
             AND MONTH(date) = MONTH(CURDATE())
           GROUP BY type""",
        (user_id,),
    )
    income = 0
    expenses = 0
    for row in rows:
        if row["type"] == "income":
            income = float(row["total"])
        else:
            expenses = float(row["total"])
    return income, expenses


def get_category_totals(user_id):
    # Expenses per category this month.
    # "percent" is the width of the bar. The biggest category gets 100.
    rows = get_rows(
        """SELECT categories.name AS name, SUM(transactions.amount) AS total
           FROM transactions
           JOIN categories ON categories.id = transactions.category_id
           WHERE transactions.user_id = %s
             AND transactions.type = 'expense'
             AND YEAR(transactions.date) = YEAR(CURDATE())
             AND MONTH(transactions.date) = MONTH(CURDATE())
           GROUP BY categories.name
           ORDER BY total DESC""",
        (user_id,),
    )

    biggest = 0
    for row in rows:
        row["total"] = float(row["total"])
        if row["total"] > biggest:
            biggest = row["total"]

    for row in rows:
        row["percent"] = round(row["total"] / biggest * 100)
        row["total_text"] = format_money(row["total"])

    return rows


def get_budget_limit(user_id):
    # Returns the monthly budget of the user, or None if there is no budget yet
    row = get_one("SELECT monthly_limit FROM budgets WHERE user_id = %s", (user_id,))
    if row is None:
        return None
    return float(row["monthly_limit"])


def calculate_percent(expenses, budget_limit):
    # How many percent of the budget is used
    if budget_limit is None:
        return 0
    return round(expenses / budget_limit * 100)


def check_transaction_form(form):
    # Checks the form on the Add and Edit pages.
    # Returns "" if everything is fine. If not, returns a text that says what is wrong.

    try:
        amount = float(form["amount"])
    except ValueError:
        return "Amount must be a number."

    # The database column holds up to 99 999 999.99, so we stop big numbers here.
    # Writing it this way also catches "nan" and "inf".
    if not (amount > 0 and amount <= 10000000):
        return "Amount must be between 0.01 and 10 000 000 kr."

    if form["type"] != "income" and form["type"] != "expense":
        return "Pick income or expense."

    category = get_one("SELECT id FROM categories WHERE id = %s", (form["category_id"],))
    if category is None:
        return "Pick a category."

    try:
        datetime.datetime.strptime(form["date"], "%Y-%m-%d")
    except ValueError:
        return "That date is not valid."

    return ""


# =====================================================
# REGISTER, LOG IN, LOG OUT
# =====================================================

@app.route("/register", methods=["GET", "POST"])
def register():
    # On POST, validate and create the account; on GET, show the registration form.
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"]
        confirm = request.form["confirm"]

        if len(username) < 3 or len(username) > 30:
            flash("Username must be 3 to 30 characters.")
            return redirect("/register")

        # Only letters, numbers and _ are allowed in a username
        if not username.replace("_", "").isalnum():
            flash("Username can only have letters, numbers and _")
            return redirect("/register")

        if len(password) < 8:
            flash("Password must be at least 8 characters.")
            return redirect("/register")

        if password != confirm:
            flash("The two passwords are not the same.")
            return redirect("/register")

        old_user = get_one("SELECT id FROM users WHERE username = %s", (username,))
        if old_user is not None:
            flash("That username is already taken.")
            return redirect("/register")

        # We never save the real password. We save a scrambled version (a hash).
        password_hash = generate_password_hash(password)

        run_command(
            "INSERT INTO users (username, password_hash) VALUES (%s, %s)",
            (username, password_hash),
        )
        flash("Account created. You can log in now.")
        return redirect("/login")

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    # On POST, verify credentials and create the session; on GET, show the login form.
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"]

        user = get_one(
            "SELECT id, password_hash FROM users WHERE username = %s",
            (username,),
        )

        if user is not None:
            if check_password_hash(user["password_hash"], password):
                # The password is correct. Remember the user in the session.
                session.clear()
                session["user_id"] = user["id"]
                session["username"] = username
                return redirect("/")

        flash("Wrong username or password.")
        return redirect("/login")

    return render_template("login.html")


@app.route("/logout")
def logout():
    # Remove all session data so the current user is logged out.
    session.clear()
    return redirect("/login")


# =====================================================
# THE PAGES (you must be logged in to see them)
# =====================================================

@app.route("/")
def dashboard():
    if "user_id" not in session:
        return redirect("/login")
    user_id = session["user_id"]

    income, expenses = get_month_totals(user_id)
    budget_limit = get_budget_limit(user_id)
    percent_used = calculate_percent(expenses, budget_limit)

    # The text in the middle of the ring
    if budget_limit is None:
        ring_big = "No budget"
        ring_small = "set yet"
        budget_text = "No budget yet"
    elif expenses > budget_limit:
        ring_big = format_money(expenses - budget_limit)
        ring_small = "over budget"
        budget_text = format_money(budget_limit)
    else:
        ring_big = format_money(budget_limit - expenses)
        ring_small = "left to spend"
        budget_text = format_money(budget_limit)

    # The ring can never be more than 100 percent full
    ring_percent = percent_used
    if ring_percent > 100:
        ring_percent = 100

    # The ring turns orange when the user is over budget
    ring_color = "var(--main)"
    if percent_used >= 100:
        ring_color = "var(--warning-text)"

    # The warning box at the top of the page
    warning_text = ""
    if budget_limit is not None:
        if percent_used >= 100:
            warning_text = "You are over your budget this month."
        elif percent_used >= 80:
            warning_text = "You have used " + str(percent_used) + "% of your budget."

    return render_template(
        "dashboard.html",
        month_name=datetime.date.today().strftime("%B"),
        income_text=format_money(income),
        expenses_text=format_money(expenses),
        balance_text=format_money(income - expenses),
        has_budget=budget_limit is not None,
        budget_text=budget_text,
        percent_used=percent_used,
        ring_big=ring_big,
        ring_small=ring_small,
        ring_percent=ring_percent,
        ring_color=ring_color,
        warning_text=warning_text,
        categories=get_category_totals(user_id),
        recent=get_transactions(user_id, 5),
    )


@app.route("/transactions")
def transactions():
    # Require login and pass a list of recent transaction records to the template.
    if "user_id" not in session:
        return redirect("/login")

    return render_template(
        "transactions.html",
        transactions=get_transactions(session["user_id"], 200),
    )


@app.route("/add", methods=["GET", "POST"])
def add():
    # Require login, validate submitted data, and save a new transaction.
    if "user_id" not in session:
        return redirect("/login")

    if request.method == "POST":
        error = check_transaction_form(request.form)
        if error != "":
            flash(error)
            return redirect("/add")

        description = request.form["description"].strip()[:200]

        run_command(
            """INSERT INTO transactions (user_id, category_id, type, amount, description, date)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            (
                session["user_id"],
                request.form["category_id"],
                request.form["type"],
                request.form["amount"],
                description,
                request.form["date"],
            ),
        )
        flash("Transaction saved.")
        return redirect("/")

    return render_template(
        "add.html",
        categories=get_categories(),
        today=datetime.date.today().isoformat(),
    )


@app.route("/edit/<int:transaction_id>", methods=["GET", "POST"])
def edit(transaction_id):
    # Load only the current user's transaction and update it after validation.
    if "user_id" not in session:
        return redirect("/login")
    user_id = session["user_id"]

    # "AND user_id = ..." means you can only open your own transactions
    transaction = get_one(
        """SELECT id, category_id, type, amount, description, date
           FROM transactions
           WHERE id = %s AND user_id = %s""",
        (transaction_id, user_id),
    )
    if transaction is None:
        flash("That transaction was not found.")
        return redirect("/transactions")

    if request.method == "POST":
        error = check_transaction_form(request.form)
        if error != "":
            flash(error)
            return redirect("/edit/" + str(transaction_id))

        description = request.form["description"].strip()[:200]

        run_command(
            """UPDATE transactions
               SET category_id = %s, type = %s, amount = %s, description = %s, date = %s
               WHERE id = %s AND user_id = %s""",
            (
                request.form["category_id"],
                request.form["type"],
                request.form["amount"],
                description,
                request.form["date"],
                transaction_id,
                user_id,
            ),
        )
        flash("Transaction updated.")
        return redirect("/transactions")

    return render_template(
        "edit.html",
        transaction=transaction,
        categories=get_categories(),
    )


@app.route("/delete/<int:transaction_id>", methods=["POST"])
def delete(transaction_id):
    # Require login and delete only a transaction owned by the current user.
    if "user_id" not in session:
        return redirect("/login")

    # "AND user_id = ..." means you can only delete your own transactions
    run_command(
        "DELETE FROM transactions WHERE id = %s AND user_id = %s",
        (transaction_id, session["user_id"]),
    )
    flash("Transaction deleted.")
    return redirect("/transactions")


@app.route("/budget", methods=["GET", "POST"])
def budget():
    # Require login, save a submitted monthly limit, or show the budget form.
    if "user_id" not in session:
        return redirect("/login")
    user_id = session["user_id"]

    if request.method == "POST":
        try:
            limit = float(request.form["limit"])
        except ValueError:
            limit = 0

        if not (limit > 0 and limit <= 10000000000):
            flash("The budget must be between 1 and 10 000 000 000 kr.")
            return redirect("/budget")

        # If the user already has a budget, update it. If not, create it.
        run_command(
            """INSERT INTO budgets (user_id, monthly_limit) VALUES (%s, %s)
               ON DUPLICATE KEY UPDATE monthly_limit = %s""",
            (user_id, limit, limit),
        )
        flash("Budget saved.")
        return redirect("/")

    income, expenses = get_month_totals(user_id)
    budget_limit = get_budget_limit(user_id)

    # The number that is already in the box when the page opens
    limit_value = ""
    if budget_limit is not None:
        limit_value = str(int(budget_limit))

    return render_template(
        "budget.html",
        has_budget=budget_limit is not None,
        limit_value=limit_value,
        expenses_text=format_money(expenses),
        percent_used=calculate_percent(expenses, budget_limit),
    )

# =====================================================
# NEWS PAGE
# =====================================================

@app.route("/news")
def news():
    if "user_id" not in session:
        return redirect("/login")

    # The ticker is the short name of a stock, like AAPL. It can be empty.
    ticker = request.args.get("ticker", "").strip().upper()

    articles = []
    error = ""

    # The key is in the .env file. It is never written in the code.
    parameters = {"limit": 20, "apiKey": os.getenv("MASSIVE_API_KEY", "")}
    if ticker != "":
        parameters["ticker"] = ticker

    try:
        response = requests.get(
            "https://api.massive.com/v2/reference/news",
            params=parameters,
            timeout=10,
        )
        if response.status_code == 200:
            articles = response.json().get("results", [])
        else:
            error = "The news service answered with error " + str(response.status_code) + "."
    except (requests.RequestException, ValueError):
        error = "Could not get the news. Try again in a minute."

    return render_template("news.html", articles=articles, ticker=ticker, error=error)


# =====================================================
# STOCKS PAGE
# =====================================================
 
# The prices are saved here for 5 minutes, so we do not ask Massive too often.
stock_cache = {}
 
POPULAR_STOCKS = ["AAPL", "MSFT", "NVDA", "TSLA", "AMZN", "GOOGL", "META"]
 
 
def ticker_is_ok(ticker):
    # A ticker is 1 to 10 characters: capital letters, numbers, a dot or a dash (like BRK.B)
    allowed = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.-"
 
    if len(ticker) < 1 or len(ticker) > 10:
        return False
 
    for letter in ticker:
        if letter not in allowed:
            return False
 
    return True
 
 
def format_price(number):
    # 123.456 becomes "123.46"
    return "{:.2f}".format(number)
 
 
def short_number(number):
    # 5200000 becomes "5.2M"
    if number >= 1000000000:
        return "{:.1f}B".format(number / 1000000000)
    if number >= 1000000:
        return "{:.1f}M".format(number / 1000000)
    if number >= 1000:
        return "{:.1f}K".format(number / 1000)
    return str(int(number))
 
 
def get_stock_days(ticker):
    # Returns two things: a list of days (oldest first), and an error text ("" if all is fine).
 
    # The key is in the .env file. It is never written in the code.
    api_key = os.getenv("MASSIVE_API_KEY", "")
    if api_key == "":
        return [], "The key is missing. Add MASSIVE_API_KEY to the .env file."
 
    # Use the saved prices if they are less than 5 minutes old
    if ticker in stock_cache:
        saved_time, saved_days = stock_cache[ticker]
        if time.time() - saved_time < 300:
            return saved_days, ""
 
    # We ask for the last 60 days. That is about 40 trading days (no weekends or holidays).
    today = datetime.date.today()
    start = today - datetime.timedelta(days=60)
    url = "https://api.massive.com/v2/aggs/ticker/" + ticker + "/range/1/day/" + str(start) + "/" + str(today)
 
    parameters = {"adjusted": "true", "sort": "asc", "limit": 120, "apiKey": api_key}
 
    # We never show the real error text to the user, because it can contain the key.
    try:
        response = requests.get(url, params=parameters, timeout=10)
    except requests.RequestException:
        return [], "Could not reach the price service. Try again in a minute."
 
    if response.status_code == 401 or response.status_code == 403:
        return [], "The price service did not accept the key. Check MASSIVE_API_KEY and your plan."
    if response.status_code == 429:
        return [], "Too many requests. Wait a minute and try again."
    if response.status_code != 200:
        return [], "The price service had a problem (error " + str(response.status_code) + ")."
 
    try:
        data = response.json()
    except ValueError:
        return [], "The price service sent something we could not read."
 
    # Every "bar" is one day: o = open, h = high, l = low, c = close, v = volume, t = time
    days = []
    for bar in data.get("results") or []:
        try:
            moment = datetime.datetime.fromtimestamp(bar["t"] / 1000, datetime.timezone.utc)
            day = {
                "date": moment.strftime("%Y-%m-%d"),
                "open": float(bar["o"]),
                "high": float(bar["h"]),
                "low": float(bar["l"]),
                "close": float(bar["c"]),
                "volume": float(bar.get("v") or 0),
            }
        except (KeyError, TypeError, ValueError, OverflowError, OSError):
            continue
        days.append(day)
 
    if len(days) == 0:
        return [], "No prices found for " + ticker + ". Check the ticker."
 
    stock_cache[ticker] = (time.time(), days)
    return days, ""
 
 
@app.route("/stocks")
def stocks():
    if "user_id" not in session:
        return redirect("/login")
 
    ticker = request.args.get("ticker", "AAPL").strip().upper()
    if ticker == "":
        ticker = "AAPL"
 
    days = []
    error = ""
 
    if not ticker_is_ok(ticker):
        error = "That ticker does not look right. Use letters, like AAPL."
    else:
        days, error = get_stock_days(ticker)
 
    # These are used by the page. They stay empty if there is no data.
    latest = None
    change_text = "-"
    change_up = True
    points = ""
    chart_count = 0
    chart_start = ""
    chart_end = ""
    chart_low = ""
    chart_high = ""
    rows = []
 
    if len(days) > 0:
        last = days[-1]
        latest = {
            "date": last["date"],
            "close_text": format_price(last["close"]),
            "high_text": format_price(last["high"]),
            "low_text": format_price(last["low"]),
            "volume_text": short_number(last["volume"]),
        }
 
        # How much did the price change since the day before?
        if len(days) > 1 and days[-2]["close"] > 0:
            change = last["close"] - days[-2]["close"]
            percent = change / days[-2]["close"] * 100
 
            sign = "+"
            if change < 0:
                sign = "-"
 
            change_text = sign + format_price(abs(change)) + " (" + sign + format_price(abs(percent)) + "%)"
            change_up = change >= 0
 
        # The chart. The picture is 600 wide and 160 high.
        # We turn every closing price into a point (x, y) on the picture.
        chart_days = days[-30:]
        closes = []
        for day in chart_days:
            closes.append(day["close"])
 
        low = min(closes)
        high = max(closes)
        spread = high - low
        count = len(closes)
 
        point_list = []
        for i in range(count):
            x = 300
            if count > 1:
                x = i * 600 / (count - 1)
 
            y = 80
            if spread > 0:
                # A high price goes near the top (a small y)
                y = 150 - (closes[i] - low) / spread * 140
 
            point_list.append(str(round(x, 1)) + "," + str(round(y, 1)))
 
        if count > 1:
            points = " ".join(point_list)
            chart_count = count
            chart_start = chart_days[0]["date"]
            chart_end = chart_days[-1]["date"]
            chart_low = format_price(low)
            chart_high = format_price(high)
 
        # The list of the latest 10 days, newest first
        for day in reversed(days[-10:]):
            rows.append({
                "date": day["date"],
                "open_text": format_price(day["open"]),
                "high_text": format_price(day["high"]),
                "low_text": format_price(day["low"]),
                "close_text": format_price(day["close"]),
                "volume_text": short_number(day["volume"]),
            })
 
    return render_template(
        "stocks.html",
        ticker=ticker,
        error=error,
        popular=POPULAR_STOCKS,
        latest=latest,
        change_text=change_text,
        change_up=change_up,
        points=points,
        chart_count=chart_count,
        chart_start=chart_start,
        chart_end=chart_end,
        chart_low=chart_low,
        chart_high=chart_high,
        rows=rows,
    )

# =====================================================
# START THE WEBSITE
# =====================================================

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)