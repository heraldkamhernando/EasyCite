
from .database import db


class Reference(db.Model):
    __tablename__ = "references"

    # Primary Key
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
    db.Integer,
    db.ForeignKey("users.id"),
    nullable=True
)

    user = db.relationship(
    "User",
    back_populates="references"
)

    # Basic Information
    reference_type = db.Column(db.String(50), nullable=False)
    title = db.Column(db.String(500), nullable=False)

    # Authors and Editors
    author = db.Column(db.String(300))  # Retain existing author field
    authors = db.Column(db.JSON)       # Supports multiple authors
    editors = db.Column(db.JSON)       # Supports multiple editors

    # Publication Information
    year = db.Column(db.Integer)
    publication = db.Column(db.String(300))  # Retain existing field
    publisher = db.Column(db.String(300))
    edition = db.Column(db.String(100))

    # Journal Article Information
    journal_title = db.Column(db.String(300))
    volume = db.Column(db.String(50))
    issue = db.Column(db.String(50))
    pages = db.Column(db.String(100))
    article_number = db.Column(db.String(100))

    # Conference Paper Information
    conference_name = db.Column(db.String(300))
    conference_location = db.Column(db.String(300))
    proceedings_title = db.Column(db.String(500))

    # Thesis and Dissertation Information
    institution = db.Column(db.String(300))
    degree_type = db.Column(db.String(150))

    # Identification and Online Access
    doi = db.Column(db.String(200))
    url = db.Column(db.String(1000))
    isbn = db.Column(db.String(30))
    issn = db.Column(db.String(30))
    access_date = db.Column(db.Date)

    # Additional Information
    abstract = db.Column(db.Text)
    notes = db.Column(db.Text)

    # Record Timestamps
    created_at = db.Column(
        db.DateTime,
        server_default=db.func.now()
    )

    updated_at = db.Column(
        db.DateTime,
        onupdate=db.func.now()
    )
