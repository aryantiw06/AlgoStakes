"""Algorand PyTeal contract for the Delta-Neutral Adaptive Vault.

PyTeal 0.27 / AVM v8 compatible. Subroutines returning uint64 are declared as
``@Subroutine(TealType.uint64)`` with an Expr-returning body (no Python return
annotation), matching the style of ``staking_contract.py``.

State schema (application created with 8 global uints, 8 global byte slices,
2 local uints, 0 local byte slices):

    Global uints:     total_assets, total_shares, nav_per_share,
                      pending_rewards, hedge_notional, target_delta_bps,
                      paused, last_param_change
    Global bytes:     admin, last_rebalance_round (Itob), risk_schema_version
                      (Itob), last_snapshot_epoch (Itob), vault_app_id (Itob),
                      last_risk_snapshot (packed uint64s)
    Local uints:      shares, last_deposit_round

Routes (``Txn.application_args[0]``, all NoOp):

    deposit            grouped [pay to app, app call]; optional extra args ignored
    redeem             no extra args; pays shares * nav_per_share / 1e6 to sender
    harvest            no extra args; folds pending_rewards into assets and NAV
    rebalance          args[1]=new_hedge_notional,
                       args[2]=new_target_delta_bps, args[3]=new_nav_per_share
    snapshot_risk      args[1]=epoch, args[2..9]=rho_bps, q_bps, delta_max_bps,
                       gross_bps, staking_bps, hedge_bps, hedge_ratio_bps,
                       delta_net_bps
    emergency_pause    admin only
    unpause            admin only
    update_params      args[1]=risk_schema_version, args[2]=target_delta_bps,
                       args[3]=hedge_notional, args[4]=nav_per_share;
                       admin only and timelocked by >= 600 seconds

Every big-endian uint64 argument is decoded through ``read_uint64`` (max 8
bytes). Payouts use fee-0 inner transactions, so callers of ``redeem`` must pay
at least 2000 microAlgos of outer fee for fee pooling.
"""
import argparse
from pathlib import Path

from pyteal import (
    App,
    Assert,
    Balance,
    Btoi,
    Bytes,
    Concat,
    Cond,
    Global,
    Gtxn,
    If,
    InnerTxnBuilder,
    Int,
    Itob,
    Len,
    MinBalance,
    Mode,
    OnComplete,
    Return,
    Seq,
    Subroutine,
    TealType,
    Txn,
    TxnField,
    TxnType,
    WideRatio,
    compileTeal,
)

# ---------------------------------------------------------------------------
# Global State Keys
# ---------------------------------------------------------------------------
KEY_ADMIN = Bytes("admin")
KEY_TOTAL_ASSETS = Bytes("total_assets")
KEY_TOTAL_SHARES = Bytes("total_shares")
KEY_NAV_PER_SHARE = Bytes("nav_per_share")
KEY_PENDING_REWARDS = Bytes("pending_rewards")
KEY_HEDGE_NOTIONAL = Bytes("hedge_notional")
KEY_TARGET_DELTA_BPS = Bytes("target_delta_bps")
KEY_LAST_PARAM_CHANGE = Bytes("last_param_change")
KEY_PAUSED = Bytes("paused")
# The following keys are stored as 8-byte big-endian values (byte-slice slots):
KEY_LAST_REBALANCE_ROUND = Bytes("last_rebalance_round")
KEY_RISK_SCHEMA_VERSION = Bytes("risk_schema_version")
KEY_LAST_SNAPSHOT_EPOCH = Bytes("last_snapshot_epoch")
KEY_VAULT_APP_ID = Bytes("vault_app_id")
KEY_LAST_RISK_SNAPSHOT = Bytes("last_risk_snapshot")

# ---------------------------------------------------------------------------
# Local State Keys
# ---------------------------------------------------------------------------
KEY_USER_SHARES = Bytes("shares")
KEY_USER_LAST_DEPOSIT_ROUND = Bytes("last_deposit_round")

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
NAV_SCALE = Int(1_000_000)          # NAV is quoted with 6 decimals
BPS_DIVISOR = Int(10_000)
MAX_RISK_BPS = Int(1_000_000)       # generous upper bound (100x) on risk inputs
TIMELOCK_SECONDS = Int(600)
INNER_PAYOUT_FEE = Int(2_000)       # outer app-call fee covering the inner pay
INITIAL_RISK_SCHEMA_VERSION = Int(1)


# ---------------------------------------------------------------------------
# Subroutines — @Subroutine(TealType.uint64) with Expr-returning bodies
# ---------------------------------------------------------------------------

@Subroutine(TealType.uint64)
def read_uint64(arg):
    """Decode a big-endian uint64 application argument (at most 8 bytes)."""
    return Seq(
        Assert(Len(arg) <= Int(8)),
        Return(Btoi(arg)),
    )


@Subroutine(TealType.uint64)
def ensure_solvency(remaining_assets):
    """Reject a payout unless the app still covers liabilities + min balance."""
    return Seq(
        Assert(
            Balance(Global.current_application_address())
            >= remaining_assets + MinBalance(Global.current_application_address())
        ),
        Return(Int(1)),
    )


@Subroutine(TealType.uint64)
def require_admin():
    """Only the vault admin may rebalance, snapshot risk, or change params."""
    return Seq(
        Assert(Txn.sender() == App.globalGet(KEY_ADMIN)),
        Return(Int(1)),
    )


@Subroutine(TealType.uint64)
def assert_nav_backed(new_nav_per_share):
    """NAV must track real assets per share, so admin calls cannot mint claims
    or dilute existing holders by marking NAV up or down arbitrarily."""
    backed_nav = WideRatio(
        [
            App.globalGet(KEY_TOTAL_ASSETS) + App.globalGet(KEY_PENDING_REWARDS),
            NAV_SCALE,
        ],
        [App.globalGet(KEY_TOTAL_SHARES)],
    )
    return Seq(
        If(App.globalGet(KEY_TOTAL_SHARES) > Int(0)).Then(
            Seq(
                Assert(new_nav_per_share <= backed_nav + Int(1)),
                Assert(new_nav_per_share + Int(1) >= backed_nav),
            )
        ).Else(
            # No shares exist yet: the seed NAV must stay exactly 1.0.
            Assert(new_nav_per_share == NAV_SCALE)
        ),
        Return(Int(1)),
    )


# ---------------------------------------------------------------------------
# Approval Program
# ---------------------------------------------------------------------------

def approval_program():
    # ── Creation ──────────────────────────────────────────────────────────
    on_creation = Seq(
        App.globalPut(KEY_ADMIN, Txn.sender()),
        App.globalPut(KEY_TOTAL_ASSETS, Int(0)),
        App.globalPut(KEY_TOTAL_SHARES, Int(0)),
        App.globalPut(KEY_NAV_PER_SHARE, NAV_SCALE),
        App.globalPut(KEY_PENDING_REWARDS, Int(0)),
        App.globalPut(KEY_HEDGE_NOTIONAL, Int(0)),
        App.globalPut(KEY_TARGET_DELTA_BPS, Int(0)),
        App.globalPut(KEY_LAST_PARAM_CHANGE, Global.latest_timestamp()),
        App.globalPut(KEY_PAUSED, Int(0)),
        App.globalPut(KEY_LAST_REBALANCE_ROUND, Itob(Int(0))),
        App.globalPut(KEY_RISK_SCHEMA_VERSION, Itob(INITIAL_RISK_SCHEMA_VERSION)),
        App.globalPut(KEY_LAST_SNAPSHOT_EPOCH, Itob(Int(0))),
        App.globalPut(KEY_VAULT_APP_ID, Itob(Global.current_application_id())),
        App.globalPut(KEY_LAST_RISK_SNAPSHOT, Bytes("")),
        Return(Int(1)),
    )

    # ── Opt-in: initialise local share accounting ────────────────────────
    on_optin = Seq(
        App.localPut(Txn.sender(), KEY_USER_SHARES, Int(0)),
        App.localPut(Txn.sender(), KEY_USER_LAST_DEPOSIT_ROUND, Int(0)),
        Return(Int(1)),
    )

    # ── Close-out: only possible with zero shares ────────────────────────
    on_closeout = Seq(
        Assert(App.localGet(Txn.sender(), KEY_USER_SHARES) == Int(0)),
        Return(Int(1)),
    )

    # ── Deposit ──────────────────────────────────────────────────────────
    # Gtxn[0] = Payment to the app account, Gtxn[1] = AppCall("deposit")
    deposit_amount = Gtxn[0].amount()
    current_nav = App.globalGet(KEY_NAV_PER_SHARE)
    current_shares = App.globalGet(KEY_TOTAL_SHARES)
    shares_to_mint = If(
        current_shares == Int(0),
        deposit_amount,  # 1:1 seed deposit while NAV is the initial 1.0
        WideRatio([deposit_amount, NAV_SCALE], [current_nav]),
    )

    on_deposit = Seq(
        Assert(App.optedIn(Txn.sender(), Global.current_application_id())),
        Assert(App.globalGet(KEY_PAUSED) == Int(0)),
        Assert(Global.group_size() == Int(2)),
        Assert(Gtxn[0].type_enum() == TxnType.Payment),
        Assert(Gtxn[0].sender() == Txn.sender()),
        Assert(Gtxn[0].receiver() == Global.current_application_address()),
        Assert(deposit_amount > Int(0)),
        Assert(current_nav > Int(0)),
        Assert(shares_to_mint > Int(0)),
        # The app id is 0 during creation, so record self on the first deposit.
        If(Btoi(App.globalGet(KEY_VAULT_APP_ID)) == Int(0)).Then(
            App.globalPut(KEY_VAULT_APP_ID, Itob(Global.current_application_id()))
        ),
        App.globalPut(KEY_TOTAL_ASSETS, App.globalGet(KEY_TOTAL_ASSETS) + deposit_amount),
        App.globalPut(KEY_TOTAL_SHARES, current_shares + shares_to_mint),
        App.localPut(
            Txn.sender(),
            KEY_USER_SHARES,
            App.localGet(Txn.sender(), KEY_USER_SHARES) + shares_to_mint,
        ),
        App.localPut(Txn.sender(), KEY_USER_LAST_DEPOSIT_ROUND, Global.round()),
        Return(Int(1)),
    )

    # ── Redeem: burn all of the caller's shares for an inner payout ──────
    # Users can always exit, including while the vault is paused.
    user_shares = App.localGet(Txn.sender(), KEY_USER_SHARES)
    payout = WideRatio([user_shares, App.globalGet(KEY_NAV_PER_SHARE)], [NAV_SCALE])
    assets_after_redeem = App.globalGet(KEY_TOTAL_ASSETS) - payout

    on_redeem = Seq(
        Assert(Txn.fee() >= INNER_PAYOUT_FEE),  # fee pooling for the fee-0 inner pay
        Assert(user_shares > Int(0)),
        Assert(App.globalGet(KEY_NAV_PER_SHARE) > Int(0)),
        Assert(App.globalGet(KEY_TOTAL_SHARES) >= user_shares),
        Assert(payout > Int(0)),
        Assert(App.globalGet(KEY_TOTAL_ASSETS) >= payout),
        Assert(ensure_solvency(assets_after_redeem)),
        InnerTxnBuilder.Begin(),
        InnerTxnBuilder.SetFields({
            TxnField.type_enum: TxnType.Payment,
            TxnField.receiver: Txn.sender(),
            TxnField.amount: payout,
            TxnField.fee: Int(0),
        }),
        InnerTxnBuilder.Submit(),
        App.localPut(Txn.sender(), KEY_USER_SHARES, Int(0)),
        App.localPut(Txn.sender(), KEY_USER_LAST_DEPOSIT_ROUND, Global.round()),
        App.globalPut(KEY_TOTAL_SHARES, App.globalGet(KEY_TOTAL_SHARES) - user_shares),
        App.globalPut(KEY_TOTAL_ASSETS, assets_after_redeem),
        If(App.globalGet(KEY_TOTAL_SHARES) == Int(0)).Then(
            App.globalPut(KEY_NAV_PER_SHARE, NAV_SCALE)  # seed a fresh vault at 1.0
        ),
        Return(Int(1)),
    )

    # ── Harvest: fold booked rewards into NAV ────────────────────────────
    pending = App.globalGet(KEY_PENDING_REWARDS)
    assets_after_harvest = App.globalGet(KEY_TOTAL_ASSETS) + pending

    on_harvest = Seq(
        Assert(pending > Int(0)),
        Assert(App.globalGet(KEY_TOTAL_SHARES) > Int(0)),
        Assert(ensure_solvency(assets_after_harvest)),
        App.globalPut(KEY_TOTAL_ASSETS, assets_after_harvest),
        App.globalPut(KEY_PENDING_REWARDS, Int(0)),
        Assert(
            WideRatio([assets_after_harvest, NAV_SCALE], [App.globalGet(KEY_TOTAL_SHARES)])
            > Int(0)
        ),
        App.globalPut(
            KEY_NAV_PER_SHARE,
            WideRatio([assets_after_harvest, NAV_SCALE], [App.globalGet(KEY_TOTAL_SHARES)]),
        ),
        Return(Int(1)),
    )

    # ── Rebalance: admin sets hedge, target delta and marked NAV ────────
    new_hedge_notional = read_uint64(Txn.application_args[1])
    new_target_delta_bps = read_uint64(Txn.application_args[2])
    new_nav_per_share = read_uint64(Txn.application_args[3])

    on_rebalance = Seq(
        Assert(require_admin()),
        Assert(new_nav_per_share > Int(0)),
        Assert(new_target_delta_bps <= BPS_DIVISOR),
        Assert(assert_nav_backed(new_nav_per_share)),
        App.globalPut(KEY_HEDGE_NOTIONAL, new_hedge_notional),
        App.globalPut(KEY_TARGET_DELTA_BPS, new_target_delta_bps),
        App.globalPut(KEY_NAV_PER_SHARE, new_nav_per_share),
        App.globalPut(KEY_LAST_REBALANCE_ROUND, Itob(Global.round())),
        Return(Int(1)),
    )

    # ── Snapshot risk: one deterministic write per strictly newer epoch ─
    snapshot_epoch = read_uint64(Txn.application_args[1])
    rho_bps = read_uint64(Txn.application_args[2])
    q_bps = read_uint64(Txn.application_args[3])
    delta_max_bps = read_uint64(Txn.application_args[4])
    gross_bps = read_uint64(Txn.application_args[5])
    staking_bps = read_uint64(Txn.application_args[6])
    hedge_bps = read_uint64(Txn.application_args[7])
    hedge_ratio_bps = read_uint64(Txn.application_args[8])
    delta_net_bps = read_uint64(Txn.application_args[9])
    packed_snapshot = Concat(
        Itob(rho_bps),
        Itob(q_bps),
        Itob(delta_max_bps),
        Itob(gross_bps),
        Itob(staking_bps),
        Itob(hedge_bps),
        Itob(hedge_ratio_bps),
        Itob(delta_net_bps),
    )

    on_snapshot_risk = Seq(
        Assert(require_admin()),
        Assert(snapshot_epoch > Btoi(App.globalGet(KEY_LAST_SNAPSHOT_EPOCH))),
        Assert(rho_bps <= MAX_RISK_BPS),
        Assert(q_bps <= MAX_RISK_BPS),
        Assert(delta_max_bps <= MAX_RISK_BPS),
        Assert(gross_bps <= MAX_RISK_BPS),
        Assert(staking_bps <= MAX_RISK_BPS),
        Assert(hedge_bps <= MAX_RISK_BPS),
        Assert(hedge_ratio_bps <= MAX_RISK_BPS),
        Assert(delta_net_bps <= MAX_RISK_BPS),
        App.globalPut(KEY_LAST_SNAPSHOT_EPOCH, Itob(snapshot_epoch)),
        App.globalPut(KEY_LAST_RISK_SNAPSHOT, packed_snapshot),
        Return(Int(1)),
    )

    # ── Emergency pause / unpause ────────────────────────────────────────
    on_emergency_pause = Seq(
        Assert(require_admin()),
        App.globalPut(KEY_PAUSED, Int(1)),
        Return(Int(1)),
    )

    on_unpause = Seq(
        Assert(require_admin()),
        App.globalPut(KEY_PAUSED, Int(0)),
        Return(Int(1)),
    )

    # ── Timelocked parameter update ──────────────────────────────────────
    new_risk_schema_version = read_uint64(Txn.application_args[1])
    updated_delta_bps = read_uint64(Txn.application_args[2])
    updated_hedge_notional = read_uint64(Txn.application_args[3])
    updated_nav_per_share = read_uint64(Txn.application_args[4])

    on_update_params = Seq(
        Assert(require_admin()),
        Assert(
            Global.latest_timestamp()
            >= App.globalGet(KEY_LAST_PARAM_CHANGE) + TIMELOCK_SECONDS
        ),
        Assert(updated_delta_bps <= BPS_DIVISOR),
        Assert(updated_nav_per_share > Int(0)),
        Assert(assert_nav_backed(updated_nav_per_share)),
        App.globalPut(KEY_RISK_SCHEMA_VERSION, Itob(new_risk_schema_version)),
        App.globalPut(KEY_TARGET_DELTA_BPS, updated_delta_bps),
        App.globalPut(KEY_HEDGE_NOTIONAL, updated_hedge_notional),
        App.globalPut(KEY_NAV_PER_SHARE, updated_nav_per_share),
        App.globalPut(KEY_LAST_PARAM_CHANGE, Global.latest_timestamp()),
        Return(Int(1)),
    )

    # ── Router: only NoOp calls may reach a named route ──────────────────
    on_noop = Cond(
        [Txn.application_args[0] == Bytes("deposit"), on_deposit],
        [Txn.application_args[0] == Bytes("redeem"), on_redeem],
        [Txn.application_args[0] == Bytes("harvest"), on_harvest],
        [Txn.application_args[0] == Bytes("rebalance"), on_rebalance],
        [Txn.application_args[0] == Bytes("snapshot_risk"), on_snapshot_risk],
        [Txn.application_args[0] == Bytes("emergency_pause"), on_emergency_pause],
        [Txn.application_args[0] == Bytes("unpause"), on_unpause],
        [Txn.application_args[0] == Bytes("update_params"), on_update_params],
    )

    return Cond(
        [Txn.application_id() == Int(0), on_creation],
        [Txn.on_completion() == OnComplete.OptIn, on_optin],
        [Txn.on_completion() == OnComplete.CloseOut, on_closeout],
        [Txn.on_completion() == OnComplete.NoOp, on_noop],
    )


# ---------------------------------------------------------------------------
# Clear State Program
# ---------------------------------------------------------------------------

def clear_state_program():
    # Clearing local state with a non-zero share balance would strand user funds.
    return Return(App.localGet(Txn.sender(), KEY_USER_SHARES) == Int(0))


# ---------------------------------------------------------------------------
# Public compile helper / CLI
# ---------------------------------------------------------------------------

def get_compiled_teal():
    approval_teal = compileTeal(approval_program(), mode=Mode.Application, version=8)
    clear_teal = compileTeal(clear_state_program(), mode=Mode.Application, version=8)
    return approval_teal, clear_teal


def _write_teal(out_dir):
    approval_teal, clear_teal = get_compiled_teal()
    output = Path(out_dir)
    output.mkdir(parents=True, exist_ok=True)
    (output / "approval.teal").write_text(approval_teal)
    (output / "clear.teal").write_text(clear_teal)
    print(
        "Compiled TEAL successfully! (Approval: %d bytes, Clear: %d bytes)"
        % (len(approval_teal), len(clear_teal))
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Compile the adaptive vault TEAL programs")
    parser.add_argument("--out-dir", required=True, help="Directory for approval.teal and clear.teal")
    _write_teal(parser.parse_args().out_dir)
