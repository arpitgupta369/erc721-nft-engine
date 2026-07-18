"""
test_erc721.py - Correctness tests for the ERC-721 engine.

Run:  python test_erc721.py        (a tiny zero-dependency test runner)
 or:  python -m unittest test_erc721

Covers: minting uniqueness, ownerOf/balanceOf accounting, authorized and
UNauthorized transfers, single-token approval (and its clearing on transfer),
operator approval + revocation, tokenURI format, and deterministic metadata.
"""

import unittest

from erc721 import ERC721, ERC721Error, new_address, ZERO_ADDRESS
from metadata import build_metadata


class TestMintingAndViews(unittest.TestCase):
    def setUp(self):
        self.nft = ERC721("Test", "TST", base_uri="ipfs://t/")
        self.alice = new_address()

    def test_mint_assigns_unique_ids(self):
        ids = [self.nft.mint(self.alice) for _ in range(5)]
        self.assertEqual(ids, [1, 2, 3, 4, 5])
        self.assertEqual(len(set(ids)), 5)

    def test_balance_and_owner(self):
        tid = self.nft.mint(self.alice)
        self.assertEqual(self.nft.owner_of(tid), self.alice)
        self.assertEqual(self.nft.balance_of(self.alice), 1)

    def test_mint_to_zero_rejected(self):
        with self.assertRaises(ERC721Error):
            self.nft.mint(ZERO_ADDRESS)

    def test_duplicate_id_rejected(self):
        self.nft.mint(self.alice, token_id=42)
        with self.assertRaises(ERC721Error):
            self.nft.mint(self.alice, token_id=42)

    def test_ownerof_nonexistent_rejected(self):
        with self.assertRaises(ERC721Error):
            self.nft.owner_of(999)


class TestTransfers(unittest.TestCase):
    def setUp(self):
        self.nft = ERC721("Test", "TST")
        self.alice = new_address()
        self.bob = new_address()
        self.carol = new_address()
        self.tid = self.nft.mint(self.alice)

    def test_owner_can_transfer(self):
        self.nft.transfer_from(self.alice, self.alice, self.bob, self.tid)
        self.assertEqual(self.nft.owner_of(self.tid), self.bob)
        self.assertEqual(self.nft.balance_of(self.alice), 0)
        self.assertEqual(self.nft.balance_of(self.bob), 1)

    def test_unauthorized_transfer_rejected(self):
        # Carol is neither owner, approved, nor operator -> must fail.
        with self.assertRaises(ERC721Error):
            self.nft.transfer_from(self.carol, self.alice, self.carol, self.tid)
        # Ownership unchanged after the failed attempt.
        self.assertEqual(self.nft.owner_of(self.tid), self.alice)

    def test_transfer_from_wrong_owner_rejected(self):
        # Even the owner cannot claim the token came `frm` someone else.
        with self.assertRaises(ERC721Error):
            self.nft.transfer_from(self.alice, self.bob, self.carol, self.tid)

    def test_transfer_to_zero_rejected(self):
        with self.assertRaises(ERC721Error):
            self.nft.transfer_from(self.alice, self.alice, ZERO_ADDRESS, self.tid)


class TestApprovals(unittest.TestCase):
    def setUp(self):
        self.nft = ERC721("Test", "TST")
        self.alice = new_address()
        self.bob = new_address()
        self.carol = new_address()
        self.tid = self.nft.mint(self.alice)

    def test_single_token_approval_allows_transfer(self):
        self.nft.approve(self.alice, self.carol, self.tid)
        self.assertEqual(self.nft.get_approved(self.tid), self.carol)
        self.nft.transfer_from(self.carol, self.alice, self.bob, self.tid)
        self.assertEqual(self.nft.owner_of(self.tid), self.bob)

    def test_approval_cleared_after_transfer(self):
        self.nft.approve(self.alice, self.carol, self.tid)
        self.nft.transfer_from(self.carol, self.alice, self.bob, self.tid)
        # New owner (Bob) should not inherit Alice's approval to Carol.
        self.assertEqual(self.nft.get_approved(self.tid), ZERO_ADDRESS)

    def test_non_owner_cannot_approve(self):
        with self.assertRaises(ERC721Error):
            self.nft.approve(self.carol, self.bob, self.tid)

    def test_operator_can_transfer_all(self):
        market = new_address()
        t2 = self.nft.mint(self.alice)
        self.nft.set_approval_for_all(self.alice, market, True)
        self.assertTrue(self.nft.is_approved_for_all(self.alice, market))
        self.nft.transfer_from(market, self.alice, self.bob, self.tid)
        self.nft.transfer_from(market, self.alice, self.bob, t2)
        self.assertEqual(self.nft.balance_of(self.bob), 2)

    def test_operator_revocation(self):
        market = new_address()
        self.nft.set_approval_for_all(self.alice, market, True)
        self.nft.set_approval_for_all(self.alice, market, False)
        self.assertFalse(self.nft.is_approved_for_all(self.alice, market))
        with self.assertRaises(ERC721Error):
            self.nft.transfer_from(market, self.alice, self.bob, self.tid)


class TestMetadata(unittest.TestCase):
    def setUp(self):
        self.nft = ERC721("Test", "TST", base_uri="ipfs://glyphs/")
        self.alice = new_address()

    def test_token_uri_format(self):
        tid = self.nft.mint(self.alice)
        self.assertEqual(self.nft.token_uri(tid), "ipfs://glyphs/1.json")

    def test_metadata_is_deterministic(self):
        a = build_metadata(7)
        b = build_metadata(7)
        self.assertEqual(a, b)

    def test_metadata_schema(self):
        meta = build_metadata(3)
        self.assertIn("name", meta)
        self.assertIn("image", meta)
        self.assertIsInstance(meta["attributes"], list)
        # Every attribute carries a trait_type + value.
        for attr in meta["attributes"]:
            self.assertIn("trait_type", attr)
            self.assertIn("value", attr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
