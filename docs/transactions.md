# Standalone atomic transactions

`AtomicStash` is an original SQLite-only simulation adapter. It cannot read a
game stash or grant native rewards. Initial bags/items are supplied synthetic
facts. `NativeUnavailable` always refuses, regardless of configuration or input.

Allowed tokens are `fictional_credit`, `fictional_contraband`, `keepsake`.
Quantities are abstract integer game tokens with no physical units or real-world
drug names. Bags have an existing exact-generation owner, purpose (`pocket`,
`stock`, `stash`, `lost_property`), capacity and revision. No completion creates
a destination bag or mints an item/reward. Missing player's stash fails closed.

## One atomic completion

A registered plan contains an operation ID, encounter ID, save scope, 1..4
transfer legs, expected revisions for every touched bag, outcome and optional
original property claim. Registration binds it to participants, session,
completion due time and expiry. JSON cannot declare its own verified completion.
The world registers the plan when starting a valid synthetic encounter.

On completion, one `BEGIN IMMEDIATE` transaction:

1. Returns an existing matching operation receipt for a retry; rejects conflicting
   reuse of the operation ID or a consumed/cancelled/unknown completion.
2. Verifies standalone capability/scope, registered plan/session/time, current
   participant generations, ownership, availability, protection and locality.
3. Checks bag revisions, existing stock and final capacities for all legs.
4. Applies every leg, increments each touched bag once, maintains property
   claims, verifies per-item conservation, writes receipt and consumes completion.
5. Commits all changes together. A refusal or SQL exception rolls back them all.

Simultaneous exchanges use final net capacities, so two full bags can exchange
existing tokens. Partial second-leg failure changes nothing. A stale revision
refuses instead of spending twice. A completed encounter cannot issue another
operation. Concurrent retries serialize and receive one committed receipt.

## Provenance and restitution

A loss records the original source/victim bag, custodian bag, item and whole
quantity. Secondary robbery changes custody of that same claim. Restitution must
return the whole remaining claim to the exact original victim bag, then marks
it consumed. It cannot create a second recovery or redirect the same claim to a
different recipient. A lost-property return separately requires the existing
owner's own lost-property bag and pocket. These are fungible fictional unit
claims, not unique game asset identities. If units are unavailable, transfer
fails; the adapter does not replace them with fabricated rewards.

## Persistence, privacy and bounds

Default CLI runs use an in-memory SQLite database and print the resulting state.
The Python adapter optionally accepts a new `.sqlite3` path for durable synthetic
receipts; existing files are refused unless `reopen=True`, which never reseeds.
It rejects symlinks, wrong scopes, unsupported versions, foreign schemas,
unexpected views/triggers, integrity failures and files above 8 MiB. SQLite
parameters carry data; no input is executed as SQL or loaded as an extension.

There are <=64 bags, three allowed item types, <=512 authorizations/operations
and <=512 claims. Completed/cancelled authorizations count toward the limit.
Receipts are never evicted; a full journal refuses new transactions. Existing
matching retries continue to return their receipts. JSON reports use exclusive
creation, and SQLite files/journals are ignored by Git and public export guards.
Keep local scenarios and reports in ignored `.development/` or outside source.

After an I/O exception, reopen the supported synthetic ledger and retry the exact
same operation/plan to reconcile; never invent a replacement operation ID. A
crash after commit is recovered by the retained receipt. Back up the SQLite file
only while closed or using SQLite's supported backup mechanism. The database
is not an authentication boundary against someone who can edit their own local
simulation files, and no record in it is accepted as native reward authority.

## Native capability boundary

A future adapter would need a legitimate documented interface and exact build
evidence for ambient ownership, quest exclusion, offline mode, stable generation
and save identity, actual successful encounter completion, existing native
inventory/stash identity, atomic compare-and-swap transfer and retry receipts.
Separate remove/add calls cannot meet this contract. Unsupported interfaces must
stay disabled. This release supplies none, makes no guessed calls, and never
accesses base game files, a runner, DRM or anti-cheat internals.
