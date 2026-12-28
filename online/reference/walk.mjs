// Random walks: cases that nobody planned. The seed and the original's answers decide every step. The database draws
// new IDs each time, and a pick from a list depends on them. So a new recording of a walk can take another way.
// Replay needs only the recording.

export function dice(seed) {
  let x = seed >>> 0
  const next = () => (x = (Math.imul(x, 1664525) + 1013904223) >>> 0) / 2 ** 32
  const below = n => Math.floor(next() * n)
  return {
    next, below,
    between: (low, high) => low + below(high - low + 1),
    chance: share => next() < share,
    pick: list => list[below(list.length)],
  }
}

// `moves` is a list of [weight, async world => ...]. A move makes any number of requests with world.call and the
// other tools of a case. The walk puts a number before each step's name, so names may repeat.
export function walk({ seed, steps, setup, moves }) {
  return async tools => {
    let made = 0
    const world = { ...tools, ...dice(seed) }
    for (const [tool, at] of [['call', 0], ['refuse', 2], ['race', 0], ['emit', 0]])
      world[tool] = (...args) => {
        args[at] = `${++made}-${args[at]}`
        return tools[tool](...args)
      }
    await setup?.(world)
    const sum = moves.reduce((total, [weight]) => total + weight, 0)
    // A move that finds nothing to do makes no step.
    for (let turn = 0; made < steps && turn < 20 * steps; turn++) {
      let left = world.next() * sum
      const [, move] = moves.find(([weight]) => (left -= weight) < 0) ?? moves.at(-1)
      await move(world)
    }
  }
}
