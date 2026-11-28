import { PeraWalletConnect } from '@perawallet/connect'

// Initialize PeraWalletConnect instance configured for Algorand TestNet (chainId: 416002)
export const peraWallet = new PeraWalletConnect({
  chainId: 416002,
  shouldShowSignTxnToast: true,
})
