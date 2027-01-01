# From builder to quality gate

One local test follows a stamped builder through join, import and publication to a quality gate on the published branch.

- Import prints the joined commit with the report in place. Extra entries, links and a changed bundle fail.
- The ledger records one release and one quality attestation for the published head. Evidence stops asking for quality.
- Rejoining either job fails without duplicating either record.
- A competing branch update survives publication. Breaking a handover fails the test.
