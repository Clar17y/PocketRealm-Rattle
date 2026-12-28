-- Players who exist only for tests. Every second one is a Champion.
INSERT INTO accounts (id, email, password_hash, is_premium, premium_expires_at)
    SELECT 'account-' || i, 'player' || i || '@example.invalid', 'disabled', i % 2 = 0,
        CASE WHEN i % 2 = 0 THEN TIMESTAMP '2100-01-01' END
    FROM generate_series(1, 1000) i;
INSERT INTO players (id, username, account_id)
    SELECT '49b2bb4e-beef-4000-8000-' || lpad(i::text, 12, '0'), 'Trial' || i, 'account-' || i FROM generate_series(1, 1000) i;
INSERT INTO turn_banks (player_id, current_turns, regen_progress, last_regen_at)
    SELECT id, 60000, 0, now() AT TIME ZONE 'UTC' FROM players;
