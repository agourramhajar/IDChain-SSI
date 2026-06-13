# IDChain SSI - Self-Sovereign Identity System

> A complete implementation of a **Self-Sovereign Identity (SSI)** system based on **Blockchain** technology, developed as part of the Project-Based Learning module (APP) - Artificial Intelligence & Cybersecurity program, ENSA Beni Mellal.

---

## Concept

Traditional authentication systems rely on centralized databases and trusted third parties, creating structural vulnerabilities (data breaches, privacy violations).

**IDChain SSI** offers a decentralized alternative where the user **fully controls their digital identity**, without depending on any central authority. The system is built on three core principles:

- **Passwordless authentication** via cryptography
- **Selective disclosure** of identity attributes
- **Decentralized verification** without a central authority server

---

## Architecture

The system follows the **SSI trust triangle** with three distinct roles:

```
        +-------------+
        |   ISSUER    |  <- Issues credentials (e.g. university, employer)
        +------+------+
               |  Credential
               v
        +-------------+
        |   HOLDER    |  <- Owns and presents their identity (the user)
        +------+------+
               |  Presentation (ZKP)
               v
        +-------------+
        |  VERIFIER   |  <- Verifies identity without contacting the Issuer
        +-------------+
               |
               v
     Hyperledger Indy (Blockchain)
```

---

## Tech Stack

| Component | Technology |
|---|---|
| Decentralized ledger | Hyperledger Indy / VON Network |
| Issuer & Verifier agents | ACA-Py (Aries Cloud Agent Python) v1.5.0 |
| Holder wallet | Aries Framework JavaScript (AFJ) |
| Orchestration backend | Python / Flask |
| User interface | HTML / CSS / JavaScript |
| Infrastructure | Docker / Docker Compose |
| Communication protocol | DIDComm v2 |
| Cryptographic proof | Zero-Knowledge Proofs (ZKP) |

---

## Project Structure

```
IDChain-SSI/
├── docker-compose.yml      # Full infrastructure (4 Docker agents)
├── genesis.txt             # Hyperledger Indy network configuration
├── webhook_listener.py     # Flask backend - orchestration & webhooks
├── ssi_portal.html         # Multi-context web portal
├── .env.example            # Environment variables template
└── .gitignore
```

---

## Local Deployment

### Prerequisites

- [Docker](https://www.docker.com/) & Docker Compose
- Python 3.9+
- pip

### Setup

```bash
# 1. Clone the repository
git clone https://github.com/agourramhajar/IDChain-SSI.git
cd IDChain-SSI

# 2. Configure environment variables
cp .env.example .env
# Edit .env with your own values

# 3. Start the blockchain infrastructure
docker compose up -d

# 4. Install Python dependencies
pip install flask requests

# 5. Start the backend and portal
python webhook_listener.py
```

### Access the portal

Once running, open: **http://localhost:5005**

---

## SSI Cycle - 10 Steps

1. **Initialization** - DID registration on the blockchain
2. **Schema publication** - Identity attribute definition
3. **Credential Definition creation** - Cryptographic parameters setup
4. **Revocation registry** - Credential lifecycle management
5. **Issuer <-> Holder connection** - DIDComm channel establishment
6. **Credential issuance** - Secure transfer to the Holder wallet
7. **Holder <-> Verifier connection** - New DIDComm channel
8. **Presentation request** - Verifier specifies required attributes
9. **ZKP proof generation** - Selective disclosure by the Holder
10. **Decentralized verification** - Cryptographic validation without third party

---

## Use Cases

The multi-context portal covers 4 business domains:

| Domain | Description |
|---|---|
| Education | Diplomas, academic certifications |
| Healthcare | Medical records, prescriptions |
| Enterprise | Employment certificates, access badges |
| Government | National ID, official documents |

---

## Security

- Secrets (wallet keys, seeds) are managed via **environment variables** (`.env` file, never committed)
- Copy `.env.example` to `.env` and fill in your own values before deployment
- In production, use a secrets manager (Vault, AWS Secrets Manager, etc.)

---

## Authors

Developed by a team of 2 students in Artificial Intelligence & Cybersecurity
Supervised by **Pr. ENNAHBAOUI** - ENSA Beni Mellal, Sultan Moulay Slimane University
Academic year: 2025-2026

---

## License

This project was developed in an academic context. All rights reserved.
