# Full-resource friendly fights

`ghost_fighter` reads equipment totals, the active plan and unlocked actions for one side of a Discord duel.
Both sides start at full health, stamina and mana, independently of their current pools. A missing allocation counts as empty.
This path never creates an allocation, spends resources or changes a player. The existing combat rule assumes
level one for the untrainable evasion skill. The journal keeps one entry per event in order and uses the
shared combat log mapper for actor fields. Database reads and the resulting wire log need replay checks.
