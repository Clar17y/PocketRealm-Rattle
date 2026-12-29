# A world keeps the potions it was seeded with. Before 21 June 2026 the two smaller stamina potions restored 30 and 60.
# The rules know 14 kinds and use the number 14 for no potion, so the old ones get 15 and 16. The greater one, with 100
# in those worlds, is kind 10.
s/^        _ => (50, 0, 0),$/        15 => (7, 30, 0), \/\/ Minor Stamina Potion before 21 June 2026\n        16 => (7, 60, 0), \/\/ Stamina Potion before 21 June 2026\n&/
s/\[u32; 14\]/[u32; 17]/g
s/\[0; 14\]/[0; 17]/g
s/\[1; *14\]/[1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 0, 0]/g
s/index >= NO_POTION {/index == NO_POTION || index > 16 {/
s/index < data::NO_POTION {/index != data::NO_POTION {/
s/^const NO_POTION: /pub const NO_POTION: /
