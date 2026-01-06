import os
import time
from dotenv import load_dotenv
from twilio.rest import Client
from flask import Flask, request
from twilio.twiml.voice_response import VoiceResponse, Gather
from google import genai 
from google.genai import types 

# 1. Load Environment Variables
load_dotenv()

# 2. Setup Credentials
account_sid = os.getenv("TWILIO_ACCOUNT_SID")
auth_token = os.getenv("TWILIO_AUTH_TOKEN")
twilio_number = os.getenv("TWILIO_NUMBER")
to_number = os.getenv("TO_PHONE_NUMBER")
ngrok_url = os.getenv("NGROK_URL")
api_key = os.getenv("GEMINI_API_KEY")

# 3. Initialize Clients
client = Client(account_sid, auth_token)
gemini_client = genai.Client(api_key=api_key)

# 4. Configuration
VALID_TWILIO_VOICE = "Google.en-US-Neural2-F"
SPEECH_RECOGNITION_LANG = "en-US" 
SYSTEM_INSTRUCTION = (
    "You are a friendly and helpful conversational assistant. "
    "You must respond naturally and politely, and you MUST ONLY SPEAK ENGLISH. "
    "Your primary goal is to wish the user a very Happy Birthday "
    "and enthusiastically ask them when and where the party is being held. "
    "Keep your responses concise."
)

# 5. Initialize Gemini Chat Session
try:
    chat = gemini_client.chats.create(
        model="gemini-2.0-flash", # Note: using 2.0 as 2.5 is not yet a standard release
        config=types.GenerateContentConfig(system_instruction=SYSTEM_INSTRUCTION)
    )
    print("Gemini Chat Session Initialized.")
except Exception as e:
    print(f"Gemini Initialization Failed: {e}")
    exit()

app = Flask(__name__)

# 6. Webhook Routes
@app.route("/voice", methods=['POST'])
def voice():
    resp = VoiceResponse()
    initial_greeting = "Hello! How are you doing today?"
    resp.say(initial_greeting, voice=VALID_TWILIO_VOICE, language=SPEECH_RECOGNITION_LANG)
    
    gather = resp.gather(
        input="speech", 
        action="/listen", 
        timeout=5, 
        speech_timeout="auto",
        language=SPEECH_RECOGNITION_LANG
    )
    return str(resp)

@app.route("/listen", methods=['POST'])
def listen():
    user_text = request.values.get("SpeechResult", "")
    resp = VoiceResponse()
    
    if not user_text:
        resp.say("I didn't hear anything. Could you repeat that?", voice=VALID_TWILIO_VOICE)
        resp.gather(input="speech", action="/listen", timeout=5)
        return str(resp)

    # Check for exit phrases
    if any(phrase in user_text.lower() for phrase in ["goodbye", "hang up", "bye"]):
        resp.say("Have a great birthday! Goodbye!", voice=VALID_TWILIO_VOICE)
        resp.hangup()
        return str(resp)

    # Get AI Response
    try:
        ai_response = chat.send_message(user_text)
        ai_text = ai_response.text.strip()
    except Exception as e:
        ai_text = "I'm sorry, I missed that. Can you say it again?"

    resp.say(ai_text, voice=VALID_TWILIO_VOICE, language=SPEECH_RECOGNITION_LANG)
    resp.gather(input="speech", action="/listen", timeout=5)
    return str(resp)


if __name__ == "__main__":
    # We trigger the call ONLY in the main process, not the reloader
    if os.environ.get("WERKZEUG_RUN_MAIN") == "true":
        try:
            print("Initiating outgoing call...")
            client.calls.create(
                url=f"{ngrok_url}/voice",
                to=to_number,
                from_=twilio_number
            )
        except Exception as e:
            print(f" Twilio Error: {e}")

    app.run(port=5050, debug=True)