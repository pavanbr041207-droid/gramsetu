from typing import Dict, Any, Optional
from app.providers.base import TelephonyProvider

class MockTelephonyProvider(TelephonyProvider):
    def __init__(self, provider_name: str = "MockGramSetuTelephony"):
        self.provider_name = provider_name

    def generate_ivr_response(
        self, 
        prompt: str, 
        gather_speech: bool = True, 
        finish_call: bool = False,
        action_url: str = "/api/v1/telephony/recording",
        language: str = "en"
    ) -> Dict[str, Any]:
        """
        Produces standard telephony IVR instruction payload (compatible with Twilio TwiML / Exotel JSON).
        """
        actions = []
        # Speak greeting / instruction
        actions.append({
            "action": "say",
            "text": prompt,
            "language": "hi-IN" if language == "hi" else ("kn-IN" if language == "kn" else "en-IN"),
            "voice": "Polly.Aditi"
        })

        if finish_call:
            actions.append({"action": "hangup"})
        elif gather_speech:
            actions.append({
                "action": "record",
                "max_duration_seconds": 60,
                "timeout_seconds": 5,
                "transcribe": True,
                "action_url": action_url,
                "finish_on_key": "#"
            })

        # XML Representation for Twilio compatibility
        twiml_parts = ["<Response>"]
        for act in actions:
            if act["action"] == "say":
                twiml_parts.append(f"  <Say language=\"{act['language']}\">{act['text']}</Say>")
            elif act["action"] == "record":
                twiml_parts.append(f"  <Record action=\"{act['action_url']}\" maxLength=\"{act['max_duration_seconds']}\" timeout=\"{act['timeout_seconds']}\" transcribe=\"true\" finishOnKey=\"{act['finish_on_key']}\" />")
            elif act["action"] == "hangup":
                twiml_parts.append("  <Hangup/>")
        twiml_parts.append("</Response>")

        return {
            "provider": self.provider_name,
            "instructions": actions,
            "twiml_xml": "\n".join(twiml_parts)
        }

telephony_provider = MockTelephonyProvider()
