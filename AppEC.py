
import os
import re
from datetime import date

from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    flash
)

from flask_login import (
    LoginManager,
    login_user,
    logout_user,
    login_required,
    current_user
)

from werkzeug.security import generate_password_hash, check_password_hash

from models.database import db
from models.reference import Reference
from models.user import User

app = Flask(__name__)
app.secret_key = os.environ.get(
    "SECRET_KEY",
    "easycite-local-development-key"
)
app.config["SESSION_COOKIE_SECURE"] = (
    os.environ.get("RENDER") == "true"
)

# Flask-Login configuration
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"
login_manager.login_message = "Please log in to access EasyCite."

# Load the logged-in user
@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

# Database configuration
BASE_DIR = os.path.abspath(os.path.dirname(__file__))

database_url = os.environ.get("DATABASE_URL")

# Render may provide a URL beginning with postgres://
if database_url:
    if database_url.startswith("postgres://"):
        database_url = database_url.replace(
            "postgres://",
            "postgresql+psycopg2://",
            1
        )
    elif database_url.startswith("postgresql://"):
        database_url = database_url.replace(
            "postgresql://",
            "postgresql+psycopg2://",
            1
        )

# Use PostgreSQL online or SQLite locally
if database_url:
    app.config["SQLALCHEMY_DATABASE_URI"] = database_url
else:
    app.config["SQLALCHEMY_DATABASE_URI"] = (
        "sqlite:///" + os.path.join(
            BASE_DIR,
            "database",
            "easycite.db"
        )
    )

app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

# Initialize database
db.init_app(app)

# Create database tables
with app.app_context():
    db.create_all()


# DOI Format Validation
def normalize_doi(value):

    doi = (value or "").strip()

    # DOI is optional
    if not doi:
        return "", None

    # Remove DOI URL prefixes
    doi = re.sub(
        r"^https?://(dx\.)?doi\.org/",
        "",
        doi,
        flags=re.IGNORECASE
    )

    # Remove optional doi: prefix
    doi = re.sub(
        r"^doi:\s*",
        "",
        doi,
        flags=re.IGNORECASE
    )

    # Validate DOI format
    if not re.fullmatch(r"10\.\d{4,9}/\S+", doi):
        return None, "Invalid DOI format. Example: 10.1000/xyz123"

    return doi, None


# Get the first non-empty form value
# Useful when the form contains repeated field names
def get_nonempty(field_name):

    values = request.form.getlist(field_name)

    for value in values:
        if value and value.strip():
            return value.strip()

    return ""


# Convert textarea entries into a list
def parse_people(value):

    people = [
        line.strip()
        for line in (value or "").splitlines()
        if line.strip()
    ]

    return people if people else None

# User Registration
@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        # Check required fields
        if not username or not email or not password:
            flash("Please complete all fields.", "error")
            return render_template("register.html")

        # Check password length
        if len(password) < 8:
            flash("Password must be at least 8 characters.", "error")
            return render_template("register.html")

        # Check existing username
        existing_user = User.query.filter_by(
            username=username
        ).first()

        if existing_user:
            flash("Username already exists.", "error")
            return render_template("register.html")

        # Check existing email
        existing_email = User.query.filter_by(
            email=email
        ).first()

        if existing_email:
            flash("Email already registered.", "error")
            return render_template("register.html")

        # Create new account
        new_user = User(
            username=username,
            email=email,
            password_hash=generate_password_hash(password)
        )

        db.session.add(new_user)
        db.session.commit()

        flash("Account created successfully! Please log in.", "success")

        return redirect(url_for("login"))

    return render_template("register.html")

# Dashboard
@app.route("/")
@login_required
def home():

    return render_template("index.html")

# User Login
@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        # Find user by email
        user = User.query.filter_by(email=email).first()

        # Verify password
        if user and check_password_hash(user.password_hash, password):

            login_user(user)

            flash("Welcome back to EasyCite!", "success")

            return redirect(url_for("home"))

        flash("Invalid email or password.", "error")

    return render_template("login.html")

# User Logout
@app.route("/logout")
@login_required
def logout():

    logout_user()

    flash("You have been logged out.", "success")

    return redirect(url_for("login"))


# My Library
@app.route("/library")
@login_required
def library():

    search_query = request.args.get("search", "").strip()

    # Retrieve only the logged-in user's references
    query = Reference.query.filter_by(
        user_id=current_user.id
    )

    if search_query:

        search_term = f"%{search_query}%"

        query = query.filter(
            db.or_(
                Reference.title.ilike(search_term),
                Reference.author.ilike(search_term),
                Reference.publication.ilike(search_term),
                Reference.journal_title.ilike(search_term),
                Reference.doi.ilike(search_term),
                Reference.url.ilike(search_term)
            )
        )

    references = query.order_by(
        Reference.created_at.desc()
    ).all()

    return render_template(
        "library.html",
        references=references,
        search_query=search_query
    )



# Delete Reference
@app.route("/delete-reference/<int:reference_id>", methods=["POST"])
@login_required
def delete_reference(reference_id):

    # Only allow users to delete their own references
    reference = Reference.query.filter_by(
        id=reference_id,
        user_id=current_user.id
    ).first_or_404()

    db.session.delete(reference)
    db.session.commit()

    flash("Reference successfully deleted.", "success")

    return redirect(url_for("library"))



# Edit Reference
@app.route("/edit-reference/<int:reference_id>", methods=["GET", "POST"])
@login_required
def edit_reference(reference_id):

    # Only allow users to edit their own references
    reference = Reference.query.filter_by(
        id=reference_id,
        user_id=current_user.id
    ).first_or_404()

    if request.method == "POST":

        # Basic Information
        reference.reference_type = request.form.get("reference_type", "").strip()
        reference.title = request.form.get("title", "").strip()
        reference.author = request.form.get("author", "").strip()

        # Multiple Authors and Editors
        reference.authors = parse_people(request.form.get("authors"))
        reference.editors = parse_people(request.form.get("editors"))

        if not reference.authors and reference.author:
            reference.authors = [reference.author]

        # Publication Year
        year_value = request.form.get("year", "").strip()

        try:
            reference.year = int(year_value) if year_value else None
        except ValueError:
            flash("Please enter a valid publication year.", "error")
            return render_template("edit_reference.html", reference=reference)

        # DOI Validation
        doi, error = normalize_doi(request.form.get("doi"))

        if error:
            flash(error, "error")
            return render_template("edit_reference.html", reference=reference)

        reference.doi = doi

        # Publication Information
        reference.publication = request.form.get("publication", "").strip()
        reference.publisher = request.form.get("publisher", "").strip()
        reference.pages = request.form.get("pages", "").strip()

        # Book Information
        reference.edition = request.form.get("edition", "").strip()
        reference.isbn = request.form.get("isbn", "").strip()

        # Journal Information
        reference.journal_title = request.form.get("journal_title", "").strip()
        reference.volume = request.form.get("volume", "").strip()
        reference.issue = request.form.get("issue", "").strip()
        reference.article_number = request.form.get("article_number", "").strip()
        reference.issn = request.form.get("issn", "").strip()

        # Website Information
        access_date_value = request.form.get("access_date", "").strip()

        try:
            reference.access_date = (
                date.fromisoformat(access_date_value)
                if access_date_value else None
            )
        except ValueError:
            flash("Please enter a valid access date.", "error")
            return render_template("edit_reference.html", reference=reference)

        # Conference Information
        reference.conference_name = request.form.get("conference_name", "").strip()
        reference.conference_location = request.form.get("conference_location", "").strip()
        reference.proceedings_title = request.form.get("proceedings_title", "").strip()

        # Thesis Information
        reference.institution = request.form.get("institution", "").strip()
        reference.degree_type = request.form.get("degree_type", "").strip()

        # Online Information
        reference.url = request.form.get("url", "").strip()

        # Additional Information
        reference.abstract = request.form.get("abstract", "").strip()
        reference.notes = request.form.get("notes", "").strip()

        # Save Changes
        db.session.commit()

        flash("Reference successfully updated.", "success")

        return redirect(url_for("library"))

    return render_template(
        "edit_reference.html",
        reference=reference
    )


    reference = Reference.query.filter_by(
    id=reference_id,
    user_id=current_user.id
).first_or_404()

    if request.method == "POST":

        reference.reference_type = request.form.get("reference_type")
        reference.title = request.form.get("title")
        reference.author = request.form.get("author")

        year_value = request.form.get("year", "").strip()

        try:
            reference.year = int(year_value) if year_value else None
        except ValueError:
            flash("Please enter a valid publication year.", "error")
            return render_template(
                "edit_reference.html",
                reference=reference
            )

        doi, error = normalize_doi(request.form.get("doi"))

        if error:
            flash(error, "error")
            return render_template(
                "edit_reference.html",
                reference=reference
            )

        reference.doi = doi
        reference.publication = request.form.get("publication")

        db.session.commit()

        return redirect(url_for("library"))

    return render_template(
        "edit_reference.html",
        reference=reference
    )



# Add Reference
@app.route("/add-reference", methods=["GET", "POST"])
@login_required
def add_reference():

    if request.method == "POST":

        # Basic Information
        reference_type = request.form.get("reference_type", "").strip()
        title = request.form.get("title", "").strip()
        author = request.form.get("author", "").strip()

        # Multiple Authors and Editors
        authors = parse_people(request.form.get("authors"))
        editors = parse_people(request.form.get("editors"))

        # If the authors list is empty, use the primary author
        if not authors and author:
            authors = [author]

        # Publication Year
        year_value = request.form.get("year", "").strip()

        try:
            year = int(year_value) if year_value else None
        except ValueError:
            flash("Please enter a valid publication year.", "error")
            return render_template("add_reference.html")

        # DOI Validation
        doi, error = normalize_doi(request.form.get("doi"))

        if error:
            flash(error, "error")
            return render_template("add_reference.html")

        # Access Date
        access_date_value = request.form.get("access_date", "").strip()

        try:
            access_date = (
                date.fromisoformat(access_date_value)
                if access_date_value else None
            )
        except ValueError:
            flash("Please enter a valid access date.", "error")
            return render_template("add_reference.html")

        # Create Reference
        new_reference = Reference(

            # Assign reference to logged-in user
            user_id=current_user.id,

            # Basic Information
            reference_type=reference_type,
            title=title,
            author=author,
            authors=authors,
            editors=editors,
            year=year,

            # Publication Information
            publication=get_nonempty("publication"),
            publisher=get_nonempty("publisher"),
            edition=request.form.get("edition"),

            # Journal Information
            journal_title=request.form.get("journal_title"),
            volume=request.form.get("volume"),
            issue=request.form.get("issue"),
            pages=get_nonempty("pages"),
            article_number=request.form.get("article_number"),
            issn=request.form.get("issn"),

            # Conference Information
            conference_name=request.form.get("conference_name"),
            conference_location=request.form.get("conference_location"),
            proceedings_title=request.form.get("proceedings_title"),

            # Thesis Information
            institution=request.form.get("institution"),
            degree_type=request.form.get("degree_type"),

            # Online Information
            doi=doi,
            url=request.form.get("url"),
            isbn=request.form.get("isbn"),
            access_date=access_date,

            # Additional Information
            abstract=request.form.get("abstract"),
            notes=request.form.get("notes")
        )

        # Save to Database
        db.session.add(new_reference)
        db.session.commit()

        flash("Reference successfully added to your library.", "success")

        return redirect(url_for("library"))

    return render_template("add_reference.html")


if __name__ == "__main__":
    app.run(debug=True, port=5001)
