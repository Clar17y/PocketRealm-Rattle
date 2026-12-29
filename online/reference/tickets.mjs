// Run with online.reference.lab record tickets, then replay tickets with --server pointing to online.
// A program which stops at the first cursor fetch loses the 129th line of "large".
import assert from 'node:assert/strict'
import { spawnSync } from 'node:child_process'
import { readFileSync, writeFileSync } from 'node:fs'
import { isDeepStrictEqual } from 'node:util'
import ts from 'typescript'
import { prepare } from './fixtures.mjs'
import { isLocalLab } from './target.mjs'
import { database, load, save } from './storage.mjs'

const url = process.env.DATABASE_URL
assert(isLocalLab(url))
const native = process.env.REFERENCE_NATIVE === '1'
const record = process.argv[2] === 'record'
assert(!record || !native)
const file = 'tickets.cli.gz'
const expected = record ? [] : load(file)
const steps = []
let different = 0
const script = 'apps/api/scripts/export-support-tickets'
if (!native) {
  // Resolve the imports against the image's compiled services.
  const source = readFileSync(script + '.ts', 'utf8').replaceAll('../src/services/', '../dist/services/')
  writeFileSync(script + '.cjs', ts.transpile(source, {module:ts.ModuleKind.CommonJS, target:ts.ScriptTarget.ES2022}))
}

const store = await database(url)
try {
  const {a} = await prepare(store, 'tickets')
  const service = native ? null : await import('../apps/api/dist/services/supportTicketService.js')
  async function check(name, args, filters = {}, database = url) {
    const start = native ? ['reference/online', 'tickets'] : [process.execPath, script + '.cjs']
    const result = spawnSync(start[0], [...start.slice(1), ...args], {
      env:{...process.env, DATABASE_URL:database, ALLOW_INSECURE_DATABASE:'1'},
      timeout:30000, maxBuffer:4*1024*1024, encoding:'utf8',
    })
    if (result.error || result.signal || ![0,1].includes(result.status)) throw Error(name + ' did not finish')
    if (database && (result.stdout.includes(database) || (native && result.stderr.includes(database))))
      throw Error('Database URL disclosed')
    const actual = {code:result.status, stdout:result.stdout, diagnostic:!!result.stderr}
    if (!native) {
      // The pinned CLI loops over a non-iterable page. Keep its real exit as well as
      // the bytes from the original service for the same successful query.
      assert.equal(actual.code, 1, name)
      if (filters) {
        assert(result.stderr.includes('tickets is not iterable'), name)
        const page = await service.listSupportTicketsForExport(filters)
        steps.push({name, args, script:actual, output:{
          code:0, stdout:page.tickets.map(service.supportTicketToJsonl).join(''), diagnostic:false,
        }})
      } else steps.push({name, args, script:actual, output:actual})
    } else steps.push({name, args, output:actual})
    const wanted = expected[steps.length - 1]
    if (native && wanted) delete wanted.script
    if (!record && !isDeepStrictEqual(wanted, steps.at(-1))) {
      console.error('tickets differs at', name)
      different++
    }
  }
  await check('empty', [])
  const statuses = ['new','needs_info','duplicate','accepted','rejected','security','known_issue','closed']
  const rows = Array.from({length:501}, (_,i)=>({
    id:'ticket-'+i, publicId:'SUP-'+i, source:'web', category:'bug', area:'other',
    privacy:['public','private','not_sure'][i%3], status:statuses[i] ?? 'new',
    title:'A "quote"\nsecond line', description:'An email test@example.invalid\nnext',
    expectedBehavior:'one', actualBehavior:'two', reproductionSteps:'click', staffNotes:'internal',
    attachmentMetadata:[{name:'screenshot',url:'https://example.invalid/file'}],
    reporterAccountId:a.accountId, reporterDisplayName:'tester', realmLabel:'World', discordReporterUserId:'1500000000000000001',
    createdAt:new Date(Date.UTC(2026,0,1,0,0,i)), updatedAt:new Date(Date.UTC(2026,0,1,1)),
  }))
  await store.db.supportTicket.createMany({data:rows.slice(0,8)})
  await check('partial', [])
  await store.db.supportTicket.createMany({data:rows.slice(8)})
  const before = await store.snapshot()
  await check('default', [])
  await check('again', [])
  await check('large', ['--format=jsonl','--limit=999','--status='+statuses.join(',')], {limit:999,statuses})
  await check('one', ['--limit=invalid','--limit=1','--unknown'], {limit:1})
  const date = '2025-12-31T21:00:01-03:00'
  await check('inclusive', ['--createdAfter='+date,'--status= needs_info, ,new'], {
    createdAfter:new Date(date),statuses:['needs_info','new'],
  })
  await check('empty flags', ['--limit=','--createdAfter='])
  for (const flag of ['--limit=0','--limit=-2','--limit=2.5','--limit=+1','--format=','--format=csv',
    '--status=,','--status=new,other','--createdAfter=no']) await check(flag, [flag], null)
  await check('empty database setting', [], null, '')
  await check('bad database setting', [], null, 'invalid-private-db')
  await check('offline', [], null, url.replace(':5432/', ':1/'))
  assert(isDeepStrictEqual(before, await store.snapshot()), 'export changed rows')
  if (record) save(file, steps)
  else assert.equal(steps.length, expected.length)
  console.log('tickets', steps.length, 'steps', different, 'different')
} finally {
  await store.db.$disconnect()
}
if (different) {
  process.exitCode = 1
  writeFileSync('/tmp/replay-differences', '')
}
