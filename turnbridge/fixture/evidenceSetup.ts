import { appendFileSync } from 'node:fs';
import { basename } from 'node:path';
import { afterAll, expect } from 'vitest';
import { nativeCounts, closeTurnWorker } from '@pocketrealm/game-engine';

afterAll((suite) => {
  closeTurnWorker();
  const evidencePath = process.env.TURNBRIDGE_EVIDENCE_FILE;
  if (!evidencePath) {
    return;
  }
  const filePath = suite?.file?.filepath ?? expect.getState().testPath ?? '';
  const record = {
    suite: basename(filePath),
    counts: nativeCounts(),
  };
  appendFileSync(evidencePath, `${JSON.stringify(record)}\n`, { encoding: 'utf8', mode: 0o600 });
});
