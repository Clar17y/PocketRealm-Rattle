# Link and search rules

The strict package checks panic freedom. Expiry is monotone and adds 15 minutes for a code or two minutes for
a challenge throughout the date range used here. Page offsets are at most 990 and exact for pages 1 through 100.

A zero refresh interval never reuses a position. No position stays fresh for more than 900 seconds.
Tests cover the alphabet, refusal order, historical names, absent logs, search whitespace, aliases and edit limits.
Spelling distance counts UTF-16 units. Lowercase text order breaks ties and can differ from locale order
for accents and punctuation.
The navigation list has the 34 pages and aliases of the original. None defines extra keywords.
