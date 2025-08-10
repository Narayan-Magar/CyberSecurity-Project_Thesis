#!/usr/bin/env python3
"""
Test Ganache connection on port 8545
"""
from web3 import Web3
from web3.middleware import geth_poa_middleware

# Test connection to Ganache on port 8545
w3 = Web3(Web3.HTTPProvider("http://127.0.0.1:8545"))
w3.middleware_onion.inject(geth_poa_middleware, layer=0)

print("🔍 Testing Ganache on port 8545...")
print(f"✅ Connected: {w3.is_connected()}")

if w3.is_connected():
    accounts = w3.eth.accounts
    print(f"✅ Accounts: {len(accounts)}")
    print(f"✅ Default account: {accounts[0] if accounts else 'None'}")
    
    # Test balance
    if accounts:
        balance = w3.eth.get_balance(accounts[0])
        print(f"✅ Balance: {w3.from_wei(balance, 'ether')} ETH")
else:
    print("❌ Not connected to Ganache") 