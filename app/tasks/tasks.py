from app.shared.database import db
from celery import shared_task
from app.shared.mail import send_email

@shared_task
def activate_user(user_id):
    from app.user.models import User
    from app import create_app
    app, celery, mail = create_app()

    with app.app_context():  
        user = User.query.filter_by(id=user_id).first()
        if user:
            user.is_active = True
            user.total_failed_login_attempts = 0
            user.first_login_attempt_datetime = None
            db.session.commit() 

             # Send activation email
            send_email(
                recipients_list=user.email,
                subject="Account Activated",
                body=f"Your account has been activated successfully."
            )
            return f"User {user_id} has been activated."
          
@shared_task
def release_new_user_otp(user_id):
    from app.user.models import User
    from app import create_app
    app, celery, mail = create_app()

    with app.app_context():  
        user = User.query.filter_by(id=user_id).first()
        if user:
            user.otp = None
            user.otp_uuid = None
            user.otp_task_id = None
            db.session.commit()


@shared_task
def release_admin_user_otp(user_id):
    from app.user.models import User
    from app import create_app
    app, celery, mail = create_app()

    with app.app_context():  
        user = User.query.filter_by(id=user_id).first()
        if user:
            user.otp = None
            user.otp_uuid = None
            user.otp_task_id = None
            db.session.commit()
            
            
@shared_task
def release_password_reset_token(user_id):
    from app.user.models import User
    from app import create_app
    app, celery, mail = create_app()

    with app.app_context():  
        user = User.query.filter_by(id=user_id).first()
        if user:
            user.password_reset_token = None
            user.password_reset_token_time = None
            user.password_reset_task_id = None
            db.session.commit()
            
            # Send notification email
            send_email(
                recipients_list=user.email,
                subject="Password Reset Token Expired",
                body="Your password reset token has expired. If you still need to reset your password, please request a new token."
            )
            return f"Password reset token released for user {user_id}"