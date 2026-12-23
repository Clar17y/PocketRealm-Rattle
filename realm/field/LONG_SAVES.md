# Campaign timestamps beyond one year

The original [rest](../CONTRACT.md) and [field](CONTRACT.md) libraries accept elapsed intervals through 31,536,000,999 ms. Keep their input checks and proofs unchanged. A stored timestamp can be much older, including the first visit to Forest Edge and a skill that was never used. Opening an intact campaign must not depend on periodically playing it.

The application accepts real timestamps from 2000 through 2099 UTC. Reject a timestamp before the supported calendar range or later than the current instant. Entitlement expiry is an absolute future deadline and is checked separately. Keep the original timestamp on disk for every clock an action does not update. Read-only requests must never rewrite the save.

Pass an unchanged elapsed value to the kernels while it is in range. For a longer interval, use 1,000,000,000 ms plus its remainder modulo 10,000 ms as a representative duration. This covers more than eleven days. Both banks and all normal pools are full even starting at zero, every old 80-unit resource node has decayed, and every old skill window is ready to reset. Knockout still prevents passive HP regeneration. A Champion tick adds 110 hundredths of a turn. Ten whole seconds add 1,100 hundredths, so the remainder preserves the fractional credit needed on a spend. Simply clipping every old interval to the maximum would lose that distinction.

This extension concerns only the local campaign adapter. It leaves the earlier numerical domains intact. Check old saves in both formats, renewal of only the chosen clock, a skill idle for a year before first gathering, a long-depleted node, each tick residue across the boundary, and preservation of the last battle and future timestamp refusals.
