// Node 24. node realm/checks/vex_forge.mjs (PROBE | --reference-only) [--game PATH]
// The Forge's own comparison for the two shields that only Vex makes.
import {MODELED, corpus, replay} from './forge_replay.mjs';

await replay('vex_forge', game => corpus(game, true), MODELED, {
  input_sha256: '0bfe6de0609bd3414ffc28c81dc13877022cd09bfa783709823bfb727b6286d6',
  output_sha256: '16518a0d7e733edadaefe67aa471e3dde9eaaa6cc74ab2d4e8afda1c758fc9ba',
});
