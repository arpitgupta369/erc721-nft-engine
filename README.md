# ERC-721 NFT Engine

**A faithful, readable Python simulation of the ERC-721 Non-Fungible Token standard - ownership, approvals, transfers, and tokenURI metadata, with zero blockchain dependencies.**

## What this is

[ERC-721 (EIP-721)](https://eips.ethereum.org/EIPS/eip-721) is the Ethereum standard for **non-fungible tokens (NFTs)**: every token is a unique, indivisible unit tracked by a `tokenId`, with exactly one owner at a time. It is the contract interface behind virtually every NFT collection (art, game items, domain names) on EVM chains.

This project reimplements the *ownership ledger and authorization state machine* of ERC-721 in pure Python - the exact rules a Solidity contract enforces (`ownerOf`, `balanceOf`, `transferFrom`, `approve`, `setApprovalForAll`, `tokenURI`), minus the chain, gas, and signatures. It is meant to make the token-ownership logic easy to read, test, and reason about. It also bundles a deterministic **metadata JSON generator** that mirrors the OpenSea-style schema a `tokenURI` resolves to.

## How it works

The engine keeps the same storage layout an on-chain contract would use, in plain dicts:

- `_owners: tokenId -> owner address`
- `_balances: owner -> token count`
- `_token_approvals: tokenId -> single approved address`
- `_operator_approvals: owner -> {operator -> bool}`

The behaviour follows the spec:

1. **Mint** - `mint(to)` assigns a fresh, monotonically increasing `tokenId` to `to`, bumps its balance, and emits a `Transfer` event *from the zero address* (how the standard models minting). Token ids are unique forever; re-minting an id reverts.
2. **Authorization predicate** - the heart of the standard. A caller may move a token **iff** it is one of:
   - the token's current **owner**, or
   - the address **approved for that specific token** (`getApproved(tokenId)`), or
   - an **operator approved for all** of the owner's tokens (`isApprovedForAll(owner, operator)`).

   Formally: `authorized = (spender == owner) OR (getApproved(id) == spender) OR isApprovedForAll(owner, spender)`.
3. **transferFrom** - checks the predicate, verifies `frm` really is the current owner and `to` is not the zero address, **clears the per-token approval** (the new owner must not inherit the old owner's allowance), then updates balances and ownership and emits `Transfer`.
4. **approve / setApprovalForAll** - `approve` grants a single-token allowance (only the owner or one of its operators may set it); `setApprovalForAll` toggles blanket operator control over every token an address holds.
5. **tokenURI** - returns `baseURI + tokenId + ".json"`, the pointer to the token's metadata document. The metadata generator derives traits deterministically from `SHA-256(tokenId)` (a reproducible "art generator" analog - trait values are public and predictable by design, **not** secure randomness).

An unauthorized `transferFrom` fails the predicate and reverts (`ERC721Error`), leaving ownership untouched - this is the "reject the theft" case the demo and tests exercise.

## Features

- Complete ERC-721 core surface: `mint`, `ownerOf`, `balanceOf`, `transferFrom`, `approve`, `getApproved`, `setApprovalForAll`, `isApprovedForAll`, `tokenURI`.
- Correct authorization: owner / single-token-approved / approved-operator, with everything else rejected.
- Spec-accurate edge cases: zero-address mint/transfer rejected, duplicate `tokenId` rejected, wrong-`frm` transfer rejected, per-token approval cleared on transfer.
- Append-only **event log** (`Transfer`, `Approval`, `ApprovalForAll`) mirroring on-chain events.
- Deterministic **metadata JSON generator** in OpenSea `attributes` schema, writable to disk (`out/<id>.json`).
- `--demo` walkthrough and a full `unittest` suite (17 tests) that verifies correct behaviour *and* that forgeries/unauthorized transfers are rejected.
- Pure Python standard library. No third-party packages.

## Tech stack

- **Python 3.8+** (standard library only: `hashlib`, `secrets`, `json`, `os`, `argparse`, `unittest`).
- `secrets` (a CSPRNG) is used for address generation - never the `random` module for any key-adjacent material.

## Installation

```bash
git clone https://github.com/arpitgupta369/erc721-nft-engine.git
cd erc721-nft-engine
# No dependencies to install - pure standard library.
python --version   # 3.8 or newer
```

## Usage

Run the end-to-end demo:

```bash
python demo.py --demo
```

Expected output (addresses are random each run):

```
ERC-721 NFT Engine -- demo
--------------------------------------------------------------
Alice  : 0x8f3a..1c04
Bob    : 0x21be..9d77
Carol  : 0x0af5..b3e2
Market : 0xc7d1..44a9 (operator)
--------------------------------------------------------------
Collection: Reference Glyphs (GLYPH)
--------------------------------------------------------------
[1] Mint 3 tokens to Alice
    minted tokenIds: [1, 2, 3]
    Alice balance  : 3
    ownerOf(1)     : 0x8f3a..1c04
--------------------------------------------------------------
[2] Alice transfers token 1 to Bob (she is the owner)
    ownerOf(1)     : 0x21be..9d77 (== Bob)
    Alice balance  : 2
    Bob balance    : 1
--------------------------------------------------------------
[3] Carol tries to steal token 2 (owned by Alice) -- must FAIL
    rejected as expected: caller is not token owner nor approved
    ownerOf(2) still: 0x8f3a..1c04 (== Alice)
--------------------------------------------------------------
[4] Alice approves Carol for token 2, then Carol transfers it
    getApproved(2) : 0x0af5..b3e2 (== Carol)
    ownerOf(2)     : 0x0af5..b3e2 (== Carol)
    approval cleared after transfer, getApproved(2): ZERO
--------------------------------------------------------------
[5] Alice authorizes Market as operator for ALL her tokens
    isApprovedForAll(Alice, Market): True
    Market moves Alice's token 3 to Bob on her behalf
    ownerOf(3)     : 0x21be..9d77 (== Bob)
--------------------------------------------------------------
[6] Generate metadata JSON for the minted tokens
    tokenURI(1) = ipfs://glyphs/1.json  ->  out/1.json
    tokenURI(2) = ipfs://glyphs/2.json  ->  out/2.json
    tokenURI(3) = ipfs://glyphs/3.json  ->  out/3.json

    Sample metadata for token 3:
{
  "name": "Glyph #3",
  "description": "Glyph #3 is a procedurally generated collectible from the erc721-nft-engine reference collection.",
  "image": "ipfs://images/3.png",
  "attributes": [
    {
      "trait_type": "Background",
      "value": "Void"
    },
    ...
  ]
}
--------------------------------------------------------------
Final ledger:
    Alice : 0 token(s)
    Bob   : 2 token(s)
    Carol : 1 token(s)
    total minted: 3
    events emitted: 8
--------------------------------------------------------------
Demo complete. Metadata written to ./out
```

Run the test suite:

```bash
python test_erc721.py
# ... Ran 17 tests ... OK
```

## Project structure

```
erc721-nft-engine/
├── erc721.py          # ERC-721 core: ownership ledger + authorization state machine
├── metadata.py        # Deterministic tokenURI metadata JSON generator
├── demo.py            # --demo walkthrough (mint, transfer, approvals, reject theft)
├── test_erc721.py     # unittest suite verifying correctness + rejections
├── README.md
├── LICENSE
└── .gitignore
```

## Security / Educational disclaimer

**This is an educational / reference implementation. It is NOT audited, NOT constant-time, and NOT intended for production, mainnet, or any handling of real funds or real assets.** It is an in-memory model of the ERC-721 *rules* - there is no blockchain, no consensus, no gas metering, no cryptographic signatures, and no `safeTransferFrom` receiver-hook (ERC721Receiver) protection. Metadata "randomness" is deterministic `SHA-256(tokenId)` and is public by design, not secure entropy. Address generation uses `secrets` (a CSPRNG) rather than the `random` module as good hygiene, but these are toy addresses, not real accounts. Do not deploy this as a real contract. Use it to learn how NFT ownership and approvals work.

---

Built by **Arpit Gupta** - [GitHub](https://github.com/arpitgupta369) . [LinkedIn](https://linkedin.com/in/arpit-gupta-060b302a7/)
