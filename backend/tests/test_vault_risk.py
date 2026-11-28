"""Pure protocol-math invariants and worked-example regression tests."""
import pytest

from backend.app.services.vault_risk_service import (
    VaultRiskInputs,
    decide_rebalance,
    evaluate_risk,
)


def test_worked_example_uses_raw_max_prob_and_single_rho_haircut():
    risk = evaluate_risk(VaultRiskInputs(
        asset_id="bitcoin",
        max_prob=0.56,
        confidence=0.39,
        disagreement=0.09,
        contrarian_risk_factor=0.85,
        nav_algo=100_000.0,
    ))
    # rho = 1 - 0.25*0.09 - 0.30*0.85 = 0.7225
    assert risk.rho == pytest.approx(0.7225)
    # q uses raw max_prob, NOT the calibrated confidence.
    assert risk.q == pytest.approx(0.56 * 0.7225, abs=1e-6)
    assert risk.q > 0.39 * 0.7225
    assert risk.delta_max == pytest.approx(0.05 * 0.7225)
    assert risk.gross_sleeve == pytest.approx(min(1.0, 0.02 / 0.035) * risk.q, abs=1e-6)
    assert risk.staking_sleeve == pytest.approx(0.60 * 0.7225)
    assert risk.hedge_notional_algo == pytest.approx(43_350.0)
    assert risk.hedge_ratio == 1.0
    assert risk.delta_net == 0.0
    assert risk.net_delta_within_tolerance is True
    assert risk.directional_halted is False


def test_alpha_halt_zeroes_directional_sleeve_but_keeps_neutral_rebalance():
    risk = evaluate_risk(VaultRiskInputs(
        asset_id="bitcoin", max_prob=0.9, confidence=0.9, disagreement=0.01,
        contrarian_risk_factor=0.95, nav_algo=100_000.0,
    ))
    assert risk.directional_halted is True
    assert risk.gross_sleeve == 0.0
    assert risk.gross_bps == 0
    assert risk.staking_sleeve > 0.0
    decision = decide_rebalance(None, risk)
    assert decision["required"] is True
    assert decision["risk_reducing_only"] is True


def test_delta_invariant_holds_across_inputs():
    for alpha in (0.0, 0.3, 0.7, 0.85, 0.95):
        for max_prob in (0.1, 0.4, 0.7, 0.99):
            risk = evaluate_risk(VaultRiskInputs(
                asset_id="bitcoin", max_prob=max_prob, confidence=0.4,
                disagreement=0.1, contrarian_risk_factor=alpha, nav_algo=50_000.0,
            ))
            assert risk.delta_net == pytest.approx(0.0, abs=1e-8)
            assert abs(risk.delta_net) <= risk.delta_max
            assert 0.0 <= risk.rho <= 1.0
            assert 0.0 <= risk.q <= 1.0
            assert 0.0 <= risk.gross_sleeve <= 1.0
            assert 0.0 <= risk.staking_sleeve <= 0.60


def test_rebalance_decision_detects_target_shift():
    risk = evaluate_risk(VaultRiskInputs(
        asset_id="bitcoin", max_prob=0.6, confidence=0.4, disagreement=0.1,
        contrarian_risk_factor=0.5, nav_algo=100_000.0,
    ))
    decision = decide_rebalance({"delta_net": 0.08, "staking_sleeve": 0.2}, risk)
    assert decision["required"] is True
    assert "delta_target_shift" in decision["reasons"]
    assert "staking_target_shift" in decision["reasons"]
