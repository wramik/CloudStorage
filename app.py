from flask import Flask, render_template, request, session, redirect, url_for, send_from_directory, flash
import sqlite3, os
import zipfile
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from werkzeug.exceptions import RequestEntityTooLarge



app = Flask(__name__)
app.secret_key = os.environ.get("SCSCSCSCSCSC", "dev-secret")
app.config['MAX_CONTENT_LENGTH'] = 150 * 1024 * 1024
ALLOWED_EXTENSIONS = {'jpg', 'png', 'jpeg', 'gif', 'pdf', 'txt', 'zip', 'md', 'mp4'}

def get_zip_preview(path):
    try:
        with zipfile.ZipFile(path, 'r') as zip_ref:
            file_list = zip_ref.namelist()[:5]
            if len(zip_ref.namelist()) > 5:
                file_list.append('...')
            return file_list
    except:
        return ["Невозможно открыть архив"]


@app.errorhandler(RequestEntityTooLarge)
def filesizelimit(e):
    return render_template("panel.html", error="Файл слишком большой (лимит: 150 мегабайт)")


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def get_db():
    return sqlite3.connect("users.db")


@app.route("/index")
@app.route("/")
def index():
    conn =get_db()
    cur = conn.cursor()
    cur.execute("SELECT title, text, created_at FROM news ORDER BY created_at DESC")
    news = cur.fetchall()
    conn.close()
    return render_template('index.html', news=news)


@app.route("/addnews", methods=["POST"])
def news():
    if "user" in session and session.get("role") == "admin":
        title = request.form['title']
        text = request.form['text']

        conn = get_db()
        cur = conn.cursor()
        cur.execute("INSERT into news (title, text) VALUES (?, ?)", (title,text))
        conn.commit()

        news = cur.execute("SELECT * FROM news ORDER BY created_at DESC").fetchall()
        conn.close()
        conn.close()



        flash("Новость успешно добавлена", "success")
        return render_template("admin/_news_select.html", news=news)
    else:
        return redirect("/")


@app.route("/removenews", methods=["POST"])
def removenews():
    if "user" in session and session.get("role") == "admin":

        news_id = request.form.get("news_id")

        conn = get_db()
        cur = conn.cursor()
        cur.execute("DELETE FROM news WHERE id = ?", (news_id, ))
        conn.commit()
        news = cur.execute("SELECT * FROM news ORDER BY created_at DESC").fetchall()
        conn.close()
        flash("Новость удалена", "danger")
        return render_template("admin/_news_select.html", news=news)
    else:
        return redirect("/")


@app.route("/auth", methods=["GET", "POST"])
def auth():
    if request.method == "POST":
        action = request.form.get("action")

        conn = get_db()
        cursor = conn.cursor()

        if action == "login":
            email = request.form.get("auth_email", "").strip().lower()
            password = request.form.get("auth_pass", "")

            cursor.execute(
                "SELECT password, role FROM users WHERE email = ?",
                (email,)
            )
            row = cursor.fetchone()
            conn.close()

            if row and check_password_hash(row[0], password):
                session["user"] = email
                session["role"] = row[1]

                os.makedirs(f"user_data/{email}", exist_ok=True)
                flash("Вы успешно вошли", "success")
                return redirect(url_for("panel"))

            flash("Неверный email или пароль", "danger")
            return redirect("/auth")

        # ---------- РЕГИСТРАЦИЯ ----------
        elif action == "register":
            email = request.form.get("reg_email", "").strip().lower()
            password = request.form.get("reg_pass", "")

            if len(password) < 6:
                flash("Пароль должен быть не короче 6 символов", "danger")
                return redirect("/auth")

            if "@" not in email:
                flash("Некорректный email", "danger")
                return redirect("/auth")

            hashed = generate_password_hash(password)

            try:
                cursor.execute(
                    "INSERT INTO users (email, password) VALUES (?, ?)",
                    (email, hashed)
                )
                conn.commit()
            except sqlite3.IntegrityError:
                flash("Email уже используется", "danger")
                conn.close()
                return redirect("/auth")

            conn.close()
            os.makedirs(f"user_data/{email}", exist_ok=True)
            session["user"] = email
            session["role"] = "user"
            return redirect("/panel")

    return render_template("auth.html")


@app.route("/panel")
def panel():
    if "user" not in session:
        return redirect("/auth")

    page = int(request.args.get("page", 1))
    per_page = 9
    offset = (page - 1) * per_page

    email = session["user"]
    user_dir = os.path.join("user_data", email)
    os.makedirs(user_dir, exist_ok=True)

    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM files WHERE user_email = ?", (email,))
    total = cur.fetchone()[0]

    sorting = request.args.get("sorting", "uploaded_at DESC")
    allowed_sort = {
        "uploaded_at": "uploaded_AT DESC",
        "filesize": "filesize DESC"
    }

    order_by = allowed_sort.get(sorting, "uploaded_at DESC")

    cur.execute(f"SELECT filename, filesize, uploaded_at FROM files WHERE user_email = ? ORDER BY {order_by} LIMIT ? OFFSET ?",
                (email, per_page, offset))
    files = cur.fetchall()
    conn.close()

    total_pages = (total + per_page - 1) // per_page

    file_previews = []
    for filename, filesize, uploaded_at in files:
        ext = filename.rsplit('.', 1)[-1].lower() if '.' in filename else ''
        preview_text = ""
        if ext in ['txt', 'md']:
            try:
                with open(os.path.join(user_dir, filename), 'r', encoding='utf-8') as f:
                    preview_text = f.read(500)
            except:
                preview_text = "невозможно прочитать файл"
        elif ext == "zip":
            preview_text = get_zip_preview(os.path.join(user_dir, filename))
        file_previews.append({
            "filename": filename,
            "filesize": filesize,
            "uploaded_at": uploaded_at,
            "ext": ext,
            "preview": preview_text
        })

    if request.headers.get("HX-Request"):
        return render_template("partials/files_block.html",
                               files=file_previews,
                               page=page,
                               total_pages=total_pages,
                               sorting=sorting)

    return render_template("panel.html", files=file_previews ,page=page, total_pages=total_pages, sorting=sorting)

@app.route("/preview/<filename>")
def preview_file(filename):
    if "user" not in session:
        return redirect("/auth")

    email = session["user"]
    filename = secure_filename(filename)
    user_dir = os.path.join("user_data", email)
    path = os.path.join(user_dir, filename)

    if not os.path.exists(path):
        return "Файл не найден", 404

    return send_from_directory(user_dir, filename)

@app.route("/logout")
def logout():
    session.pop("user", None)
    return redirect("/")


@app.route("/upload", methods=["POST"])
def upload():
    if "user" not in session:
        return redirect("/auth")

    file = request.files.get("file")
    if not file or file.filename == "":
        return redirect("/panel")

    if not allowed_file(file.filename):
        flash("Недопустимый формат файла", "danger")
        return redirect("/panel")

    filename = secure_filename(file.filename)
    email = session["user"]
    user_dir = os.path.join("user_data", email)
    os.makedirs(user_dir, exist_ok=True)
    save_path = os.path.join(user_dir, filename)

    file.save(save_path)

    filesize = os.path.getsize(save_path)
    conn = get_db()
    cur = conn.cursor()
    cur.execute("INSERT INTO files (user_email, filename, filesize) VALUES (?, ?, ?)", (email, filename, filesize))
    conn.commit()
    conn.close()

    flash("Файл успешно загружен", "success")
    return redirect("/panel")


@app.route("/download/<filename>")
def download_file(filename):
    if "user" not in session:
        return redirect("/auth")

    email = session["user"]
    filename = secure_filename(filename)
    user_dir = os.path.join("user_data", email)

    return send_from_directory(user_dir, filename, as_attachment=True)


@app.route("/delete/<filename>")
def delete_file(filename):
    if "user" not in session:
        return redirect("/auth")
    email = session["user"]
    filename = secure_filename(filename)
    user_dir = os.path.join("user_data", email)
    path = os.path.join(user_dir, filename)

    if os.path.exists(path):
        os.remove(path)
        conn = get_db()
        cur = conn.cursor()
        cur.execute("DELETE FROM files WHERE user_email = ? and filename = ?", (email, filename))
        conn.commit()
        conn.close()
# TODO: adapt code for HTMX
    return redirect("/panel")


@app.route("/admin")
def admin():
    if "user" not in session:
        return redirect("/auth")

    if session.get("role") != "admin":
        return "Доступ запрещен", 403

    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT email, role FROM users")
    users = cur.fetchall()

    cur.execute("SELECT id, title FROM news")
    news = cur.fetchall()
    conn.close()

    return render_template("admin.html", users=users, news=news)


@app.route("/admin/delete/<email>")
def admin_delete_user(email):
    if session.get("role") != "admin":
        return "Доступ запрещен", 403

    conn = get_db()
    cur = conn.cursor()
    cur.execute("DELETE FROM users WHERE email = ?", (email,))
    conn.commit()
    conn.close()

    return redirect("/admin")


@app.route("/admin/make_admin/<email>")
def admin_make_admin(email):
    if session.get("role") != "admin":
        return "Доступ запрещен", 403

    conn = get_db()
    cur = conn.cursor()
    cur.execute("UPDATE users SET role='admin' WHERE email = ?", (email,))
    conn.commit()
    conn.close()
    return redirect("/admin")


@app.route("/admin/make_user/<email>")
def admin_make_user(email):
    if session.get("role") != "admin":
        return "Access restricted", 403

    conn = get_db()
    cur = conn.cursor()
    cur.execute("UPDATE users SET role='user' WHERE email = ?", (email,))
    conn.commit()
    conn.close()
    return redirect("/admin")

@app.route("/profile")
def profile():
    if "user" not in session:
        return redirect("/auth")

    return render_template("profile.html")


@app.route("/profile/change_password", methods=["GET", "POST"])
def change_password():
    if "user" not in session:
        return redirect("/auth")
    if request.method == "POST":
        email = session["user"]
        new_password = request.form.get("new_password", "")
        hashed = generate_password_hash(new_password)
        conn = get_db()
        cur = conn.cursor()
        cur.execute("UPDATE users SET password = ? WHERE email = ?", (hashed, email))
        conn.commit()
        conn.close()
        flash("Пароль успешно изменен", "success")
        return render_template("profile.html")



if __name__ == '__main__':
    app.run(debug=True)
