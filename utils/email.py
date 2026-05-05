import smtplib

def send_email(to, subject, body):
    sender = "mohd.25007095@kiet.edu"
    password = "xyvhsdcdhkaddqsl"  # your app password (no spaces)

    message = f"Subject: {subject}\n\n{body}"

    try:
        server = smtplib.SMTP("smtp.gmail.com", 587)
        server.starttls()
        server.login(sender, password)
        server.sendmail(sender, to, message)
        server.quit()
        print("✅ Email sent successfully")

    except Exception as e:
        print("❌ Email failed:", e)