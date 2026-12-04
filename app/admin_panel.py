from urllib.parse import urlsplit

from flask import (
    Blueprint,
    abort,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_admin import Admin, AdminIndexView, expose
from flask_admin.contrib.sqla import ModelView
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_wtf import FlaskForm
from sqlalchemy import func
from wtforms import PasswordField, StringField, SubmitField
from wtforms.validators import DataRequired

from app.business_listing.models import BusinessListing
from app.shared.database import db
from app.user.models import User

admin_panel_auth = Blueprint(
    "admin_panel_auth",
    __name__,
    url_prefix="/admin-panel",
)
login_limiter = Limiter(key_func=get_remote_address, default_limits=[])


class AdminLoginForm(FlaskForm):
    email = StringField("Email", validators=[DataRequired()])
    password = PasswordField("Password", validators=[DataRequired()])
    submit = SubmitField("Sign in")


class AdminLogoutForm(FlaskForm):
    submit = SubmitField("Sign out")


def _current_admin():
    user_id = session.get("admin_panel_user_id")
    if user_id is None:
        return None

    user = db.session.get(User, user_id)
    if (
        user is None
        or user.user_type != "ADMIN"
        or not user.is_active
        or not user.user_verified
        or not user.email_verified
        or user.is_blocked
    ):
        session.pop("admin_panel_user_id", None)
        return None

    return user


def _login_redirect(next_url):
    if next_url:
        parsed_url = urlsplit(next_url)
        if (
            not parsed_url.scheme
            and not parsed_url.netloc
            and next_url.startswith("/")
            and not next_url.startswith("//")
            and "\\" not in next_url
        ):
            return next_url
    return url_for("admin_panel.index")


@admin_panel_auth.route("/login/", methods=["GET", "POST"])
@login_limiter.limit("5 per minute")
def login():
    if _current_admin():
        return redirect(url_for("admin_panel.index"))

    form = AdminLoginForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        user = User.query.filter(
            func.lower(User.email) == email,
            User.user_type == "ADMIN",
        ).first()

        if (
            user
            and user.check_password(form.password.data)
            and user.is_active
            and user.user_verified
            and user.email_verified
            and not user.is_blocked
        ):
            session.clear()
            session["admin_panel_user_id"] = user.id
            session.permanent = True
            return redirect(_login_redirect(request.args.get("next")))

        flash("Invalid email or password.", "error")

    return render_template("admin_panel/login.html", form=form)


@admin_panel_auth.route("/logout/", methods=["POST"])
def logout():
    if not _current_admin():
        session.clear()
        return redirect(url_for("admin_panel_auth.login"))

    form = AdminLogoutForm()
    if not form.validate_on_submit():
        abort(400)

    session.clear()
    return redirect(url_for("admin_panel_auth.login"))


class ProtectedAdminIndexView(AdminIndexView):
    def is_accessible(self):
        return _current_admin() is not None

    def inaccessible_callback(self, name, **kwargs):
        return redirect(
            url_for("admin_panel_auth.login", next=request.full_path.rstrip("?"))
        )

    @expose("/")
    def index(self):
        return self.render(
            "admin_panel/dashboard.html",
            logout_form=AdminLogoutForm(),
            user_count=User.query.count(),
            listing_count=BusinessListing.query.count(),
        )


class ProtectedModelView(ModelView):
    can_create = False
    can_edit = False
    can_delete = False
    can_export = False
    column_display_actions = False

    def is_accessible(self):
        return _current_admin() is not None

    def inaccessible_callback(self, name, **kwargs):
        return redirect(url_for("admin_panel_auth.login", next=request.url))


class UserAdminView(ProtectedModelView):
    column_list = (
        "uuid",
        "first_name",
        "last_name",
        "email",
        "user_type",
        "is_active",
        "is_blocked",
        "user_verified",
        "created_at",
    )
    column_details_list = column_list
    column_searchable_list = ("first_name", "last_name", "email")
    column_filters = ("user_type", "is_active", "is_blocked", "user_verified")
    column_exclude_list = ("password", "otp", "jwt_secret")


class BusinessListingAdminView(ProtectedModelView):
    column_list = (
        "uuid",
        "name",
        "business_email",
        "price",
        "is_active",
        "is_approved",
        "is_verified",
        "is_expired",
        "for_rent",
        "created_at",
    )
    column_searchable_list = ("name", "business_email")
    column_filters = ("is_active", "is_approved", "is_verified", "for_rent")


def register_admin_panel(app):
    login_limiter.init_app(app)
    app.register_blueprint(admin_panel_auth)

    @app.context_processor
    def inject_admin_logout_form():
        return {"admin_logout_form": AdminLogoutForm()}

    admin = Admin(
        app,
        name="Jyaswa Admin",
        url="/admin-panel",
        endpoint="admin_panel",
        index_view=ProtectedAdminIndexView(
            name="Dashboard",
            endpoint="admin_panel",
            url="/admin-panel",
        ),
    )
    admin.add_view(
        UserAdminView(
            User,
            db.session,
            name="Users",
            endpoint="admin_panel_users",
        )
    )
    admin.add_view(
        BusinessListingAdminView(
            BusinessListing,
            db.session,
            name="Business Listings",
            endpoint="admin_panel_business_listings",
        )
    )
