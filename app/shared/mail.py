from flask_mailman import EmailMessage

def send_email(recipients_list, subject=None, body=None):
    try:
        msg = EmailMessage(
            subject=subject,
            body=body,
            to=[recipients_list] if isinstance(recipients_list, str) else recipients_list

        )
        msg.send()
 
    except Exception as e:
        raise e