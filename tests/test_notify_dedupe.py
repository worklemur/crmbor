from app.services.notify_dedupe_keys import dedupe_ticket_event_key


def test_dedupe_insert():
    assert dedupe_ticket_event_key({"op": "INSERT", "ticket_id": 7}) == "INS:7"


def test_dedupe_update():
    assert (
        dedupe_ticket_event_key(
            {"op": "UPDATE", "ticket_id": 3, "old_status": "open", "new_status": "closed"}
        )
        == "UPD:3:open:closed"
    )


def test_dedupe_delete():
    assert dedupe_ticket_event_key({"op": "DELETE", "ticket_id": 9}) == "DEL:9"


def test_dedupe_bad_ticket_id():
    assert dedupe_ticket_event_key({"op": "INSERT", "ticket_id": "x"}) is None
