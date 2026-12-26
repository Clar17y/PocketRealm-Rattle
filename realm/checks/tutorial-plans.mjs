// Node 24. The guided exploration of new and older characters, fought by the
// pinned original. tutorial_replay.mjs compares the branch that leads there.
import assert from 'node:assert/strict';
import {revision} from '../../inventory/pinned.mjs';
import {campaign, start} from './patrol-reference.mjs';

// A new character after five steps: Kessa's sword, the buckler, five points
// of strength and a rotation with its first spell.
const pupil = (seed,hp) => ({named:true,crafted:false,actions:[34,0],seed,hp,stamina:100,mana:50,gold:0,
  weapon:41,condition:7000,shield:4000,profile:[0,5,0,0,0,0],xp:[0,0,0],windows:[0,0,0],
  stock:Array(14).fill(0),forest:0});
const older = (seed,hp) => start(seed,{named:true,weak:hp < 60,hp});

// The first game is the one that a server with a fixed clock creates. Then
// take the first seeds that end the fight in each of its four ways.
const games = [await campaign('pupil 0',pupil(12345,100),[['forest',1,false,true]])];
for (const [name,make,...leg] of [['pupil',pupil,'forest',1],['older',older,'forest',4],['distant',older,'world',1]]) {
  for (const result of [1,2,3,4]) {
    for (let seed = 0;; seed++) {
      assert.ok(seed < 2000,name+' '+result);
      const game = await campaign(name+' '+result,make(seed,result === 1 ? 60 : 3),[[...leg,false,true]]);
      if (game.trips[0].fights[0].result !== result) continue;
      games.push(game);
      break;
    }
  }
}
for (const {trips:[t]} of games) {
  assert.equal(t.fights.length,1);
  assert.equal(t.spent,t.fights[0].result === 1 ? 100 : 50);
}
console.log(JSON.stringify({revision,games}));
