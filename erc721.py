"""
erc721.py - A faithful in-memory simulation of the ERC-721 Non-Fungible Token
standard (EIP-721).

This models the *ownership ledger* and *authorization rules* of ERC-721 exactly
as a Solidity contract would, but in pure Python with no chain, no gas, and no
signatures. It exists to make the token-ownership state machine easy to read,
poke at, and test.

Key ERC-721 concepts implemented here:

  * ownerOf(tokenId)      -> the single current owner of a unique tokenId
  * balanceOf(owner)      -> how many tokens an address owns
  * transferFrom(...)     -> move a token, enforcing authorization
  * approve(...)          -> grant a single-token spending allowance
  * setApprovalForAll(...) -> grant an operator control over ALL your tokens
  * tokenURI(tokenId)     -> pointer to the token's off-chain metadata JSON

Authorization rule (the heart of the standard): a token may be moved only by
its owner, by the address approved for that specific token, or by an operator
approved for all of the owner's tokens. Any other caller is rejected -- this is
what the demo's "unauthorized transfer" case exercises.

EDUCATIONAL / REFERENCE ONLY. Not audited. Not for production or real assets.
"""

import secrets


# ERC-721 uses the zero address as a sentinel for "no owner" / "burn target".
ZERO_ADDRESS = "0x" + "0" * 40


def new_address() -> str:
    """Return a fresh, random 20-byte hex address.

    We use `secrets` (a CSPRNG) rather than the `random` module. Addresses are
    not secret, but any material that could ever be key-adjacent should come
    from a cryptographically secure source as a matter of habit.
    """
    return "0x" + secrets.token_hex(20)


class ERC721Error(Exception):
    """Raised when an ERC-721 rule is violated (mirrors a Solidity revert)."""


class ERC721:
    """An in-memory ERC-721 token collection.

    All state lives in plain dicts, mirroring the storage layout an on-chain
    contract would use.
    """

    def __init__(self, name: str, symbol: str, base_uri: str = "ipfs://collection/"):
        self.name = name
        self.symbol = symbol
        self.base_uri = base_uri

        # Core storage (same shape as the reference Solidity contract):
        self._owners = {}            # tokenId        -> owner address
        self._balances = {}          # owner address  -> token count
        self._token_approvals = {}   # tokenId        -> single approved address
        self._operator_approvals = {}  # owner -> {operator -> bool}

        # A monotonically increasing counter so each minted tokenId is unique.
        self._next_id = 1

        # An append-only event log, like the events a real contract would emit.
        self.events = []

    # ------------------------------------------------------------------ #
    # Internal helpers
    # ------------------------------------------------------------------ #
    def _emit(self, name: str, **fields):
        self.events.append((name, fields))

    def _exists(self, token_id: int) -> bool:
        return token_id in self._owners

    def _require_minted(self, token_id: int):
        if not self._exists(token_id):
            raise ERC721Error("query for nonexistent token %r" % token_id)

    def _is_approved_or_owner(self, spender: str, token_id: int) -> bool:
        """The authorization predicate at the core of ERC-721 transfers.

        A spender is authorized iff it is the owner, the per-token approved
        address, or an approved operator for the owner.
        """
        owner = self.owner_of(token_id)
        return (
            spender == owner
            or self.get_approved(token_id) == spender
            or self.is_approved_for_all(owner, spender)
        )

    # ------------------------------------------------------------------ #
    # Read-only views
    # ------------------------------------------------------------------ #
    def balance_of(self, owner: str) -> int:
        if owner == ZERO_ADDRESS:
            raise ERC721Error("balance query for the zero address")
        return self._balances.get(owner, 0)

    def owner_of(self, token_id: int) -> str:
        self._require_minted(token_id)
        return self._owners[token_id]

    def get_approved(self, token_id: int) -> str:
        self._require_minted(token_id)
        return self._token_approvals.get(token_id, ZERO_ADDRESS)

    def is_approved_for_all(self, owner: str, operator: str) -> bool:
        return self._operator_approvals.get(owner, {}).get(operator, False)

    def token_uri(self, token_id: int) -> str:
        """Return the metadata pointer for a token: baseURI + tokenId + .json.

        This matches the common convention used by OpenSea-style collections,
        where each token resolves to a JSON document (see metadata.py).
        """
        self._require_minted(token_id)
        return "%s%d.json" % (self.base_uri, token_id)

    def total_minted(self) -> int:
        return self._next_id - 1

    # ------------------------------------------------------------------ #
    # Minting
    # ------------------------------------------------------------------ #
    def mint(self, to: str, token_id: int = None) -> int:
        """Mint a new unique token to `to`.

        If `token_id` is omitted an auto-incrementing id is assigned. Returns
        the minted tokenId. Minting from/to the zero address is forbidden, and
        re-minting an existing id is forbidden (ids are unique forever).
        """
        if to == ZERO_ADDRESS:
            raise ERC721Error("mint to the zero address")

        if token_id is None:
            token_id = self._next_id

        if self._exists(token_id):
            raise ERC721Error("token %r already minted" % token_id)

        self._owners[token_id] = to
        self._balances[to] = self._balances.get(to, 0) + 1

        # Keep the auto-counter ahead of any explicitly-chosen id so future
        # auto-mints never collide.
        if token_id >= self._next_id:
            self._next_id = token_id + 1

        # ERC-721 models a mint as a Transfer from the zero address.
        self._emit("Transfer", frm=ZERO_ADDRESS, to=to, tokenId=token_id)
        return token_id

    # ------------------------------------------------------------------ #
    # Approvals
    # ------------------------------------------------------------------ #
    def approve(self, caller: str, approved: str, token_id: int):
        """Grant `approved` permission to transfer this one token.

        Only the token's owner (or an operator of the owner) may set this.
        """
        owner = self.owner_of(token_id)
        if approved == owner:
            raise ERC721Error("approval to current owner")
        if caller != owner and not self.is_approved_for_all(owner, caller):
            raise ERC721Error("approve caller is not owner nor approved operator")

        self._token_approvals[token_id] = approved
        self._emit("Approval", owner=owner, approved=approved, tokenId=token_id)

    def set_approval_for_all(self, caller: str, operator: str, approved: bool):
        """Grant/revoke `operator` control over ALL of the caller's tokens."""
        if operator == caller:
            raise ERC721Error("approve to caller")
        self._operator_approvals.setdefault(caller, {})[operator] = approved
        self._emit("ApprovalForAll", owner=caller, operator=operator, approved=approved)

    # ------------------------------------------------------------------ #
    # Transfers
    # ------------------------------------------------------------------ #
    def transfer_from(self, caller: str, frm: str, to: str, token_id: int):
        """Move `token_id` from `frm` to `to`, initiated by `caller`.

        `caller` must be authorized (owner, per-token approved, or operator).
        This is where an unauthorized transfer is rejected.
        """
        if not self._is_approved_or_owner(caller, token_id):
            raise ERC721Error("caller is not token owner nor approved")
        if self.owner_of(token_id) != frm:
            raise ERC721Error("transfer from incorrect owner")
        if to == ZERO_ADDRESS:
            raise ERC721Error("transfer to the zero address")

        # Clearing the per-token approval on transfer is mandated by the spec:
        # the new owner should not inherit the old owner's approvals.
        self._token_approvals.pop(token_id, None)

        self._balances[frm] -= 1
        self._balances[to] = self._balances.get(to, 0) + 1
        self._owners[token_id] = to

        self._emit("Transfer", frm=frm, to=to, tokenId=token_id)
