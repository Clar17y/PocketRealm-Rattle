import {id} from '../fixtures.mjs'
import {malformed} from './malformed.mjs'

const challenge = {channel:7,command:'duel',options:{opponent:21}}
const accept = {channel:7,actor:21,button:'duel:accept:d1:'+id(21)}
const page = {channel:7,button:'duel:replay:d1:1'}

export default [
  ...malformed('challenge',challenge,'POST duels',{duel:null}),
  ...malformed('accept',accept,'POST duels/d1/resolve',{duel:null}),
  ...malformed('replay',page,'GET duels/d1/replay',{replay:null})
]
