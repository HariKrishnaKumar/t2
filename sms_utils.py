from twilio.rest import Client

# ✅ Twilio credentials (these should ideally be stored in environment variables)
TWILIO_ACCOUNT_SID = "ACbfffe431ce7211302830f6cfe93151a8"
TWILIO_AUTH_TOKEN = "63c656aa9334e78158fabfcaa3f21cf7"
TWILIO_PHONE = "+15075854769"  # Your Twilio trial phone number

def send_sms(to_number, message):
    try:
        client = Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)
        sms = client.messages.create(
            body=message,
            from_=TWILIO_PHONE,
            to=to_number
        )
        print(f"✅ SMS sent to {to_number}. SID: {sms.sid}")
        return True
    except Exception as e:
        print(f"❌ Failed to send SMS to {to_number}. Error: {e}")
        return False
