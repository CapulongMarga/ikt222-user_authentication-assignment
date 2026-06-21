import sqlite3
import pathlib

from flask import (
    Flask,
    request,
    redirect,
    url_for,
    render_template_string,
    g,
    session,
    flash
)

from auth_database import (
    setup_auth_database,
    create_user,
    find_user_by_username,
    find_user_by_email,
    verify_password,
    log_login_attempt,
    log_last_login,
)


DATABASE_LOCATION = pathlib.Path(__file__).parent / "posts.db"

app = Flask(__name__)
app.config['SECRET_KEY'] = 'dev-secret-for-demo-only'

def get_database():
    db = getattr(g, '_database', None)
    if db is None:
        db = g._database = sqlite3.connect(str(DATABASE_LOCATION))
        db.row_factory = sqlite3.Row
    return db

def close_database(exception):
    db = getattr(g, '_database', None)
    if db is not None:
        db.close()

def initialize_database():
    db = sqlite3.connect(str(DATABASE_LOCATION))
    cur = db.cursor()
    cur.execute('''
        CREATE TABLE IF NOT EXISTS posts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            content TEXT NOT NULL
        )
    ''')
    db.commit()
    db.close()


INDEX_PAGE = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Blabble</title>

  <link href="https://fonts.googleapis.com/css2?family=Playfair+Display:wght@700;900&display=swap" rel="stylesheet">

   <style>
    html,body { height:100%; margin:0; }
    body{
      font-family: Inter, system-ui, -apple-system, "Segoe UI", Roboto, Arial, sans-serif;
      min-height:100vh;
      background-image: url('{{ url_for("static", filename="bg.jpg") }}'), linear-gradient(135deg,#f5f7fa,#dfe9f3);
      background-size: cover;
      background-position: center;
      background-repeat: no-repeat;
      color: #fff;
      position: relative;
      overflow: hidden;
    }

    .overlay {
      position: absolute;
      inset: 0;
      background: linear-gradient(to bottom, rgba(0,0,0,0.08) 0%, rgba(0,0,0,0.5) 65%);
      z-index: 0;
      pointer-events: none;
    }

    h1.app-title{
      position: absolute;
      top: 6%;                
      left: 50%;
      transform: translateX(-50%);
      margin: 0;
      z-index: 2;
      font-family: 'Playfair Display', serif;
      font-weight: 900;
      font-size: 72px;        
      color: #ffd9c3;         
      letter-spacing: -1px;
      text-shadow: 0 6px 18px rgba(0,0,0,0.45);
    }

    .card{
      position: absolute;
      top: 28%;               
      left: 50%;
      transform: translateX(-50%);
      z-index: 2;
      width: min(760px, 92%);
      text-align: center;
      padding: 28px 36px;
      border-radius: 14px;
      background: rgba(0,0,0,0.18);   
      backdrop-filter: blur(4px);
      box-shadow: 0 12px 40px rgba(0,0,0,0.35);
    }

    ul.options { list-style:none; padding:0; margin: 8px 0 18px; }
    ul.options li { margin: 18px 0; }

    a.option {
      display:inline-block;
      text-decoration:none;
      color: #ffd9c3;
      font-size: 26px;
      font-weight: 600;
      padding: 8px 14px;
      border-radius: 8px;
      transition: transform .12s ease, background .12s ease;
    }
    a.option:hover { transform: translateY(-4px); background: rgba(255,255,255,0.04); }

    .tagline {
      margin-top: 10px;
      color: #f1c2a6;
      font-size: 18px;
      letter-spacing: 1px;
    }

    .home-link { margin-top: 18px; display:block; color: rgba(255,255,255,0.85); text-decoration:none; font-size:14px; }
    .home-link:hover { text-decoration:underline; }

    @media (max-width:600px){
      h1.app-title { font-size:40px; top:4%; }
      .card { top: 22%; padding:20px; }
      a.option { font-size:20px; }
    }
  </style>
</head>
<body>
  <div class="overlay"></div>

  <h1 class="app-title">BLABBLE</h1>

  <div class="card">
  {% if session.get("user_id") %}
    <p style="color:#ffd9c3;">You are logged in as <strong>{{ session_user['username'] }}</strong></p>
    <p><a class="option" href="{{ url_for('logout') }}">Logout</a></p>
  {% else %}
    <p><a class="option" href="{{ url_for('login') }}">Login</a> | <a class="option" href="{{ url_for('register') }}">Register</a></p>
  {% endif %}

    <ul class="options">
      <li><a class="option" href="{{ url_for('drop_blabble') }}">Drop a Blabble</a></li>
      <li><a class="option" href="{{ url_for('posts_vulnerable') }}">See what's blabbling (VULNERABLE)</a></li>
      <li><a class="option" href="{{ url_for('posts_safe') }}">See what's blabbling (SAFE)</a></li>
    </ul>

    <div class="tagline">The Great Outdoors</div>

    <a class="home-link" href="{{ url_for('index') }}">Refresh / Home</a>
  </div>
</body>
</html>
"""


CREATE_POST_PAGE = """<!doctype html>
<title>Blabble away!</title>
<h1>Blabble away!</h1>
<form method="post">
  Title:<br><input name="title" required maxlength="200" style="width:400px"><br><br>
  Content (HTML allowed):<br><textarea name="content" rows="6" cols="80" required></textarea><br><br>
  <button type="submit">Submit</button>
</form>
<p><a href="{{ url_for('index') }}">Back</a></p>
"""

VULNERABLE_PAGE = """<!doctype html>
<title>Blabbles (VULNERABLE)</title>
<h1>Blabbles (VULNERABLE)</h1>
<p style="color:darkred;">Warning: This page is unprotected.</p>
<ul>
{% for post in posts %}
  <li><strong>{{ post['title'] }}</strong> — <small><a href="{{ url_for('delete_post', post_id=post['id']) }}">Delete</a></small><br>
      <div>{{ post['content'] | safe }}</div>
      <hr>
  </li>
{% else %}
  <li>Be the first to blabble :)</li>
{% endfor %}
</ul>
<p><a href="{{ url_for('index') }}">Home</a></p>
"""

SAFE_PAGE = """<!doctype html>
<title>Blabbles (SAFE)</title>
<h1>Blabbles (SAFE)</h1>
<p style="color:green;">This page is protected: XSS is blocked.</p>
<ul>
{% for post in posts %}
  <li><strong>{{ post['title'] }}</strong> — <small><a href="{{ url_for('delete_post', post_id=post['id']) }}">Delete</a></small><br>
      <div>{{ post['content'] }}</div>
      <hr>
  </li>
{% else %}
  <li>Be the first to blabble :)</li>
{% endfor %}
</ul>
<p><a href="{{ url_for('index') }}">Home</a></p>
"""

REGISTER_PAGE = """<!doctype html>
<title>Register</title>
<h1>Register a new account</h1>

{% with msgs = get_flashed_messages(with_categories=true, category_filter=['register']) %}
  {% if msgs %}
    <ul>
      {% for cat, msg in msgs %}
        <li><strong>{{ cat|title }}:</strong> {{ msg }}</li>
      {% endfor %}
    </ul>
  {% endif %}
{% endwith %}

<form method="post">
  <label>Username</label><br>
  <input name="username" required maxlength="50"><br><br>

  <label>Email</label><br>
  <input name="email" maxlength="200"><br><br>

  <label>Password</label><br>
  <input name="password" type="password" required minlength="8" maxlength="72"><br><br>

  <button type="submit">Create My Account</button>
</form>
<p><a href="{{ url_for('index') }}">Back</a></p>
"""

LOGIN_PAGE = """<!doctype html>
<title>Login</title>
<h1>Login</h1>

{% with msgs = get_flashed_messages(with_categories=true, category_filter=['login']) %}
  {% if msgs %}
    <ul>
      {% for cat, msg in msgs %}
        <li><strong>{{ cat|title }}:</strong> {{ msg }}</li>
      {% endfor %}
    </ul>
  {% endif %}
{% endwith %}


<form method="post">
  <label>Username</label><br>
  <input name="username" required maxlength="50"><br><br>

  <label>Password</label><br>
  <input name="password" type="password" required maxlength="72"><br><br>

  <button type="submit">Access Account</button>
</form>
<p><a href="{{ url_for('index') }}">Back</a></p>
"""



app.teardown_appcontext(close_database)


@app.route('/')
def index():
    user = None
    if "user_id" in session:
        con = get_database()
        user = con.execute("SELECT * FROM users WHERE id = ?", (session["user_id"],)).fetchone()
    return render_template_string(INDEX_PAGE, session_user=user)

@app.route('/drop_blabble', methods=['GET', 'POST'])
def drop_blabble():
    if request.method == 'POST':
        title = request.form['title']
        content = request.form['content']
        db = get_database()
        cur = db.cursor()
        cur.execute('INSERT INTO posts (title, content) VALUES (?, ?)', (title, content))
        db.commit()
        return redirect(url_for('posts_vulnerable'))
    return render_template_string(CREATE_POST_PAGE)

@app.route('/posts_vulnerable')
def posts_vulnerable():
    cur = get_database().cursor()
    cur.execute('SELECT id, title, content FROM posts ORDER BY id DESC')
    posts = cur.fetchall()
    return render_template_string(VULNERABLE_PAGE, posts=posts)

@app.route('/posts_safe')
def posts_safe():
    cur = get_database().cursor()
    cur.execute('SELECT id, title, content FROM posts ORDER BY id DESC')
    posts = cur.fetchall()
    return render_template_string(SAFE_PAGE, posts=posts)

@app.route('/delete/<int:post_id>')
def delete_post(post_id):
    cur = get_database().cursor()
    cur.execute('DELETE FROM posts WHERE id = ?', (post_id,))
    get_database().commit()
    return redirect(url_for('index'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = (request.form.get('username') or '').strip()
        email    = (request.form.get('email') or '').strip() or None  # optional email
        password = request.form.get('password') or ''

        if len(username) < 3:
            flash('Please choose a longer username.', 'register')
            return render_template_string(REGISTER_PAGE)

        if not (8 <= len(password) <= 72):
            flash('Password should be at least 8 characters.', 'register')
            return render_template_string(REGISTER_PAGE)

        if find_user_by_username(username):
            flash('Whoops! That  username is already taken. Choose a more unique one!', 'register')
            return render_template_string(REGISTER_PAGE)

        if email and find_user_by_email(email):
            flash('Seems like this email address is already linked to another account.', 'register')
            return render_template_string(REGISTER_PAGE)

        create_user(username, email, password)
        flash('You are good to go! Please log in to continue.', 'login')
        return redirect(url_for('login'))

    return render_template_string(REGISTER_PAGE)

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"]

        user = find_user_by_username(username)
        if not user:
            flash("There is no match for that username and password. Please try again.", "login")
            log_login_attempt(None, username, request.remote_addr, False)
            return redirect(url_for("login"))

        if not verify_password(password, user["password_hash"]):
            flash("There is no match for that username and password. Please try again.", "login")
            log_login_attempt(user["id"], username, request.remote_addr, False)
            return redirect(url_for("login"))

        log_login_attempt(user["id"], username, request.remote_addr, True)
        log_last_login(user["id"])
        session["user_id"] = user["id"]
        return redirect(url_for("index"))

    return render_template_string(LOGIN_PAGE)


@app.route("/logout")
def logout():
    session.pop("user_id", None)
    flash("See you again soon!", "info")
    return redirect(url_for("index"))



if __name__ == '__main__':
    initialize_database()
    setup_auth_database()
    app.run(debug=True)