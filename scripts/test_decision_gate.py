#!/usr/bin/env python3
"""Offline-Tests fuer decision_gate.py (keine API-Aufrufe)."""
import sys

sys.path.insert(0, "scripts")
import decision_gate as gate  # noqa: E402


def test_guards():
    g = gate.guards({"hp": 6, "food": 10, "inventory": {"bread": 2}, "detail": ""})
    assert g["retreat"] is True and g["eat"] is True, g
    assert any("hp" in r for r in g["reasons"])
    g = gate.guards({"hp": 20, "food": 20, "inventory": {}, "detail": ""})
    assert g["retreat"] is None and g["eat"] is None, g
    g = gate.guards({"hp": 20, "food": 8, "inventory": {}, "detail": ""})
    assert g["eat"] is None, "ohne Essen im Inventar kein Eat-Guard"
    g = gate.guards({"hp": 20, "food": 20, "inventory": {}, "detail": "im Wasser: raus zu 678,64,-478"})
    assert g["retreat"] is True


def test_decide():
    model = {"ok": True, "model": "x", "latency": 0.1, "cost": 0.0, "answers": {
        "should_retreat": {"noul": 0.7}, "should_eat": {"noul": 0.2},
        "danger": {"score": 1.5},
        "phase": {"choice": "overworld_survival", "confidence": 0.9,
                  "probabilities": {"overworld_survival": 0.95, "nether_expedition": 0.05}}}}
    out = gate.decide(model, gate.guards({"hp": 20, "food": 20, "inventory": {}, "detail": ""}),
                      {})
    assert out["retreat"] is True and out["eat"] is False
    assert out["phase"] == "overworld_survival" and out["escalate"] is False

    # niedrige Konfidenz -> keine Phase, Eskalation
    model["answers"]["phase"] = {"choice": "nether_expedition", "confidence": 0.1,
                                 "probabilities": {"nether_expedition": 0.52, "overworld_survival": 0.48}}
    out = gate.decide(model, gate.guards({"hp": 20, "food": 20, "inventory": {}, "detail": ""}), {})
    assert out["phase"] is None and out["escalate"] is True

    # hoher danger-score erzwingt Rueckzug, auch wenn noul niedrig
    model["answers"]["should_retreat"] = {"noul": 0.05}
    model["answers"]["danger"] = {"score": 2.8}
    out = gate.decide(model, gate.guards({"hp": 20, "food": 20, "inventory": {}, "detail": ""}), {})
    assert out["retreat"] is True


def test_no_model():
    out = gate.run(state_file="/tmp/decision_gate_test_state.json", use_log=False,
                   models=["gibt/es/nicht"])
    assert out["ok"] is False and out["escalate"] is True


if __name__ == "__main__":
    import json
    json.dump({"hp": 20, "food": 20, "dimension": "overworld", "inventory": {}, "detail": ""},
              open("/tmp/decision_gate_test_state.json", "w"))
    test_guards()
    test_decide()
    test_no_model()
    print("decision_gate: 3/3 Tests OK")
