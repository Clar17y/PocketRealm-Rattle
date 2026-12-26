-- Mirror the conditional update in turnBankService.ts. The caller binds the
-- observed snapshot, followed by the prospective Rattle receipt and clock.
UPDATE turn_banks
SET current_turns = $5, regen_progress = $6, last_regen_at = $7
WHERE player_id = $1
  AND current_turns = $2
  AND regen_progress = $3
  AND last_regen_at = $4
RETURNING player_id;
