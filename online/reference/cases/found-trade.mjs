import { createCopperNode } from '../fixtures.mjs'

// Nodes that were found at the same moment come as they lie in the table.
export default async function ({ db, users: { c, d }, call }) {
  await createCopperNode(db, c.currentZoneId, c.id, 70)
  await call('nodes', 'c', 'GET /gathering/nodes?pageSize=3')
  const oak = await db.resourceNode.findFirstOrThrow({
    where: { zoneId: d.currentZoneId, resourceType: 'Oak Log' },
  })
  await call('another-oak', 'd', 'POST /admin/resource-nodes/spawn', { resourceNodeId: oak.id, capacity: 1 })
  await call('discoveries', 'd', 'GET /gathering/nodes')
}
