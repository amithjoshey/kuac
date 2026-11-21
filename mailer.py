import smtplib
import os
from email.message import EmailMessage
from dotenv import load_dotenv
load_dotenv()

# getting the necessary details from the .env file, hots, login creds and port

SMTP_HOST = os.environ["SMTP_HOST"]
SMTP_PORT = int(os.environ["SMTP_PORT"])
SMTP_LOGIN = os.environ["SMTP_LOGIN"]
SMTP_KEY = os.environ["SMTP_KEY"]

def send_email(subject,body):
	msg = EmailMessage()
	msg["Subject"] = subject
	msg["From"] = "alerts@ajsecurity.in"
	msg["To"] = "josheyamith@gmail.com"
	msg.set_content(body)
	
	with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
		server.starttls()
		server.login(SMTP_LOGIN, SMTP_KEY)
		server.send_message(msg)

	print("Email sent!")

# test it on its own
if __name__ == "__main__":
    send_email("[Kuac] Test", "This is a test from Kuac.")
