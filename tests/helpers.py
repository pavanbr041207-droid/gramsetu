from conftest import login

API = "/api/v1/conversation"


async def register(client, text="Drainage is blocked in Belur near the temple", phone="9000011111", name="Asha", lang="en", landmark=None):
    """Citizen flow without AI: typed text -> clarify -> confirm. Returns (ticket_id, complaint_id)."""
    s = (await client.post(f"{API}/session", json={"language": lang})).json()
    tok = s["session_token"]
    r = (await client.post(f"{API}/message", json={"session_token": tok, "user_speech_text": text})).json()
    for _ in range(5):
        if r["current_state"] != "ASKING_CLARIFICATION":
            break
        mf = r["missing_fields"][0]
        if mf == "landmark":
            r = (await client.post(f"{API}/clarify", json={"session_token": tok, "field_name": "landmark", "value": landmark or "__skip__"})).json()
        elif mf == "village":
            r = (await client.post(f"{API}/clarify", json={"session_token": tok, "field_name": "village", "value": "BEL"})).json()
        elif mf == "category":
            r = (await client.post(f"{API}/clarify", json={"session_token": tok, "field_name": "category", "value": "OTHER"})).json()
        else:
            r = (await client.post(f"{API}/message", json={"session_token": tok, "user_speech_text": "ok"})).json()
    assert r["current_state"] == "CONFIRMATION", r
    r = (await client.post(f"{API}/confirm", json={"session_token": tok, "citizen_name": name, "citizen_phone": phone})).json()
    assert r["current_state"] == "SUCCESS", r
    return r["ticket_id"], r["complaint_id"]
