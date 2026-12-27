// The command line of a comparison, and the answers of its probe.
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {parseArgs} from 'node:util';

export function command(name) {
  const {values,positionals} = parseArgs({allowPositionals:true,options:{
    game:{type:'string'},'reference-only':{type:'boolean'},
  }});
  if (positionals.length !== (values['reference-only'] ? 0 : 1) || positionals[0] === '') {
    throw Error(`Usage: node realm/checks/${name}.mjs PROBE|--reference-only [--game PATH]`);
  }
  return {game:values.game,probe:positionals[0]};
}

export function answers(probe,requests,expected) {
  const result = spawnSync(probe,[],{env:{},input:requests,timeout:90000,maxBuffer:expected.length+65536});
  if (result.error) throw result.error;
  assert.equal(result.status,0,'Probe failed: '+(result.signal ?? result.status));
  assert.equal(result.stderr.length,0,'Unexpected probe diagnostics');
  return result.stdout;
}
