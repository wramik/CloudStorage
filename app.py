import base64
import io
import mimetypes
import tempfile
import cv2
from flask import Flask, render_template, request, session, redirect, url_for, send_from_directory, make_response, flash, send_file
import os
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from create_db import db, File, Folder, User
from PIL import Image
import pefile
import imageio.v3 as iio
from sqlalchemy import func


app = Flask(__name__)
app.secret_key = os.environ.get("SCSCSCSCSCSC", "dev-secret")
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///users.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db.init_app(app)





# @app.route("/admin")
# def admin():
#     if "user" not in session:
#         return redirect("/auth")
#
#     if session.get("role") != "admin":
#         return "Доступ запрещен", 403
#
#     conn = get_db()
#     cur = conn.cursor()
#     cur.execute("SELECT email, role FROM users")
#     users = cur.fetchall()
#
#     cur.execute("SELECT id, title FROM news")
#     news = cur.fetchall()
#     conn.close()
#
#     return render_template("admin.html", users=users, news=news)
#
#
# @app.route("/admin/delete/<email>")
# def admin_delete_user(email):
#     if session.get("role") != "admin":
#         return "Доступ запрещен", 403
#
#     conn = get_db()
#     cur = conn.cursor()
#     cur.execute("DELETE FROM users WHERE email = ?", (email,))
#     conn.commit()
#     conn.close()
#
#     return redirect("/admin")
#
#
# @app.route("/admin/make_admin/<email>")
# def admin_make_admin(email):
#     if session.get("role") != "admin":
#         return "Доступ запрещен", 403
#
#     conn = get_db()
#     cur = conn.cursor()
#     cur.execute("UPDATE users SET role='admin' WHERE email = ?", (email,))
#     conn.commit()
#     conn.close()
#     return redirect("/admin")
#
#
# @app.route("/admin/make_user/<email>")
# def admin_make_user(email):
#     if session.get("role") != "admin":
#         return "Access restricted", 403
#
#     conn = get_db()
#     cur = conn.cursor()
#     cur.execute("UPDATE users SET role='user' WHERE email = ?", (email,))
#     conn.commit()
#     conn.close()
#     return redirect("/admin")
#
#
# @app.route("/profile/change_password", methods=["GET", "POST"])
# def change_password():
#     if "user" not in session:
#         return redirect("/auth")
#     if request.method == "POST":
#         email = session["user"]
#         new_password = request.form.get("new_password", "")
#         hashed = generate_password_hash(new_password)
#         conn = get_db()
#         cur = conn.cursor()
#         cur.execute("UPDATE users SET password = ? WHERE email = ?", (hashed, email))
#         conn.commit()
#         conn.close()
#         flash("Пароль успешно изменен", "success")
#         return render_template("profile.html")



def getdata(email, folder_id=None):

    db_folders = Folder.query.filter_by(user_email=email, parent_id=folder_id).all()

    folders = [
        {"id": f.id,
         "name": f.name,
         "type": "folder"
         } for f in db_folders
    ]

    db_files = File.query.filter_by(user_email=email, folder_id=folder_id).all()

    files = [
        {
            "id": f.id,
            "filename": f.filename,
            "filesize": f.filesize,
            "ext": f.filename.rsplit(".", 1)[-1].lower() if '.' in f.filename else '',
            "type": "file"
        } for f in db_files
    ]

    return folders + files

def storage_limit(user):
    limit = 10 * 1024 * 1024 * 1024

    used = db.session.query(func.sum(File.filesize)).filter_by(user_email=user).scalar()
    used = used or 0

    percent = (used/limit) * 100

    return {
        "limit": limit,
        "used": used,
        "percent": min(round(percent, 2), 100),
    }

@app.route("/")
def index():
    if "user" in session:
        response = make_response(redirect(url_for("panel")))
        response.headers["HX-Push-Url"] = "/panel"
        return response

    return render_template("index.html")


images = ["static/img/index_page/img1.svg", "static/img/index_page/img2.svg", "static/img/index_page/img3.svg", "static/img/index_page/img4.svg", "static/img/index_page/img5.svg"]
index1 = 0

# TODO: mig on js

@app.route("/index_logo")
def index_logo():
    global index1
    index1 = (index1 + 1) % len(images)
    return f"<img src='{images[index1]}'>"


@app.route("/auth_new", methods=["POST"])
def auth_new():
    action = request.form.get("action")
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    if not email or not password:
        return "<div style='color:red; padding:20px;'>Заполните все поля</div>"

    # ==================== ЛОГИН ====================
    if action == "auth":

        user = User.query.filter_by(email=email).first()

        if user and check_password_hash(user.password, password):
            session.clear()
            session["user"] = user.email
            session["role"] = user.role

            user_key = generate_unique_key(password)
            session["user_key"] = user_key.decode()

            os.makedirs(f"user_data/{user.email}", exist_ok=True)
            files_list = getdata(user.email)
            response = make_response(render_template("partials/panel_block.html", email=user.email, files=files_list))
            response.headers["HX-Push-Url"] = "/panel"
            return response

        # Ошибка логина
        return """
        <div class="authorization" style="color:red;">
            <h2>Неверный email или пароль</h2>
            <form hx-post="/auth_new" hx-target="#app" hx-swap="innerHTML" hx-push-url="true">
                <input type="email" name="email" placeholder="Email" required>
                <input type="password" name="password" placeholder="Пароль" required>
                <input type="hidden" name="action" value="auth">
                <button type="submit">Войти</button>
            </form>
            <span class="span_getback" hx-get="/" hx-target="#app" hx-swap="innerHTML">← На главную</span>
        </div>
        """

    # ==================== РЕГИСТРАЦИЯ ====================
    elif action == "reg":
        if len(password) < 6 or "@" not in email:
            return """
            <div class="authorization" style="color:red;">
                <h2>Некорректные данные (пароль ≥ 6 символов, email должен содержать @)</h2>
                <form hx-post="/auth_new" hx-target="#app" hx-swap="innerHTML" hx-push-url="true">
                    <input type="email" name="email" placeholder="Email" required>
                    <input type="password" name="password" placeholder="Пароль" required>
                    <input type="hidden" name="action" value="reg">
                    <button type="submit">Зарегистрироваться</button>
                </form>
            </div>
            """

        is_user_exist = User.query.filter_by(email=email).first()
        if is_user_exist:
            return """
          <div class="authorization" style="color:red;">
            <h2>Этот email уже зарегистрирован</h2>
            <form hx-post="/auth_new" hx-target="#app" hx-swap="innerHTML" hx-push-url="true">
                <input type="email" name="email" placeholder="Email" required>
                <input type="password" name="password" placeholder="Пароль" required>
                <input type="hidden" name="action" value="reg">
                <button type="submit">Зарегистрироваться</button>
            </form>
          </div>
          """

        hashed = generate_password_hash(password)

        new_user = User(
            email=email,
            password=hashed,
            role='user'
        )

        try:
            db.session.add(new_user)
            db.session.commit()
        except Exception as e:
            db.session.rollback()
            return f"Error: {e}", 500

        session.clear()
        session["user"] = email
        session["role"] = "user"

        user_key = generate_unique_key(password)
        session["user_key"] = user_key.decode()

        os.makedirs(f"user_data/{email}", exist_ok=True)

        files_list = getdata(email)
        response = make_response(render_template("partials/panel_block.html", email=email, files=files_list))
        response.headers["HX-Push-Url"] = "/panel"
        return response

    return "<div>Ошибка</div>"

@app.route("/auth_window")
def auth_window():
    if "user" in session:
        response = make_response(render_template("partials/panel_block.html", email=session["user"]))
        response.headers["HX-Push-Url"] = "/panel"
        return response

    if request.headers.get("HX-Request"):
        return render_template("partials/auth_window.html")

    return render_template("index.html", show_auth=True)


def generate_unique_key(password, salt=b'static_key_testing'):
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length = 32,
        salt=salt,
        iterations=100000,
    )
    return base64.urlsafe_b64encode(kdf.derive(password.encode()))

@app.route("/panel")
def panel():
    if "user" not in session:
        return redirect("/")

    email = session["user"]
    folder_id = request.args.get("folder_id")
    if folder_id:
        folder_id = int(folder_id)
    else:
        folder_id = None

    os.makedirs(os.path.join("user_data", email), exist_ok=True)


    files_list=getdata(email, folder_id)

    if request.headers.get("HX-Request"):
        return render_template("partials/panel_block.html", email=email, files=files_list, current_folder=folder_id)

    return render_template("index.html", authorized=True, email=email, files=files_list, current_folder=folder_id)


@app.route("/storage")
def storage():
    if "user" not in session:
        return redirect("/")

    email = session["user"]
    folder_id = request.args.get("folder_id")

    session["current_folder"] = folder_id

    files_list = getdata(email, folder_id)

    print(f"DEBUG: Rendering storage with folder_id: {folder_id}")

    target = request.headers.get("HX-target")
    if request.headers.get("HX-Request"):
        if target == "dynamic-files":
            return render_template("partials/files_list.html", files=files_list, current_folder=folder_id)

        if target == "main-display":
            return render_template("partials/storage.html", files=files_list, current_folder=folder_id)

    return render_template("partials/storage.html", files=files_list, current_folder=folder_id)

@app.route("/get_storage")
def get_storage():
    if "user" not in session:
        return "В доступе отказано", 500

    email = session["user"]

    info = storage_limit(email)

    return render_template("partials/limit_bar.html", info=info)


@app.route("/file/<id>")
def file(id):
    if "user" not in session:
        return redirect("/")

    email = session["user"]

    f = File.query.filter_by(id=id, user_email=email).first()

    mime_type, _ = mimetypes.guess_type(f.filename)

    if not mime_type:
        mime_type = "application/octet-stream"

    if f is None:
        return "Доступ запрещен", 403

    print(f.id)
    print(id)

    if request.headers.get("HX-Request"):
        response = make_response(render_template("partials/file_info.html", email=email, file=f, mimetype=mime_type))
        response.headers["HX-Push-Url"] = "/panel"
        return response

    return redirect("/")


@app.route("/create_folder", methods=["POST"])
def create_folder():
    if "user" not in session:
        return redirect("/")

    parent_id = session.get("current_folder")
    name = "Новая папка"
    email = session["user"]

    new_folder = Folder(name=name, user_email=email, parent_id=parent_id)
    db.session.add(new_folder)
    db.session.commit()

    files_list = getdata(email, parent_id)

    return render_template("partials/files_list.html", files=files_list, current_folder=parent_id)

@app.route("/rename_folder/<id>", methods=["POST"])
def rename_folder(id):
    if "user" not in session:
        return redirect("/")

    parent_id = session.get("current_folder")
    email = session["user"]
#     TODO: complete function



@app.route("/go_back")
def go_back():
    folder_id = request.args.get("folder_id")

    if folder_id:
        folder = Folder.query.get(folder_id)
        new_folder = folder.parent_id if folder else None
    else:
        new_folder = None

    session["current_folder"] = new_folder
    files = getdata(session["user"], new_folder)

    return render_template("partials/files_list.html", files=files, current_folder=new_folder)

@app.route("/profile")
def profile():
    if "user" not in session:
        return redirect("/")

    email=session["user"]

    if request.headers.get("HX-Request"):
        return render_template("partials/user_profile.html", email=email)

    return render_template("index.html", authorized=True, email=email, view="profile")


@app.route("/upload", methods=["POST"])
def upload():
    if "user_key" not in session:
        return redirect("/")

    file = request.files.get("files")
    folder_id = session.get("current_folder")

    if file:
        email = session["user"]
        filename = file.filename
        user_dir = os.path.join("user_data", email)
        file_path = os.path.join(user_dir, filename)

        file_data = file.read()
        file_size = len(file_data)

        fernet = Fernet(session["user_key"].encode())
        encrypted_data = fernet.encrypt(file_data)

        with open(file_path, "wb") as f:
            f.write(encrypted_data)

        new_file = File(
            user_email=email,
            filename=filename,
            filesize=file_size,
            folder_id=folder_id,
        )

        db.session.add(new_file)
        db.session.commit()

        files_list = getdata(email, folder_id)

        return render_template("partials/files_list.html", email=email, files=files_list, current_folder=folder_id)

    return "Error", 400
@app.route("/preview/<filename>")
def preview(filename):
    if "user" not in session:
        return redirect("/")

    email = session["user"]
    filename = filename
    user_dir = os.path.join("user_data", email)

    path = os.path.join(user_dir, filename)
    if not os.path.exists(path):
        return "Файл не существует", 404

    mime_type, _ = mimetypes.guess_type(filename)

    with open(path, "rb") as f:
        encrypted_data = f.read()
    try:
        fernet = Fernet(session["user_key"].encode())
        decrypted_data = fernet.decrypt(encrypted_data)
    except Exception as e:
        return f"Ошибка: {e}", 400

    if mime_type and mime_type.startswith("image/"):
        img = Image.open(io.BytesIO(decrypted_data))
        img.thumbnail((112, 112))
        buffer = io.BytesIO()
        img.save(buffer, format="JPEG", quality=75, optimize=True)
        buffer.seek(0)
        return send_file(buffer, mimetype="image/jpeg")

    if mime_type and mime_type.startswith("video/"):
        with tempfile.NamedTemporaryFile(delete=True, suffix=".mp4") as temp_video:
            temp_video.write(decrypted_data)
            temp_video.flush()

            cap = cv2.VideoCapture(temp_video.name)
            success, frame = cap.read()
            cap.release()

            if success:
                _, buffer = cv2.imencode('.jpg', frame)

            return send_file(
                io.BytesIO(buffer),
                mimetype="image/jpeg"
            )
    else:
        def get_icon(file_bytes):
            try:
                pe = pefile.PE(data=file_bytes)
                if not hasattr(pe, "DIRECTORY_ENTRY_RESOURCE"):
                    return None
                icon_idx = pefile.RESOURCE_TYPE['RT_ICON']
                icon_resources = []
                for entry in pe.DIRECTORY_ENTRY_RESOURCE.entries:
                    if entry.id == icon_idx:
                        icon_resources.append(entry)

                if not icon_resources:
                    return "No icon", 404
                icon_entry = icon_resources[0].directory.entries[0].directory.entries[0]

                data_rva_icon = icon_entry.data.struct.OffsetToData
                size_icon = icon_entry.data.struct.Size
                icon_data = pe.get_data(data_rva_icon, size_icon)

                img_arr = iio.imread(icon_data, extension=".dib")
                img = Image.fromarray(img_arr)
                return img
            except pefile.PEFormatError:
                return None
            except Exception as e:
                print(f"Ошибка: ", e)


        img = get_icon(decrypted_data)

        if img is None:
            return "No icon", 404

        img.thumbnail((112, 112))

        buffer = io.BytesIO()
        if img.mode in ("RGBA", "p"):
            img.save(buffer, format="PNG", quality=75, optimize=True)
        else:
            img.save(buffer, format="JPEG", quality=75, optimize=True)
        buffer.seek(0)
        return send_file(buffer, mimetype="image/jpeg")

    return send_file(
        io.BytesIO(decrypted_data),
        mimetype=mime_type or "application/octet-stream"
    )

@app.route("/delete/<id>", methods=["POST"])
def delete_file(id):
    if "user" not in session:
        return redirect("/auth")

    email = session["user"]
    folder_id = session.get("current_folder")

    temp = File.query.filter_by(user_email=email, id=id).first()

    if not temp:
        return "Файл не существует", 404

    user_dir = os.path.join("user_data", email)
    path = os.path.join(user_dir, temp.filename)

    if os.path.exists(path):
        os.remove(path)

        db.session.delete(temp)
        db.session.commit()

    if request.headers.get("HX-Request"):
        files_list = getdata(email, folder_id)
        return render_template("partials/files_list.html", files=files_list, current_folder=folder_id)

    return "В доступе отказано", 400


@app.route("/download/<id>")
def download_file(id):
    if "user" not in session:
        return "В доступе отказано", 400

    email = session["user"]

    temp = File.query.filter_by(user_email=email, id=id).first()
    user_dir = os.path.join("user_data", email)
    path= os.path.join(user_dir, temp.filename)

    with open(path, "rb") as f:
        encrypted_data = f.read()

    try:
        fernet = Fernet(session["user_key"].encode())
        decrypted_data = fernet.decrypt(encrypted_data)
    except Exception as e:
        return f"Ошибка: {e}", 400

    import mimetypes

    mime_type, _ = mimetypes.guess_type(temp.filename)
    return send_file(
        io.BytesIO(decrypted_data),
        "application/octet-stream",
        as_attachment=True,
        download_name=temp.filename
    )

@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    response = make_response(redirect("/"))
    response.headers["HX-Push-Url"] = "/"
    return response
@app.route("/check")
def check():
    return str(session)


if __name__ == '__main__':
    app.run(debug=True)
    # app.run(host='0.0.0.0', port=5000)