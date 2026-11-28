import React, { createContext, useContext, useState, useEffect, useCallback } from 'react'
import { peraWallet } from '../services/peraWallet'

interface WalletContextType {
  walletAddress: string | null
  isConnected: boolean
  isConnecting: boolean
  algoBalance: number | null
  connectWallet: () => Promise<string | null>
  disconnectWallet: () => Promise<void>
  signTransaction: (txGroups: any[]) => Promise<Uint8Array[]>
  refreshBalance: () => Promise<void>
  error: string | null
}

const WalletContext = createContext<WalletContextType | undefined>(undefined)

const ALGOD_SERVER = 'https://testnet-api.algonode.cloud'

export const WalletProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [walletAddress, setWalletAddress] = useState<string | null>(null)
  const [isConnecting, setIsConnecting] = useState(false)
  const [algoBalance, setAlgoBalance] = useState<number | null>(null)
  const [error, setError] = useState<string | null>(null)

  // Fetch real on-chain balance from AlgoNode TestNet
  const fetchBalance = useCallback(async (address: string) => {
    try {
      const resp = await fetch(`${ALGOD_SERVER}/v2/accounts/${address}`)
      if (resp.ok) {
        const data = await resp.json()
        const microAlgos = data.amount || 0
        setAlgoBalance(microAlgos / 1e6)
      }
    } catch (err) {
      console.warn('Failed to fetch on-chain balance for address:', address, err)
    }
  }, [])

  const refreshBalance = useCallback(async () => {
    if (walletAddress) {
      await fetchBalance(walletAddress)
    }
  }, [walletAddress, fetchBalance])

  // Reconnect previous session on mount
  useEffect(() => {
    peraWallet
      .reconnectSession()
      .then((accounts) => {
        peraWallet.connector?.on('disconnect', handleDisconnect)
        if (accounts.length > 0) {
          setWalletAddress(accounts[0])
          fetchBalance(accounts[0])
        }
      })
      .catch((err) => {
        console.info('No active Pera Wallet session to reconnect:', err)
      })

    return () => {
      peraWallet.connector?.off('disconnect')
    }
  }, [fetchBalance])

  const handleDisconnect = () => {
    setWalletAddress(null)
    setAlgoBalance(null)
  }

  const connectWallet = async (): Promise<string | null> => {
    setIsConnecting(true)
    setError(null)
    try {
      const accounts = await peraWallet.connect()
      peraWallet.connector?.on('disconnect', handleDisconnect)

      if (accounts && accounts.length > 0) {
        const addr = accounts[0]
        setWalletAddress(addr)
        await fetchBalance(addr)
        setIsConnecting(false)
        return addr
      }
      setIsConnecting(false)
      return null
    } catch (err: any) {
      console.error('Pera Wallet connection error:', err)
      if (err?.data?.type !== 'CONNECT_MODAL_CLOSED') {
        setError(err.message || 'Failed to connect to Pera Wallet')
      }
      setIsConnecting(false)
      return null
    }
  }

  const disconnectWallet = async () => {
    try {
      await peraWallet.disconnect()
    } catch (err) {
      console.warn('Error during Pera Wallet disconnect:', err)
    } finally {
      handleDisconnect()
    }
  }

  const signTransaction = async (txGroups: any[]): Promise<Uint8Array[]> => {
    setError(null)
    try {
      const signedTxns = await peraWallet.signTransaction(txGroups)
      return signedTxns
    } catch (err: any) {
      console.error('Pera Wallet transaction signing rejected/failed:', err)
      const msg = err.message || 'Transaction signing rejected in Pera Wallet'
      setError(msg)
      throw new Error(msg)
    }
  }

  return (
    <WalletContext.Provider
      value={{
        walletAddress,
        isConnected: !!walletAddress,
        isConnecting,
        algoBalance,
        connectWallet,
        disconnectWallet,
        signTransaction,
        refreshBalance,
        error,
      }}
    >
      {children}
    </WalletContext.Provider>
  )
}

export const useWallet = (): WalletContextType => {
  const context = useContext(WalletContext)
  if (!context) {
    throw new Error('useWallet must be used within a WalletProvider')
  }
  return context
}
