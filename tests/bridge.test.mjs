import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {prepare,adapt} from '../../todo-product-studio/backend/art-direction-library/tools/prepare-case.mjs';
const root=new URL('../../todo-product-studio/backend/art-direction-library/',import.meta.url);
const entries=JSON.parse(fs.readFileSync(new URL('visual-cases/INDEX.json',root))).cases;
test('Explainer demo paths resolve locally and original drawing stays in the page',()=>{
  for(const c of entries){
    const src=fs.readFileSync(new URL(c.codePath,root),'utf8');
    if(!src.includes('/core/runtime/stage.js'))continue;
    assert.ok(c.dependencies.includes('explainer-runtime:stage.js'),c.id);
    const page=adapt(src,'16:9');
    assert.match(page,/data-aspect="16:9"/);
    assert.match(page,/\.start\(/);
    assert.doesNotMatch(page,/\/core\/runtime\/|\/node_modules\/three\/|new \w+\.WebGLRenderer\(/);
    for(const [,name] of page.matchAll(/\.\/explainer-v4\/([\w./-]+\.js)/g))
      assert.ok(fs.existsSync(new URL('visual-cases/explainer/'+name,root)),c.id+' '+name);
  }
});
test('project runtime shares safely, no overwrites or edits to the timeline',t=>{
  const dir=fs.mkdtempSync(path.join(os.tmpdir(),'bridge-'));
  t.after(()=>fs.rmSync(dir,{recursive:true,force:true}));
  const page=prepare('desktop-stickman-studio',dir);
  assert.match(fs.readFileSync(page,'utf8'),/data-aspect="9:16"/);
  assert.throws(()=>prepare('desktop-stickman-studio',dir),/already exists/);
  assert.throws(()=>prepare('../outside',dir),/Invalid/);
  assert.throws(()=>prepare('vox-halftone',dir),/asset rights/);
  prepare('algorithm-manim-canvas',dir);
  assert.ok(!fs.existsSync(path.join(dir,'film.html')));
  fs.appendFileSync(path.join(dir,'explainer-v4','bridge.js'),'// local');
  assert.throws(()=>prepare('3d-globe-network',dir),/differs/);
});
