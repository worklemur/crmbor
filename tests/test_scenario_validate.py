"""Валидация графа сценария и сценарные хелперы."""

import pytest

from app.services import scenario_service


def test_validate_ok_minimal_chain():
    nodes = [
        {"node_key": "a", "type": "message", "payload": {"text": "hi", "next": "b"}, "sort_order": 0},
        {"node_key": "b", "type": "end", "payload": {"text": "bye"}, "sort_order": 1},
    ]
    scenario_service.validate_scenario_nodes(nodes)


def test_validate_rejects_unknown_next():
    nodes = [
        {"node_key": "a", "type": "message", "payload": {"text": "hi", "next": "missing"}, "sort_order": 0},
    ]
    with pytest.raises(ValueError, match="неизвестный"):
        scenario_service.validate_scenario_nodes(nodes)


def test_validate_question_requires_choice_next():
    nodes = [
        {"node_key": "q", "type": "question", "payload": {"text": "?", "choices": [{"id": "1", "label": "A"}]}, "sort_order": 0},
        {"node_key": "x", "type": "end", "payload": {}, "sort_order": 1},
    ]
    with pytest.raises(ValueError, match="next"):
        scenario_service.validate_scenario_nodes(nodes)


def test_validate_question_text_requires_next():
    nodes = [
        {"node_key": "t", "type": "question_text", "payload": {"text": "Budget?"}, "sort_order": 0},
        {"node_key": "x", "type": "end", "payload": {}, "sort_order": 1},
    ]
    with pytest.raises(ValueError, match="question_text"):
        scenario_service.validate_scenario_nodes(nodes)


def test_validate_question_text_ok():
    nodes = [
        {"node_key": "t", "type": "question_text", "payload": {"text": "Budget?", "next": "x"}, "sort_order": 0},
        {"node_key": "x", "type": "end", "payload": {}, "sort_order": 1},
    ]
    scenario_service.validate_scenario_nodes(nodes)


def test_validate_empty():
    with pytest.raises(ValueError, match="хотя бы одну"):
        scenario_service.validate_scenario_nodes([])


def test_validate_duplicate_keys():
    nodes = [
        {"node_key": "a", "type": "end", "payload": {}, "sort_order": 0},
        {"node_key": "a", "type": "end", "payload": {}, "sort_order": 1},
    ]
    with pytest.raises(ValueError, match="Дублирующийся"):
        scenario_service.validate_scenario_nodes(nodes)


def test_validate_bad_type():
    nodes = [{"node_key": "a", "type": "unknown", "payload": {}, "sort_order": 0}]
    with pytest.raises(ValueError, match="Недопустимый type"):
        scenario_service.validate_scenario_nodes(nodes)
