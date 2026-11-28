/**
 * Algorand staking transaction builder.
 * Constructs grouped transactions for opt-in, stake, claim, and withdraw.
 * All transactions are signed by the user via Pera Wallet — the backend never holds private keys.
 */
import algosdk from 'algosdk'

const ALGOD_SERVER = 'https://testnet-api.algonode.cloud'
const ALGOD_PORT = ''
const ALGOD_TOKEN = ''

function getAlgodClient() {
  return new algosdk.Algodv2(ALGOD_TOKEN, ALGOD_SERVER, ALGOD_PORT)
}

/** Fetch suggested params from AlgoNode TestNet */
async function getSuggestedParams() {
  const client = getAlgodClient()
  const params = await client.getTransactionParams().do()
  return params
}

/**
 * Check opt-in status. Returns null when the node lookup fails so callers can
 * distinguish "not opted in" from "unknown" instead of prompting a duplicate
 * opt-in after a transient AlgoNode error.
 */
export async function fetchOptInStatus(
  walletAddress: string,
  appId: number
): Promise<boolean | null> {
  try {
    const resp = await fetch(`${ALGOD_SERVER}/v2/accounts/${walletAddress}`)
    if (!resp.ok) return null
    const data = await resp.json()
    const apps: any[] = data['apps-local-state'] || []
    return apps.some((a: any) => a.id === appId)
  } catch {
    return null
  }
}

/** Boolean convenience wrapper for callers that only need a yes/no answer. */
export async function hasOptedIn(walletAddress: string, appId: number): Promise<boolean> {
  return (await fetchOptInStatus(walletAddress, appId)) === true
}

/**
 * Build an opt-in transaction for the staking app.
 * Returns a base64-encoded unsigned transaction for Pera Wallet to sign.
 */
export async function buildOptInTxn(walletAddress: string, appId: number): Promise<algosdk.Transaction> {
  const params = await getSuggestedParams()
  return algosdk.makeApplicationOptInTxnFromObject({ sender: walletAddress, appIndex: appId, suggestedParams: params })
}

/**
 * Build a grouped stake transaction:
 *   [0] PaymentTxn: walletAddress → appAddress (stakeAmountMicroAlgos)
 *   [1] AppCallTxn: "stake" + plan_id
 * Returns the two ungrouped transactions; call algosdk.assignGroupID before signing.
 */
export async function buildStakeTxns(
  walletAddress: string,
  appId: number,
  appAddress: string,
  stakeAmountMicroAlgos: number,
  planId: number
): Promise<algosdk.Transaction[]> {
  const params = await getSuggestedParams()

  const paymentTxn = algosdk.makePaymentTxnWithSuggestedParamsFromObject({
    sender: walletAddress, receiver: appAddress, amount: BigInt(stakeAmountMicroAlgos), suggestedParams: params,
  })

  const appArgs = [
    new TextEncoder().encode('stake'),
    algosdk.encodeUint64(planId),
  ]

  const appCallTxn = algosdk.makeApplicationNoOpTxnFromObject({
    sender: walletAddress, suggestedParams: params, appIndex: appId, appArgs,
  })

  // Assign group ID
  algosdk.assignGroupID([paymentTxn, appCallTxn])
  return [paymentTxn, appCallTxn]
}

/**
 * Build a "claim" app call transaction.
 * The inner transaction (reward payout) is handled by the smart contract.
 */
export async function buildClaimTxn(
  walletAddress: string,
  appId: number
): Promise<algosdk.Transaction> {
  const params = await getSuggestedParams()
  // Extra fee to cover inner txn (0.001 ALGO each = 2000 microAlgos total)
  params.fee = 2000n
  params.flatFee = true

  const appArgs = [new TextEncoder().encode('claim')]
  return algosdk.makeApplicationNoOpTxnFromObject({ sender: walletAddress, suggestedParams: params, appIndex: appId, appArgs })
}

/**
 * Build a "withdraw" app call transaction.
 * The inner transaction (principal + final reward) is handled by the smart contract.
 */
export async function buildWithdrawTxn(
  walletAddress: string,
  appId: number
): Promise<algosdk.Transaction> {
  const params = await getSuggestedParams()
  params.fee = 2000n
  params.flatFee = true

  const appArgs = [new TextEncoder().encode('withdraw')]
  return algosdk.makeApplicationNoOpTxnFromObject({ sender: walletAddress, suggestedParams: params, appIndex: appId, appArgs })
}

/**
 * Submit signed transactions to Algorand TestNet via AlgoNode.
 *
 * IMPORTANT: Algod's POST /v2/transactions returns the ID of the FIRST
 * transaction in a group (go-algorand keeps this for backwards compatibility).
 * A staking group is [payment, "stake" app call], and the backend must receive
 * the app-call txid because it verifies the selector and local-state delta.
 * Callers of grouped transactions therefore pass the wanted member's txid.
 */
export async function submitSignedTxns(
  signedTxns: Uint8Array[],
  preferredTxId?: string
): Promise<string> {
  const client = getAlgodClient()
  const response = await client.sendRawTransaction(signedTxns).do()
  return preferredTxId || response.txid
}

/** Wait for transaction confirmation (up to 4 rounds ≈ ~16 seconds on TestNet). */
export async function waitForConfirmation(txId: string): Promise<Record<string, any>> {
  const client = getAlgodClient()
  return await algosdk.waitForConfirmation(client, txId, 4)
}
