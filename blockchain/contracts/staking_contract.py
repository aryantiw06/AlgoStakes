"""Algorand PyTeal Staking Smart Contract for AlgoStakes.

PyTeal 0.27 compatible implementation.
Subroutines that return uint64 use @Subroutine(TealType.uint64) with
a function body that returns an Expr — NOT a typed Python return annotation.
"""
from pyteal import (
    App,
    Assert,
    Btoi,
    Bytes,
    Balance,
    Cond,
    Global,
    Gtxn,
    If,
    InnerTxnBuilder,
    Int,
    Mode,
    MinBalance,
    OnComplete,
    Or,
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
KEY_TOTAL_STAKED = Bytes("total_staked")
KEY_TOTAL_REWARDS_PAID = Bytes("total_rewards_paid")
KEY_STAKE_COUNT = Bytes("stake_count")
KEY_IS_PAUSED = Bytes("is_paused")

# ---------------------------------------------------------------------------
# Local State Keys
# ---------------------------------------------------------------------------
KEY_USER_STAKE = Bytes("user_stake")
KEY_USER_START_TIME = Bytes("start_time")
KEY_USER_LOCK_DURATION = Bytes("lock_dur")
KEY_USER_PLAN_ID = Bytes("plan_id")
KEY_USER_LAST_CLAIM = Bytes("last_claim")
KEY_USER_TOTAL_CLAIMED = Bytes("total_claimed")

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
# Plan APY in basis points (10 000 bps = 100 %)
#   Plan 1: 8 % APY  → 800 bps   (lock: 300 s demo)
#   Plan 2: 14 % APY → 1 400 bps (lock: 600 s demo)
#   Plan 3: 22 % APY → 2 200 bps (lock: 1 800 s demo)
SECONDS_PER_YEAR = Int(31_536_000)   # 365 × 86 400
BPS_DIVISOR = Int(10_000)
MIN_STAKE_MICROALGOS = Int(1_000_000)  # 1 ALGO


# ---------------------------------------------------------------------------
# Subroutines — MUST use @Subroutine(TealType.X) with Expr-returning body
# ---------------------------------------------------------------------------

@Subroutine(TealType.uint64)
def get_plan_apy_bps(plan_id):
    """Return basis-point APY for the given plan_id."""
    return Cond(
        [plan_id == Int(1), Int(800)],
        [plan_id == Int(2), Int(1400)],
        [plan_id == Int(3), Int(2200)],
        [Int(1), Int(800)],           # default fallback
    )


@Subroutine(TealType.uint64)
def get_plan_lock_seconds(plan_id):
    """Return lock duration in seconds for the given plan_id."""
    return Cond(
        [plan_id == Int(1), Int(300)],
        [plan_id == Int(2), Int(600)],
        [plan_id == Int(3), Int(1800)],
        [Int(1), Int(300)],
    )


@Subroutine(TealType.uint64)
def calculate_accrued_reward(principal, plan_id, duration_seconds):
    """Deterministic integer reward: principal × apy_bps × seconds / (10 000 × seconds_per_year)."""
    return WideRatio(
        [principal, get_plan_apy_bps(plan_id), duration_seconds],
        [BPS_DIVISOR, SECONDS_PER_YEAR],
    )


# ---------------------------------------------------------------------------
# Approval Program
# ---------------------------------------------------------------------------

def approval_program():
    # ── Creation ──────────────────────────────────────────────────────────
    on_creation = Seq(
        App.globalPut(KEY_ADMIN, Txn.sender()),
        App.globalPut(KEY_TOTAL_STAKED, Int(0)),
        App.globalPut(KEY_TOTAL_REWARDS_PAID, Int(0)),
        App.globalPut(KEY_STAKE_COUNT, Int(0)),
        App.globalPut(KEY_IS_PAUSED, Int(0)),
        Return(Int(1)),
    )

    # ── Opt-in ────────────────────────────────────────────────────────────
    on_optin = Seq(
        App.localPut(Txn.sender(), KEY_USER_STAKE, Int(0)),
        App.localPut(Txn.sender(), KEY_USER_START_TIME, Int(0)),
        App.localPut(Txn.sender(), KEY_USER_LOCK_DURATION, Int(0)),
        App.localPut(Txn.sender(), KEY_USER_PLAN_ID, Int(0)),
        App.localPut(Txn.sender(), KEY_USER_LAST_CLAIM, Int(0)),
        App.localPut(Txn.sender(), KEY_USER_TOTAL_CLAIMED, Int(0)),
        Return(Int(1)),
    )

    # ── Close-out ─────────────────────────────────────────────────────────
    on_closeout = Seq(
        # Block closeout while stake is active to prevent fund loss
        Assert(App.localGet(Txn.sender(), KEY_USER_STAKE) == Int(0)),
        Return(Int(1)),
    )

    # ── Stake ─────────────────────────────────────────────────────────────
    # Grouped txn: Gtxn[0] = Payment to app, Gtxn[1] = AppCall("stake", plan_id)
    plan_arg = Btoi(Txn.application_args[1])
    stake_amount = Gtxn[0].amount()
    user_existing_stake = App.localGet(Txn.sender(), KEY_USER_STAKE)

    on_stake = Seq(
        Assert(App.globalGet(KEY_IS_PAUSED) == Int(0)),
        Assert(Global.group_size() == Int(2)),
        Assert(Gtxn[0].type_enum() == TxnType.Payment),
        Assert(Gtxn[0].receiver() == Global.current_application_address()),
        Assert(Gtxn[0].sender() == Txn.sender()),
        Assert(stake_amount >= MIN_STAKE_MICROALGOS),
        Assert(Or(plan_arg == Int(1), plan_arg == Int(2), plan_arg == Int(3))),
        Assert(user_existing_stake == Int(0)),       # one active stake per address
        App.localPut(Txn.sender(), KEY_USER_STAKE, stake_amount),
        App.localPut(Txn.sender(), KEY_USER_START_TIME, Global.latest_timestamp()),
        App.localPut(Txn.sender(), KEY_USER_LOCK_DURATION, get_plan_lock_seconds(plan_arg)),
        App.localPut(Txn.sender(), KEY_USER_PLAN_ID, plan_arg),
        App.localPut(Txn.sender(), KEY_USER_LAST_CLAIM, Global.latest_timestamp()),
        App.globalPut(KEY_TOTAL_STAKED, App.globalGet(KEY_TOTAL_STAKED) + stake_amount),
        App.globalPut(KEY_STAKE_COUNT, App.globalGet(KEY_STAKE_COUNT) + Int(1)),
        Return(Int(1)),
    )

    # ── Fund Pool (admin/sponsor deposits reward reserve) ─────────────────
    on_fund_pool = Seq(
        Assert(Global.group_size() == Int(2)),
        Assert(Txn.sender() == App.globalGet(KEY_ADMIN)),
        Assert(Gtxn[0].sender() == App.globalGet(KEY_ADMIN)),
        Assert(Gtxn[0].type_enum() == TxnType.Payment),
        Assert(Gtxn[0].receiver() == Global.current_application_address()),
        Return(Int(1)),
    )

    # ── Claim Rewards (without withdrawing principal) ──────────────────────
    current_stake_c = App.localGet(Txn.sender(), KEY_USER_STAKE)
    plan_c = App.localGet(Txn.sender(), KEY_USER_PLAN_ID)
    last_claim_c = App.localGet(Txn.sender(), KEY_USER_LAST_CLAIM)
    time_elapsed_c = Global.latest_timestamp() - last_claim_c
    claimable_reward = calculate_accrued_reward(current_stake_c, plan_c, time_elapsed_c)

    on_claim_rewards = Seq(
        Assert(current_stake_c > Int(0)),
        Assert(claimable_reward > Int(0)),
        # Never pay rewards from funds backing active principal or minimum balance.
        Assert(
            Balance(Global.current_application_address())
            >= App.globalGet(KEY_TOTAL_STAKED) + claimable_reward
            + MinBalance(Global.current_application_address())
        ),
        InnerTxnBuilder.Begin(),
        InnerTxnBuilder.SetFields({
            TxnField.type_enum: TxnType.Payment,
            TxnField.receiver: Txn.sender(),
            TxnField.amount: claimable_reward,
            TxnField.fee: Int(0),
        }),
        InnerTxnBuilder.Submit(),
        App.localPut(Txn.sender(), KEY_USER_LAST_CLAIM, Global.latest_timestamp()),
        App.localPut(
            Txn.sender(),
            KEY_USER_TOTAL_CLAIMED,
            App.localGet(Txn.sender(), KEY_USER_TOTAL_CLAIMED) + claimable_reward,
        ),
        App.globalPut(
            KEY_TOTAL_REWARDS_PAID,
            App.globalGet(KEY_TOTAL_REWARDS_PAID) + claimable_reward,
        ),
        Return(Int(1)),
    )

    # ── Withdraw (principal + final accrued reward after lock) ─────────────
    current_stake_w = App.localGet(Txn.sender(), KEY_USER_STAKE)
    plan_w = App.localGet(Txn.sender(), KEY_USER_PLAN_ID)
    stake_start_w = App.localGet(Txn.sender(), KEY_USER_START_TIME)
    lock_duration_w = App.localGet(Txn.sender(), KEY_USER_LOCK_DURATION)
    last_claim_w = App.localGet(Txn.sender(), KEY_USER_LAST_CLAIM)
    total_time_staked_w = Global.latest_timestamp() - last_claim_w
    final_reward = calculate_accrued_reward(current_stake_w, plan_w, total_time_staked_w)
    total_payout = current_stake_w + final_reward

    on_withdraw = Seq(
        Assert(current_stake_w > Int(0)),
        Assert(Global.latest_timestamp() >= stake_start_w + lock_duration_w),
        Assert(
            Balance(Global.current_application_address())
            >= App.globalGet(KEY_TOTAL_STAKED) + final_reward
            + MinBalance(Global.current_application_address())
        ),
        InnerTxnBuilder.Begin(),
        InnerTxnBuilder.SetFields({
            TxnField.type_enum: TxnType.Payment,
            TxnField.receiver: Txn.sender(),
            TxnField.amount: total_payout,
            TxnField.fee: Int(0),
        }),
        InnerTxnBuilder.Submit(),
        # Reset local state
        App.localPut(Txn.sender(), KEY_USER_STAKE, Int(0)),
        App.localPut(Txn.sender(), KEY_USER_START_TIME, Int(0)),
        App.localPut(Txn.sender(), KEY_USER_LOCK_DURATION, Int(0)),
        App.localPut(Txn.sender(), KEY_USER_PLAN_ID, Int(0)),
        App.localPut(Txn.sender(), KEY_USER_LAST_CLAIM, Int(0)),
        App.localPut(
            Txn.sender(),
            KEY_USER_TOTAL_CLAIMED,
            App.localGet(Txn.sender(), KEY_USER_TOTAL_CLAIMED) + final_reward,
        ),
        App.globalPut(KEY_TOTAL_STAKED, App.globalGet(KEY_TOTAL_STAKED) - current_stake_w),
        App.globalPut(
            KEY_TOTAL_REWARDS_PAID,
            App.globalGet(KEY_TOTAL_REWARDS_PAID) + final_reward,
        ),
        Return(Int(1)),
    )

    # ── Router ─────────────────────────────────────────────────────────────
    program = Cond(
        [Txn.application_id() == Int(0), on_creation],
        [Txn.on_completion() == OnComplete.OptIn, on_optin],
        [Txn.on_completion() == OnComplete.CloseOut, on_closeout],
        [Txn.application_args[0] == Bytes("stake"), on_stake],
        [Txn.application_args[0] == Bytes("fund_pool"), on_fund_pool],
        [Txn.application_args[0] == Bytes("claim"), on_claim_rewards],
        [Txn.application_args[0] == Bytes("withdraw"), on_withdraw],
    )
    return program


# ---------------------------------------------------------------------------
# Clear State Program
# ---------------------------------------------------------------------------

def clear_state_program():
    # Clearing local state while a stake exists would permanently strand principal.
    return Return(Int(0))


# ---------------------------------------------------------------------------
# Public compile helper
# ---------------------------------------------------------------------------

def get_compiled_teal():
    approval_teal = compileTeal(approval_program(), mode=Mode.Application, version=8)
    clear_teal = compileTeal(clear_state_program(), mode=Mode.Application, version=8)
    return approval_teal, clear_teal


if __name__ == "__main__":
    app_teal, clear_teal = get_compiled_teal()
    with open("approval.teal", "w") as f:
        f.write(app_teal)
    with open("clear.teal", "w") as f:
        f.write(clear_teal)
    print(
        "Compiled TEAL successfully! (Approval: %d bytes, Clear: %d bytes)"
        % (len(app_teal), len(clear_teal))
    )
