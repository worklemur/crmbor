"""Сборка тела PATCH сценария (как с формы) проходит валидацию графа."""

from app.services.scenario_service import validate_scenario_nodes


def test_editor_like_chain_validates():
    nodes = [
        {"node_key": "welcome", "type": "message", "payload": {"text": "Hi", "next": "q1"}, "sort_order": 0},
        {
            "node_key": "q1",
            "type": "question",
            "payload": {
                "text": "?",
                "choices": [{"id": "x", "label": "OK", "next": "end"}],
            },
            "sort_order": 1,
        },
        {"node_key": "end", "type": "end", "payload": {"text": "Bye"}, "sort_order": 2},
    ]
    validate_scenario_nodes(nodes)
