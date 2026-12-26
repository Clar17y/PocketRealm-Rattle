export default async function ({ call }) {
  // --- Create Support Tickets (Player) ---
  await call('ticket-create-invalid-short', 'a', 'POST /support/tickets', { title: 'bad' })
  await call('ticket-create-unknown-field', 'a', 'POST /support/tickets', {
    privacy: 'private',
    category: 'bug',
    area: 'combat',
    title: 'Extra field test',
    description: 'This payload has an unexpected property.',
    extra: true,
  })
  await call('ticket-create-bad-enum', 'a', 'POST /support/tickets', {
    privacy: 'everyone',
    category: 'bug',
    area: 'combat',
    title: 'Bad privacy enum',
    description: 'Testing invalid privacy enum rejection.',
  })

  const t1 = await call('ticket-create-public-redacted', 'a', 'POST /support/tickets', {
    privacy: 'public_candidate',
    category: 'bug',
    area: 'combat',
    title: 'Combat stuck for player@example.com',
    description: 'Token Bearer secret-token-123 and id 11111111-1111-4111-8111-111111111111 appeared.',
    expectedBehavior: 'Combat finishes normally.',
    actualBehavior: 'Playback froze after round 2.',
    reproductionSteps: '1. Start combat 2. Wait for round 2',
    screen: 'combat',
    appVersion: '1.0.0',
    apiVersion: '1.0.0',
    browser: 'TestBrowser/1.0',
    device: 'Desktop',
    requestId: 'req-123',
    sentryEventId: 'sentry-456',
    attachments: [
      {
        name: 'trace.txt',
        url: 'https://example.invalid/trace.txt',
        contentType: 'text/plain',
        sizeBytes: 128,
      },
    ],
  })
  if (!t1?.ticket?.publicId) throw new Error('Expected t1 publicId')

  const t2 = await call('ticket-create-private', 'b', 'POST /support/tickets', {
    privacy: 'private',
    category: 'account',
    area: 'auth',
    title: 'Private account report',
    description: 'Sensitive details that must be withheld from NDJSON export.',
  })
  if (!t2?.ticket?.publicId) throw new Error('Expected t2 publicId')

  const t3 = await call('ticket-create-not-sure', 'c', 'POST /support/tickets', {
    privacy: 'not_sure',
    category: 'suggestion',
    area: 'mobile',
    title: 'Unsure privacy report',
    description: 'Should also be withheld from external NDJSON export.',
  })
  if (!t3?.ticket?.publicId) throw new Error('Expected t3 publicId')

  const id1 = t1.ticket.publicId
  const id2 = t2.ticket.publicId
  const id3 = t3.ticket.publicId

  // --- Admin Scope & Update Refusals ---
  await call('ticket-patch-non-admin', 'a', `PATCH /support/tickets/${id1}`, { status: 'accepted' })
  await call('ticket-patch-bad-id', 'd', 'PATCH /support/tickets/not-a-public-id', { status: 'accepted' })
  await call('ticket-patch-empty-body', 'd', `PATCH /support/tickets/${id1}`, {})
  await call('ticket-patch-unknown-field', 'd', `PATCH /support/tickets/${id1}`, { bogus: 1 })
  await call('ticket-patch-bad-status', 'd', `PATCH /support/tickets/${id1}`, { status: 'bogus' })
  await call('ticket-patch-bad-flag', 'd', `PATCH /support/tickets/${id1}`, { sensitivityFlags: ['bogus'] })
  await call('ticket-patch-not-found', 'd', 'PATCH /support/tickets/SUP-00000000', { status: 'accepted' })

  // --- Update Successes ---
  await call('ticket-patch-accept', 'd', `PATCH /support/tickets/${id1}`, {
    status: 'accepted',
    note: 'Reproduced locally.',
    githubIssueUrl: 'https://example.invalid/issues/1',
    sensitivityFlags: ['personal_data'],
  })
  await call('ticket-patch-same-status', 'd', `PATCH /support/tickets/${id1}`, {
    status: 'accepted',
    note: 'Follow-up staff note.',
  })
  await call('ticket-patch-reject-dup', 'd', `PATCH /support/tickets/${id2}`, {
    status: 'rejected',
    note: 'Duplicate report.',
    duplicateTicketIds: [id1],
  })
  await call('ticket-patch-needs-info', 'd', `PATCH /support/tickets/${id3}`, {
    status: 'needs_info',
    note: 'Need reproduction steps.',
  })

  // --- Admin List (JSON) & Output Filters ---
  await call('tickets-list-non-admin', 'a', 'GET /support/tickets')
  await call('tickets-list-unknown-query', 'd', 'GET /support/tickets?nope=1')
  await call('tickets-list-bad-status', 'd', 'GET /support/tickets?status=not-a-status')
  await call('tickets-list-bad-limit', 'd', 'GET /support/tickets?limit=0')
  await call('tickets-list-bad-date', 'd', 'GET /support/tickets?createdAfter=not-a-date')

  await call('tickets-list-default', 'd', 'GET /support/tickets')
  await call('tickets-list-filtered', 'd', 'GET /support/tickets?status=accepted,rejected,needs_info&limit=25')
  await call('tickets-list-truncated', 'd', 'GET /support/tickets?status=accepted,rejected,needs_info&limit=1')
  await call('tickets-list-after-future', 'd', 'GET /support/tickets?status=accepted,rejected,needs_info&createdAfter=2026-12-31T00:00:00.000Z')
  await call('tickets-list-after-past', 'd', 'GET /support/tickets?status=accepted,rejected,needs_info&createdAfter=2026-01-01T00:00:00.000Z')

  // --- Admin Export (NDJSON) & Output Filters ---
  await call('tickets-export-non-admin', 'a', 'GET /support/tickets/export')
  await call('tickets-export-unknown-query', 'd', 'GET /support/tickets/export?nope=1')
  await call('tickets-export-bad-status', 'd', 'GET /support/tickets/export?status=bad')

  await call('tickets-export-filtered', 'd', 'GET /support/tickets/export?status=accepted,rejected,needs_info&limit=10&createdAfter=2026-01-01T00:00:00.000Z')
  await call('tickets-export-truncated', 'd', 'GET /support/tickets/export?status=accepted,rejected,needs_info&limit=1')
}
