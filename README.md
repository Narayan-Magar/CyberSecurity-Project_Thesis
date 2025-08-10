# Blockchain-Based Secure Digital Evidence Storage System

## Overview
A comprehensive blockchain-based system for secure digital evidence storage designed specifically for cybercrime investigation in Kathmandu Valley. The system ensures forensic validity and legal integrity while providing real-time attack detection capabilities.

## Features
- **Secure Evidence Storage**: Immutable blockchain storage with cryptographic hashing
- **Access Control**: Role-based permissions for investigators, administrators, and legal authorities
- **Attack Detection**: Real-time monitoring and threat detection system
- **Forensic Integrity**: Chain of custody tracking and audit trails
- **Legal Compliance**: Meets digital evidence standards for court admissibility
- **Web Interface**: User-friendly dashboard for evidence management

## Technology Stack
- **Blockchain**: Ethereum (Ganache for development)
- **Smart Contracts**: Solidity with Truffle framework
- **Backend**: Python with Web3.py
- **Frontend**: HTML, CSS, JavaScript
- **Database**: SQLite for metadata storage
- **Security**: Cryptographic hashing, digital signatures

## Project Structure

narayan/
├── contracts/           # Smart contracts
├── migrations/          # Truffle migrations
├── backend/            # Python backend
├── frontend/           # HTML/CSS/JS frontend
├── config/             # Configuration files
├── tests/              # Test files
├── docs/               # Documentation
└── scripts/            # Utility scripts
```

## Quick Start
1. Install dependencies: `npm install` and `pip install -r requirements.txt`
2. Start Ganache: `ganache-cli`
3. Deploy contracts: `truffle migrate`
4. Start backend: `python backend/app.py`
5. Open frontend: Open `frontend/index.html` in browser

## Security Features
- SHA-256 hashing for evidence integrity
- Digital signatures for authentication
- Role-based access control
- Audit trail logging
- Real-time attack detection
- Encrypted communication channels

## Legal Compliance
- Chain of custody tracking
- Timestamp verification
- Digital signature validation
- Audit trail preservation
- Evidence integrity verification

## License
MIT License - For educational and research purposes 