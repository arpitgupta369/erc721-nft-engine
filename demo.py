"""
demo.py - End-to-end walkthrough of the ERC-721 engine.

Run:  python demo.py --demo

It mints NFTs, transfers one directly, exercises single-token approval and
operator (approve-for-all) transfers, REJECTS an unauthorized transfer, and
writes token metadata JSON to ./out. All console output is plain ASCII.
"""

import argparse
import json

from erc721 import ERC721, ERC721Error, new_address
from metadata import build_metadata, write_metadata_file


def short(addr: str) -> str:
    """Shorten an address for display: 0x1234...abcd."""
    return addr[:6] + ".." + addr[-4:]


def line():
    print("-" * 62)


def run_demo():
    print("ERC-721 NFT Engine -- demo")
    line()

    # --- cast of characters -------------------------------------------------
    alice = new_address()
    bob = new_address()
    carol = new_address()
    market = new_address()  # an "operator" contract, e.g. a marketplace
    print("Alice  :", short(alice))
    print("Bob    :", short(bob))
    print("Carol  :", short(carol))
    print("Market :", short(market), "(operator)")
    line()

    nft = ERC721("Reference Glyphs", "GLYPH", base_uri="ipfs://glyphs/")
    print("Collection: %s (%s)" % (nft.name, nft.symbol))
    line()

    # --- 1. mint ------------------------------------------------------------
    print("[1] Mint 3 tokens to Alice")
    ids = [nft.mint(alice) for _ in range(3)]
    print("    minted tokenIds:", ids)
    print("    Alice balance  :", nft.balance_of(alice))
    print("    ownerOf(1)     :", short(nft.owner_of(1)))
    line()

    # --- 2. direct transfer -------------------------------------------------
    print("[2] Alice transfers token 1 to Bob (she is the owner)")
    nft.transfer_from(caller=alice, frm=alice, to=bob, token_id=1)
    print("    ownerOf(1)     :", short(nft.owner_of(1)), "(== Bob)")
    print("    Alice balance  :", nft.balance_of(alice))
    print("    Bob balance    :", nft.balance_of(bob))
    line()

    # --- 3. reject unauthorized transfer ------------------------------------
    print("[3] Carol tries to steal token 2 (owned by Alice) -- must FAIL")
    try:
        nft.transfer_from(caller=carol, frm=alice, to=carol, token_id=2)
        print("    ERROR: unauthorized transfer succeeded (BUG!)")
    except ERC721Error as exc:
        print("    rejected as expected:", exc)
    print("    ownerOf(2) still:", short(nft.owner_of(2)), "(== Alice)")
    line()

    # --- 4. single-token approval -------------------------------------------
    print("[4] Alice approves Carol for token 2, then Carol transfers it")
    nft.approve(caller=alice, approved=carol, token_id=2)
    print("    getApproved(2) :", short(nft.get_approved(2)), "(== Carol)")
    nft.transfer_from(caller=carol, frm=alice, to=carol, token_id=2)
    print("    ownerOf(2)     :", short(nft.owner_of(2)), "(== Carol)")
    print("    approval cleared after transfer, getApproved(2):",
          "ZERO" if nft.get_approved(2) == "0x" + "0" * 40 else "SET")
    line()

    # --- 5. operator approval (setApprovalForAll) ---------------------------
    print("[5] Alice authorizes Market as operator for ALL her tokens")
    nft.set_approval_for_all(caller=alice, operator=market, approved=True)
    print("    isApprovedForAll(Alice, Market):",
          nft.is_approved_for_all(alice, market))
    print("    Market moves Alice's token 3 to Bob on her behalf")
    nft.transfer_from(caller=market, frm=alice, to=bob, token_id=3)
    print("    ownerOf(3)     :", short(nft.owner_of(3)), "(== Bob)")
    line()

    # --- 6. tokenURI + metadata generation ----------------------------------
    print("[6] Generate metadata JSON for the minted tokens")
    for token_id in ids:
        uri = nft.token_uri(token_id)
        path = write_metadata_file(token_id, out_dir="out")
        print("    tokenURI(%d) = %s  ->  %s" % (token_id, uri, path))
    print()
    print("    Sample metadata for token 3:")
    print(json.dumps(build_metadata(3), indent=2))
    line()

    # --- final ledger -------------------------------------------------------
    print("Final ledger:")
    print("    Alice :", nft.balance_of(alice), "token(s)")
    print("    Bob   :", nft.balance_of(bob), "token(s)")
    print("    Carol :", nft.balance_of(carol), "token(s)")
    print("    total minted:", nft.total_minted())
    print("    events emitted:", len(nft.events))
    line()
    print("Demo complete. Metadata written to ./out")


def main():
    parser = argparse.ArgumentParser(description="ERC-721 NFT engine demo")
    parser.add_argument("--demo", action="store_true", help="run the full walkthrough")
    args = parser.parse_args()

    # Default to running the demo so `python demo.py` also does something useful.
    if args.demo or True:
        run_demo()


if __name__ == "__main__":
    main()
