export interface TurnChannel {
  /**
   * Send one LF-terminated tab-separated request line and synchronously return
   * the raw LF-terminated response frame bytes (at most 128 bytes).
   * Enforces sequence agreement and fails terminally on transport or framing errors.
   */
  request(line: string | Uint8Array): Buffer;

  /**
   * Idempotently close the channel, ending the child process normally where
   * possible with bounded shutdown escalation.
   */
  close(): void;
}

/**
 * Open a persistent synchronous channel backed by one trusted local executable
 * owned by a dedicated worker_thread.
 */
export function openChannel(executable: string, timeoutMs?: number): TurnChannel;
