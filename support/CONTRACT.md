# Ordered group healing and threat, v1

Preserve the pinned [support helper](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/combatHelpers.ts#L127-L182). It runs in both the raid and boss resolvers. The caller supplies participants and mutable states in matching order, with unique nonempty IDs. Positions are one-based. Zero marks no participant. Use one threat row at most per participant. Initial healing done is zero and initial output target is unset.

## Eligibility and target selection

Process participants in input order. Skip the dead, missing actions, non-supportive categories and unsupported action types. Code 0 is no heal, 1 is self-heal and 2 is ally-heal, with a separate flag for the supportive category. The caller resolves identifiers to indices. Current HP and caps are integer values from zero through 1,000,000, with positive caps. Zero HP means dead. The initial alive set used for manual targeting stays valid because a heal on a live player always leaves that player alive, even in the over-cap case below.

Self-heal targets the caster. For ally-heal, a manual target that was alive at entry wins, even the caster or a full-health participant. Otherwise choose the live **other** participant with the lowest current absolute HP. Search after any earlier updates, breaking ties by the first position. If none exists choose the caster. No other candidate is tried because the chosen target happens to be full. Record the target field only for ally-heal, even when no HP changes. On a self-heal the numeric destination is the caster, while the recorded ally target remains zero.

## Amount and credit

Let flat and the caster's maximum HP be nonnegative integers through 1,000,000. The supplied fraction is finite binary64 in [0,10]. Missing fields use zero. Multiply the fraction by the **caster's** maximum HP, round the product to binary64, floor it, and add flat. For the target, cap the resulting HP at the target's maximum. Actual healing is the change in HP. If HP is already above the cap, the result decreases HP and the actual heal is negative. Preserve that result in the synthetic domain.

Use nonnegative credit and debit fields to encode an otherwise signed amount. The caster’s healingDone is the change, including a negative change. For a matching threat entry add exactly half the change to the caster’s threat. With scores measured in half units, add the credit or subtract the debit directly. A missing entry gets no update. Initial threat in half units is an integer in [0,1,000,000,000]. If the resulting score goes below zero record the magnitude separately. Timers must remain unchanged.

## Proof and challenges

Verify the ordered lowest-HP scan over arbitrary finite slices, the eligibility and destination rules, per-recipient arithmetic and threat credit against the [formal rules](specs/Lib.antt). Use a wide unsigned integer for the requested amount. The formal cast is defined for all inputs and agrees with floor on the stated products. Compare complete states after linked sequences, including changed targets after earlier heals, valid self targets, dead and unknown requests, an absent threat row, ties at different health fractions, over-cap inputs, skipped participants, and repeated rounds. Probe an ordinary ally heal and a potion fallback through the actual pinned raid resolver, using recorded inputs. Compare caller resource and target changes, and distinguish that observation from the numerical proof. String decoding, state-array assembly, downstream action processing, combat outcomes and persistence remain outside the proof.
