-- What the server needs besides the original's tables. They stay as they are.
CREATE SCHEMA rattle;

-- Every action that changes something leaves one row in the same transaction. If the answer to
-- a COMMIT gets lost, its row says whether the action is saved. Rows older than a day have no use.
CREATE TABLE rattle.receipts (
    action uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    made timestamptz NOT NULL DEFAULT now()
);
