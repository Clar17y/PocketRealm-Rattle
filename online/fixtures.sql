-- Synthetic, independent players. The fixture is valid only inside the lab.
BEGIN;
INSERT INTO accounts (id, email, password_hash) VALUES
    ('account-a', 'a@example.invalid', 'disabled'), ('account-b', 'b@example.invalid', 'disabled');
INSERT INTO players (id, username, account_id) VALUES
    ('a', 'FixtureA', 'account-a'), ('b', 'FixtureB', 'account-b');
INSERT INTO turn_banks (player_id, current_turns, regen_progress, last_regen_at)
    SELECT id, 9, 0, TIMESTAMP '2026-01-01 00:00:00' FROM players WHERE id IN ('a', 'b');
COMMIT;
