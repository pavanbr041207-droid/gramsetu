from conftest import login

API = "/api/v1/conversation"


async def say(client, tok, text):
    r = await client.post(f"{API}/message", json={"session_token": tok, "user_speech_text": text})
    assert r.status_code == 200, r.text
    return r.json()


async def complete_contact(client, tok, r, name="Asha", phone="9000011111", landmark=None):
    """Drive the spoken landmark -> name -> mobile -> 'yes, that is right' questions until the read-back (CONFIRMATION)."""
    for _ in range(8):
        if r["current_state"] != "ASKING_CLARIFICATION":
            break
        mf = (r.get("missing_fields") or [""])[0]
        if mf == "landmark":
            r = await say(client, tok, landmark or "no landmark")
        elif mf == "name":
            r = await say(client, tok, f"my name is {name}")
        elif mf == "phone":
            r = await say(client, tok, phone)
        elif mf == "phone_confirm":
            r = await say(client, tok, "yes")
        elif mf == "village":
            r = (await client.post(f"{API}/clarify", json={"session_token": tok, "field_name": "village", "value": "BEL"})).json()
        else:
            break
    return r


async def register(client, text="Drainage is blocked in Belur near the temple", phone="9000011111", name="Asha", lang="en", landmark=None):
    """Citizen flow without AI, entirely by spoken answers. Returns (ticket_id, complaint_id)."""
    s = (await client.post(f"{API}/session", json={"language": lang})).json()
    tok = s["session_token"]
    r = await say(client, tok, text)
    r = await complete_contact(client, tok, r, name=name, phone=phone, landmark=landmark)
    assert r["current_state"] == "CONFIRMATION", r
    r = await say(client, tok, "yes")                       # spoken yes registers it
    assert r["current_state"] == "SUCCESS", r
    return r["ticket_id"], r["complaint_id"]


async def confirm_by_voice(client, tok, r, **kw):
    """From any clarification state: answer the spoken questions, then say 'yes' to the read-back."""
    r = await complete_contact(client, tok, r, **kw)
    assert r["current_state"] == "CONFIRMATION", r
    return await say(client, tok, "yes")
